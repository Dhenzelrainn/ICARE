"""The one-time maintenance window: parsing, evaluation, and worker cache."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging
import threading
import time
from zoneinfo import ZoneInfo


_LOGGER = logging.getLogger(__name__)

MANILA = ZoneInfo("Asia/Manila")
MAX_DURATION = timedelta(hours=72)


@dataclass(frozen=True)
class MaintenanceWindow:
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    def state(self, now):
        if self.starts_at is None or now >= self.ends_at:
            return "off"
        return "active" if now >= self.starts_at else "scheduled"


def parse_instant(value):
    """Return an aware UTC datetime, or raise ValueError."""
    if not isinstance(value, str):
        raise ValueError("A date and time is required.")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("The time zone is required.")
    try:
        return parsed.astimezone(timezone.utc)
    except OverflowError:
        raise ValueError("The date is out of range.") from None


def parse_window(action, starts_at, ends_at):
    """Check a requested window. Postgres judges "past" and "start now" times."""
    if action == "start_now" and starts_at is None:
        return None, parse_instant(ends_at)
    if action != "schedule":
        raise ValueError("Unsupported maintenance request.")
    starts, ends = parse_instant(starts_at), parse_instant(ends_at)
    if not timedelta(0) < ends - starts <= MAX_DURATION:
        raise ValueError("The window must end within 72 hours of its start.")
    return starts, ends


def format_manila(instant):
    local = instant.astimezone(MANILA)
    return (
        f"{local:%B} {local.day}, {local.year}, "
        f"{local.hour % 12 or 12}:{local:%M %p} (Asia/Manila)"
    )


class MaintenanceCache:
    """The last window read, reloaded at most every ttl seconds.

    A failed read keeps the last window; before any successful read that is
    "no window", so requests are allowed.
    """

    def __init__(self, load, ttl=10, clock=time.monotonic):
        self._load = load
        self._ttl = ttl
        self._clock = clock
        self._window = MaintenanceWindow()
        self._loaded_at = None
        self._lock = threading.Lock()

    def _stale(self):
        return self._load is not None and (
            self._loaded_at is None
            or self._clock() - self._loaded_at >= self._ttl
        )

    def current(self):
        if self._stale():
            # Others wait, so a new worker cannot allow requests mid-read.
            with self._lock:
                if self._stale():
                    started = self._clock()
                    try:
                        self._window = self._load()
                    except Exception:
                        _LOGGER.warning(
                            "The maintenance window could not be read"
                        )
                    self._loaded_at = started
        return self._window

    def refresh(self):
        self._loaded_at = None
