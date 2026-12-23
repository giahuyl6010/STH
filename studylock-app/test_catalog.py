import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from catalog import build_catalog, filter_catalog


class CatalogTests(unittest.TestCase):
    def test_scan_and_filter(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / 'Music.lnk').touch()
            (folder / 'Study.lnk').touch()
            paths = build_catalog([folder, folder])
            self.assertEqual(len(paths), 2)
            self.assertEqual(len(filter_catalog(paths, 'MUSIC')), 1)

    def test_missing_folder(self):
        with TemporaryDirectory() as directory:
            self.assertEqual(build_catalog([Path(directory) / 'missing']), [])
