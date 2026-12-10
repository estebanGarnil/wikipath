
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from django.test import override_settings

from .activity_throttles import (
    AuthenticatedWriteThrottle,
)

from .security import SecurityUnavailable


class TestWriteThrottle(AuthenticatedWriteThrottle):

    scope = "test-write"
    rate = "3/minute"


@override_settings(
    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem."
                "LocMemCache"
            ),
            "LOCATION": "activity-throttle-tests",
        },
    },
)
class ActivityThrottleTests(SimpleTestCase):

    def setUp(self):

        cache.clear()
        self.addCleanup(cache.clear)

        clock = patch(
            "apps.accounts.security.time.time",
            return_value=1800000001,
        )

        clock.start()
        self.addCleanup(clock.stop)

    def make_request(
        self,
        user_id=1,
        method="POST",
    ):

        return SimpleNamespace(
            method=method,
            user=SimpleNamespace(
                pk=user_id,
                is_authenticated=True,
            ),
        )

    def allow(self, user_id=1, method="POST"):

        throttle = TestWriteThrottle()

        return throttle.allow_request(
            self.make_request(
                user_id=user_id,
                method=method,
            ),
            None,
        )

    def test_write_limit(self):

        for _ in range(3):
            self.assertTrue(self.allow())

        self.assertFalse(self.allow())

    def test_accounts_have_separate_limits(self):

        for _ in range(3):
            self.allow(user_id=1)

        self.assertFalse(
            self.allow(user_id=1),
        )

        self.assertTrue(
            self.allow(user_id=2),
        )

    def test_reads_do_not_consume_quota(self):

        for _ in range(20):

            self.assertTrue(
                self.allow(method="GET"),
            )

        for _ in range(3):
            self.assertTrue(self.allow())

        self.assertFalse(self.allow())

    def test_retry_after_is_available(self):

        for _ in range(3):
            self.allow()

        throttle = TestWriteThrottle()

        self.assertFalse(
            throttle.allow_request(
                self.make_request(),
                None,
            )
        )

        self.assertGreater(
            throttle.wait(),
            0,
        )

    def test_cache_failure_refuses_write(self):

        with patch.object(
            cache,
            "add",
            side_effect=ConnectionError,
        ):

            with self.assertRaises(
                SecurityUnavailable,
            ):
                self.allow()
