"""What a player does with an old save on a new build, after the Continue: open the menus and, on a gym screen, train once.

releases.py emu calls these after it has loaded a corpus card. A load that reads right can still leave the game unable to draw
a page (the 0.0.15 Techset tab: a selected technique whose list entry was gone) or to finish a session (the 0.0.13 gym freeze
after a v0.0.12 save, the 0.0.15 Brains session at the end of which an NPC slot was empty). Each step waits for the game's own
state with a time limit and reads the frame counter: a page that never opens, a menu that cannot be closed, or a frame counter
that stands still is a FAIL row, not a hang of the harness.

  menus(emu, rows, work)               Items list, the Digimon page (Status, Techniques, Traits), the Player page (every tab)
  gym_training(emu, rows, work, screen)  one Brains session and one HP session on the gym the card was saved in
"""
import os
import subprocess
import time

GYMS = {112: 'TRN', 99: 'TRN2', 107: 'TRN2'}      # gym screens and the prefix of their training library


def debugger_session(e, work):
    """Interpreter + debugger mode on a private virtual display (the playtest helpers call game functions through
    breakpoints). Returns the display process; the caller terminates it."""
    from pathlib import Path
    display = next(n for n in range(231, 280) if not Path(f'/tmp/.X11-unix/X{n}').exists())
    log = open(os.path.join(work, 'tour-xvfb.log'), 'w')
    x = subprocess.Popen(['Xvfb', f':{display}', '-screen', '0', '1024x768x24', '-nolisten', 'tcp'], stdout=log, stderr=log)
    time.sleep(1)
    e.env.update(EMU_ARGS='-interpreter -debugger', DISPLAY=f':{display}')
    return x


def alive(e, seconds=1.5):
    """The game's frame counter moves: the main loop is running (a freeze, an address error or a wait loop stops it)."""
    a = e.peek('CURRENT_FRAME', 'H')
    e.wait(seconds)
    return e.peek('CURRENT_FRAME', 'H') != a


def until(e, ok, seconds=30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if ok(): return True
        e.wait(.3)
    return False


def close_menus(e):
    for _ in range(10):
        if not e.peek('IS_IN_MENU', 'i'): return True
        e.press('CANCEL', 10); e.wait(1)
    return not e.peek('IS_IN_MENU', 'i')


def open_triangle(e):
    for _ in range(6):
        if e.peek('IS_IN_MENU', 'i'): return True
        e.press('TRIANGLE', 10); e.wait(1.5)
    return bool(e.peek('IS_IN_MENU', 'i'))


def step(rows, e, name, ok, why='did not open'):
    rows.append((bool(ok), name, '' if ok else why))
    return bool(ok)


def menus(e, rows, work):
    """The triangle menu's pages. Nothing here changes the save's state."""
    if not step(rows, e, 'menu: triangle menu opens', open_triangle(e), 'IS_IN_MENU never became 1'): return
    # Items: the first entry of the grid
    e.press('CONFIRM', 10); e.wait(2)
    e.run('shot', os.path.join(work, 'tour-items.png'))
    step(rows, e, 'menu: Items list closes', close_menus(e), 'IS_IN_MENU stayed 1 after CANCEL')
    # the Digimon page: right of Items
    for attempt in range(3):       # an older build can swallow the first pad press after the menu opens
        open_triangle(e); e.wait(1 + attempt); e.press('RIGHT', 8); e.wait(1); e.press('CONFIRM', 10)
        if until(e, lambda: e.peek('MENU_STATE', 'b') == 1 and e.peek('DIGIMON_MENU_STATE', 'b') == 0, 10): break
        close_menus(e)
    tabs = [('Status', 0), ('Techniques', 1)] + ([('Traits', 2)] if e.has('modTraitsRefresh') else [])
    for k, (name, n) in enumerate(tabs):
        if k:
            for _ in range(3):
                e.press('RIGHT', 8)
                if until(e, lambda: e.peek('DIGIMON_MENU_STATE', 'b') == n, 8): break
        if not step(rows, e, f'menu: Digimon page, {name} tab',
                    until(e, lambda: e.peek('MENU_STATE', 'b') == 1 and e.peek('DIGIMON_MENU_STATE', 'b') == n),
                    f'the tab never became interactive (MENU_STATE {e.peek("MENU_STATE", "b")}, '
                    f'DIGIMON_MENU_STATE {e.peek("DIGIMON_MENU_STATE", "b")})'):
            e.run('shot', os.path.join(work, f'tour-digimon-fail-{n}.png'))
            break
        e.run('shot', os.path.join(work, f'tour-digimon-{n}.png'))
    step(rows, e, 'menu: Digimon page closes', close_menus(e), 'IS_IN_MENU stayed 1 after CANCEL')
    # the Player page: two to the right of Items; its tabs (Player, Table, Medals, Cards, City) by PLAYER_MENU_STATE
    open_triangle(e); e.press('RIGHT', 8); e.wait(.5); e.press('RIGHT', 8); e.wait(.5); e.press('CONFIRM', 10)
    seen = []
    for _ in range(6):
        if until(e, lambda: e.peek('MENU_STATE', 'b') == 1 and e.peek('PLAYER_MENU_STATE', 'b') not in seen, 20):
            seen.append(e.peek('PLAYER_MENU_STATE', 'b'))
            e.run('shot', os.path.join(work, f'tour-player-{len(seen)}.png'))
            e.press('RIGHT', 8)
        else:
            break
    step(rows, e, f'menu: Player page, {len(seen)} tabs drawn ({seen})', len(seen) >= 4,
         'a Player tab never became interactive')
    step(rows, e, 'menu: Player page closes', close_menus(e), 'IS_IN_MENU stayed 1 after CANCEL')
    # (the frame counter only runs on the field: menus prove themselves by answering the pad)
    step(rows, e, 'menu: the field runs again after the menus', alive(e, 3), 'the frame counter stands still')


def gym_training(e, rows, work, screen):
    """One Brains and one HP session, started the way the gym's own setup does (the pad is held: nothing is skipped, the
    sessions run to their tally and the field control comes back). The saved partner is the one trained."""
    from tools.dev.playtest import training_care_hud as H
    prefix = GYMS[screen]
    state = os.path.join(work, 'tour-boot.state')
    e.run('save', state)
    for gym in ('Brains', 'Hp'):
        name = f'gym training: {gym} session on screen {screen}'
        try:
            H.fixture(e, state, screen, prefix, gym=gym, sessions=1)
            button = 'CROSS' if e.peek('MOD_OPT_BUTTONS', 'i') else 'TRIANGLE'
            e.api('/api/v1/lua/press?button=' + button)
            e.run('resume')
            try:
                end = time.monotonic() + 240
                done = False
                sym = 'TRAINING_STATE' if prefix == 'TRN' else 'MAIN_D_801353BD'
                ended = False
                while time.monotonic() < end:
                    if not ended and e.peek(sym, 'b') not in (2, 3):     # the session is over: stop holding the pad
                        ended = True
                        e.api('/api/v1/lua/release?button=' + button)
                    if ended:
                        e.press('CONFIRM', 8)                                # close the tally box (a held pad would talk to the sign)
                        e.wait(.3)
                        if e.peek('TAMER_STATE', 'b') == 0 and e.peek('TRN_LOADING_COMPLETE', 'b') == 0:
                            done = True
                            break
                    else:
                        e.wait(.5)
            finally:
                e.api('/api/v1/lua/release?button=' + button)
            e.gs('set', 'gametime_running=1')                # the fixture stopped the clock; the frame counter follows it
            e.run('shot', os.path.join(work, f'tour-gym-{gym}.png'))
            rows.append((done and alive(e), name, '' if done else 'the session never gave the field back in 240 s (frozen?)'))
        except Exception as ex:
            rows.append((False, name, f'{type(ex).__name__}: {ex}'))
