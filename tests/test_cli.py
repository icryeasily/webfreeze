import unittest, tempfile
from pathlib import Path
from webfreeze.__main__ import write
from webfreeze.engine import build_archive
from unittest.mock import patch

class CliTests(unittest.TestCase):
    def test_write_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'archive.html';write(path,b'a');self.assertEqual(path.read_bytes(),b'a')
            with self.assertRaises(FileExistsError):write(path,b'b')
            write(path,b'b',True);self.assertEqual(path.read_bytes(),b'b')
    def test_inline_budget(self):
        with patch('webfreeze.engine.MAX_INLINE',100):
            html,stats=build_archive('<img src="a.png">','https://example.com/',{'https://example.com/a.png':(b'x'*100,'image/png')})
        self.assertEqual(stats['budget_omissions'],1);self.assertEqual(stats['missing'],1);self.assertIn('data:,',html)
