#!/usr/bin/env python3
"""tools/online/android_resume.py: a PC resume state rewritten for the Android app keeps the core state whole"""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'online'))
import android_resume as ar  # noqa: E402


def pc_state(media, data, pad=4096):
    """a Horizon Play state as the PC writes it: header, core header, media path, data, padding to the core's size"""
    f = [len(media), ar.CORE_HEADER, 0, 0, 0, 0, 0, 0, 0, len(data), len(data), ar.CORE_HEADER + len(media)]
    core = (ar.CORE_MAGIC + struct.pack('<I', 57) + b'embedded'.ljust(128, b'\0') + b'SLUS-01032'.ljust(32, b'\0')
            + struct.pack('<12I', *f) + media + data)
    core += bytes(pad)
    head = b'HPRESUME' + b'0.0.11-dev.1'.ljust(40, b'\0') + struct.pack('<qq', 0, len(core))
    return head + core


def parse(state):
    version = state[8:48].rstrip(b'\0').decode()
    disc, size = struct.unpack('<qq', state[48:64])
    core = state[64:64 + size]
    f = struct.unpack('<12I', core[168:ar.CORE_HEADER])
    return version, disc, size, core[f[1]:f[1] + f[0]].decode(), core[f[11]:f[11] + f[10]]


class AndroidResume(unittest.TestCase):
    data = bytes(range(256)) * 40

    def test_longer_path(self):
        pc = pc_state(b'/tmp/x/embedded.cue', self.data)
        out = ar.convert(pc, '0.0.11-dev.300', 938422128)
        self.assertEqual(len(out), len(pc))
        self.assertEqual(parse(out), ('0.0.11-dev.300', 938422128, len(pc) - 64, ar.ANDROID_CUE, self.data))

    def test_shorter_path(self):
        pc = pc_state(('/tmp/' + 'y' * 120 + '/embedded.cue').encode(), self.data)
        out = ar.convert(pc, '0.0.11-dev.300 W424', 5)
        self.assertEqual(parse(out), ('0.0.11-dev.300 W424', 5, len(pc) - 64, ar.ANDROID_CUE, self.data))

    def test_no_padding_left(self):
        with self.assertRaises(SystemExit):
            ar.convert(pc_state(b'/t/e.cue', self.data, pad=0), 'v', 1)


if __name__ == '__main__':
    unittest.main()
