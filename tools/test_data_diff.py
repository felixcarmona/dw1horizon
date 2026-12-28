"""tools/data_diff.py on small trees: each defect of the real history is planted and must be found, and a clean change must not fail."""
import json
import tempfile
import unittest
from pathlib import Path

from tools import data_diff as D

MOD = Path('story/mods') / 'm'   # the fixture's own mod, not a path of this repository


def tree(root, techniques=('A', 'B', 'C'), flags=None, npc_extra='', items=((0, 'herb'),), medals=None):
    root = Path(root)
    (root / 'content/species').mkdir(parents=True)
    (root / 'content/techniques').mkdir(parents=True)
    (root / 'content/items').mkdir(parents=True)
    (root / 'content/tables').mkdir(parents=True)
    (root / MOD).mkdir(parents=True)
    (root / 'content/species/5-zudo.json').write_text(json.dumps(dict(id=5, name='Zudo', techniques=list(techniques))))
    for i, name in items:
        (root / f'content/items/{i}-{name}.json').write_text(json.dumps(dict(id=i, name=name)))
    (root / 'content/tables/medals.json').write_text(json.dumps(dict(medals=medals or [dict(medal=0, when=['year', 1])])))
    (root / 'story/story.lock').write_text(json.dumps(dict(flags={}, vars={})))
    (root / MOD / 'save.lock').write_text(json.dumps(dict(flags=flags or {'a': 10, 'b': 11}, vars={})))
    (root / MOD / 'gym.py').write_text(
        'from dw.base.green_gym import gym, koromon\n'
        "kotemon = gym.npc(Species.Kotemon, at=(1, 2), when=recruited(Species.Kotemon))\n" + npc_extra)
    return D.Tree(root=root)


def kinds(findings, level=None):
    return sorted(f.kind for f in findings if level in (None, f.level))


class DataDiff(unittest.TestCase):
    def run_diff(self, **new):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            return D.compare(tree(a), tree(b, **new))

    def test_clean_tree_has_no_findings(self):
        self.assertEqual(self.run_diff(), [])

    def test_technique_slot_emptied_blocks(self):         # Zudomon, PR 1323
        f = self.run_diff(techniques=('A', None, None))
        self.assertEqual(kinds(f, D.BLOCK), ['technique-slot-removed'] * 2)
        self.assertIn('Zudo slot 1', f[0].key)

    def test_technique_slot_renamed_warns(self):
        f = self.run_diff(techniques=('A', 'X', 'C'))
        self.assertEqual((kinds(f, D.BLOCK), kinds(f, D.WARN)), ([], ['technique-slot-changed']))

    def test_flag_renumbered_removed_and_reused(self):
        f = self.run_diff(flags={'a': 12, 'c': 11})
        self.assertEqual(kinds(f, D.BLOCK), ['flag-removed', 'flag-renumbered', 'flag-reused'])

    def test_item_removed_blocks_and_renamed_warns(self):
        self.assertEqual(kinds(self.run_diff(items=()), D.BLOCK), ['item-removed'])
        self.assertEqual(kinds(self.run_diff(items=((0, 'tonic'),)), D.WARN), ['item-renamed'])

    def test_medal_id_changed_blocks(self):
        self.assertEqual(kinds(self.run_diff(medals=[dict(medal=3, when=['year', 1])]), D.BLOCK), ['medal-changed'])
        self.assertEqual(kinds(self.run_diff(medals=[dict(medal=0, when=['year', 2])]), D.BLOCK), [])

    def test_npc_leaving_a_gym_screen_blocks(self):       # the Koromon move, PR 1295 / 1317
        f = self.run_diff(npc_extra='\n@gym.on_enter(when=recruited(Species.Kotemon))\ndef go():\n    koromon.leave()\n')
        self.assertEqual(kinds(f, D.BLOCK), ['npc-leaves'])
        self.assertIn('first NPC slot', f[0].refs)

    def test_npc_declaration_removed_blocks(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            new = tree(b)
            (new.root / MOD / 'gym.py').write_text('x = 1\n')
            f = D.compare(tree(a), new)
        self.assertEqual(kinds(f, D.BLOCK), ['npc-removed'])

    def test_allow_file_silences_exact_finding(self):
        f = self.run_diff(techniques=('A', 'B', None))[0]
        with tempfile.NamedTemporaryFile('w', suffix='.allow') as fh:
            fh.write(f'# why\n{f.allow_key()}\n'); fh.flush()
            self.assertIn(f.allow_key(), D.allowed(fh.name))


if __name__ == '__main__':
    unittest.main()
