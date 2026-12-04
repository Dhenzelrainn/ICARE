import unittest
from datetime import datetime, timedelta, timezone

from core.maintenance_mode import (
    MaintenanceCache,
    MaintenanceWindow,
    format_manila,
    parse_window,
)


START = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
END = START + timedelta(hours=2)
SECOND = timedelta(seconds=1)


class WindowTests(unittest.TestCase):
    def test_state_follows_the_half_open_interval(self):
        window = MaintenanceWindow(START, END)

        self.assertEqual(window.state(START - SECOND), "scheduled")
        self.assertEqual(window.state(START), "active")
        self.assertEqual(window.state(END - SECOND), "active")
        self.assertEqual(window.state(END), "off")
        self.assertEqual(MaintenanceWindow().state(START), "off")

    def test_manila_times_map_to_utc_instants(self):
        self.assertEqual(
            parse_window(
                "schedule",
                "2026-12-10T20:00:00+08:00",
                "2026-12-10T22:00:00+08:00",
            ),
            (START, END),
        )
        self.assertEqual(
            format_manila(END), "December 10, 2026, 10:00 PM (Asia/Manila)"
        )

    def test_start_now_takes_only_an_end(self):
        self.assertEqual(
            parse_window("start_now", None, END.isoformat()), (None, END)
        )

    def test_72_hours_is_the_longest_schedule(self):
        longest = START + timedelta(hours=72)

        self.assertEqual(
            parse_window("schedule", START.isoformat(), longest.isoformat()),
            (START, longest),
        )
        with self.assertRaises(ValueError):
            parse_window(
                "schedule", START.isoformat(), (longest + SECOND).isoformat()
            )

    def test_invalid_windows_are_rejected(self):
        start, end = START.isoformat(), END.isoformat()
        for action, starts_at, ends_at in (
            ("schedule", None, end),
            ("schedule", "", end),
            ("schedule", True, end),
            ("schedule", "2026-12-10T20:00:00", end),
            ("schedule", "tomorrow", end),
            ("schedule", end, start),
            ("schedule", start, start),
            ("schedule", start, None),
            ("start_now", start, end),
            ("start_now", None, True),
            ("pause", None, end),
            ("schedule", "0001-01-01T00:00:00+08:00", end),
        ):
            with self.subTest(action=action, starts_at=starts_at):
                with self.assertRaises(ValueError):
                    parse_window(action, starts_at, ends_at)


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.loads = 0
        self.result = MaintenanceWindow(START, END)

    def load(self):
        self.loads += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

    def cache(self):
        return MaintenanceCache(self.load, clock=lambda: self.now)

    def test_a_change_is_seen_after_ten_seconds(self):
        cache = self.cache()
        cache.current()
        self.result = MaintenanceWindow()
        self.now = 9
        self.assertEqual(cache.current(), MaintenanceWindow(START, END))
        self.now = 10
        self.assertEqual(cache.current(), MaintenanceWindow())
        self.assertEqual(self.loads, 2)

    def test_refresh_reloads_at_once(self):
        cache = self.cache()
        cache.current()
        self.result = MaintenanceWindow()
        cache.refresh()
        self.assertEqual(cache.current(), MaintenanceWindow())

    def test_an_outage_keeps_the_last_window_and_waits_to_retry(self):
        cache = self.cache()
        cache.current()
        self.result = RuntimeError("down")
        self.now = 10
        with self.assertLogs("core.maintenance_mode", level="WARNING"):
            self.assertEqual(cache.current(), MaintenanceWindow(START, END))
        cache.current()
        self.assertEqual(self.loads, 2)

    def test_a_worker_that_never_read_a_window_allows_requests(self):
        self.result = RuntimeError("down")
        with self.assertLogs("core.maintenance_mode", level="WARNING"):
            self.assertEqual(self.cache().current(), MaintenanceWindow())
        self.assertEqual(MaintenanceCache(None).current(), MaintenanceWindow())


if __name__ == "__main__":
    unittest.main()
