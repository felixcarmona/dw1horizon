"""The Back Dimension's warp pads never take the tamer's control without a warp, whatever the portal says."""
from types import SimpleNamespace
import unittest

from test_factory import Dummy, handler

PAD_228 = 'story/base/zones/back-dimension/s187-228/script.py'
PAD_226 = 'story/base/zones/back-dimension/s185-226/script.py'


def run(path, name, decorator, portal):
    calls = []
    dummy = Dummy()
    tamer = SimpleNamespace(walk=lambda *a, **kw: calls.append('walk'))
    screen = SimpleNamespace(**{n: n for n in ('ice_sanctuary_104', 'mansion_basement', 'ogre_fortress_47', 'freezeland_92',
                                               'overdell_cemetery', 'fortress_entrance', 'back_dimension_227')})
    env = dict(back_dimension_portal=portal, tamer=tamer, Screen=screen, wait=dummy,
               warp=lambda target, **kw: calls.append(('warp', target)))
    handler(path, name, env, decorator)()
    return calls


class PadsWithoutDestination(unittest.TestCase):
    def test_228_pad_is_inert_for_the_summits_portal_states(self):
        for portal in (0, 4):
            self.assertEqual(run(PAD_228, 'step1', 'dimension.on_step(1', portal), [])

    def test_228_pad_warps_as_before_for_1_to_3(self):
        for portal, target in ((1, 'ice_sanctuary_104'), (2, 'mansion_basement'), (3, 'ogre_fortress_47')):
            self.assertEqual(run(PAD_228, 'step1', 'dimension.on_step(1', portal), ['walk', ('warp', target)])

    def test_226_pad_leaves_by_the_fortress_for_the_summits_portal_states(self):
        for portal in (0, 4):
            self.assertEqual(run(PAD_226, 'step0', 'dimension.on_step(0', portal), ['walk', ('warp', 'fortress_entrance')])

    def test_226_pad_warps_as_before_for_1_to_3(self):
        for portal, target in ((1, 'freezeland_92'), (2, 'overdell_cemetery'), (3, 'fortress_entrance')):
            self.assertEqual(run(PAD_226, 'step0', 'dimension.on_step(0', portal), ['walk', ('warp', target)])


if __name__ == '__main__':
    unittest.main()
