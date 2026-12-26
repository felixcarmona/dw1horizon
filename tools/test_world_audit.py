"""Story-frontier regressions, unsafe-edge mutants, and legacy-save escape paths."""
import ast
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from world_audit import Edge, MOD, ROOT, World, arc_audit, audit, baseline_changes, possible, profile_state, reachable


class WorldGates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = World()
        cls.original, cls.horizon = cls.world.graphs()

    def profile(self, name):
        return profile_state(next(p for p in self.world.policy['profiles'] if p['name'] == name))


    def test_birdramon_lands_on_three_more_screens_once_hawkmon_is_recruited(self):
        landings = {e.target: e for e in self.horizon if e.source == 207 and e.kind == 'transport'}
        self.assertEqual(sorted(landings), [21, 35, 38, 70, 79, 93, 105, 119, 140])
        self.assertFalse({21, 35, 140} & {e.target for e in self.original if e.source == 207 and e.kind == 'transport'})
        for target, cost in ((21, 1000), (35, 1000), (140, 3000)):
            e = landings[target]
            self.assertEqual(e.entry, 9)
            self.assertIn('recruited(Species.Birdramon)', e.condition)
            self.assertIn('recruited(Species.Hawkmon)', e.condition)
            self.assertIn(f'money >= {cost}', e.condition)


    def test_unsafe_sewer_edge_is_detected(self):
        mutant = self.horizon + [Edge(27, 220, 1, 'True', 'test mutant', 'map')]
        failures = audit(self.world, self.original, mutant)
        self.assertTrue(any(f['profile'] == 'factory-closed' and f['screen'] == 220 and not f['allowed']
                            for f in failures))

    def test_unsafe_northern_edge_is_detected(self):
        mutant = self.horizon + [Edge(27, 165, 1, 'True', 'test mutant', 'map')]
        failures = audit(self.world, self.original, mutant)
        self.assertTrue(any(f['profile'] == 'before-regional-unlocks' and f['screen'] == 165
                            and not f['allowed'] for f in failures))

    def test_bypass_of_metalgreymon_is_detected(self):
        mutant = self.horizon + [Edge(247, 225, 0, 'True', 'test mutant', 'map')]
        failures = audit(self.world, self.original, mutant)
        self.assertTrue(any(f['profile'] == 'metalgreymon-barrier' and f['screen'] == 225
                            and not f['allowed'] for f in failures))


    def test_no_unreviewed_early_original_areas(self):
        self.assertEqual([f for f in audit(self.world, self.original, self.horizon) if not f['allowed']], [])
        self.assertEqual(self.world.unresolved, [])
        self.assertEqual(baseline_changes(self.world, self.original), [])
        self.assertEqual([f for f in arc_audit(self.world, self.horizon) if not f['allowed']], [])







    def test_arcs_keep_their_entry_prerequisites(self):
        cases = [
            ({'root1': False}, (366, 367, 368)),
            ({'root2': False}, (307, 308)),
            ({'post_guided': False, 'bone_field_visited': False}, (305, 306)),
            ({'root3': False, 'recruited(Species.Angemon)': False,
              'engine.game_beaten': False, 'back_dimension_portal': 0}, (310, 311)),
            ({'ogre_fortress_cleared': False, 'root1': False, 'Canyon.OPEN': False, 'Canyon.CHASING': False},
             (300, 301, 302, 303)),
            ({'mt_infinity_entrance_found': False}, (312, 313)),
            ({'recruited(Species.Digmon)': False, 'trigger(308)': False}, tuple(range(357, 366))),
            ({'recruited(Species.Whamon)': False}, (309,)),
        ]
        for state, screens in cases:
            with self.subTest(state=state):
                paths = reachable(self.horizon, state)
                self.assertTrue(set(screens).isdisjoint(paths))



    def test_original_northern_way_around_canyon_is_preserved(self):
        state = self.profile('before-canyon-rumor')
        self.assertFalse(state['invisible_bridge_rumor_heard'])
        self.assertIn(38, reachable(self.original, state))
        self.assertIn(38, reachable(self.horizon, state))


    def test_freezing_library_jump_keeps_its_callers(self):
        edges = [e for e in self.original if e.target == 137
                 and 'libraries/s203/script.py' in e.evidence]
        self.assertTrue({89, 92, 93, 94}.issubset({e.source for e in edges}))
        self.assertTrue(all(e.condition != 'True' for e in edges))

    def test_debug_city_is_excluded_even_from_partial_frontiers(self):
        self.assertNotIn(238, reachable(self.original, {}))
        cheat = Edge(109, 238, 9, 'True', 'debug menu mutant', 'step',
                     effects=(('debug_mode', True),))
        self.assertNotIn(238, reachable([cheat], {}))



class Conditions(unittest.TestCase):
    def test_unknown_condition_never_hides_a_route(self):
        self.assertTrue(possible('has(Item.Gear) and root2', {'root2': True}))
        self.assertFalse(possible('has(Item.Gear) and root2', {'root2': False}))
        self.assertTrue(possible('root2 or has(Item.Gear)', {'root2': False}))

    def test_flag_written_before_warp_changes_the_frontier(self):
        edge = Edge(247, 312, 0, 'True', 'Devimon pays his debt', 'step',
                    effects=(('mt_infinity_devimon_beaten', True),))
        self.assertNotIn(312, reachable([edge], {'mt_infinity_devimon_beaten': False}, starts=(247,)))
        self.assertIn(312, reachable([edge], {}, starts=(247,)))


if __name__ == '__main__':
    unittest.main()
