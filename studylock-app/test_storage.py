import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from storage import read_data, write_data, valid_history, totals


class StorageTests(unittest.TestCase):
    def test_round_trip(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'data.json'
            self.assertEqual(read_data(path), {})
            data = {'music': 'Nhạc', 'history': []}
            write_data(path, data)
            self.assertEqual(read_data(path), data)

    def test_invalid_data_is_not_silently_replaced(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'data.json'
            path.write_text('{bad', encoding='utf-8')
            with self.assertRaises(ValueError):
                read_data(path)
            self.assertEqual(path.read_text(encoding='utf-8'), '{bad')

    def test_totals_ignore_invalid_records(self):
        records = [{'date': '2026-12-18T10:00:00', 'seconds': 60},
                   {'date': '2026-12-17T10:00:00', 'seconds': 120},
                   {'date': '2026-12-10T10:00:00', 'seconds': 500},
                   {'date': 'bad', 'seconds': 1}, None]
        self.assertEqual(len(valid_history(records)), 3)
        self.assertEqual(totals(records, date(2026, 12, 18)), (60, 180))
