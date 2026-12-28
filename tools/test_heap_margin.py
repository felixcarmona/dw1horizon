"""tools/dws/checks/heap.py margin_report: a tight screen under the floor, or one that lost more than the allowed drop since
the last cut, fails; a roomy screen losing a lot does not (0.0.15 lost 19 KB of heap over 73 patches that each fit)."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tools/dws')]
from dws.checks import heap  # noqa: E402

BASE = {'tag': 'v0.0.15', 'margins': {'115': 632, '209': 6000, '10': 90000}}


def rows(**margins):
    return [{'screen': int(k[1:]), 'margin': v} for k, v in margins.items()]


class MarginReport(unittest.TestCase):
    def test_no_change_passes(self):
        self.assertEqual(heap.margin_report(rows(s115=632, s209=6000, s10=90000), BASE)[1], [])

    def test_file_city_at_night_under_the_floor_fails(self):
        errors = heap.margin_report(rows(s115=100), BASE)[1]
        self.assertEqual(len(errors), 1)
        self.assertIn('under the floor', errors[0])

    def test_just_above_the_floor_passes(self):
        self.assertEqual(heap.margin_report(rows(s115=heap.FLOOR), BASE)[1], [])

    def test_a_tight_screen_that_lost_a_lot_fails_even_above_the_floor(self):
        errors = heap.margin_report(rows(s209=3000), BASE)[1]
        self.assertEqual(len(errors), 1)
        self.assertIn('3000 B less', errors[0])

    def test_a_roomy_screen_losing_a_lot_passes(self):
        self.assertEqual(heap.margin_report(rows(s10=20000), BASE)[1], [])

    def test_without_a_baseline_only_the_floor_applies(self):
        self.assertEqual(heap.margin_report(rows(s209=3000), None)[1], [])
        self.assertEqual(len(heap.margin_report(rows(s209=100), None)[1]), 1)


if __name__ == '__main__':
    unittest.main()
