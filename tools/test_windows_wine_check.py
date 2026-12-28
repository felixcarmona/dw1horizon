"""The watchdog and window logic of tools/dev/windows_wine_check.py, with fake clocks and processes (no wine needed)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dev'))
import windows_wine_check as w  # noqa: E402

TREE = '''
  Root window id: 0x21f (the root window) (has no name)
     4 children:
     0x600001 "Unhandled exception in script": ("horizon patcher.exe" "horizon patcher.exe")  400x300+440+375  +440+375
     0x600003 (has no name): ("horizon patcher.exe" "horizon patcher.exe")  1x1+0+0  +0+0
     0x600002 "Default IME": ("horizon patcher.exe" "horizon patcher.exe")  1x1+0+0  +0+0
     0x400018 (has no name): ()  1x1+-1+-1  +-1+-1
'''


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class Watch(unittest.TestCase):
    def dog(self, clock, alive=lambda: None, windows=lambda: [], signature=lambda: 1, stall=120, timeout=1000):
        return w.Watchdog(alive, windows, signature, stall, timeout, clock)

    def test_the_bootloader_box_is_found(self):
        self.assertEqual(w.parse_windows(TREE), [('Unhandled exception in script', 400, 300)])
        self.assertEqual(w.parse_windows(TREE.replace('Unhandled exception in script', 'Default IME')), [])

    def test_a_window_fails_at_once(self):
        clock = Clock()
        verdict, text = self.dog(clock, windows=lambda: [('Unhandled exception in script', 400, 300)]).step()
        self.assertEqual(verdict, 'fail')
        self.assertIn('Unhandled exception in script', text)

    def test_a_process_that_stops_moving_is_a_hang(self):
        clock = Clock()
        dog = self.dog(clock)
        clock.now = 100
        self.assertEqual(dog.step()[0], 'running')
        clock.now = 130
        verdict, text = dog.step()
        self.assertEqual(verdict, 'fail')
        self.assertIn('hung', text)

    def test_progress_keeps_it_alive_and_the_total_time_still_ends_it(self):
        clock, seen = Clock(), [0]
        dog = self.dog(clock, signature=lambda: seen[0], stall=120, timeout=500)
        for t in range(100, 500, 100):
            clock.now = t
            seen[0] += 1
            self.assertEqual(dog.step()[0], 'running')
        clock.now = 600
        seen[0] += 1
        self.assertIn('not finished', dog.step()[1])

    def test_the_exit_code_is_reported(self):
        self.assertEqual(self.dog(Clock(), alive=lambda: 3).step(), ('done', 3))

    def test_the_disc_must_exist_and_look_like_one(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIn('expected one .cue', w.disc_problem(t))
            with open(os.path.join(t, 'a.cue'), 'w') as f:
                f.write('FILE "a.bin" BINARY\n')
            self.assertIn('not in the output', w.disc_problem(t))
            with open(os.path.join(t, 'a.bin'), 'wb') as f:
                f.write(b'x' * 2352)
            self.assertIn('not a raw disc', w.disc_problem(t))
            with open(os.path.join(t, 'a.bin'), 'wb') as f:
                f.truncate(2352 * 50000)
            self.assertIsNone(w.disc_problem(t))
            self.assertIn('not the expected', w.disc_problem(t, '0' * 64))


if __name__ == '__main__':
    unittest.main()
