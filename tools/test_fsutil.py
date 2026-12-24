"""fsutil.replace: a rename Windows refuses for a moment is tried again."""
import os
import tempfile
import unittest
from unittest import mock

from tools import fsutil


class ReplaceTests(unittest.TestCase):
    def test_replaces(self):
        with tempfile.TemporaryDirectory() as d:
            tmp, dst = os.path.join(d, 'a.part'), os.path.join(d, 'a')
            open(tmp, 'w').write('new'); open(dst, 'w').write('old')
            fsutil.replace(tmp, dst)
            self.assertEqual(open(dst).read(), 'new')
            self.assertFalse(os.path.exists(tmp))

    def test_tries_again_after_a_refusal(self):
        calls = []
        def refused_twice(tmp, dst):
            calls.append((tmp, dst))
            if len(calls) < 3: raise PermissionError(13, 'Access is denied')
        with mock.patch.object(fsutil.os, 'replace', refused_twice), mock.patch.object(fsutil.time, 'sleep') as sleep:
            fsutil.replace('a.part', 'a')
        self.assertEqual(calls, [('a.part', 'a')] * 3)
        self.assertEqual(sleep.call_count, 2)

    def test_gives_up_with_the_error(self):
        with mock.patch.object(fsutil.os, 'replace', side_effect=PermissionError(13, 'Access is denied')), \
                mock.patch.object(fsutil.time, 'sleep'):
            with self.assertRaises(PermissionError): fsutil.replace('a.part', 'a')

    def test_other_errors_are_not_waited_on(self):
        with mock.patch.object(fsutil.os, 'replace', side_effect=FileNotFoundError()) as rep, \
                mock.patch.object(fsutil.time, 'sleep') as sleep:
            with self.assertRaises(FileNotFoundError): fsutil.replace('a.part', 'a')
        self.assertEqual(rep.call_count, 1); sleep.assert_not_called()


if __name__ == '__main__':
    unittest.main()
