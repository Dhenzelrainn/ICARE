"""The editable session and sign-in limits, and the session expiry rules."""

from dataclasses import dataclass
import logging
import time


_LOGGER = logging.getLogger(__name__)

# Endpoints the browser calls on its own; they must not keep a session alive.
BACKGROUND_ENDPOINTS = frozenset({
    "announcement_unread_count_api",
    "superadmin_messages_events_api",
})

POLICY_BOUNDS = {
    "max_session_hours": (1, 24),
    "idle_timeout_minutes": (5, 60),
    "max_failed_attempts": (3, 10),
    "lockout_minutes": (5, 30),
}


@dataclass(frozen=True)
class SecurityPolicy:
    max_session_hours: int
    idle_timeout_minutes: int
    max_failed_attempts: int
    lockout_minutes: int


DEFAULT_POLICY = SecurityPolicy(24, 30, 5, 15)


class SecurityPolicyCache:
    def __init__(self, load, ttl=30, clock=time.monotonic):
        self._load = load
        self._ttl = ttl
        self._clock = clock
        self._policy = DEFAULT_POLICY
        self._loaded_at = None

    def current(self):
        now = self._clock()
        if self._load is not None and (
            self._loaded_at is None or now - self._loaded_at >= self._ttl
        ):
            # Failures also wait for the TTL, so an outage is not retried
            # on every request.
            self._loaded_at = now
            try:
                self._policy = self._load()
            except Exception:
                _LOGGER.warning("The security policy could not be read")
        return self._policy

    def refresh(self):
        self._loaded_at = None


def expiry_reason(session, policy, now):
    """Return why the session has ended, or None while it is still valid."""
    for key, limit, reason in (
        ("login_at", policy.max_session_hours * 3600, "session_expired"),
        (
            "last_active_at",
            policy.idle_timeout_minutes * 60,
            "inactivity_timeout",
        ),
    ):
        if key not in session:
            continue
        started = session[key]
        if not isinstance(started, (int, float)) or now - started >= limit:
            return reason
    return None
