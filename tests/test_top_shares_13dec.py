"""owner 13 Dec: the daily summary lists each page's top 3 reels by shares / reach"""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "poster"))


class TopShares(unittest.TestCase):
    def test_top_three(self):
        import posted_report as pr
        h = {str(i): {"page": "salem", "t": f"2026-12-13T0{i}:00:00+0000", "reach": 1000, "shares": i * 3, "caption": f"செய்தி {i}\nx"}
             for i in range(1, 6)}
        h["x"] = {"page": "salem", "t": "2026-12-13T05:00:00+0000", "reach": 50, "shares": 40, "caption": "small"}      # reach < 100
        h["y"] = {"page": "erode", "t": "2026-12-13T05:00:00+0000", "reach": 900, "shares": 900, "caption": "other page"}
        with mock.patch.object(pr, "raw", return_value=json.dumps(h)):
            top = pr.top_shares("salem360-autopost", "salem", datetime(2026, 12, 12, 18, 30, tzinfo=timezone.utc),
                                datetime(2026, 12, 13, 18, 30, tzinfo=timezone.utc))
        self.assertEqual([t[1] for t in top], [15, 12, 9])
        self.assertEqual(top[0][0], 15.0)
        self.assertEqual(top[0][3], "செய்தி 5")


if __name__ == "__main__":
    unittest.main()
