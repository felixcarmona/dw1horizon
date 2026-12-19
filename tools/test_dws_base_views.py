#!/usr/bin/env python3
"""The story's shared base views in a tree without the disc's MAPHEAD.SCN (the release's recording tree has only the
files the other releases also have)."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dws import backend as BE, parser, textbank
from dws.py import lower


class ViewsWithoutMaphead(unittest.TestCase):
    def test_written(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(BE, 'MAPHEAD_SCN', os.path.join(d, 'MAPHEAD.SCN')), \
                    mock.patch.object(lower, '_views_key', return_value={'stamp': []}), \
                    mock.patch.object(lower, '_lower_views_here', return_value={}), \
                    mock.patch.object(parser, 'store_tree'), \
                    mock.patch.object(textbank, 'write_single_keys'):
                self.assertTrue(os.path.isfile(lower.write_views(d, os.path.join(d, 'views'))))


if __name__ == '__main__':
    unittest.main()
