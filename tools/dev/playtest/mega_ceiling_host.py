#!/usr/bin/env python3
"""Compile the partner's stat ceiling functions as they are in the tree and check them.

Run: python3 tools/dev/playtest/mega_ceiling_host.py build/decomp-dev
Covers chips, food and script gains (modAddPartnerStat), the post-battle and
training boxes (modCapGain) and evolution (modEvolveStats) for every
level, at and around both ceilings, with stats already above them and with
losses. The game around them is stubbed; emulator proofs remain separate.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]


def extract(path, name, result):
    source = path.read_text()
    match = re.search(re.escape(result) + r' ' + name + r'\([^)]*\)\n[^{}]*?\{', source)
    if not match:
        raise ValueError(f'{path}: cannot extract {name}')
    return source[match.start():source.index('\n}', match.end()) + 2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tree', type=Path)
    args = parser.parse_args()
    tree = args.tree.resolve()
    rules = json.loads((ROOT / 'content/tables/evolution-rules.json').read_text())
    text = json.dumps(rules)
    gain_div = int(re.search(r'"gainDiv": (\d+)', text).group(1))
    average_div = int(re.search(r'"averageDiv": (\d+)', text).group(1))
    source = r'''
#include <stdint.h>
#include <stdio.h>
#include "caps.h"
typedef struct { int level; } Para;
static Para paras[8];
typedef struct { int16_t off, def, speed, brain, hp, mp; } BaseStats;
static struct { struct { struct { int type; } entity; struct { BaseStats base; } stats; } digimonEntity; } PARTNER_ENTITY;
#define DIGI_PARA(type) (paras[type])
enum { MOD_EVF_STAT_GAIN_DIV, MOD_EVF_STAT_AVG_DIV };
static int evoAmt(int row) { return row == MOD_EVF_STAT_GAIN_DIV ? GAIN_DIV : AVERAGE_DIV; }
'''.replace('GAIN_DIV :', f'{gain_div} :').replace('AVERAGE_DIV;', f'{average_div};')
    source += extract(tree / 'src/main/item.c', 'modCapGain', 'int32_t') + '\n'
    source += extract(tree / 'src/main/item.c', 'modAddPartnerStat', 'void') + '\n'
    source += extract(tree / 'src/main/item.c', 'modEvolveStats', 'void') + '\n'
    source += r'''
/* the original rule, to compare with */
static int blend(int stat, int gain) { return stat >= gain ? stat + gain / ''' + str(gain_div) + r''' : (gain + stat) / ''' + str(average_div) + r'''; }
/* one stat through an evolution, the other five at 1 */
static int evolve(int old, int target, int level, int hpmp) {
    BaseStats *b = &PARTNER_ENTITY.digimonEntity.stats.base;
    int16_t values[6] = {1, 1, 1, 1, 1, 1};
    int16_t *stat = hpmp ? &b->mp : &b->speed;
    b->off = b->def = b->speed = b->brain = b->hp = b->mp = 1;
    *stat = old;
    values[hpmp ? 1 : 4] = target;
    modEvolveStats(values, level);
    return *stat;
}
'''
    source += r'''
static int failed, cases;
static void expect(const char *what, int level, int hpmp, int a, int b, int got, int want) {
    cases++;
    if (got != want && failed++ < 12)
        printf("FAIL %s level=%d hpmp=%d %d %d: got %d, expected %d\n", what, level, hpmp, a, b, got, want);
}
int main(void) {
    static const int gains[] = {-500, -1, 0, 1, 7, 22, 100, 999, 9999};
    for (int level = 0; level < 8; level++) {
        paras[level].level = level;
        PARTNER_ENTITY.digimonEntity.entity.type = level;
        for (int hpmp = 0; hpmp < 2; hpmp++) {
            int cap = level == 6 ? (hpmp ? 12000 : 1200) : (hpmp ? 9999 : 999);
            int starts[] = {1, cap / 2, cap - 22, cap - 1, cap, cap + 1, cap + 300, hpmp ? 30000 : 9999};
            for (int s = 0; s < 8; s++) for (int g = 0; g < 9; g++) {
                int start = starts[s], gain = gains[g], want = start + gain;
                if (gain > 0 && want > cap) want = start > cap ? start : cap;
                int16_t stat = start;
                expect("gain", level, hpmp, start, gain, start + modCapGain(hpmp, start, gain), want);
                modAddPartnerStat(&stat, gain, hpmp);
                expect("add", level, hpmp, start, gain, stat, want);
            }
            /* evolution: the game's own formula, then the ceiling of the level it evolves to */
            static const int targets[] = {0, 100, 800, 1000, 8000};
            for (int s = 0; s < 8; s++) for (int t = 0; t < 5; t++) {
                int old = starts[s], target = targets[t] * (hpmp && targets[t] < 1000 ? 10 : 1);
                if (target > 9999) continue;
                int raw = blend(old, target), want = raw;
                if (raw > cap && raw > old) want = old > cap ? old : cap;
                expect("evolve", level, hpmp, old, target, evolve(old, target, level, hpmp), want);
            }
        }
    }
    /* the numbers players are told */
    PARTNER_ENTITY.digimonEntity.entity.type = 6;
    expect("ultimate 999 to a Mega of 800", 6, 0, 999, 800, evolve(999, 800, 6, 0), 1079);
    expect("ultimate 9999 to a Mega of 8000", 6, 1, 9999, 8000, evolve(9999, 8000, 6, 1), 10799);
    expect("mega trains 1190 + 22", 6, 0, 1190, 22, 1190 + modCapGain(0, 1190, 22), 1200);
    expect("mega eats at 12000", 6, 1, 12000, 500, 12000 + modCapGain(1, 12000, 500), 12000);
    expect("older save at 5000", 6, 0, 5000, 22, 5000 + modCapGain(0, 5000, 22), 5000);
    PARTNER_ENTITY.digimonEntity.entity.type = 5;
    expect("ultimate trains 990 + 22", 5, 0, 990, 22, 990 + modCapGain(0, 990, 22), 999);
    expect("champion 999 to an Ultimate of 500", 5, 0, 999, 500, evolve(999, 500, 5, 0), 999);
    printf("%d ceiling checks, %d failures; every level, both ceilings, gains, losses, stats above the ceiling and evolution\n",
           cases, failed);
    return failed != 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='mega-ceiling-') as tmp:
        directory = Path(tmp)
        (directory / 'dw').mkdir()
        (directory / 'dw/types.h').write_text('#include <stdint.h>\n')
        (directory / 'test.c').write_text(source)
        subprocess.run(['cc', '-std=gnu99', '-O2', '-Wno-deprecated-non-prototype',
                        '-fsanitize=undefined', '-fno-sanitize-recover=all',
                        '-I' + str(directory), '-I' + str(tree / 'include/dw'),
                        str(directory / 'test.c'), '-o', str(directory / 'test')], check=True)
        return subprocess.run([str(directory / 'test')]).returncode


if __name__ == '__main__':
    sys.exit(main())
