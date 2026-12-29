import datetime as dt
import unittest

from availability import preview


class AvailabilityTests(unittest.TestCase):
    def slots(self, day, start, end, zone="America/New_York", minutes=30):
        return preview(day, start, end, zone, minutes,
                       current=dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc))

    def test_normal_window_and_offset(self):
        slots = self.slots("2026-12-30", "09:00", "10:10")
        self.assertEqual(len(slots), 2)
        self.assertEqual(slots[0]["start_utc"], "2026-12-30T14:00:00+00:00")
        self.assertEqual(slots[1]["end_utc"], "2026-12-30T15:00:00+00:00")

    def test_spring_gap_and_fall_fold_are_skipped(self):
        spring = self.slots("2026-03-08", "01:00", "04:00")
        fall = self.slots("2026-11-01", "00:00", "04:00")
        self.assertFalse(any("T02:" in s["start_local"] for s in spring))
        self.assertFalse(any("T01:" in s["start_local"] for s in fall))
        self.assertTrue(all(dt.datetime.fromisoformat(s["end_utc"]) -
                            dt.datetime.fromisoformat(s["start_utc"]) == dt.timedelta(minutes=30)
                            for s in spring + fall))

    def test_past_and_invalid_inputs(self):
        self.assertEqual(self.slots("2024-12-30", "09:00", "10:00"), [])
        for args in [("2026-12-30", "10:00", "09:00", "UTC", 30),
                     ("2026-12-30", "09:00", "10:00", "invalid/zone", 30),
                     ("2026-12-30", "09:00", "10:00", "UTC", True),
                     ("2026-12-30", "09:00+02:00", "10:00", "UTC", 30)]:
            with self.assertRaises(ValueError):
                self.slots(*args)
