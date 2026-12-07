"""owner 7 Dec: the top-5 news mail goes out automatically twice a day (morning / evening) with a backup run; one mail per slot."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "poster"))
import top5_mail as T  # noqa: E402


class SlotsOneMailEach7Dec(unittest.TestCase):
    def test_clock_slots(self):
        self.assertEqual(T.slot_of(datetime(2026, 12, 7, 1, 20, tzinfo=timezone.utc)), "2026-12-07 AM")   # 06:50 IST
        self.assertEqual(T.slot_of(datetime(2026, 12, 7, 1, 50, tzinfo=timezone.utc)), "2026-12-07 AM")   # 07:20 IST backup
        self.assertEqual(T.slot_of(datetime(2026, 12, 7, 10, 20, tzinfo=timezone.utc)), "2026-12-07 PM")  # 15:50 IST
        self.assertEqual(T.slot_of(datetime(2026, 12, 7, 10, 50, tzinfo=timezone.utc)), "2026-12-07 PM")  # 16:20 IST backup

    def test_scheduled_run_uses_its_own_slot(self):
        late = datetime(2026, 12, 7, 7, 5, tzinfo=timezone.utc)     # 12:35 IST: a late morning run still counts as AM
        self.assertEqual(T.current_slot(late, {"TOP5_SLOT": "AM"}), "2026-12-07 AM")
        self.assertEqual(T.current_slot(late, {"TOP5_SLOT": "PM"}), "2026-12-07 PM")

    def test_manual_run_falls_back_to_the_clock(self):
        now = datetime(2026, 12, 7, 10, 50, tzinfo=timezone.utc)
        self.assertEqual(T.current_slot(now, {}), T.slot_of(now))
        self.assertEqual(T.current_slot(now, {"TOP5_SLOT": ""}), "2026-12-07 PM")

    def test_manual_morning_run_is_labelled_morning(self):
        import os
        from unittest import mock
        now = datetime(2026, 12, 7, 6, 45, tzinfo=timezone.utc)      # 12:15 IST: the clock says evening, the slot says morning
        with mock.patch.dict(os.environ, {"TOP5_SLOT": "AM"}):
            self.assertEqual(T.email({}, now)[0].split(" | ")[-1], "Morning 7 AM")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TOP5_SLOT", None)
            self.assertEqual(T.email({}, now)[0].split(" | ")[-1], "Evening 4 PM")


if __name__ == "__main__":
    unittest.main()
