import unittest

from core.login_attempts import LoginAttempts, LoginAttemptsUnavailable


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


class BrokenRedis:
    def __getattr__(self, name):
        def fail(*args, **kwargs):
            raise ConnectionError("down")
        return fail


class LoginAttemptsTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.attempts = LoginAttempts(clock=self.clock)

    def fail(self, username="maria", times=1):
        results = [
            self.attempts.record_failure(username, 3, 900)
            for _ in range(times)
        ]
        return results[-1]

    def test_locks_at_threshold(self):
        self.assertFalse(self.fail(times=2))
        self.assertFalse(self.attempts.is_locked("maria"))
        self.assertTrue(self.fail())
        self.assertTrue(self.attempts.is_locked("maria"))

    def test_lock_expires_and_is_not_extended(self):
        self.fail(times=3)
        self.clock.now += 899
        self.assertTrue(self.fail())
        self.assertTrue(self.attempts.is_locked("maria"))
        self.clock.now += 1
        self.assertFalse(self.attempts.is_locked("maria"))
        self.assertFalse(self.fail())

    def test_failures_expire_without_a_new_failure(self):
        self.fail(times=2)
        self.clock.now += 900
        self.assertFalse(self.fail())

    def test_clear_resets_the_count(self):
        self.fail(times=2)
        self.attempts.clear("maria")
        self.assertFalse(self.fail(times=2))

    def test_username_is_normalized(self):
        self.fail(" Maria ", times=3)
        self.assertTrue(self.attempts.is_locked("maria"))

    def test_redis_errors_are_reported_as_unavailable(self):
        attempts = LoginAttempts(BrokenRedis())
        for call in (
            lambda: attempts.is_locked("maria"),
            lambda: attempts.record_failure("maria", 3, 900),
            lambda: attempts.clear("maria"),
        ):
            with self.assertRaises(LoginAttemptsUnavailable):
                call()


if __name__ == "__main__":
    unittest.main()
