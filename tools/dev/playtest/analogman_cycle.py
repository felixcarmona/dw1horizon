#!/usr/bin/env python3
"""Play the post-game Analogman cycle (arcs/postgame/README.md) and the Machinedramon rematch (arcs/factory/machinedramon.py)
on 2 MB, checking the saved state after each step, with screenshots.

  on:  a save with an original station beaten (Koromon recruited, the portal closed) enters the cycle on its File City
       visit (the ending does the same in its own script); a day later Jijimon's message opens the portal on the
       fortress; the three Generals one after another (each pays its fragment, the next station's portal); the summit
       asks and takes the fragments; a lost Chaosdramon fight leaves the door open; the next visit fights again without
       fragments; the win closes the door and starts the 20 days; 20 days on, the message again. Andromon's line,
       158's door to the rebuilt Machinedramon (Giromon gone), its fight and its 20 days.
  off: nothing of it: a door left open closes and the city rolls the original's portal; 158's door is the base's and
       the wrecked room has no Machinedramon.

  analogman_cycle.py DISC.cue --exe EXE --out DIR [--new-digimon-off]
"""
import argparse
import json
import os
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from tools.dev.saves.releases import Emu
from tools.dev.playtest.qol import test_card
from tools.langpatch import elf_symbols

PORTAL, DAYS, MACHINE = 16, 28, 29
DOOR_OPEN = 4                        # the portal while the summit's door is open (state.py CHAOS_DOOR_OPEN)
KOROMON, PUNIMON = 202, 215          # their recruit triggers (200 + species)
FRAGMENTS = (128, 129, 130)


class Run:
    def __init__(self, e, out):
        self.e, self.out, self.n, self.results = e, out, 0, []

    def trigger(self, n, v=None):
        r = self.e.gs('trigger', str(n), *([str(v)] if v is not None else []))
        return int(re.search(r'= (\d)', r).group(1))

    def pstat(self, n, v=None):
        r = self.e.gs('pstat', str(n), *([str(v)] if v is not None else []))
        return int(re.search(r'= (\d+)', r).group(1))

    def bag(self):
        return [t for t in struct.unpack('<30h', bytes(self.e.raw('INVENTORY', 60, self.e.ram()))) if t >= 0]

    def keep(self, items):
        """A 30-slot bag holding only these items, one each (no full-bag menu after a fight)."""
        n = len(items)
        self.e.poke('INVENTORY', struct.pack('<30h', *items, *([-1] * (30 - n))) + bytes([1] * n) + bytes(30 - n)
                    + bytes(items) + bytes([255] * (30 - n)) + bytes([30]))

    def shot(self, name):
        self.n += 1
        path = self.out / f'{self.n:03d}-{name}.png'
        self.e.run('shot', str(path), check=False)
        return path

    def check(self, what, ok, seen=None):
        self.results.append(dict(check=what, ok=bool(ok), seen=seen))
        print(('PASS ' if ok else 'FAIL ') + what + ('' if seen is None else f'  ({seen})'), flush=True)

    def screen(self):
        return self.e.peek('CURRENT_SCREEN', 'h')

    def partner(self, strong):
        stats, health = ((9999, 9999, 999, 999), 30000) if strong else ((1, 1, 1, 1), 1)
        self.e.poke('PARTNER_ENTITY+0x38', struct.pack('<4h', *stats))
        self.e.poke('PARTNER_ENTITY+0x48', struct.pack('<4h', *[health] * 4))

    def warp(self, screen, ex=0):
        if not self.e.warp(screen, ex):
            self.shot(f'warp-{screen}-failed')
            raise AssertionError(f'warp to {screen} failed')
        self.e.wait(2)

    def drive(self, name, done, seconds=400, answer='CONFIRM'):
        """Answer boxes (CONFIRM; SQUARE in a battle) until done() holds or the screen changes; a shot every 2 s."""
        start = self.screen()
        for step in range(seconds):
            ram = self.e.ram()
            if done(ram):
                return True
            if step % 2 == 0:
                self.shot(f'{name}-{step:03d}')
            self.e.press('SQUARE' if self.e.peek('GAME_STATE', 'H', ram) == 1 else answer, 8)
            self.e.wait(1)
        return False

    def step_on(self, x, z, dirs=('UP', 'DOWN', 'LEFT', 'RIGHT')):
        """Put the tamer at (x, z) and walk a little each way until a script runs."""
        for d in dirs:
            self.e.gs('move', str(x), str(z))
            self.e.wait(0.5)
            self.e.press(d, 12)
            self.e.wait(1)
            if self.e.peek('IS_SCRIPT_PAUSED', 'i') == 0:
                return True
        return False

    def city(self):
        self.warp(168)
        self.e.wait(2)

    def free(self, ram=None):
        ram = ram or self.e.ram()
        return self.e.peek('IS_SCRIPT_PAUSED', 'i', ram) != 0 and self.e.peek('TAMER_STATE', 'b', ram) == 0


def station(r, portal, name):
    """Through the Back Dimension's last screen to the station the portal sends to, the fight, back to File City."""
    r.partner(True)
    r.keep([t for t in r.bag() if t in (128, 129, 130)])
    r.warp(228, 1)
    r.step_on(-3100, 760, ('LEFT', 'UP', 'DOWN', 'RIGHT'))
    r.drive(f'{name}-station', lambda ram: r.e.peek('CURRENT_SCREEN', 'h', ram) in range(168, 180) and r.free(ram), seconds=500)
    r.shot(f'{name}-back-in-city')


def on(r):
    e = r.e
    r.partner(True)
    e.gs('trigger', '50', '1')       # the game beaten
    e.gs('trigger', '256', '1')      # Digitamamon recruited: his summit scene is over
    e.gs('trigger', '344', '1')      # factory_giromon_beaten (the town reopened long ago)
    r.trigger(KOROMON, 1)            # an original station beaten: Koromon and Punimon recruited, the portal closed
    r.trigger(PUNIMON, 1)
    r.pstat(PORTAL, 0)
    r.pstat(DAYS, 5)
    r.pstat(MACHINE, 0)
    r.city()
    r.check('the city visit enters the cycle: Koromon and Punimon leave', (r.trigger(KOROMON), r.trigger(PUNIMON)) == (0, 0))
    r.check('portal closed, Analogman a day away', (r.pstat(PORTAL), r.pstat(DAYS)) == (0, 19), (r.pstat(PORTAL), r.trigger(KOROMON)))
    r.check('Machinedramon ready from the ending', r.pstat(MACHINE) >= 20, r.pstat(MACHINE))
    r.pstat(DAYS, 20)                # a day later
    r.warp(169)
    r.drive('jijimon-message', lambda ram: r.free(ram), seconds=30)
    r.check('a day later the portal opens on the fortress', r.pstat(PORTAL) == 3, r.pstat(PORTAL))
    for portal, name, nxt, fragment in ((3, 'fortress', 1, 128), (1, 'ice-hall', 2, 129), (2, 'basement', 0, 130)):
        before = r.pstat(DAYS)
        station(r, portal, name)
        r.check(f'{name}: portal on to {nxt}', r.pstat(PORTAL) == nxt, r.pstat(PORTAL))
        r.check(f'{name}: fragment {fragment} paid', fragment in r.bag(), r.bag())
        if nxt:
            r.check(f'{name}: no Koromon and the clock runs on', r.pstat(DAYS) >= before, (before, r.pstat(DAYS)))
    r.check('after the basement the clock is reset for the summit reminder', r.pstat(DAYS) == 0, r.pstat(DAYS))
    # the summit: yes takes the fragments, then lose to Chaosdramon
    r.warp(225)
    e.gs('move', '0', '-1900')
    r.partner(True)
    for _ in range(4):
        e.press('UP', 12); e.wait(1)
        if e.peek('IS_SCRIPT_PAUSED', 'i') == 0:
            break
    def in_battle(ram): return r.e.peek('GAME_STATE', 'H', ram) == 1
    r.drive('summit-ask', in_battle, seconds=120)
    r.check('the door opened', r.pstat(PORTAL) == DOOR_OPEN, r.pstat(PORTAL))
    r.check('the fragments went into the machine', not set(FRAGMENTS) & set(r.bag()), r.bag())
    r.partner(False)
    r.drive('summit-lose', lambda ram: r.e.peek('CURRENT_SCREEN', 'h', ram) != 225 and r.free(ram), seconds=500)
    r.shot('after-the-loss')
    r.check('a loss leaves the door open', r.pstat(PORTAL) == DOOR_OPEN, r.pstat(PORTAL))
    # back: the fight starts with no fragments; win both
    r.partner(True)
    r.warp(225)
    e.gs('move', '0', '-1900')
    for _ in range(4):
        e.press('UP', 12); e.wait(1)
        if e.peek('IS_SCRIPT_PAUSED', 'i') == 0:
            break
    r.drive('summit-win', lambda ram: r.e.peek('CURRENT_SCREEN', 'h', ram) in range(168, 180) and r.free(ram), seconds=700)
    r.check('the win closes the door and starts the 20 days', r.pstat(DAYS) == 0 and r.pstat(PORTAL) == 0, (r.pstat(DAYS), r.pstat(PORTAL)))
    r.pstat(DAYS, 19)
    r.city()
    r.check('19 days on: nothing yet', r.pstat(PORTAL) == 0, r.pstat(PORTAL))
    r.pstat(DAYS, 20)
    r.warp(169)
    r.drive('jijimon-again', lambda ram: r.free(ram), seconds=30)
    r.check('20 days on: the Generals again', r.pstat(PORTAL) == 3, r.pstat(PORTAL))
    # Machinedramon
    r.warp(157)
    e.gs('approach', '0')
    e.wait(1)
    e.press('CONFIRM', 8)
    e.wait(2)
    r.shot('andromon')
    r.drive('andromon', lambda ram: r.free(ram), seconds=20)
    r.warp(158)
    for x, z in ((-1400, 1000), (-1350, 1050), (-1400, 950)):
        e.gs('move', str(x), str(z)); e.wait(0.5)
        e.press('LEFT', 6); e.press('CONFIRM', 8); e.wait(4)
        if r.screen() != 158:
            break
    r.drive('door', lambda ram: r.e.peek('CURRENT_SCREEN', 'h', ram) == 160 and r.free(ram), seconds=20)
    r.check("158's door leads to the wrecked room", r.screen() == 160, r.screen())
    r.shot('machinedramon-room')
    r.partner(True)
    r.step_on(2500, 600, ('LEFT', 'UP', 'DOWN'))
    r.drive('machinedramon', lambda ram: r.free(ram) and r.e.peek('GAME_STATE', 'H', ram) == 0 and r.pstat(MACHINE) == 0, seconds=400)
    r.shot('machinedramon-after')
    r.check('the win starts its 20 days', r.pstat(MACHINE) == 0, r.pstat(MACHINE))
    r.warp(160)
    r.shot('wrecked-room-after-win')
    r.step_on(2500, 600, ('LEFT', 'UP', 'DOWN'))
    e.wait(3)
    r.check('after the win no Machinedramon in the room', e.peek('GAME_STATE', 'H') == 0 and r.pstat(MACHINE) == 0,
            (e.peek('GAME_STATE', 'H'), r.pstat(MACHINE)))
    e.gs('set', 'hour=10', 'minute=0')
    r.warp(158)
    for x, z in ((-1400, 1000), (-1350, 1050), (-1400, 950)):
        e.gs('move', str(x), str(z)); e.wait(0.5)
        e.press('LEFT', 6); e.press('CONFIRM', 8); e.wait(4)
        if r.screen() != 158:
            break
    r.drive('door-after', lambda ram: r.free(ram), seconds=20)
    r.check("after the win the door is the base's (159 with a cook, else 160)", r.screen() in (159, 160), r.screen())
    r.shot('door-after-win')


def off(r):
    e = r.e
    e.gs('trigger', '50', '1')
    e.gs('trigger', '256', '1')
    e.gs('trigger', '344', '1')
    r.trigger(KOROMON, 0)
    r.trigger(PUNIMON, 0)
    r.pstat(PORTAL, DOOR_OPEN)       # a save from the cycle with the door open, played with the option off
    r.pstat(MACHINE, 30)
    r.city()
    r.check("off: the door closes and the original's portal is back", r.pstat(PORTAL) in (1, 2, 3) and not r.trigger(KOROMON),
            (r.pstat(PORTAL), r.trigger(KOROMON)))
    r.shot('off-city')
    portal = r.pstat(PORTAL)
    r.city()
    r.check('off: later visits keep the station', r.pstat(PORTAL) == portal, r.pstat(PORTAL))
    e.gs('set', 'hour=10', 'minute=0')
    r.warp(158)
    for x, z in ((-1400, 1000), (-1350, 1050), (-1400, 950)):
        e.gs('move', str(x), str(z)); e.wait(0.5)
        e.press('LEFT', 6); e.press('CONFIRM', 8); e.wait(4)
        if r.screen() != 158:
            break
    r.drive('door-off', lambda ram: r.free(ram), seconds=20)
    r.check("off: 158's door is the base's", r.screen() in (159, 160), r.screen())
    r.shot('door-off')
    r.warp(160)                      # the wrecked room itself (the base's door leads here without a cook)
    r.shot('off-wrecked-room')
    r.step_on(2500, 600, ('LEFT', 'UP', 'DOWN'))
    e.wait(3)
    r.check('off: no Machinedramon fight in the wrecked room',
            e.peek('GAME_STATE', 'H') == 0 and r.pstat(MACHINE) == 30, (e.peek('GAME_STATE', 'H'), r.pstat(MACHINE)))
    r.shot('off-wrecked-room-after')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('disc'); p.add_argument('--exe', required=True); p.add_argument('--out', required=True)
    p.add_argument('--new-digimon-off', action='store_true')
    p.add_argument('--port', type=int, default=int(os.environ.get('EMU_PORT', 39271)))
    a = p.parse_args(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    e = Emu(a.disc, a.exe, a.port, str(out / 'emu'))
    for name, (address, _, _) in elf_symbols(a.exe + '.elf').items():
        e.table.setdefault(name, address)
    r = Run(e, out)
    try:
        e.start(test_card(out))
        assert e.continue_game() == 0, 'Continue failed'
        e.gs('set', 'gametime_running=0', 'hour=10', 'minute=0')
        e.poke('MOD_OPT_NEW_DIGIMON', struct.pack('<i', 0 if a.new_digimon_off else 1))
        (off if a.new_digimon_off else on)(r)
    finally:
        (out / 'results.json').write_text(json.dumps(r.results, indent=1) + '\n')
        e.stop()
    bad = [x for x in r.results if not x['ok']]
    print(f'{len(r.results) - len(bad)} passed, {len(bad)} failed')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
