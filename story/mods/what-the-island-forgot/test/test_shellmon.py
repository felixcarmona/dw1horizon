"""The Motor must wait for Shellmon's plea without closing either quest route; breaking it does not recruit him, it lets him appear on 127."""
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from test_factory import ROOT, Dummy, handler
from test_story import Counter


ENGINE = 'story/mods/what-the-island-forgot/arcs/canyon/engine-room.py'
BRIDGE = 'story/base/zones/great-canyon-bridge/s039-39/script.py'
WAITS = 'story/mods/what-the-island-forgot/arcs/challenges/shellmon.py'
CANYON = 'story/base/zones/great-canyon/s122-127/script.py'
WAY = 'story/mods/what-the-island-forgot/arcs/canyon/shellmon-way.py'


class Shellmon(unittest.TestCase):
    def scene(self, plea=False, joined=False, answer=True):
        dummy = Dummy()
        prompts, joins, stages = [], [], []
        env = {name: Counter() for name in (
            'shellmon_plea_heard', 'root1', 'invisible_bridge_rumor_heard',
            'invisible_bridge_crossed', 'glances')}
        env['shellmon_plea_heard'].set(plea)
        residents = {35} if joined else set()

        def recruit(species, prosperity=0):
            residents.add(species)
            joins.append((species, prosperity))

        def ask(**options):
            prompts.append(options)
            return answer

        env.update(tamer=dummy, partner=dummy, narrator=dummy, camera=dummy,
                   sound=dummy, wait=dummy, fade_to_white=dummy, fade_from_white=dummy,
                   ask=ask, recruit=recruit, recruited=residents.__contains__,
                   Species=SimpleNamespace(Shellmon=35), Canyon=SimpleNamespace(SETTLED=2),
                   advance=stages.append)
        choice = handler(ENGINE, 'the_choice', env)
        return env, choice, prompts, joins, stages

    def hear_plea(self, env):
        dummy = Dummy()
        env.update(ogre_fortress_cleared=True, canyon_elevator_ridden=True,
                   ogre_fortress_elevator_ridden=False, t51=dummy, anim=dummy)
        handler(BRIDGE, 'step0', env)()
        self.assertTrue(env['shellmon_plea_heard'])

    def test_machine_first_defers_destruction_and_recruitment(self):
        env, choice, prompts, joins, stages = self.scene()
        choice()
        self.assertEqual(prompts, [])
        self.assertFalse(env['root1'])
        self.assertFalse(env['invisible_bridge_crossed'])
        self.assertEqual(joins, [])
        self.assertEqual(stages, [2], 'the rest of the chase must continue')

    def test_machine_first_then_plea_then_return(self):
        env, choice, prompts, joins, stages = self.scene()
        choice()
        self.hear_plea(env)
        # The existing settled/notebook/not-root1 entry handler retries the choice.
        handler(ENGINE, 'the_motor_again', env)()
        self.assertEqual(len(prompts), 1)
        self.assertTrue(env['root1'])
        self.assertTrue(env['invisible_bridge_crossed'])
        self.assertEqual(joins, [], 'breaking the Motor does not recruit him on the spot')

    def test_plea_first_can_break_motor(self):
        env, choice, prompts, joins, stages = self.scene(plea=True)
        choice()
        self.assertTrue(env['root1'])
        self.assertEqual(joins, [])
        self.assertEqual(len(prompts), 1)

    def test_declining_changes_nothing_and_he_stays_away(self):
        env, choice, prompts, joins, stages = self.scene(plea=True, answer=False)
        choice()
        self.assertFalse(env['root1'])
        self.assertEqual(joins, [])
        self.assertEqual(self.on_screen_127(env, ridden=True), ['left'])

    def test_shellmon_appears_on_127_only_after_the_motor(self):
        env, choice, prompts, joins, stages = self.scene(plea=True)
        self.assertEqual(self.on_screen_127(env, ridden=True), ['left'])
        choice()
        self.assertEqual(self.on_screen_127(env, ridden=True), [])
        # his original talk recruits him
        dummy = Dummy()
        env.update(shellmon=dummy, t5=dummy, anim=dummy, say=dummy, walk_away=dummy)
        handler(CANYON, 'talk', env, 'shellmon.')()
        self.assertEqual(joins, [(35, 2)])

    def on_screen_127(self, env, ridden):
        """What the 127 entry handler does: the guard is the handler's own `when`, evaluated here by hand."""
        out = []
        env.update(home_shellmon=SimpleNamespace(leave=lambda: out.append('left')), ogre_fortress_elevator_ridden=ridden)
        waits = (env['ogre_fortress_elevator_ridden'] and env['shellmon_plea_heard']
                 and not env['root1'] and not env['recruited'](35))
        if waits:
            handler(WAITS, 'shellmon_waits_for_the_motor', env)()
        return out

    def test_declining_can_be_reversed_on_revisit(self):
        env, choice, prompts, joins, stages = self.scene(plea=True, answer=False)
        choice()
        env['ask'] = lambda **options: True
        handler(ENGINE, 'the_motor_again', env)()
        self.assertTrue(env['root1'])
        self.assertEqual(joins, [])

    def test_existing_recruit_is_preserved_without_duplicate_reward(self):
        for plea in (False, True):
            with self.subTest(plea=plea):
                env, choice, prompts, joins, stages = self.scene(plea=plea, joined=True)
                choice()
                self.assertTrue(env['recruited'](35))
                self.assertEqual(joins, [])

class EveryWayUpReachesShellmon(unittest.TestCase):
    """Route trap: the fortress lift up, or the canyon lift Roof -> 366 -> "Down 2", leaves 180 set and 181 clear."""

    def edge(self, root1, plea, joined, ridden181):
        env = {name: Counter() for name in ('root1', 'shellmon_plea_heard', 'ogre_fortress_elevator_ridden')}
        env['root1'].set(root1)
        env['shellmon_plea_heard'].set(plea)
        env['ogre_fortress_elevator_ridden'].set(ridden181)
        warps = []
        env.update(tamer=Dummy(), warp=lambda screen, entry=0: warps.append((screen, entry)),
                   Screen=SimpleNamespace(great_canyon_127=127), Species=SimpleNamespace(Shellmon=35),
                   recruited=lambda species: joined)
        guard = (root1 and plea and not joined)
        if guard:        # the hook's own `when`, evaluated by hand as above
            handler(WAY, 'to_shellmon', env)()
        return env, warps, guard

    def test_in_the_state_either_flag_pair_leads_to_127_and_stands_him_there(self):
        for ridden181 in (False, True):
            with self.subTest(ridden181=ridden181):
                env, warps, guard = self.edge(True, True, False, ridden181)
                self.assertTrue(guard)
                self.assertEqual(warps, [(127, 0)])
                # the base maphead's own condition for 127 (hooks.py): he is spawned
                self.assertTrue(env['ogre_fortress_elevator_ridden'] and env['shellmon_plea_heard'])

    def test_outside_the_state_the_hook_is_silent(self):
        for root1, plea, joined in ((False, True, False), (True, False, False), (True, True, True)):
            with self.subTest(root1=root1, plea=plea, joined=joined):
                self.assertFalse(self.edge(root1, plea, joined, False)[2])

    def test_hook_guard_is_exactly_the_state(self):
        src = (ROOT / WAY).read_text()
        self.assertIn('when=root1 and shellmon_plea_heard and not recruited(Species.Shellmon)', src)


class WaitingShellmonHasNoGoblimon(unittest.TestCase):
    """Council (Panon, 2026-12-18): no Goblimon on 127 while Shellmon waits (the Motor broken, he is not in the city yet)."""

    # 127's setup as the base MAPHEAD places it: the screen's only wild Goblimon is slot 1 (slot 0 is Shellmon)
    BASE_127 = ('.section 127 sec127\nsec127:\n    SET_SCRIPT 122, 127\n'
                '    LOAD_DIGIMON 80\n    LOAD_DIGIMON 155\n    SET_DIGIMON 80, 1, 1\n    END_SECTION\n')
    ROOT1, SHELLMON = 719, 235          # the story flag root1 and Shellmon's recruited flag in the compiled MAPHEAD

    def test_goblimon_is_the_only_ordinary_wild_of_127(self):
        from tools.dws.recruit_screens import ordinary_slots
        ordinary_slots.cache_clear()
        self.assertEqual(ordinary_slots(127), {1}, 'a Goblimon the guard does not cover would stand beside the waiting Shellmon')

    def test_shellmon_site_keeps_the_wilds_away_exactly_while_he_waits(self):
        src = (ROOT / WAITS).read_text()
        self.assertIn('alone=(root1 and not recruited(Species.Shellmon)) or challenger == CH_SHELLMON', src)
        from tools.dws import presence, recruitment
        from tools.dws.recruit_screens import guard_wilds
        waiting = ('and', [('trig', self.ROOT1), ('not', ('trig', self.SHELLMON))])
        challenge = ('cmp', 'p15', '==', 34)
        comp = SimpleNamespace(placements=[(127, 2, 35)], city={'presence': {127: {
            'npcs': [(2, 35, 0, challenge)], 'alone': [(2, ('or', [waiting, challenge]))]}}})
        for story in (False, True):
            with recruitment.story(story):
                text = guard_wilds(comp, self.BASE_127, [])
            with patch.dict(presence._CACHE, {'prog': presence.Program(text)}):
                for root1 in (False, True):
                    for recruited in (False, True):
                        triggers = ([self.ROOT1] if root1 else []) + ([self.SHELLMON] if recruited else [])
                        placed = presence.run_original(127, presence.Concrete(triggers=triggers, pstats={15: 0}))[0]
                        goblimon = [slot for slot, (species, _) in placed.items() if species == 80]
                        waits = root1 and not recruited
                        self.assertEqual(goblimon, [] if waits else [1], (story, root1, recruited))


if __name__ == '__main__':
    unittest.main()
