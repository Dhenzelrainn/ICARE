"""Per-username failed sign-in counting and temporary lockout."""

import hashlib
import threading
import time


LOCKED_MESSAGE = "Too many failed attempts. Try again later."


class LoginAttemptsUnavailable(RuntimeError):
    pass


class LoginAttempts:
    """Counts in Redis, or in this process when no Redis client is given.

    shortcut: the in-memory counters are per process and lost on restart,
    which only affects local development because production requires Redis.
    """

    def __init__(self, redis_client=None, clock=time.time):
        self._redis = redis_client
        self._clock = clock
        self._memory = {}
        self._guard = threading.Lock()

    @staticmethod
    def _keys(username):
        digest = hashlib.sha256(
            username.strip().casefold().encode("utf-8")
        ).hexdigest()
        return f"icare:login:fail:{digest}", f"icare:login:lock:{digest}"

    def _value(self, key):
        value, expires_at = self._memory.get(key, (0, 0))
        return value if expires_at > self._clock() else 0

    def is_locked(self, username):
        _, lock_key = self._keys(username)
        if self._redis is None:
            with self._guard:
                return bool(self._value(lock_key))
        try:
            return bool(self._redis.exists(lock_key))
        except Exception:
            raise LoginAttemptsUnavailable() from None

    def record_failure(self, username, max_attempts, lockout_seconds):
        """Count one rejected password and return True while locked."""
        fail_key, lock_key = self._keys(username)
        if self._redis is None:
            with self._guard:
                if self._value(lock_key):
                    return True
                expires_at = self._clock() + lockout_seconds
                count = self._value(fail_key) + 1
                if count < max_attempts:
                    self._memory[fail_key] = (count, expires_at)
                    return False
                self._memory.pop(fail_key, None)
                self._memory[lock_key] = (1, expires_at)
                return True
        try:
            if self._redis.exists(lock_key):
                return True
            pipeline = self._redis.pipeline()
            pipeline.incr(fail_key)
            pipeline.expire(fail_key, lockout_seconds)
            count = pipeline.execute()[0]
            if count < max_attempts:
                return False
            self._redis.set(lock_key, 1, ex=lockout_seconds)
            self._redis.delete(fail_key)
            return True
        except Exception:
            raise LoginAttemptsUnavailable() from None

    def clear(self, username):
        fail_key, _ = self._keys(username)
        if self._redis is None:
            with self._guard:
                self._memory.pop(fail_key, None)
            return
        try:
            self._redis.delete(fail_key)
        except Exception:
            raise LoginAttemptsUnavailable() from None
