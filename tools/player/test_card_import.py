#!/usr/bin/env python3
"""Test of Horizon Play's memory card import (card_import.c) with made-up cards, no disc needed:
    python3 tools/player/test_card_import.py"""
import io
import os
import subprocess
import sys
import tempfile
import zipfile
from ctypes import CDLL, c_char_p, c_size_t, create_string_buffer
from pathlib import Path

HERE = Path(__file__).resolve().parent
CARD, SAVE, EMPTY, UNKNOWN, STATE, FULL = range(6)
SIZE, BLOCK = 131072, 8192
failures = []


def check(name, ok):
    print(('  ok    ' if ok else '  FAIL  ') + name)
    if not ok:
        failures.append(name)


def seal(f):
    x = 0
    for b in f[:127]:
        x ^= b
    return bytes(f[:127]) + bytes([x])


def frame(state, name=b'', size=0, nxt=0xFFFF):
    f = bytearray(128)
    f[0] = state
    f[4:8] = size.to_bytes(4, 'little')
    f[8:10] = nxt.to_bytes(2, 'little')
    f[10:10 + len(name)] = name
    return seal(f)


def blank():
    c = bytearray(SIZE)
    c[0:128] = seal(bytearray(b'MC' + bytes(126)))
    for i in range(15):
        c[128 + i * 128:256 + i * 128] = frame(0xA0)
    return c


def payload(blocks, fill):
    return b'SC' + bytes([fill]) * (blocks * BLOCK - 2)


def saves(card):
    """{name: data} as the console reads the card, checking every directory frame's checksum"""
    out = {}
    for i in range(15):
        f = card[128 + i * 128:256 + i * 128]
        assert seal(bytearray(f)) == f, 'checksum of slot %d' % i
        if f[0] != 0x51:
            continue
        name, data, s = f[10:30].rstrip(b'\0'), b'', i
        while s != 0xFFFF:
            data += card[BLOCK * (1 + s):BLOCK * (2 + s)]
            s = int.from_bytes(card[128 + s * 128 + 8:128 + s * 128 + 10], 'little')
        assert int.from_bytes(f[4:8], 'little') == len(data), 'size of slot %d' % i
        out[bytes(name)] = bytes(data)
    return out


def main():
    with tempfile.TemporaryDirectory() as tmp:
        lib_path = os.path.join(tmp, 'ci.so')
        subprocess.run([os.environ.get('CC', 'cc'), '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                        '-o', lib_path, str(HERE / 'card_import.c')], check=True)
        lib = CDLL(lib_path)
        lib.card_import_file.argtypes = [c_char_p, c_size_t, c_char_p]

        def run(data, card=None):
            buf = create_string_buffer(bytes(card if card is not None else blank()), SIZE)
            return lib.card_import_file(bytes(data), len(data), buf), buf.raw

        other = bytearray(blank())
        other[BLOCK:BLOCK * 2] = payload(1, 7)
        other[128:256] = frame(0x51, b'BASLUS-01032OTHER', BLOCK)
        full_card = bytes(other)
        for name, head in [('raw', b''), ('gme', b'123-456-STD' + bytes(3893)), ('vgs', b'VgsM' + bytes(60)),
                           ('vmp', b'\0PMV' + bytes(124)), ('gme with a damaged header', bytes(3904))]:
            r, c = run(head + full_card)
            check(name + ' replaces the card', r == CARD and c == full_card)

        name, data = b'BASLUS-01032DWH', payload(2, 9)
        mcs = frame(0x51, name, len(data)) + data
        head = bytearray(0x84)
        head[0:4] = b'\0VSP'
        head[0x3C] = 1
        head[0x64:0x64 + len(name)] = name
        psv = bytes(head) + data
        psx = name.ljust(54, b'\0') + data
        for kind, blob in [('mcs', mcs), ('psv', psv), ('psx', psx)]:
            r, c = run(blob, full_card)
            check(kind + ' is added and the others stay',
                  r == SAVE and saves(c) == {b'BASLUS-01032OTHER': payload(1, 7), name: data})

        r, c = run(mcs, full_card)
        newer = payload(1, 3)
        r, c = run(frame(0x51, name, BLOCK) + newer, c)
        check('a save of the same name is replaced', r == SAVE and saves(c)[name] == newer and len(saves(c)) == 2)
        check('and its other block is free again', sum(c[128 + i * 128] == 0xA0 for i in range(15)) == 13)

        r, c = run(mcs, bytes(SIZE))
        check('an unformatted card is formatted first', r == SAVE and c[:2] == b'MC' and saves(c) == {name: data})

        crowded = blank()
        for i in range(14):
            crowded[128 + i * 128:256 + i * 128] = frame(0x51, b'S%d' % i, BLOCK)
        r, c = run(mcs, crowded)
        check('no room: the card is untouched', r == FULL and c == bytes(crowded))
        crowded[128 + 3 * 128:256 + 3 * 128] = frame(0xA1, b'GONE', BLOCK)
        r, c = run(mcs, crowded)
        check("a deleted save's block is used, apart from the free one", r == SAVE and saves(c)[name] == data)

        for label, method in [('stored', zipfile.ZIP_STORED), ('deflated', zipfile.ZIP_DEFLATED)]:
            z = io.BytesIO()
            with zipfile.ZipFile(z, 'w', method) as f:
                f.writestr('readme.txt', 'not a card ' * 50)
                f.writestr('folder/card.mcd', full_card)
            r, c = run(z.getvalue())
            check('a %s zip' % label, r == CARD and c == full_card)
        class Stream(io.RawIOBase):   # no seeking: the local header's sizes are 0, as Android's and macOS's zippers do
            def __init__(self):
                self.data = bytearray()

            def writable(self):
                return True

            def write(self, b):
                self.data += b
                return len(b)

        s = Stream()
        with zipfile.ZipFile(s, 'w', zipfile.ZIP_DEFLATED) as f:
            f.writestr('card.mcd', full_card)
        r, c = run(s.data)
        check('a zip with the sizes after the data', s.data[6] & 8 and not any(s.data[18:26])
              and r == CARD and c == full_card)
        noisy = bytearray(full_card)
        noisy[BLOCK * 2:BLOCK * 6] = os.urandom(BLOCK * 2) + bytes(range(256)) * 64
        for level in (1, 9):
            z = io.BytesIO()
            with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=level) as f:
                f.writestr('card.srm', bytes(noisy))
            r, c = run(z.getvalue())
            check('a zip at level %d' % level, r == CARD and c == noisy)

        card = blank()
        for label, blob, want in [('nothing', b'', EMPTY), ('text', b'hello' * 100, UNKNOWN),
                                  ('a short card', full_card[:-1], UNKNOWN), ('a cut gme', b'123-456-STD', UNKNOWN),
                                  ('a DuckStation state', b'DUCC' + bytes(100), STATE),
                                  ('a gzip state', b'\x1f\x8b' + bytes(100), STATE),
                                  ('a cut zip', z.getvalue()[:100], UNKNOWN)]:
            r, c = run(blob, card)
            check(label + ' is refused', r == want and c == bytes(card))

        # damaged archives must be refused or read, never crash
        base = z.getvalue()
        for i in range(0, 3000):
            bad = bytearray(base)
            pos = (i * 7919) % len(bad) if i % 2 else len(bad) - 1 - (i % 120)
            bad[pos] ^= 1 << (i % 8)
            run(bad)
        check('3000 damaged zips', True)
    print('card import: %d problems' % len(failures))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
