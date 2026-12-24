"""Hawkmon at Birdra Transport (city/birdra-transport.py): the first talk after he is recruited tells of the new landing
spots (a once-per-save story bit), every later talk is the log; every language has the three lines."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot'
FIRST = "I helped Birdramon find new secure landing spots."
LATER = ("Birdramon flies, I write it down.", "Nobody asks, but I keep a log.")
LANGS = ('ca', 'de', 'en', 'es', 'fr', 'id', 'it', 'ja', 'pt-br', 'zh-hans', 'zh-hant')


def state_bit():
    ns = {}
    for line in (MOD / 'state.py').read_text().splitlines():
        if line.startswith('HAWKMON_SPOTS_TOLD ='):
            exec(line.split('#')[0], ns)
    return ns['HAWKMON_SPOTS_TOLD']


class HawkmonSpotsTalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run([sys.executable, str(ROOT / 'tools/dws.py'), 'lower', str(MOD / 'city/birdra-transport.py')],
                             capture_output=True, text=True, cwd=ROOT)
        if out.returncode:
            raise AssertionError(out.stderr)
        talk = out.stdout.split('on talk(hawkmon)')[1].split('on talk(birdramon)')[0]
        cls.talk = talk
        en = json.loads((MOD / 'text/en.json').read_text())
        cls.key = {v: k.split('"')[0] for k, v in en.items() if isinstance(v, str)}

    def test_first_talk_once_then_the_log(self):
        bit = state_bit()
        self.assertEqual(bit, 0x9040)
        first, later = self.talk.split('} else {')
        self.assertIn(f'if (!trigger({bit}))', first)
        self.assertIn(f'set_trigger({bit})', first)
        self.assertIn(self.key[FIRST], first)
        self.assertNotIn(f'set_trigger({bit})', later)
        for line in LATER:
            self.assertIn(self.key[line], later)
            self.assertNotIn(self.key[line], first)

    def test_every_language_has_the_three_lines(self):
        for lang in LANGS:
            d = json.loads((MOD / 'text' / f'{lang}.json').read_text())
            for line in (FIRST, *LATER):
                self.assertTrue(d.get(self.key[line]), (lang, line))
            # the old two-line talk is gone
            self.assertNotIn('what-the-island-forgot.88d1969d', d)


if __name__ == '__main__':
    unittest.main()
