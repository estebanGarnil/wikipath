
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from rest_framework.test import APIClient

from .security import (
    SecurityUnavailable,
    allow_login_attempt,
    consume_limit_strict,
    reserve_cooldown,
)


User = get_user_model()


@override_settings(
    LOGIN_ATTEMPT_LIMIT=30,
    LOGIN_ATTEMPT_PER_IP_LIMIT=5,
    LOGIN_ATTEMPT_WINDOW=900,
    TRUST_PROXY_CLIENT_IP=False,

    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem."
                "LocMemCache"
            ),
            "LOCATION": "account-rate-limit-tests",
        },
    },
)
class AccountRateLimitTests(TestCase):

    def setUp(self):

        cache.clear()
        self.addCleanup(cache.clear)

        clock = patch(
            "apps.accounts.security.time.time",
            return_value=1800000001,
        )

        clock.start()
        self.addCleanup(clock.stop)

        self.user = User.objects.create_user(
            username="explorer",
            email="explorer@example.com",
            password="Secure-password-2026!",
        )

        profile = self.user.profile

        profile.email_verified_at = timezone.now()
        profile.email_verified_for = self.user.email

        profile.save()

        self.client = APIClient()

    def login(
        self,
        *,
        identifier="explorer",
        password="incorrect",
        ip="192.0.2.10",
    ):
        return self.client.post(
            "/api/auth/login/",
            {
                "identifier": identifier,
                "password": password,
            },
            format="json",
            REMOTE_ADDR=ip,
        )

    def test_strict_limit(self):

        for _ in range(3):
            self.assertTrue(
                consume_limit_strict(
                    "test",
                    "example",
                    3,
                    60,
                )
            )

        self.assertFalse(
            consume_limit_strict(
                "test",
                "example",
                3,
                60,
            )
        )

    def test_cache_failure_is_distinguished(self):

        with patch.object(
            cache,
            "add",
            side_effect=ConnectionError,
        ):
            with self.assertRaises(
                SecurityUnavailable
            ):
                consume_limit_strict(
                    "test",
                    "example",
                    3,
                    60,
                )

    def test_account_ip_limit(self):

        for _ in range(5):

            response = self.login()

            self.assertEqual(
                response.status_code,
                400,
                response.data,
            )

        response = self.login()

        self.assertEqual(
            response.status_code,
            429,
        )

        self.assertIn(
            "Retry-After",
            response,
        )

    def test_other_ip_remains_available(self):

        for _ in range(5):
            self.login()

        blocked = self.login()

        self.assertEqual(
            blocked.status_code,
            429,
        )

        response = self.login(
            ip="192.0.2.20",
            password="Secure-password-2026!",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

    def test_same_account_email_and_username(self):

        for _ in range(5):
            self.login()

        response = self.login(
            identifier="EXPLORER@example.com",
        )

        self.assertEqual(
            response.status_code,
            429,
        )

    def test_blocked_ip_does_not_consume_global_limit(
        self,
    ):

        identity = f"user:{self.user.pk}"

        for _ in range(5):
            self.assertTrue(
                allow_login_attempt(
                    identity,
                    "192.0.2.10",
                )
            )

        for _ in range(40):
            self.assertFalse(
                allow_login_attempt(
                    identity,
                    "192.0.2.10",
                )
            )

        self.assertTrue(
            allow_login_attempt(
                identity,
                "192.0.2.20",
            )
        )

    def test_distributed_global_limit(self):

        identity = f"user:{self.user.pk}"

        for index in range(1, 31):
            self.assertTrue(
                allow_login_attempt(
                    identity,
                    f"192.0.2.{index}",
                )
            )

        self.assertFalse(
            allow_login_attempt(
                identity,
                "192.0.2.31",
            )
        )

    def test_accounts_have_independent_limits(self):

        for _ in range(5):
            allow_login_attempt(
                "user:1",
                "192.0.2.10",
            )

        self.assertFalse(
            allow_login_attempt(
                "user:1",
                "192.0.2.10",
            )
        )

        self.assertTrue(
            allow_login_attempt(
                "user:2",
                "192.0.2.10",
            )
        )

    def test_network_throttle(self):

        for index in range(15):

            response = self.login(
                identifier=f"unknown-{index}",
            )

            self.assertEqual(
                response.status_code,
                400,
            )

        response = self.login(
            identifier="another-unknown-user",
        )

        self.assertEqual(
            response.status_code,
            429,
        )

    def test_login_cache_failure_returns_503(self):

        with patch.object(
            cache,
            "add",
            side_effect=ConnectionError,
        ):
            response = self.login()

        self.assertEqual(
            response.status_code,
            503,
        )

    def test_register_cache_failure_returns_503(self):

        with patch.object(
            cache,
            "add",
            side_effect=ConnectionError,
        ):
            response = self.client.post(
                "/api/auth/register/",
                {},
                format="json",
            )

        self.assertEqual(
            response.status_code,
            503,
        )

        self.assertEqual(
            User.objects.count(),
            1,
        )

    def test_cooldown_prevents_duplicate_request(self):

        self.assertTrue(
            reserve_cooldown(
                "test-cooldown",
                timeout=60,
            )
        )

        self.assertFalse(
            reserve_cooldown(
                "test-cooldown",
                timeout=60,
            )
        )

    def test_cooldown_cache_failure(self):

        with patch.object(
            cache,
            "add",
            side_effect=ConnectionError,
        ):
            with self.assertRaises(
                SecurityUnavailable
            ):
                reserve_cooldown(
                    "test-cooldown",
                    timeout=60,
                )
