"""Maintenance regressions for publisher corrections and service failures."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import sync_books

SOURCE = json.loads((ROOT / 'tests/initial-snapshot.json').read_text())
BASELINE = json.loads((ROOT / 'tests/baseline-manifest.json').read_text())
CORRECTIONS = json.loads((ROOT / 'data/corrections.json').read_text())

class MaintenanceTests(unittest.TestCase):
    def test_publisher_verified_historical_totals(self):
        _, editions, manifest = sync_books.synchronize(
            SOURCE, {'records': BASELINE['reads']}, BASELINE['editions'],
            CORRECTIONS, today='2026-12-28')
        expected = {'9780316258777': 384, '9780679723059': 176,
                    '9780679735694': 272, '9780743247542': 304,
                    '9781590204597': 240}
        for isbn, pages in expected.items():
            with self.subTest(isbn=isbn):
                self.assertEqual(editions[isbn]['page_count'], pages)
                self.assertEqual(editions[isbn]['page_status'], 'verified')
                self.assertEqual(editions[isbn]['page_source'], CORRECTIONS[isbn]['source'])
        totals = {year: sum(editions[r['isbn']]['page_count'] for r in manifest['reads']
                           if r['year'] == year) for year in (2025, 2026)}
        self.assertEqual(totals, {2025: 2208, 2026: 5690})
        self.assertEqual(len(manifest['reads']), 21)

    def test_unavailable_edition_lookup_keeps_new_book_and_existing_archive(self):
        isbn = '9781234567897'
        source = copy.deepcopy(SOURCE)
        source['gallery'].append({'isbn': isbn, 'title': 'New reading', 'author': 'Example', 'cover': ''})
        source['calendar'].append({'id': 'new-record', 'isbn': isbn, 'finished_date': '2027-01-01'})
        with patch.object(sync_books, 'lookup_pages', return_value=None), \
             patch.object(sync_books, 'sample_color', return_value=None), \
             patch.object(sync_books.time, 'sleep'):
            _, editions, manifest = sync_books.synchronize(
                source, {'records': BASELINE['reads']}, BASELINE['editions'],
                CORRECTIONS, online=True, today='2027-01-01')
        self.assertEqual(len(manifest['reads']), 22)
        self.assertEqual(editions[isbn]['page_status'], 'unresolved')
        self.assertNotIn('page_count', editions[isbn])
        self.assertEqual(next(r['year'] for r in manifest['reads'] if r['isbn'] == isbn), 2027)
        self.assertEqual(editions['9780316258777']['page_count'], 384)

    def test_source_fetch_failure_does_not_replace_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            paths = [directory / 'reading-history.json', directory / 'book-metadata.json',
                     directory / 'reading-data.json']
            for p in paths:
                p.write_bytes(b'previous successful state')
            with patch.object(sys, 'argv', ['sync_books.py', '--data-dir', tmp, '--output', str(paths[2])]), \
                 patch.object(sync_books, 'fetch', side_effect=OSError('source unavailable')):
                with self.assertRaises(OSError):
                    sync_books.main()
            self.assertTrue(all(p.read_bytes() == b'previous successful state' for p in paths))
