#!/usr/bin/env python3
"""Compile actual option/save, shortcut and pause functions on the host.

Usage: python3 tools/test_cheats.py [build/decomp-cheats]
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))  # tools/ modules resolve under `python -m unittest tools.<name>`
from host_tree import host_tree
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def function(source, name):
    start = re.search(r'^(?:static )?(?:void|int32_t) (?:__attribute__\(\(noinline\)\) )?' + name + r'\([^;]*?\)\n\{', source, re.M)
    assert start, name
    end = source.index('\n}', start.end()) + 2
    return source[start.start():end]


def test_pause(work):
    source = (work / 'src/main/utils2.c').read_text()
    code = r'''
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
typedef unsigned long u_long;
#define PAUSE_HINT_TEXT_W 200
#define PAUSE_HINT_TEXT_H 12
#define PAUSE_HINT_WORDS 1
#define PAUSE_VERSION_WORDS 1
int PAUSE_BOX_VISIBLE, IS_GAMETIME_RUNNING = 1, GAME_STATE, FADE_PROTECTION;
int PAUSE_STATE, MOD_OPT_CHEATS, IS_SCRIPT_PAUSED, MAIN_D_80134E7C;
uint32_t PAUSE_INPUT, PAUSE_INPUT_PREVIOUS;
int reads, creates, removes, menus, hints;
int MOD_TAP_CHEATS_ASK;
void modTapOwn(void) { }
int modTapPress(short *x, short *y) { return 0; }
int readPStat(int n) { return 0; }
void removePauseBox(void) { removes++; MAIN_D_80134E7C = 0; }
void createPauseBox(void) { creates++; MAIN_D_80134E7C = 1; }
void modPauseHintShow(u_long *p) { hints++; }
void modPauseHintHide(u_long *p) { }
void pauseFrame(void) { }
void modLabMenu(uint32_t *input, uint32_t *previous) { menus++; }
uint32_t PadRead(int port) {
    assert(reads < 24);
    /* Enter pause, ten distinct Select presses, then unpause. */
    int n = reads++;
    return n == 0 || n == 21 ? 0x800 : n % 2 ? 0x100 : 0;
}
''' + function(source, 'handlePause') + r'''
int main(void) {
    for (int cheats = 0; cheats < 2; cheats++) {
        for (int script = 0; script < 3; script++) {
            MOD_OPT_CHEATS = cheats; IS_SCRIPT_PAUSED = script;
            PAUSE_STATE = PAUSE_BOX_VISIBLE = MAIN_D_80134E7C = 0;
            PAUSE_INPUT = PAUSE_INPUT_PREVIOUS = 0;
            reads = creates = removes = menus = hints = 0;
            handlePause();
            int allowed = cheats && script == 1;
            assert(reads == 22 && PAUSE_STATE == 0);
            assert(menus == (allowed ? 10 : 0));
            assert(creates == (allowed ? 11 : 1));
            assert(hints == creates && removes == 0);
        }
    }
    puts("PASS: ten paused Select presses leave forbidden states untouched; field menu still opens");
}
'''
    compile_check(code)


def compile_check(code):
    with tempfile.TemporaryDirectory(prefix='dw-cheats-') as tmp:
        source = Path(tmp) / 'check.c'
        source.write_text(code)
        binary = Path(tmp) / 'check'
        subprocess.run(['cc', '-std=c99', '-fsanitize=address,undefined', str(source), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)


def lang_is_zh(work):
    """The tree's own MOD_LANG_IS_ZH, which the OPTIONS helpers use."""
    header = (work / 'include/dw/lang.h').read_text()
    return next(line for line in header.splitlines() if line.startswith('#define MOD_LANG_IS_ZH'))


def main():
    work = host_tree()
    menu = (work / 'src/main/main_menu.c').read_text()
    lab = (work / 'src/main/mod_lab.c').read_text()
    code = r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
#define FONT_SWITCH 0
#define MOD_BUTTONS_US 0
#define MOD_DIFF_EASY 1
#define MOD_DIFF_NORMAL 0
#define MOD_DIFF_HARD 2
#define MOD_OPT_BYTES 14
#define MOD_OPT_HEADER_COUNT 0x1f
#define MOD_OPT_HEADER_OLD_BARS 0x40
#define MOD_OPT_HEADER_HIDE_BARS 0x20
#define MOD_OPT_HEADER_BYTES 12
#define MOD_OPT_HEADER_CHEATS 0x80
#define MOD_OPT_CHEATS_BIT 1
#define MOD_OPT_SHORTCUTS_BIT 2
#define PAD_SELECT 0x100
#define PAD_L1 4
#define PAD_R1 8
#define PAD_L2 1
#define PAD_R2 2
int32_t MOD_OPT_BUTTONS, MOD_OPT_EVO_GUIDE;
int32_t MOD_OPT_NEW_CARDS=1, MOD_OPT_NEW_DIGIMON, MOD_LANG, MOD_OPT_SIGNS, MOD_OPT_STORY;
int32_t MOD_OPT_STRENGTH=1, MOD_OPT_FULL_FINISHER;
#define MOD_OPT_FULL_FINISHER_BIT 4
int32_t MOD_OPT_DIFFICULTY, MOD_OPT_QUICK_BATTLE, MOD_OPT_CHEATS, MOD_OPT_SHORTCUTS, MOD_OPT_TOUCHED, MOD_OPT_WALK_ROOKIE, MOD_OPT_WILD_EVO=1, MOD_OPT_DAMAGE_COLORS=1, MOD_OPT_WEATHER=1;
int32_t MOD_SAVE_NUMBER, MOD_FPS_MODE_RUN = 2, MOD_OPT_FPS;
#define MOD_FPS_AUTO 0
void modSetFrameRate(int32_t mode) { MOD_OPT_FPS = mode; }
struct { uint8_t prefix[0x50], pocketStation[16], icon[32]; } SAVE_FILE;
void modSetButtons(int32_t v) { MOD_OPT_BUTTONS = v; }
void modSetLanguage(int32_t v) { MOD_LANG = v; }
void modSetSigns(int32_t v) { MOD_OPT_SIGNS = v; }
void modSetStory(int32_t v) { MOD_OPT_STORY = v; }
void modApplySpeciesLevels(void) { }
uint32_t POLLED_INPUT, POLLED_INPUT_PREVIOUS;
int IS_SCRIPT_PAUSED = 1, EVOLUTION_TARGET = -1, state = 1, busy, effects;
struct { struct { struct { int type; } entity; } digimonEntity; } PARTNER_ENTITY;
int partnerGetState(void) { effects++; return state; }
int isFileReadQueueBusy(void) { effects++; return busy; }
void playSound(int a, int b) { effects++; }
int modScreenJump(int step) { effects++; return 1; }
int modRosterStep(int step) { effects++; return 17; }
void modRosterSwitch(int type) { effects++; PARTNER_ENTITY.digimonEntity.entity.type = type; }
void modRosterShowCaption(int type) { effects++; }
'''
    for name in ('modOptionBytes', 'modApplyOptions', 'modTitleOptions', 'modHeaderSaveNumber'):
        code += '\n' + function(menu, name)
    # Compile the actual OPTIONS get/set helpers as well as the saved representation.
    rows = menu[menu.index('#define MOD_OPT_ROW_CARDS'):menu.index('int32_t CURRENT_MENU;')]
    rows = '\n'.join(line for line in rows.splitlines() if line.startswith(('#define', '#if', '#else', '#endif')))
    code += '\n' + rows + r'''
#define MOD_BUTTONS_JP 1
#define MOD_LANG_ZH 8
''' + lang_is_zh(work) + r'''
int MOD_COLD_CACHE_TYPE=0;
static int32_t MOD_LANGUAGE_SKIP;
int modLanguageAt(int v) { return v; }
int modLanguageCount(void) { return 9; }
void modShowLanguageError(void) { }
'''
    code += '\n' + function(menu, 'modOptionValue') + '\n' + function(menu, 'modSetOption')
    code += '\n' + function(lab, 'modRosterTick')
    code += r'''
int main(void) {
    uint8_t options[MOD_OPT_BYTES + 1];
    /* Old records default ON; both copies preserve independent Digimon/cards switches. */
    for(int len=0;len<=14;len++)for(int digi=0;digi<2;digi++) {
        memset(options,0,sizeof(options));options[6]=digi;
        MOD_OPT_TOUCHED=0;MOD_OPT_NEW_CARDS=0;MOD_OPT_WILD_EVO=0;MOD_OPT_DAMAGE_COLORS=0;MOD_OPT_WEATHER=0;modApplyOptions(options,len);
        assert(MOD_OPT_NEW_CARDS==1 && MOD_OPT_WILD_EVO==1 && MOD_OPT_DAMAGE_COLORS==1 && MOD_OPT_WEATHER==1);
    }
    /* WILD EVOLUTION: byte 6 bit 0x10, inverted (old saves ON); OFF survives both copies */
    for(int wild=0;wild<2;wild++) {
        MOD_OPT_TOUCHED=0;MOD_OPT_NEW_CARDS=1;MOD_OPT_NEW_DIGIMON=1;
        modSetOption(MOD_OPT_ROW_WILD,wild);assert(modOptionValue(MOD_OPT_ROW_WILD)==wild);
        modOptionBytes(options);modTitleOptions();
        assert((options[6]&0x10)==(wild?0:0x10) && SAVE_FILE.pocketStation[10]==options[6]);
        MOD_OPT_TOUCHED=0;MOD_OPT_WILD_EVO=!wild;modApplyOptions(options,14);assert(MOD_OPT_WILD_EVO==wild);
        MOD_OPT_WILD_EVO=!wild;modApplyOptions(&SAVE_FILE.pocketStation[4],12);assert(MOD_OPT_WILD_EVO==wild);
    }
    MOD_OPT_WILD_EVO=1;
    /* DAMAGE COLORS: byte 6 bit 0x08, inverted (old saves ON); OFF survives both copies */
    for(int colors=0;colors<2;colors++) {
        MOD_OPT_TOUCHED=0;MOD_OPT_NEW_CARDS=1;MOD_OPT_NEW_DIGIMON=1;
        modSetOption(MOD_OPT_ROW_COLORS,colors);assert(modOptionValue(MOD_OPT_ROW_COLORS)==colors);
        modOptionBytes(options);modTitleOptions();
        assert((options[6]&0x08)==(colors?0:0x08) && SAVE_FILE.pocketStation[10]==options[6]);
        MOD_OPT_TOUCHED=0;MOD_OPT_DAMAGE_COLORS=!colors;modApplyOptions(options,14);assert(MOD_OPT_DAMAGE_COLORS==colors);
        MOD_OPT_DAMAGE_COLORS=!colors;modApplyOptions(&SAVE_FILE.pocketStation[4],12);assert(MOD_OPT_DAMAGE_COLORS==colors);
    }
    MOD_OPT_DAMAGE_COLORS=1;
    for(int cards=0;cards<2;cards++)for(int digi=0;digi<2;digi++) {
        MOD_OPT_NEW_DIGIMON=digi;modSetOption(MOD_OPT_ROW_CARDS,cards);
        assert(MOD_OPT_TOUCHED && modOptionValue(MOD_OPT_ROW_CARDS)==cards);
        modOptionBytes(options);modTitleOptions();
        assert(options[6]==(digi|(cards?0:0x80)) && SAVE_FILE.pocketStation[10]==options[6]);
        MOD_OPT_TOUCHED=0;MOD_OPT_NEW_CARDS=!cards;MOD_OPT_NEW_DIGIMON=!digi;
        modApplyOptions(options,14);assert(MOD_OPT_NEW_CARDS==cards && MOD_OPT_NEW_DIGIMON==digi);
        MOD_OPT_NEW_CARDS=!cards;modApplyOptions(&SAVE_FILE.pocketStation[4],12);
        assert(MOD_OPT_NEW_CARDS==cards);
        MOD_OPT_TOUCHED=1;MOD_OPT_NEW_CARDS=!cards;modApplyOptions(options,14);
        assert(MOD_OPT_NEW_CARDS==!cards);
    }
    /* Every new FPS choice survives both copies without changing adjacent bytes. */
    for (int fps = 0; fps < 3; fps++) {
        MOD_OPT_FPS = fps; MOD_OPT_TOUCHED = 0;
        modOptionBytes(options); modTitleOptions();
        assert(options[2] == 0xA0 + fps && SAVE_FILE.pocketStation[6] == 0xA0 + fps);
        MOD_OPT_FPS = 99; modApplyOptions(options, 14); assert(MOD_OPT_FPS == fps);
        MOD_OPT_TOUCHED = 1; MOD_OPT_FPS = (fps + 1) % 3;
        modApplyOptions(options, 14); assert(MOD_OPT_FPS == (fps + 1) % 3);
        MOD_OPT_TOUCHED = 0;
    }
    /* Difficulty uses the existing byte in both tagged saves and the title header. */
    for (int value=0;value<256;value++) {
        memset(options,0,sizeof(options)); options[10]=value;
        MOD_OPT_TOUCHED=0; MOD_OPT_DIFFICULTY=MOD_DIFF_HARD;
        modApplyOptions(options,14);
        assert(MOD_OPT_DIFFICULTY==(value<=MOD_DIFF_HARD?value:MOD_DIFF_NORMAL));
        modOptionBytes(options); modTitleOptions();
        assert(options[10]==MOD_OPT_DIFFICULTY);
        assert(SAVE_FILE.pocketStation[14]==MOD_OPT_DIFFICULTY);
    }
    for (int len=0;len<11;len++) {
        MOD_OPT_DIFFICULTY=MOD_DIFF_HARD; modApplyOptions(options,len);
        assert(MOD_OPT_DIFFICULTY==MOD_DIFF_NORMAL);
    }
    /* Old OFF/ON bytes are ignored; adjacent saved settings retain their offsets. */
    for (int mode = 0; mode <= 2; mode += 2) {
        for (int oldFps = 0; oldFps <= 255; oldFps++) {
            for (int oldBars = 0; oldBars < 2; oldBars++) {
                memset(options, 0, sizeof(options));
                options[1] = 1; options[2] = oldFps; options[3] = oldBars; options[5] = 1;
                MOD_OPT_TOUCHED = 0; MOD_FPS_MODE_RUN = mode;
                modApplyOptions(options, 6);
                assert(MOD_OPT_FPS == (oldFps >= 0xA0 && oldFps <= 0xA2 ? oldFps - 0xA0 : 0));
                assert(MOD_FPS_MODE_RUN == mode && MOD_OPT_EVO_GUIDE == 1);
                modOptionBytes(options);
                assert(options[1] == 1 && options[2] == 0xA0 + MOD_OPT_FPS && options[3] == 1 && options[13] == 0);
                modTitleOptions();
                assert(SAVE_FILE.pocketStation[5] == 1 && SAVE_FILE.pocketStation[7] == 1);
            }
        }
    }
    for (int cheats = 0; cheats < 2; cheats++) {
        for (int quick = 0; quick < 2; quick++) {
            memset(options, 0xA5, sizeof(options));
            memset(&SAVE_FILE, 0xA5, sizeof(SAVE_FILE));
            MOD_OPT_CHEATS = cheats; MOD_OPT_QUICK_BATTLE = quick;
            modOptionBytes(options);
            assert(options[11] == quick && options[12] == cheats && options[13] == 0 && options[14] == 0xA5);
            modTitleOptions();
            assert(modHeaderSaveNumber((uint8_t *)&SAVE_FILE) == MOD_SAVE_NUMBER);
            assert(!memcmp(SAVE_FILE.pocketStation + 4, options, 12));
            assert(!!(SAVE_FILE.pocketStation[1] & 0x80) == cheats);
            for (int i = 0; i < 32; i++) assert(SAVE_FILE.icon[i] == 0xA5);
            MOD_OPT_CHEATS = !cheats; MOD_OPT_QUICK_BATTLE = !quick;
            modApplyOptions(options, 13);
            assert(MOD_OPT_CHEATS == cheats && MOD_OPT_QUICK_BATTLE == quick);
            MOD_OPT_TOUCHED = 1; MOD_OPT_CHEATS = !cheats;
            modApplyOptions(options, 13); assert(MOD_OPT_CHEATS == !cheats);
            MOD_OPT_TOUCHED = 0;
        }
    }
    for (int len = 0; len <= 12; len++) {
        MOD_OPT_CHEATS = 1; MOD_OPT_SHORTCUTS = 1; modApplyOptions(options, len); assert(!MOD_OPT_CHEATS && !MOD_OPT_SHORTCUTS);
    }
    for (int cheats = 0; cheats < 2; cheats++) {
        for (int shortcuts = 0; shortcuts < 2; shortcuts++) {
            MOD_OPT_CHEATS = cheats; MOD_OPT_SHORTCUTS = shortcuts;
            modOptionBytes(options);
            MOD_OPT_CHEATS = !cheats; MOD_OPT_SHORTCUTS = !shortcuts;
            modApplyOptions(options, 13);
            assert(MOD_OPT_CHEATS == cheats && MOD_OPT_SHORTCUTS == shortcuts);
            /* OPTIONS has no such row: a save decides the shortcuts even after OPTIONS was touched */
            MOD_OPT_TOUCHED = 1; MOD_OPT_SHORTCUTS = !shortcuts;
            modApplyOptions(options, 13); assert(MOD_OPT_SHORTCUTS == shortcuts);
            MOD_OPT_TOUCHED = 0;
        }
    }
    MOD_OPT_SHORTCUTS = 0; modOptionBytes(options); modApplyOptions(options, 12); /* the card header's copy */
    assert(!MOD_OPT_SHORTCUTS);
    for (int count = 0; count < 128; count++) {
        SAVE_FILE.pocketStation[1] = count;
        assert((modHeaderSaveNumber((uint8_t *)&SAVE_FILE) >= 0) == ((count & 0x1f) > 0 && (count & 0x1f) <= 12));
    }
    /* Legacy clock/style/brief choices never disable permanent displays. */
    for (int len = 0; len <= 14; len++) for (int flags = 0; flags < 4; flags++) {
        memset(options, 0, sizeof(options)); options[13] = flags;
        modApplyOptions(len ? options : NULL, len);
        modOptionBytes(options);
        assert(options[1] == 1 && options[2] == 0xA0 + MOD_OPT_FPS && options[3] == 1 && options[13] == 0);
        modTitleOptions();
        assert((SAVE_FILE.pocketStation[1] & 0x60) == 0);
        assert(SAVE_FILE.pocketStation[5] == 1 && SAVE_FILE.pocketStation[7] == 1);
    }
    for (int key = 1; key <= 8; key *= 2) {
        POLLED_INPUT = PAD_SELECT | key; POLLED_INPUT_PREVIOUS = 0;
        MOD_OPT_CHEATS = 0; MOD_OPT_SHORTCUTS = 1; effects = 0;
        assert(modRosterTick() == 0 && effects == 0);
        MOD_OPT_CHEATS = 1; MOD_OPT_SHORTCUTS = 0;
        assert(modRosterTick() == 0 && effects == 0);
        MOD_OPT_SHORTCUTS = 1;
        for (int script = 0; script < 3; script += 2) {
            IS_SCRIPT_PAUSED = script; effects = 0;
            assert(modRosterTick() == 0 && effects == 1); /* refusal sound only */
        }
        IS_SCRIPT_PAUSED = 1;
        assert(modRosterTick() == 1 && effects > 0);
        POLLED_INPUT_PREVIOUS = POLLED_INPUT; effects = 0;
        assert(modRosterTick() == 0 && effects == 0);
    }
    puts("PASS: save round trips, legacy defaults, permanent-display migration, header bounds, explicit options retained, all four shortcuts gated");
}
'''
    compile_check(code)
    test_pause(work)


if __name__ == '__main__':
    main()
