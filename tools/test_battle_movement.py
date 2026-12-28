"""The battle walk and run (slots 35, 36) of the species in content/models/imports/battle-movement.json play the final
field walk and run (tools/models/battle_movement.py), and nothing else changes.

Needs a build's imported models (BATTLE_MOVEMENT_MODELS, default build/*/imported-models, the newest); skipped without."""
import glob
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import animsheet
import mmd
from tools.models import battle_movement


def base_folder():
    found = os.environ.get('BATTLE_MOVEMENT_MODELS')
    if found:
        return Path(found)
    folders = sorted(glob.glob(str(ROOT / 'build/*/imported-models')), key=os.path.getmtime)
    return Path(folders[-1]) if folders else None


def speed(model, nb, slot):
    frames = animsheet.slot_frames(model, nb, slot)[0]
    return (frames[0][0][8] - frames[-1][0][8]) / (len(frames) - 1)


class BattleMovement(unittest.TestCase):
    def test_the_manifest_names_known_species_and_slots(self):
        rows = battle_movement.rows()
        self.assertTrue(rows)
        for sid, row in rows.items():
            self.assertTrue(list(ROOT.glob(f'content/species/{sid}-*.json')), sid)
            self.assertTrue(set(row['slots']) <= set(battle_movement.SLOTS), sid)

    def test_a_species_off_the_list_is_untouched(self):
        data = b'not a model'
        self.assertEqual(battle_movement.apply(data, [(0, -1)], 1), (data, dict(applied=False)))

    def test_slots_share_the_field_streams_and_only_they_change(self):
        folder = base_folder()
        rows = battle_movement.rows()
        sid = next((s for s in rows if folder and (folder / f'{s}.MMD').exists()), None)
        if sid is None:
            self.skipTest('needs the imported models of a build')
        skeleton = json.loads(next(ROOT.glob(f'content/species/{sid}-*.json')).read_text())['model']['skeleton']
        nb = len(skeleton)
        data = (folder / f'{sid}.MMD').read_bytes()
        mmd.exe().add_type(int(sid), skeleton)
        out, proof = battle_movement.apply(data, skeleton, int(sid))
        self.assertTrue(proof['applied'])
        old, new = mmd.MMD.parse(data, nb), mmd.MMD.parse(out, nb)
        old.type = new.type = int(sid)
        self.assertEqual(new.tmd.build(), old.tmd.build())
        self.assertEqual(new.anims.table[35], new.anims.table[2])
        self.assertEqual(new.anims.table[36], new.anims.table[4])
        self.assertEqual(proof['changed'], [s for s in (35, 36) if s in rows[sid]['slots']])
        self.assertLessEqual(len(out), len(data) + 64)
        self.assertEqual(speed(new, nb, 36), speed(new, nb, 4))
        # applying it twice changes nothing more
        again, _ = battle_movement.apply(out, skeleton, int(sid))
        self.assertEqual(again, out)


if __name__ == '__main__':
    unittest.main()
