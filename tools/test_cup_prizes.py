"""The prizes on the Arena device's cup card (CUP_PRIZE, src/dget/dget.c) are the ones the prize scripts give."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'mods/patches/Arena-cup-list.patch'
LATER = ROOT / 'mods/patches/Grade-cups-by-level-a-cup-rule-that-takes-a-mask-of-.patch'   # moved Grade A's three items to cup 3

CUP43 = ROOT / 'mods/patches/Aberration-Cup-cup-43-a-type-cup-by-a-cup-tag-bit-ru.patch'   # adds the row of cup 43


CUPH = ROOT / 'mods/patches/V-H-Cup-cup-44-the-twenty-species-of-one-list-by-a-c.patch'   # the row of cup 44
SPECIALTY = ROOT / 'mods/patches/Specialty-cups-prizes-8000-Bits-and-the-council-s-ite.patch'   # 8000 Bits and the council's items
GRADE2 = ROOT / 'mods/patches/Grade-cups-the-rivals-are-every-partner-species-of-t.patch'   # empties the rows of cups 24 to 26


def effective_patch():
    """The card's source: the Arena cup list patch with the table rows the later patch changes."""
    text = PATCH.read_text()
    row = re.compile(r'\{\s*\d+,\s*\d+,\s*\d+\s*\}')
    for patch in (LATER, CUP43, GRADE2, CUPH, SPECIALTY):
        later = patch.read_text().split('diff --git a/src/dget/dget.c', 1)[1].split('\ndiff --git', 1)[0].splitlines()
        gone = [l[1:].strip() for l in later if l.startswith('-') and not l.startswith('---') and row.search(l)]
        came = [l[1:].strip() for l in later if l.startswith('+') and not l.startswith('+++') and row.search(l)]
        for old, new in zip(gone, came):
            if old in text:
                text = text.replace(old, new)
    return text


def extras():
    """{cup: [item ids]} of cupAlt() in the later patch: the other prizes a cup's card shows after the first."""
    text = LATER.read_text().split('diff --git a/src/dget/dget.c', 1)[1].split('\ndiff --git', 1)[0]
    body = text.split('static int32_t cupAlt', 1)[1].split('\n+}', 1)[0].replace('\n+', '\n')
    out = {}
    for cup, expr in re.findall(r'case (\d+):\s+return (.*?);', body):
        out[int(cup)] = [int(n) for n in re.findall(r'\? (\d+) :', expr)]
    return out


OFF = ROOT / 'mods/patches/NEW-DIGIMON-off-the-cup-medals-and-prizes-that-still.patch'   # the card with NEW DIGIMON off


def script_prizes(new_digimon=True):
    """{cup: (bits / 1000, count, [item ids])} of the winner's branch of scripts 214 and 220."""
    ids = dict((n, int(v)) for n, v in re.findall(r'^    (\w+) = (\d+)$', (ROOT / 'typings/dw/__init__.pyi').read_text()
                                                  .split('class Item(')[1].split('\nclass ')[0], re.M))
    prizes = {}
    staged = []
    for script in (214, 220):
        text = (ROOT / f'story/base/zones/libraries/s{script}/script.py').read_text()
        win = text.split('if engine.result == 3:', 1)[1]
        win = re.split(r'\n    (?:elif engine\.result|if tournament\.cup)', win)[0]
        cup = None
        skip = None
        for line in win.splitlines():
            # a prize that asks engine.arg (digimon routine new_digimon_check) has one branch per value of NEW DIGIMON
            depth = len(line) - len(line.lstrip())
            if skip is not None and (not line.strip() or depth > skip):
                continue
            skip = None
            if line.strip().startswith('if engine.arg != 0:' if not new_digimon else 'else:    # off:'):
                skip = depth
                continue
            m = re.search(r'tournament\.cup == (\d+)(?: and roll == \d+)?:', line)
            if m:
                cup = int(m.group(1))
            bits = re.search(r'give\(bits=(\d+)\)', line)
            item = re.match(r'\s+give\(Item\.(\w+)(?:, (\d+))?\)', line)
            if bits and cup is None:
                staged.append(int(bits.group(1)))   # the attribute cups' purse by the partner's stage, before the cups' branches
            elif bits:
                prizes.setdefault(cup, [int(bits.group(1)) // 1000, 1, []])
            if item and cup is not None:
                row = prizes.setdefault(cup, [0, 1, []])
                row[1] = int(item.group(2) or 1)
                if ids[item.group(1)] not in row[2]:
                    row[2].append(ids[item.group(1)])
    # 2026-12-17 (Panon): the attribute cups (27-29) pay 3000 / 3500 / 4000 / 5000 Bits by the partner's stage (Rookie ..
    # Mega); the card shows the top amount
    assert sorted(staged) == [3000, 3500, 4000, 5000], staged
    for cup in (27, 28, 29):
        prizes[cup][0] = max(staged) // 1000
    return {c: (b, n, i) for c, (b, n, i) in prizes.items()}


class CupPrizes(unittest.TestCase):
    def test_card_matches_scripts(self):
        patch = effective_patch()
        table = patch.split('CUP_PRIZE[NUM_CUPS][3] = {', 1)[1].split('};', 1)[0]
        rows = [tuple(int(n) for n in r.split(',')) for r in re.findall(r'\{\s*(\d+, \d+, \d+)\s*\}', table)]
        more = extras()
        self.assertEqual(sorted(more), [3, 27, 28, 29])
        want = script_prizes()
        self.assertEqual(len(rows), 45)
        for cup, row in enumerate(rows):
            if cup not in want:
                self.assertEqual(row, (0, 0, 0), cup)
                continue
            bits, count, items = want[cup]
            self.assertEqual(row, (bits, count, items[0]), cup)
            self.assertEqual(items[1:], more.get(cup, []), cup)

    def test_new_digimon_off_pays_an_item_that_works(self):
        """Items 132 to 140 ask for species that are off: those cups pay the item they paid before, on the card too."""
        card = {int(c): int(i) for c, i in re.findall(r'^\+\s+case (\d+): return (\d+);', OFF.read_text(), re.M)}
        on, off = script_prizes(), script_prizes(False)
        changed = {c: i for c, (_, _, i) in off.items() if i != on[c][2]}
        self.assertEqual(changed, {c: [i] for c, i in card.items() if c != 22})
        self.assertEqual(sorted(card), [13, 14, 15, 22, 38, 39, 41, 42])   # 22: the Beetle Cup, by its final (cupAlt)
        for cup in set(card) - {22}:
            self.assertEqual(off[cup][:2], on[cup][:2], cup)
            self.assertLess(off[cup][2][0], 132, cup)

    def test_version_cups_pay_5000_bits_and_their_item(self):
        # 2026-12-17 (Panon): V1 Rainbowhorn, V2 Blue Crystal, V3 Iron Hoof, V4 Mono Stone, V0 the Koga laws
        ids = dict((n, int(v)) for n, v in re.findall(r'^    (\w+) = (\d+)$', (ROOT / 'typings/dw/__init__.pyi').read_text()
                                                      .split('class Item(')[1].split('\nclass ')[0], re.M))
        want = script_prizes()
        for cup, item in ((6, 'Rainbowhorn'), (7, 'Bluecrystal'), (8, 'IronHoof'), (9, 'MonoStone'), (10, 'KogaLaws')):
            self.assertEqual(want[cup], (5, 1, [ids[item]]), cup)

    def test_specialty_cups_pay_8000_bits_and_the_councils_items(self):
        # 2026-12-17 (Panon): every specialty cup 8000 Bits and an item (the Dirty Cup 5000 and Sunglasses). The council's
        # evolution items (132 to 138, content/items) pay Thunder, Cool, Gaia, Dark, Holy, Blade and Rock; the Coral Charm
        # (113) and the Metal Part, Noble Mane and Giga Hand exist
        ids = dict((n, int(v)) for n, v in re.findall(r'^    (\w+) = (\d+)$', (ROOT / 'typings/dw/__init__.pyi').read_text()
                                                      .split('class Item(')[1].split('\nclass ')[0], re.M))
        want = script_prizes()
        for cup, item in ((11, ids['MetalPart']), (12, ids['NobleMane']), (13, ids['VWings']), (14, ids['NorseHammer']),
                          (15, ids['SpringFlower']), (16, ids['GigaHand']), (38, ids['EbonyChain']), (39, ids['MarbleBow']),
                          (40, ids['CoralCharm']), (41, ids['Longsword']), (42, ids['AncientHorn'])):
            self.assertEqual(want[cup], (8, 1, [item]), cup)
        self.assertEqual((ids['VWings'], ids['NorseHammer'], ids['SpringFlower'], ids['MarbleBow'], ids['EbonyChain'],
                          ids['AncientHorn'], ids['Longsword']), (132, 133, 134, 135, 136, 137, 138))
        self.assertEqual(want[17], (5, 1, [ids['Sunglasses']]))
        self.assertEqual(want[44], (5, 1, [ids['Longsword']]))   # the VH Cup pays the Blade Cup's item
        items = {json.loads(p.read_text())['id'] for p in (ROOT / 'content/items').glob('*.json')}
        for cup in list(range(11, 17)) + [17] + list(range(38, 43)):
            self.assertIn(want[cup][2][0], items, cup)

    def test_beetle_cup_pays_8000_bits_and_the_item_of_its_final(self):
        # 2026-12-18 (Panon, council): Mega Horn (139) if the final is HerculesKabuterimon (60), Gran Jaw (140) if GranKuwagamon
        # (210); C leaves the final's species in unsaved pstat 135 (engine.cup_final) when the rivals are drawn
        script = (ROOT / 'story/base/zones/beetle-land/s102-106/script.py').read_text()
        win = script.split('if tournament.cup == 22:', 1)[1].split('jump_to_script', 1)[0]
        self.assertIn('give(bits=8000)', win)
        self.assertIn('engine.cup_final == 210', win)
        self.assertEqual(win.count('give(Item.GranJaw)'), 2)
        self.assertEqual(win.count('give(Item.MegaHorn)'), 2)
        self.assertNotIn('GiantMeat', win)
        # with NEW DIGIMON off (engine.arg 0) the two finals pay the disc's Beetle items instead
        self.assertEqual(win.count('give(Item.ScissorJaw)'), 2)
        self.assertEqual(win.count('give(Item.HornHelmet)'), 2)
        types = (ROOT / 'typings/dw/__init__.pyi').read_text()
        self.assertIn('MegaHorn = 139', types)
        self.assertIn('GranJaw = 140', types)
        self.assertIn('cup_final: Var    # var 135', types)
        species = {p.name.split('-', 1)[1]: int(p.name.split('-', 1)[0]) for p in (ROOT / 'content/species').glob('*.json')}
        self.assertEqual((species['herculeskabuterimon.json'], species['grankuwagamon.json']), (60, 210))
        c = (ROOT / 'mods/patches/Beetle-Cup-six-rivals-from-every-Beetle-type-Rookie-.patch').read_text()
        self.assertIn('#define PSTAT_CUP_FINAL 135', c)
        self.assertIn('writePStat(PSTAT_CUP_FINAL, (uint8_t)STD_CUP_FINALIST);', c)
        for path in sorted(ROOT.glob('text/*/dialogue/beetle-land.json')):
            d = json.loads(path.read_text())
            names = json.loads((path.parents[1] / 'names.json').read_text())
            for key, item in (('s102.sec82.u3', 139), ('s102.sec82.u5', 140)):
                self.assertIn(names[f'main.ITEM_NAMES.{item}'], json.dumps(d[key], ensure_ascii=False), (path, key))
                self.assertIn('8000', json.dumps(d[key]), (path, key))

    def test_the_row_the_card_leaves_out_is_blank(self):
        """The card draws the script's cup text without its fifth row: no language may put words there."""
        files = sorted(Path(__file__).resolve().parents[1].glob('text/*/dialogue/*.json'))
        self.assertGreaterEqual(len(files), 11)
        for path in files:
            for key, pages in json.loads(path.read_text()).items():
                if re.match(r's(102|168|209|213)\.sec10\.u\d+$', key):
                    where = (path.parts[-3], path.name, key)
                    self.assertEqual(len(pages), 1, where)
                    self.assertIn(len(pages[0]), (6, 7), where)
                    self.assertRegex(pages[0][0], r'^[-－].*[-－]$', where)
                    self.assertFalse(pages[0][4].strip(), where)


if __name__ == '__main__':
    unittest.main()


def test_the_purse_line_names_the_item_given():
    """Every language: the dialogue of a specialty cup's purse names the item its script gives."""
    import json, pathlib
    root = pathlib.Path(__file__).resolve().parent.parent / 'text'
    given = {'s214.sec51.u34': 132, 's214.sec51.u36': 133, 's214.sec51.u38': 134, 's220.sec51.u23': 135,
             's220.sec51.u24': 136, 's220.sec51.u26': 138, 's220.sec51.u27': 137, 's220.sec51.u37': 138}
    files = sorted(root.glob('*/dialogue/libraries.json'))
    assert files
    for f in files:
        lines = json.loads(f.read_text(encoding='utf-8'))
        names = json.loads((f.parent.parent / 'names.json').read_text(encoding='utf-8'))
        for key, item in given.items():
            said = ''.join(str(x) for x in lines[key])
            assert names[f'main.ITEM_NAMES.{item}'] in said, (f.parent.parent.name, key)
