"""The Grey Lord's Mansion gate stays open once Myotismon was freed, even after the news board takes him from the city."""
from types import SimpleNamespace
import unittest

from test_factory import Dummy, handler

CEMETERY = 'story/base/zones/overdell-cemetery/s035-35/script.py'


class MansionGate(unittest.TestCase):
    def enters(self, attribute, freed, recruited=False):
        warps = []
        dummy = Dummy()
        env = dict(back_dimension_portal=0, partner_type=0, partner_attribute=attribute, myotismon_freed=freed,
                   recruited=lambda _: recruited, Species=SimpleNamespace(Myotismon=1),
                   Screen=SimpleNamespace(grey_lords_mansion_52='m52'),
                   warp=lambda screen, **kw: warps.append(screen),
                   tamer=dummy, partner=dummy, narrator=dummy, raw=dummy, sound=dummy,
                   t51=dummy, hide_hud=dummy, wait=dummy, engine=dummy)
        try:
            handler(CEMETERY, 'step0', env, 'cemetery.on_step')()
        except Exception:
            pass    # the refusal branch runs on past the gate with dummies
        return warps == ['m52']

    def test_virus_partner_enters(self):
        self.assertTrue(self.enters(3, False))

    def test_freed_myotismon_opens_it_after_the_news_took_him(self):
        self.assertTrue(self.enters(1, True, recruited=False))

    def test_recruited_myotismon_opens_it(self):
        self.assertTrue(self.enters(1, False, recruited=True))

    def test_other_partner_is_refused_before_he_is_freed(self):
        self.assertFalse(self.enters(1, False))


if __name__ == '__main__':
    unittest.main()
