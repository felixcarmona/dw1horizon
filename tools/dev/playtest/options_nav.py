"""Reach title OPTIONS rows with real UP/DOWN presses (the list scrolls: docs/mods/options.md "Help box").

The cursor (MenuCursor over MENU_HIGHLIGHTS[22] in main_menu.c) holds the position inside the 9-row window (byte 0), the
row count of the window (byte 1) and the rows scrolled off above (byte 3); the selected row is their sum. Row numbers
are read from the `#define MOD_OPT_ROW_*` lines of the source the executable was built from, so a new row moves them
here too.
"""
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CURSOR = 22 * 16   # offset of OPTIONS' cursor in MENU_HIGHLIGHTS (16 bytes an entry)
SOURCES = ('build/decomp-dev/src/main/main_menu.c', 'build/decomp-int/src/main/main_menu.c')
# The first rows have no name in the source: JAPANESE CONTROLS, EVOLUTION GUIDE, NEW DIGIMON, then NEW CARDS (3).
FIRST_ROWS = dict(JP=0, EVO=1, NEWDIGI=2)


def option_rows(e):
    """{'CARDS': 3, ..., 'LANG': n, 'FONT': n, 'SIGNS': n, 'CHEATS': n, 'ROWS': n, 'VISIBLE': 9} for the executable `e` runs."""
    for rel in SOURCES:
        path = ROOT / rel
        if path.exists():
            text = path.read_text()
            break
    else:
        raise FileNotFoundError('main_menu.c of the build: ' + ' or '.join(SOURCES))
    font = e.has('modSetFont')   # FONT_SWITCH: the build has both fonts
    text = re.sub(r'#if FONT_SWITCH\n(.*?)#else\n(.*?)#endif\n', lambda m: m.group(1 if font else 2), text, count=1, flags=re.S)
    values = {}
    def number(expr):
        expr = expr.split('/*')[0].strip()
        return eval(re.sub(r'MOD_OPT_(ROW_)?(\w+)', lambda m: str(values.get(m.group(2), values.get(m.group(0), 0))), expr))
    for name, expr in re.findall(r'#define\s+MOD_OPT_(ROW_\w+|ROWS|VISIBLE)\s+([^\n]+)', text):
        try:
            values[name.replace('ROW_', '')] = number(expr)
        except Exception:
            pass
    rows = dict(FIRST_ROWS, **values)
    rows['CHEATS'] = rows['ROWS'] - 1
    return rows


def current_row(e):
    return e.peek('MENU_HIGHLIGHTS+%d' % CURSOR, 'b') + e.peek('MENU_HIGHLIGHTS+%d' % (CURSOR + 3), 'b')


def settle(e, ticks=3, timeout=120):
    """Wait for completed menu ticks: language and font loads block the menu logic for a while."""
    first = e.peek('MAIN_MENU_TICKS', 'i')
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if e.peek('MAIN_MENU_TICKS', 'i') >= first + ticks:
            return
        e.wait(.1)
    raise AssertionError('OPTIONS did not become idle')


def goto(e, row, frames=4, settle_ticks=3):
    """Walk the cursor to `row` with UP/DOWN presses (a dropped press is pressed again)."""
    for _ in range(60):
        now = current_row(e)
        if now == row:
            return
        settle(e, settle_ticks)
        e.press('DOWN' if now < row else 'UP', frames)
    settle(e, settle_ticks)
    assert current_row(e) == row, ('row', row, current_row(e))
