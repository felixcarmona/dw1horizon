"""The cup medals' rows (content/tables/medals.json), their encoding and the art: one picture per medal."""
import json
import re
import struct
import tomllib
import unittest
from pathlib import Path

from tools.balance import MEDAL_MAX, MEDAL_ROW, encode_medals
from tools.localize.ui import bounds

ROOT = Path(__file__).resolve().parents[1]


def rows():
    return json.loads((ROOT / 'content/tables/medals.json').read_text())['medals']


def patched(macro):
    """The last value the patch series gives a #define."""
    value = None
    for name in (ROOT / 'mods/patches/series').read_text().split():
        for n in re.findall(r'^\+#define %s\s+(\d+)' % macro, (ROOT / 'mods/patches' / name).read_text(), re.M):
            value = int(n)
    return value


def series_text():
    return [(ROOT / 'mods/patches' / n).read_text() for n in (ROOT / 'mods/patches/series').read_text().split()]


def won_triggers():
    """modCupWonTrigger's table as the last patch of the series leaves it: cup id -> the trigger it sets."""
    table = None
    for text in series_text():
        for body in re.findall(r'^\+\s*static const uint16_t MOD_CUP_WON_TRIGGER\[NUM_CUPS\] = \{\n((?:\+.*\n)*?)\+\s*\};', text, re.M):
            table = [int(n) for n in re.findall(r'\d+', re.sub(r'/\*.*?\*/', '', body))]
    return table


def story_flags():
    return {int(n): v if isinstance(v, str) else v['name']
            for n, v in tomllib.loads((ROOT / 'story/names.toml').read_text())['flags'].items()}


def arena_prize_medals():
    """Section 51 of script 204 (after a cup is won): medal name -> the flag names its condition asks for."""
    script = (ROOT / 'story/base/zones/libraries/s204/script.py').read_text()
    body = script.split('def step0():', 1)[1].split('sections(', 1)[0]
    found = {}
    for chunk in re.split(r'^    (?=if )', body, flags=re.M)[1:]:
        medal = re.search(r'medal\.(\w+)\.set\(\)', chunk).group(1)
        found[medal] = re.findall(r'\bcup_won\.\w+', chunk)
    return found


def medal_flags():
    """Every trigger a medal is saved in (MEDAL_TRIGGER), and the ones New Game Plus keeps with them."""
    return {*range(364, 384), 585, 637, 638, 639, 641, *range(643, 649)}


class CupWonFlags(unittest.TestCase):
    def test_one_flag_a_cup_and_none_of_the_story(self):
        """A won flag shared with a story flag or another cup marks the cup won, or the story advanced, for free."""
        won = won_triggers()
        self.assertEqual(len(won), patched('NUM_CUPS'))
        self.assertEqual(len(set(won)), len(won))
        flags = story_flags()
        for cup, trigger in enumerate(won):
            self.assertTrue(flags.get(trigger, 'cup_won.').startswith('cup_won.'), (cup, trigger, flags.get(trigger)))
            self.assertLess(trigger, 717, cup)          # 717.. are the story mods' and the engine's daily flags
        self.assertFalse(medal_flags() & set(won))
        for type_ in (t - 512 for t in won if 512 <= t < 512 + 256):
            self.assertGreaterEqual(type_, 63, 'a raised flag')

    def test_new_game_plus_keeps_the_won_flags(self):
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

    def test_arena_script_awards_on_the_medals_lists(self):
        won, flags = won_triggers(), story_flags()
        number = {name: n for n, name in flags.items()}
        script = arena_prize_medals()
        table = {r['medal']: r['when'] for r in rows()}
        for medal, name in ((0, 'grade_cup'), (1, 'version_cup'), (3, 'special_cup')):
            self.assertEqual(table[medal][0], 'allCups')
            self.assertEqual({number[f] for f in script[name]}, {won[c] for c in table[medal][1:]}, name)
        first, count = table[2][1:]
        self.assertEqual({number[f] for f in script['type_cup']}, set(range(first, first + count)))
        # the VH Cup takes no original Digimon: with NEW DIGIMON off neither the script nor the desk's count asks for it
        arena = (ROOT / 'story/base/zones/libraries/s204/script.py').read_text()
        self.assertIn('if cup_won.version_h or engine.arg == 0:', arena)
        patch = (ROOT / 'mods/patches/NEW-DIGIMON-off-the-cup-medals-and-prizes-that-still.patch').read_text()
        self.assertIn('if (i == 44 && !end && !MOD_OPT_NEW_DIGIMON) {', patch)


class CupMedals(unittest.TestCase):
    def cups(self, medal):
        row = next(r for r in rows() if r['medal'] == medal)
        self.assertEqual(row['when'][0], 'allCups')
        return row, set(row['when'][1:])

    def test_type_cups_ask_for_beetle_and_aberration(self):
        self.assertEqual(self.cups(3)[1], {18, 19, 20, 21, 22, 43})

    def test_horizon_specialties_asks_for_every_specialty_cup(self):
        """The original seven specialty cups (11 to 17) and Horizon's five (38 to 42), not Horizon's alone."""
        row = next(r for r in rows() if r['medal'] == 25)
        self.assertEqual(row['when'], ['allCups', *range(11, 18), *range(38, 43)])

    def test_attribute_cups(self):
        row, cups = self.cups(30)
        self.assertEqual(cups, {27, 28, 29})            # Vaccine, Data, Virus
        self.assertEqual(row['checkedBy'], ['tick'])    # a save that already won them gets it at once
        encoded = encode_medals([row])
        _, _, _, _, _, low, high = struct.unpack_from(MEDAL_ROW, encoded)
        self.assertEqual((low, high), (1 << 27 | 1 << 28 | 1 << 29, 0))

    def test_room_and_art(self):
        self.assertEqual(MEDAL_MAX, patched('MOD_MEDAL_MAX'))
        self.assertLessEqual(len(rows()), MEDAL_MAX)
        art = sorted(p.name for p in (ROOT / 'content/medals').glob('*.txt'))
        self.assertEqual(art, ['%02d.txt' % i for i in range(patched('MOD_MEDAL_COUNT'))])

    def test_view_order(self):
        """MEDAL_ORDER (the Medals view) lists every medal once, without the retired 26."""
        order = None
        for name in (ROOT / 'mods/patches/series').read_text().split():
            for body in re.findall(r'^\+static const uint8_t MEDAL_ORDER\[[^\n]*\n((?:\+[\d, \t]+,\n)+)', (ROOT / 'mods/patches' / name).read_text(), re.M):
                order = [int(n) for n in re.findall(r'\d+', body)]
        self.assertEqual(sorted(order), [i for i in range(patched('MOD_MEDAL_COUNT')) if i != 26])

    def test_view_texts_fit(self):
        """The panel: 172 px for a name, 252 px a line, in the NEW and CLASSIC fonts."""
        for path in sorted((ROOT / 'text').glob('*/names.json')):
            language = path.parent.name
            if language in ('us', 'jp', 'jp-rev1', 'es-fan', 'original'):
                continue
            for key, value in json.loads(path.read_text()).items():
                if key.startswith('main.STR_MEDAL_'):
                    for font in ('b', 'classic'):
                        right = bounds(value, font, 'en' if language == 'ours' else language)[1]
                        self.assertLessEqual(right, 172 if '_NAME_' in key else 252, (language, font, key, value))


class MedalRepair(unittest.TestCase):
    """loadSaveCopy's repair of the false Attribute Cups medal (v0.0.15 told Jijimon's Elecmon news with trigger 585)."""

    def test_repair_constants(self):
        """The repair asks for the Attribute cups' own won triggers and sets the Elecmon news' story bit."""
        text = next(t for t in series_text() if '+void modMedalRepair(void)' in t)
        won = won_triggers()
        for cup in (27, 28, 29):
            self.assertIn('MOD_TRG(%d)' % won[cup], text, cup)
        self.assertIn('MOD_TRG(MEDAL_TRIGGER(30))', text)
        self.assertIn('wregs[4] |= 1 << 2', text)  # 0x9042 = 0x9000 + 4 * 16 + 2
        names = (ROOT / 'story/base/names.dws').read_text()
        self.assertIn('pub alias flag elecmon = 0x9042;', names)
        self.assertIn('pub alias flag elecmon_old = 585;', names)
        medal = next(r for r in rows() if r['medal'] == 30)
        self.assertEqual(medal['when'], ['allCups', 27, 28, 29])


if __name__ == '__main__':
    unittest.main()
