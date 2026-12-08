"""The Chaos Generals' stations give Board Fragment 1, 2 and 3 once a playthrough: each mod handler replays the base's
section 60 line for line, adds the fragment after a won fight (nothing and a line when the bag is full), and runs only
while the fragment is not in the bag; the fragments can't leave the bag, so having one is the saved record."""
import json
import re
import subprocess
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot'
STATIONS = {   # mod file -> (base script, item id)
    'fragment-fortress.py': ('story/base/zones/ogre-fortress/s047-47/script.py', 128),
    'fragment-sanctuary.py': ('story/base/zones/ice-sanctuary/s100-104/script.py', 129),
    'fragment-basement.py': ('story/base/zones/mansion-basement/s063-66/script.py', 130),
}


def lower(path):
    r = subprocess.run([sys.executable, str(ROOT / 'tools/dws.py'), 'lower', str(path)], capture_output=True, text=True, cwd=ROOT)
    if r.returncode: raise AssertionError(r.stdout + r.stderr)
    return [re.sub(r'\s*//.*$', '', l).strip() for l in r.stdout.splitlines()]


def block(lines, head):
    """The statements inside the `{` of the first line that starts with head, without the outer braces."""
    start = next(i for i, l in enumerate(lines) if l.startswith(head))
    depth, out = 0, []
    for l in lines[start:]:
        depth += l.count('{') - l.count('}')
        out.append(l)
        if depth == 0: break
    return [l for l in out[1:-1] if l]


class BoardFragments(unittest.TestCase):
    def test_each_station_replays_the_base_and_adds_the_fragment(self):
        for name, (base, item) in STATIONS.items():
            with self.subTest(name):
                mod = lower(MOD / 'arcs/postgame' / name)
                section = block(mod, 'section(60)')
                self.assertEqual(section[0], f'if (!has(item({item}))) {{')          # only while it is not in the bag
                body = section[1:-1]
                won = body.index('if (engine.result == 1) {')                   # the battle was won
                self.assertTrue(body[won - 1].startswith('wait('), body[won - 1])  # after the base's post-fight moves
                self.assertTrue(body[won + 1].startswith('give('))
                self.assertTrue(body[won - 5].startswith('battle(foes: ['), body[won - 5])
                given = block(body[won:], 'if (engine.result == 1) {')
                self.assertEqual(given[0], f'give(item({item}));')
                self.assertEqual(given[1], 'if (engine.item_did_not_fit) {')          # a full bag: a line, nothing saved
                self.assertIn('else {', ' '.join(given))
                self.assertEqual(body[-1], 'gosub back_to_the_city;')
                replay = body[:won] + body[won + len(given) + 2:-1] + block(mod, 'shared back_to_the_city')
                original = block(lower(ROOT / base), 'on step(9) replace')
                self.assertEqual(replay, original)

    def test_the_fragments_cannot_leave_the_bag(self):
        for item in (128, 129, 130):
            (f,) = (ROOT / 'content/items').glob(f'{item}-*.json')
            r = json.loads(f.read_text())
            self.assertEqual((r['droppable'], r['value'], r['meritValue']), (0, 0, 0), f.name)

    def test_lines_are_translated(self):
        en = json.loads((MOD / 'text/en.json').read_text())
        keys = [k for k, v in en.items() if not k.startswith('_') and ('BoardFragment' in str(v) or 'the fragment stays' in str(v))]
        self.assertEqual(len(keys), 4)
        for lang in ('ca', 'de', 'es', 'fr', 'id', 'it', 'ja', 'pt-br', 'zh-hans', 'zh-hant'):
            tr = json.loads((MOD / f'text/{lang}.json').read_text())
            self.assertEqual([k for k in keys if k not in tr], [], lang)


if __name__ == '__main__':
    unittest.main()
