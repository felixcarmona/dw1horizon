#!/usr/bin/env python3
"""Stable pickup compiler checks and the actual C pickup functions under UBSan."""

from pathlib import Path as _DevPath
import sys as _dev_sys
_dev_sys.path.insert(0, str(next(p for p in _DevPath(__file__).resolve().parents if (p / "tools").is_dir())))
import json
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dws.pickups import emitted, load_registry, placements, rewrite, rewrite_text, switched_off


def spots_by_key(data):
    return {(r['screen'], *r['tile']): r['id'] for r in data['spots']}


class RegistryTests(unittest.TestCase):
    def test_registry_bound_and_unique(self):
        data, spots = load_registry()
        self.assertGreater(len(spots), 65)
        self.assertTrue(any(screen >= 300 for screen, x, y in spots))
        self.assertEqual(len(spots), len({r['id'] for r in data['spots']}))
        with self.assertRaisesRegex(ValueError, 'bound'):
            load_registry(limit=65)

    def test_existing_save_ids_never_move(self):
        data, _ = load_registry()
        old = [[r['id'], r['screen'], *r['tile']] for r in sorted(data['spots'], key=lambda r: r['id']) if r['id'] < 499]
        self.assertEqual(hashlib.sha256(json.dumps(old, separators=(',', ':')).encode()).hexdigest(),
                         '99abccd9f1bfbba1f2857e1c4d008df51e2f419bb622cc1354c13467ac27c15d')

    def test_digimushroom_spots_hold_no_bit_except_on_amida_forest(self):
        from dws.pickups import compact
        text = ('SPAWN_ITEM_DAILY 44, 10, 11, 5, 3\nSPAWN_ITEM_DAILY 44, 12, 13, 9, 17\nSPAWN_ITEM_DAILY 46, 14, 15, 2, 3\n'
                'SPAWN_ITEM_DAILY 69, 16, 17, 7, 4 ; kept\n')
        out, free, bits = compact({'a': text}, 4)
        self.assertEqual((free, bits), (1, 3))
        self.assertEqual(out['a'], 'SPAWN_ITEM_DAILY 44, 10, 11, 65535, 3\nSPAWN_ITEM_DAILY 44, 12, 13, 2, 17\n'
                         'SPAWN_ITEM_DAILY 46, 14, 15, 0, 3\nSPAWN_ITEM_DAILY 69, 16, 17, 1, 4 ; kept\n')
        with self.assertRaises(ValueError):
            compact({'a': text}, 2)

    def test_unlimited_spots_never_fire_on_another_screen(self):
        """0.0.16 wrote unlimited spots as a plain SPAWN_ITEM (no screen operand): every screen running a shared script spawned
        every screen's mushrooms. What fires on a screen is the plain spawns plus the daily ones whose screen operand it is."""
        from dws.pickups import compact
        data, spots = load_registry()
        script = ('SPAWN_ITEM 44, 30, 79\nSPAWN_ITEM 44, 31, 85\nSPAWN_ITEM 44, 35, 88\nSPAWN_ITEM 44, 68, 84\n'
                  'SPAWN_ITEM 44, 49, 46\nSPAWN_ITEM 46, 39, 43\nSPAWN_ITEM 44, 78, 31\n')
        screens = sorted({0, *(s for s, _, _ in spots if s >= 300 and (s, 30, 79) in spots)})
        out, _, _ = compact({'a': rewrite_text(script, screens, spots, placements(data), switched_off(data))}, 4096)
        fires = {}
        for line in out['a'].splitlines():
            m = re.fullmatch(r'\s*(SPAWN_ITEM|SPAWN_ITEM_DAILY) ([^,]+), (-?\d+), (-?\d+)(?:, (\d+), (\d+))?', line)
            self.assertTrue(m, line)
            self.assertEqual(m[1], 'SPAWN_ITEM_DAILY', 'a spawn without a screen operand fires on every screen of its script: ' + line)
            fires.setdefault(int(m[6]), []).append((int(m[3]), int(m[4])))
        want = emitted(data)
        for screen in screens:                 # (Root Clearing's own spots 499 and 500 are not this script's)
            self.assertEqual(sorted(fires.get(screen, [])), sorted(t for i, t in want.get(screen, []) if i < 499), screen)
        self.assertEqual(len(fires.get(0, [])), 7)

    def test_bitset_save_decode(self):
        from tools.dev import memory_card as mcd
        self.assertEqual(mcd.decode_records([(0x000C, b'\x81')])['groundPickupBits'], [0, 7])

    def test_manual_compiler_target_capacity(self):
        from dws.build import exe_ground_pickup_max
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            header = root / 'include/dw/item.h'
            header.parent.mkdir(parents=True)
            header.write_text('#define MOD_GROUND_PICKUP_MAX 1024\n')
            target = root / 'build/us/psx/gcc'
            self.assertEqual(exe_ground_pickup_max(target), 1024)
            header.write_text('/* older target */\n')
            self.assertEqual(exe_ground_pickup_max(target), 0)

    def test_item_and_branch_changes_keep_location_id(self):
        spots = {(17, 33, 49): 64}
        text = '    SPAWN_ITEM 1, 33, 49\n    SPAWN_ITEM16 300, 33, 49 ; alternate item\n'
        got = rewrite_text(text, [17], spots)
        self.assertIn('SPAWN_ITEM_DAILY 1, 33, 49, 64', got)
        self.assertIn('SPAWN_ITEM_DAILY 300, 33, 49, 64, 17 ; alternate item', got)

    def test_unregistered_and_nonliteral_spawns_fail(self):
        with self.assertRaisesRegex(ValueError, 'no stable ID'):
            rewrite_text('SPAWN_ITEM 1, 2, 3', [17], {})
        with self.assertRaisesRegex(ValueError, 'cannot assign'):
            rewrite_text('SPAWN_ITEM 1, some_tile, 3', [17], {})

    def test_shared_new_screen_uses_its_own_ids(self):
        from dws import bytecode as bytecode
        from dws.pickups import script_screens
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            registry = work / 'registry.json'
            registry.write_text(json.dumps(dict(format=1, script_screens={'18': [17]}, spots=[
                dict(id=0, screen=17, tile=[33, 49]), dict(id=1, screen=314, tile=[33, 49])])) )
            mh = work / 'MAPHEAD.SCN'
            mh.write_bytes(bytecode.assemble_script('.section 17 old\n.section 314 new\nold:\n SET_SCRIPT 18, 17\n END_SECTION\nnew:\n SET_SCRIPT 18, 314\n END_SECTION\ndead:\n SET_SCRIPT 999, 666\n END_SECTION\n', 'test', {'quiet': True})[0])
            self.assertEqual(script_screens(mh), {18: [17, 314]})
            target = work / 'script_018.scn.txt'
            target.write_text('SPAWN_ITEM 1, 33, 49\n')
            rewrite(work, mh, 2, registry)
            self.assertIn(', 0, 17\n', target.read_text())
            self.assertIn(', 1, 314\n', target.read_text())

    def test_placed_spot_keeps_its_id_and_moves_on_its_screen_only(self):
        from dws.pickups import placements
        data = dict(spots=[dict(id=0, screen=0, tile=[30, 79]), dict(id=7, screen=314, tile=[30, 79], at=[37, 61])])
        got = rewrite_text('    SPAWN_ITEM 1, 30, 79\n', [0, 314], {(0, 30, 79): 0, (314, 30, 79): 7}, placements(data))
        self.assertEqual(got, '    SPAWN_ITEM_DAILY 1, 30, 79, 0, 0\n    SPAWN_ITEM_DAILY 1, 37, 61, 7, 314\n')

    def test_registry_places_new_screen_spots_on_distinct_tiles(self):
        from dws.pickups import emitted
        data, _ = load_registry()
        moved = [r for r in data['spots'] if 'at' in r]
        self.assertTrue(moved)
        self.assertTrue(all(r['screen'] >= 300 or r['screen'] in (21, 234) for r in moved))
        for screen, spots in emitted(data).items():
            self.assertEqual(len({t for _, t in spots}), len(spots), screen)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'bad.json'
            for spots, error in (([dict(id=0, screen=314, tile=[30, 79], at=[49, 46]), dict(id=1, screen=314, tile=[49, 46])],
                                  'one tile'), ([dict(id=0, screen=314, tile=[30, 79], at=[100, 46])], 'invalid')):
                p.write_text(json.dumps(dict(format=1, spots=spots)))
                with self.assertRaisesRegex(ValueError, error):
                    load_registry(p)

    def test_spots_switched_off_are_left_out_on_their_screen(self):
        from dws.pickups import emitted, switched_off
        data, spots = load_registry()
        off = switched_off(data)
        self.assertTrue(off and all(s >= 300 for s, _, _ in off))
        for screen, kept in emitted(data).items():
            if screen >= 300:
                # 3 of Native Forest's 7 mushrooms on a new screen; Root Clearing (314) also has its own 2 spots (499, 500)
                self.assertEqual(len(kept), 5 if screen == 314 else 3, screen)
        got = rewrite_text('    SPAWN_ITEM 1, 30, 79\n', [0, 314], spots, off=off)
        self.assertEqual(got, '    SPAWN_ITEM_DAILY 1, 30, 79, 0, 0\n')

    def test_spore_mushrooms_clear_chests_without_changing_save_ids(self):
        import ast
        import dwmap
        from dws.pickups import placements
        data, spots = load_registry()
        root = Path(__file__).resolve().parents[1]
        rows = {r['id']: r for r in data['spots']}
        for ident, screen, key, source in (
                (61, 21, (84, 49), 's022-21'),
                (232, 234, (59, 42), 's190-234')):
            with self.subTest(screen=screen):
                row = rows[ident]
                self.assertEqual((row['screen'], *row['tile']), (screen, *key))
                tree = ast.parse((root / 'story/base/zones/mt-panorama-spore-area' / source / 'script.py').read_text())
                chests = []
                for node in ast.walk(tree):
                    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'spawn_chest'):
                        continue
                    at = next(k.value for k in node.keywords if k.arg == 'at')
                    chests.append(dwmap.world_to_tile(*ast.literal_eval(at)))
                x, z = row['at']
                if screen == 21:                       # the variant on the main route keeps no chests (flags 696-698 stay 234's)
                    self.assertEqual(chests, [])
                else:
                    # spawnChest blocks [tile - 2, tile + 2) after the item has spawned.
                    self.assertTrue(any(x2 - 2 <= key[0] < x2 + 2 and z2 - 2 <= key[1] < z2 + 2 for x2, z2 in chests))
                    self.assertTrue(all(max(abs(x - cx), abs(z - cz)) > 4 for cx, cz in chests))
                rewritten = rewrite_text(f'SPAWN_ITEM 69, {key[0]}, {key[1]}\n', [screen], spots, placements(data))
                self.assertEqual(rewritten, f'SPAWN_ITEM_DAILY 69, {x}, {z}, {ident}, {screen}\n')

    def test_spore_area_variant_extra_spots_match_the_council_request(self):
        """Screen 21's ground spots: 20% DigiMushroom x4, 10% HappyMushroom, and Panon's red circle 5% DeluxeMushroom only one tile of its own, registered as 501."""
        import ast
        import dwmap
        data, _ = load_registry()
        root = Path(__file__).resolve().parents[1]
        rows = {r['id']: r for r in data['spots']}
        tree = ast.parse((root / 'story/base/zones/mt-panorama-spore-area/s022-21/script.py').read_text())
        enter = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'enter')
        found = []                                      # (limit of "if roll <= N", item, tile) in the order of the script
        for node in enter.body:
            if isinstance(node, ast.If):
                call = node.body[0].value
                at = ast.literal_eval(next(k.value for k in call.keywords if k.arg == 'at'))
                found.append((node.test.comparators[0].value, call.args[0].attr, dwmap.world_to_tile(*at)))
        expected = [(4, 'Deluxmushrm', (29, 69))]
        self.assertEqual(found[-1:], expected)
        self.assertEqual([f[:2] for f in found[:-1]], [(9, 'IceMushrm')] + [(19, 'Digimushrm')] * 3 + [(9, 'Happymushrm')])
        # The IceMushroom (10%): its script tile (15, 41) has rock in the three rows above it, so the spot lies two rows lower, on
        # (15, 43) (comfortable floor, 4 free rows behind); the ID stays the original spot's (57)
        self.assertEqual(found[0][2], (15, 43))
        self.assertEqual(rows[57], dict(id=57, screen=21, tile=[15, 41], at=[15, 43]))
        self.assertEqual(rewrite_text('SPAWN_ITEM 69, 15, 43\n', [21], spots_by_key(data), placements(data)),
                         'SPAWN_ITEM_DAILY 69, 15, 43, 57, 21\n')
        for ident, (_, _, tile) in zip(range(501, 502), expected):
            self.assertEqual((rows[ident]['screen'], *rows[ident]['tile']), (21, *tile))
            self.assertNotIn('at', rows[ident])
        spots = {(r['screen'], *r['tile']): r['id'] for r in data['spots']}
        for ident, (_, _, tile) in zip(range(501, 502), expected):
            got = rewrite_text(f'SPAWN_ITEM 1, {tile[0]}, {tile[1]}\n', [21], spots)
            self.assertEqual(got, f'SPAWN_ITEM_DAILY 1, {tile[0]}, {tile[1]}, {ident}, 21\n')

    def test_duplicate_registry_entries_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'bad.json'
            row = dict(id=0, screen=17, tile=[33, 49])
            p.write_text(json.dumps(dict(format=1, spots=[row, row])))
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                load_registry(p)

    def test_borrowed_and_authored_coordinates_keep_the_same_id(self):
        spots = {(314, 39, 43): 236}
        places = {(314, 39, 43): (49, 51)}
        expected = '    SPAWN_ITEM_DAILY 25, 49, 51, 236, 314\n'
        for tile in ('39, 43', '49, 51'):
            with self.subTest(tile=tile):
                self.assertEqual(rewrite_text(f'    SPAWN_ITEM 25, {tile}\n', [314], spots, places), expected)

    def test_relocated_disabled_spot_stays_disabled(self):
        key = (314, 30, 79)
        self.assertEqual(rewrite_text('SPAWN_ITEM 24, 37, 61\n', [314], {key: 233},
                                      {key: (37, 61)}, {key}), '\n')



def function(source, name):
    start = re.search(r'^(?:static )?(?:void|int32_t) ' + name + r'\([^;]*?\)[^\n]*\n\{', source, re.M)
    assert start, name
    return source[start.start():source.index('\n}', start.end()) + 2]


def native(work):
    source = (work / 'src/main/item.c').read_text()
    header = (work / 'include/dw/item.h').read_text()
    bound = int(re.search(r'#define MOD_GROUND_PICKUP_MAX (\d+)', header)[1])
    unlimited = int(re.search(r'#define MOD_GROUND_UNLIMITED (0x[0-9A-Fa-f]+)', header)[1], 16)
    assert unlimited == 0xFFFF, unlimited
    code = r'''
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef int16_t ItemId;
#define ITEM_NONE -1
#define OBJECT_ID_DROPPED_ITEM 999
struct Vec { int vx,vy,vz; };
struct Pos { struct Vec location; } pos;
struct Entity { struct Pos *posData; } entity={&pos}, *ENTITY_TABLE[]={&entity};
struct Drop { struct { ItemId type; struct Vec spriteLocation; } worldItem; int16_t tileX,tileY; } DROPPED_ITEMS[11];
static uint16_t MOD_DROPPED_SPOT[11];
static int awarded, allow=1;
void renderDroppedItem(int32_t i) { }
void addObject(int a,int b,int c,void(*d)(int32_t)) { }
void removeObject(int a,int b) { }
int giveItem(ItemId id,int n) { if(allow) awarded+=n; return allow; }
void spawnItem(ItemId,int16_t,int16_t);
'''
    code += f'\n#define MOD_GROUND_PICKUP_MAX {bound}\n#define MOD_GROUND_UNLIMITED {unlimited}\nuint8_t MOD_GROUND_PICKED[MOD_GROUND_PICKUP_MAX/8];\n'
    for name in ('modForgetGroundPicked', 'modGroundPicked', 'spawnDailyItem', 'spawnItem',
                 'deleteDroppedItem', 'clearDroppedItems', 'pickupItem'):
        code += '\n' + function(source, name) + '\n'
    code += r'''
int main(void) {
 for(int i=0;i<11;i++) DROPPED_ITEMS[i].worldItem.type=ITEM_NONE;
 modForgetGroundPicked();
 for(int id=0;id<MOD_GROUND_PICKUP_MAX;id++) {
  spawnDailyItem(1,33,49,id); assert(DROPPED_ITEMS[0].worldItem.type==1);
  assert(pickupItem(0));
  for(int old=0;old<=id;old++) assert(modGroundPicked(old));
 }
 assert(awarded==MOD_GROUND_PICKUP_MAX);
 for(int id=0;id<MOD_GROUND_PICKUP_MAX;id++) {
  spawnDailyItem(1,33,49,id); assert(DROPPED_ITEMS[0].worldItem.type==ITEM_NONE);
 }
 // An unlimited spot (0xFFFF) drops every time, reads and writes no bit, and is untracked (pickup does not set a bit).
 modForgetGroundPicked();
 for(int i=0;i<3;i++) { clearDroppedItems(); spawnDailyItem(1,33,49,0xFFFF); assert(DROPPED_ITEMS[0].worldItem.type==1);
  assert(pickupItem(0)); for(int id=0;id<MOD_GROUND_PICKUP_MAX;id++) assert(!modGroundPicked(id)); }
 clearDroppedItems();
 spawnDailyItem(1,33,49,-1); spawnDailyItem(1,33,49,MOD_GROUND_PICKUP_MAX);
 assert(DROPPED_ITEMS[0].worldItem.type==ITEM_NONE);
 modForgetGroundPicked();
 for(int id=0;id<MOD_GROUND_PICKUP_MAX;id++) assert(!modGroundPicked(id));
 spawnDailyItem(1,33,49,0); allow=0; assert(!pickupItem(0)); assert(!modGroundPicked(0));
 allow=1; assert(pickupItem(0)); assert(modGroundPicked(0));
 // A copied instance cannot grant a second pickup of an already spawned ID.
 spawnDailyItem(1,33,49,1); spawnDailyItem(1,33,49,1);
 assert(pickupItem(0)); int before=awarded; assert(!pickupItem(1)); assert(awarded==before);
 // Battle and legacy drops are untracked even when reusing a previously tracked slot.
 spawnItem(1,33,49); assert(pickupItem(0)); assert(awarded==before+1);
 modForgetGroundPicked();
 for(int i=0;i<11;i++) spawnDailyItem(1,33,49,i);
 spawnDailyItem(1,33,49,50); assert(!modGroundPicked(50));
 clearDroppedItems(); spawnDailyItem(1,33,49,50); assert(pickupItem(0));
 puts("PASS: every ID beyond 65, duplicates, failed/full pickups, next day, invalid IDs, untracked drops");
}
'''
    with tempfile.TemporaryDirectory(prefix='dw-ground-items-') as tmp:
        c, binary = Path(tmp) / 'check.c', Path(tmp) / 'check'
        c.write_text(code)
        subprocess.run(['cc', '-std=c99', '-Wall', '-Werror', '-fsanitize=undefined', str(c), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)


if __name__ == '__main__':
    work = Path(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else None
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RegistryTests)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        sys.exit(1)
    if work:
        native(work)
