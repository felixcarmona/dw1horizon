"""The triggers of the cups won (modCupWonTrigger): one per cup, none shared with another cup or with anything else that
holds a trigger, kept by New Game Plus, as docs/reference/ids.md lists them."""
import json
import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def series_text():
    return [(ROOT / 'mods/patches' / n).read_text() for n in (ROOT / 'mods/patches/series').read_text().split()]


def won_triggers():
    """modCupWonTrigger's table as the last patch of the series that writes it leaves it: cup id -> its trigger."""
    table = []
    for text in series_text():
        for body in re.findall(r'^\+\s*static const uint16_t MOD_CUP_WON_TRIGGER\[NUM_CUPS\] = \{\n((?:\+.*\n)*?)\+\s*\};',
                               text, re.M):
            table = [int(n) for n in re.findall(r'\d+', re.sub(r'/\*.*?\*/', '', body))]
    return table


def num_cups():
    return int([n for text in series_text() for n in re.findall(r'^\+#define NUM_CUPS\s+(\d+)', text, re.M)][-1])


def story_triggers():
    """(trigger, name, where) of every story flag: the base game's names, its aliases and the flags of each story mod's
    lock. The names of the cups won themselves (cup_won.*) are not story flags."""
    for n, v in tomllib.loads((ROOT / 'story/names.toml').read_text())['flags'].items():
        name = v if isinstance(v, str) else v['name']
        if not name.startswith('cup_won.'):
            yield int(n), name, 'story/names.toml'
    group = None
    for line in (ROOT / 'story/base/names.dws').read_text().splitlines():
        m = re.match(r'pub group (\w+) \{', line)
        if m:
            group = m[1]
        elif line == '}':
            group = None
        m = re.match(r'\s*pub (?:alias )?flag (\w+) = (\d+);', line)
        if m and group != 'cup_won':
            yield int(m[2]), m[1], 'story/base/names.dws'
    for lock in ROOT.glob('story/mods/**/save.lock'):
        for name, n in json.loads(lock.read_text()).get('flags', {}).items():
            yield n, name, str(lock.relative_to(ROOT))


class CupWonTriggers(unittest.TestCase):
    def test_one_trigger_a_cup(self):
        won = won_triggers()
        self.assertEqual(len(won), num_cups())
        self.assertEqual(len(set(won)), len(won))

    def test_no_story_flag_is_a_cup_won_trigger(self):
        """A shared trigger marks the cup won by playing the story, or advances the story by winning the cup."""
        cup_of = {trigger: cup for cup, trigger in enumerate(won_triggers())}
        self.assertEqual([(cup_of[n], n, name, where) for n, name, where in story_triggers() if n in cup_of], [])

    def test_no_engine_trigger_is_a_cup_won_trigger(self):
        won = set(won_triggers())
        medals = {*range(0x16C, 0x16C + 20), 637, 638, 639, 641, *range(643, 649)}
        self.assertFalse(won & (medals | {642, 649} | set(range(200, 312)) | set(range(0x180, 0x200))))
        self.assertFalse(won & set(range(650, 789)), 'chests and the story mods\' pool')
        self.assertFalse({t - 0x200 for t in won if 0x200 <= t < 0x200 + 63}, 'a raised flag')

    def test_new_game_plus_keeps_the_won_triggers(self):
        # the new side of every hunk: a later patch may change one line of a macro and leave its #define as context
        text = '\n'.join(line[1:] for patch in series_text() for line in patch.splitlines() if line[:1] in ('+', ' '))
        low, high = re.findall(r'^#define NG_PLUS_KEPT\(t\) \(\(\(t\) >= (\d+) && \(t\) <= (\d+)\)', text, re.M)[-1]
        new = re.findall(r'^#define NG_PLUS_NEW_CUP\(t\)((?:.*\\\n)*.*)', text, re.M)[-1]
        kept = set(range(int(low), int(high) + 1))
        kept |= {int(n) for n in re.findall(r'\(t\) == (\d+)', new)}
        for a, b in re.findall(r'\(t\) >= (\d+) && \(t\) <= (\d+)', new):
            kept |= set(range(int(a), int(b) + 1))
        self.assertFalse(set(won_triggers()) - kept)
        self.assertNotIn(37, kept)                      # tournament_registered starts clear

    def test_documented(self):
        won = won_triggers()
        doc = ' '.join((ROOT / 'docs/reference/ids.md').read_text().split())
        for ids in (won[23:30], won[30:38]):
            self.assertIn(', '.join(map(str, ids[:-1])) + ' and %d' % ids[-1], doc)
        for trigger in (won[22], won[43], won[44]):
            self.assertRegex(doc, r'\b%d\b' % trigger)


if __name__ == '__main__':
    unittest.main()
