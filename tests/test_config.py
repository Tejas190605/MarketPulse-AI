import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from probe import utc_window, asset_for


class ConfigTests(unittest.TestCase):
    def test_asset_count(self):
        assets = json.loads((Path(__file__).resolve().parents[1] / 'assets.json').read_text(encoding='utf-8'))
        self.assertEqual(len(assets), 10)
        self.assertEqual(len({a['ticker'] for a in assets}), 10)
        for exchange in ('HKEX', 'KRX'):
            self.assertEqual(sum(a['exchange'] == exchange for a in assets), 5)

    def test_utc_window(self):
        start, end = map(datetime.fromisoformat, utc_window())
        self.assertEqual(end - start, timedelta(days=10))
        self.assertEqual(end.utcoffset(), timedelta(0))

    def test_lookup(self):
        self.assertEqual(asset_for('005930.KS')['name'], 'Samsung Electronics')


if __name__ == '__main__':
    unittest.main()
