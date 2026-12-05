"""The effects of the Darkness, Light, Water, Weapon and Earth rows (tools/technique_effects): each one builds into a chunk of the
machine's size, keeps what it leaves in memory inside what the disc's own effects keep, plays in the simulator to
its end, sounds, and hits what its technique hits (one enemy, or all of them for the area ones). The ones that hit by
position miss a target that walks away. The finishers written the same way (finishers.py, finishers_<kind>.py) pass the same checks,
against the range of their own design (content/finishers/imports.json)."""
import glob
import importlib
import json
import os
import unittest

from tools import efecompose as E
from tools import efesim as S
from tools.technique_effects import dark, earth, light, water, weapon

ROWS = {'dark': dark, 'light': light, 'water': water, 'weapon': weapon, 'earth': earth}
KEPT_MAX = 14 * 1024            # the largest of the disc's own effects keeps about 14 KB
# the single-target techniques whose hit is where the target stood, not the target (a shot's flight, a strike's spot)
DODGED = (123, 128, 131, 135, 137, 138, 139, 142, 147, 154, 157)
# the finishers (by species) that fly to where the target stood
FINISHERS_DODGED = (433, 409, 403,
                    185, 190, 195, 202, 205, 213, 214, 218, 225, 227, 228, 232, 235, 236, 240, 244,
                    246, 254, 269, 273, 278, 282, 285, 286, 291, 299, 304, 307, 311, 322, 460)


def finisher_effects(module):
    """{species: effect} of one of the finishers' modules (finishers.py, finishers_<kind>.py)."""
    return importlib.import_module('tools.technique_effects.' + module).EFFECTS


def play(chunk, walk=0):
    """The chunk cast by fighter 1 on fighter 2, two more enemies beside it, at the distance techniques are cast
    from; walk: what the target moves sideways every tick."""
    f = [None] * 10
    f[1] = S.Fighter(-2, (0, 0, 0), 0)
    for k, pos in enumerate(((0, 0, -700), (450, 0, -920), (-450, 0, -920))):
        f[2 + k] = S.Fighter(-2, pos, 0x800)
    sim = S.Sim(chunk, f, 1, 2, seed=1)
    run(sim, walk)
    return sim


def run(sim, walk=0):
    for _ in range(240):
        sim.fighters[2].pos[0] -= walk
        sim.step(reset_hits=False)
        if not sim.live():
            break


def casts(chunk, n=3):
    """Whom each of n casts of one loaded chunk hits and the sounds it plays (not where or on which tick: a scatter
    draws other numbers each cast): the engine runs the init script once a fight, so a cast must not depend on what
    the one before left behind."""
    sim, seen = play(chunk), []
    for k in range(n):
        if k:
            sim.recast()
            run(sim)
        seen.append((sorted(h[1] for h in sim.hits), [s[1] for s in sim.sounds]))
    return seen


def entries(finisher=False):
    with open(os.path.join('content', 'battle', 'own-effects.json')) as f:
        spec = json.load(f)
    return {int(k): e for k, e in spec.items() if k != 'note' and 'authored' in e
            and e['authored'].startswith('finishers') == finisher}


def finisher_moves():
    with open(os.path.join('content', 'finishers', 'imports.json')) as f:
        return {e['species']: e for e in json.load(f)['finishers']}


def own_effect(species):
    name = next(n for n in os.listdir(os.path.join('content', 'species')) if n.startswith(f'{species}-'))
    with open(os.path.join('content', 'species', name)) as f:
        return json.load(f).get('own_effect')


def technique(tid):
    name = next(n for n in os.listdir(os.path.join('content', 'techniques')) if n.startswith(f'{tid}-'))
    with open(os.path.join('content', 'techniques', name)) as f:
        return json.load(f)


class TechniqueEffects(unittest.TestCase):
    def test_committed_chunks_are_the_drawn_ones(self):
        # The player's patcher reads content/battle/own-effects.bin.z: it has no numpy to draw them.
        from tools.technique_effects import prebuilt
        with open(os.path.join('content', 'battle', 'own-effects.json')) as f:
            spec = json.load(f)
        self.assertEqual(prebuilt.load('.', spec), prebuilt.draw(spec),
                         'run python3 -m tools.technique_effects.prebuilt')

    def test_aimed_techniques_need_a_target(self):
        """Every authored effect reads its target at its first tick; a confused fighter with no target
        (BTL_selectConfusedMove) may only pick techniques with bit 0 of unk3 (T), or the effect script reads a NULL
        target and the fight hangs. A support technique (range 4) targets its caster."""
        for e in entries().values():
            with open(glob.glob(os.path.join('content', 'techniques', f"{e['technique']}-*.json"))[0]) as f:
                t = json.load(f)
            if t['range'] != 4:
                self.assertTrue(t['unk3'] & 1, f"{t['name']} ({t['id']}) is aimed but not flagged T")

    def test_every_new_technique_has_its_effect(self):
        e = entries()
        self.assertEqual(sorted(e), list(range(330, 370)))
        for key, entry in e.items():
            self.assertEqual(entry['technique'], key - 330 + 122)
            self.assertIn(entry['technique'], ROWS[entry['authored']].EFFECTS)

    def test_every_authored_finisher_is_its_species_own_effect(self):
        moves = finisher_moves()
        for key, entry in entries(finisher=True).items():
            species = entry['technique']
            with self.subTest(species=species, name=entry['name']):
                self.assertIn(species, finisher_effects(entry['authored']))
                self.assertEqual(moves[species]['name'], entry['name'])
                self.assertEqual(moves[species]['effect']['status'], 'authored')
                own = own_effect(species)
                self.assertEqual(own['chunk'], key)
                self.assertEqual(own['technique'], moves[species]['replaces']['name'])
        modules = {e['authored'] for e in entries(finisher=True).values()}
        self.assertEqual(sorted(e['technique'] for e in entries(finisher=True).values()),
                         sorted(s for m in modules for s in finisher_effects(m)))

    def test_each_finisher_builds_plays_and_hits(self):
        moves = finisher_moves()
        for key, entry in sorted(entries(finisher=True).items()):
            species = entry['technique']
            with self.subTest(species=species, name=entry['name']):
                chunk, kept = finisher_effects(entry['authored'])[species]().build(0x100 + key)
                self.assertEqual(len(chunk), E.CHUNK)
                self.assertLessEqual(kept, KEPT_MAX)
                sim = play(bytes(chunk))
                self.assertFalse(sim.live(), 'still running after 240 ticks')
                self.assertGreaterEqual(sim.tick, 20)
                self.assertTrue(sim.sounds)
                self.assertTrue(sim.sprites or sim.quads)
                wants = [2, 3, 4] if moves[species]['move']['range'] == 3 else [2]
                self.assertEqual(sorted({h[1] for h in sim.hits}), wants)
                if species in FINISHERS_DODGED:
                    self.assertNotIn(2, {h[1] for h in play(bytes(chunk), walk=60).hits})

    def test_each_builds_plays_and_hits(self):
        for key, entry in sorted(entries().items()):
            tid = entry['technique']
            with self.subTest(technique=tid, name=entry['name']):
                chunk, kept = ROWS[entry['authored']].EFFECTS[tid]().build(0x100 + key)
                self.assertEqual(len(chunk), E.CHUNK)
                self.assertLessEqual(kept, KEPT_MAX)
                sim = play(bytes(chunk))
                self.assertFalse(sim.live(), 'still running after 240 ticks')
                self.assertGreaterEqual(sim.tick, 20)
                self.assertTrue(sim.sounds)
                self.assertTrue(sim.sprites or sim.quads)
                hit = sorted({h[1] for h in sim.hits})
                wants = {3: [2, 3, 4]}.get(technique(tid)['range'], [2])    # range 3: every enemy; 4: the caster,
                self.assertEqual(hit, wants)                                # which the game makes the target
                if tid in DODGED:
                    self.assertNotIn(2, {h[1] for h in play(bytes(chunk), walk=60).hits})

    def test_every_cast_plays_as_the_first(self):
        # Clay Bomb's throw counter, set only by the init script, hit with the first cast of a fight and never again
        for finisher in (False, True):
            for key, entry in sorted(entries(finisher).items()):
                effects = finisher_effects(entry['authored']) if finisher else ROWS[entry['authored']].EFFECTS
                with self.subTest(effect=key, name=entry['name']):
                    chunk, _ = effects[entry['technique']]().build(0x100 + key)
                    first, *later = casts(bytes(chunk))
                    for seen in later:
                        self.assertEqual(seen, first)


if __name__ == '__main__':
    unittest.main()
