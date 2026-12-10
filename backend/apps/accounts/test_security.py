
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from rest_framework.test import APIClient

from .security import (
    allow_login_attempt,
    reserve_email_slot,
    consume_limit,
)
from .throttles import get_client_ip


User = get_user_model()


@override_settings(
    LOGIN_ATTEMPT_LIMIT=3,
    LOGIN_ATTEMPT_WINDOW=900,
    AUTH_EMAIL_HOURLY_LIMIT=3,
    AUTH_EMAIL_DAILY_LIMIT=5,
    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "account-security-tests",
        },
    },
)
class AccountSecurityTests(TestCase):

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        clock = patch(
            "apps.accounts.security.time.time",
            return_value=1800000001,
        )
        clock.start()
        self.addCleanup(clock.stop)

    def test_login_limit(self):
        for _ in range(3):
            self.assertTrue(
                allow_login_attempt("user:1")
            )

        self.assertFalse(
            allow_login_attempt("user:1")
        )

    def test_accounts_have_separate_counters(self):
        for _ in range(3):
            allow_login_attempt("user:1")

        self.assertFalse(
            allow_login_attempt("user:1")
        )

        self.assertTrue(
            allow_login_attempt("user:2")
        )

    def test_hourly_email_limit(self):

        for _ in range(3):

            self.assertTrue(
                reserve_email_slot("verification")
            )

        self.assertFalse(
            reserve_email_slot("verification")
        )

    @override_settings(AUTH_EMAIL_HOURLY_LIMIT=100)
    def test_daily_email_limit(self):

        for _ in range(5):

            self.assertTrue(
                reserve_email_slot("verification")
            )

        self.assertFalse(
            reserve_email_slot("verification")
        )

    def test_cache_failure_rejects_attempt(self):
        with patch.object(
            cache,
            "add",
            side_effect=ConnectionError,
        ):
            self.assertFalse(
                consume_limit(
                    "login",
                    "user:1",
                    10,
                    900,
                )
            )

    def test_username_and_email_share_login_limit(self):
        user = User.objects.create_user(
            username="explorer",
            email="explorer@example.com",
            password="Secure-password-2026!",
        )

        profile = user.profile
        profile.email_verified_at = timezone.now()
        profile.email_verified_for = user.email
        profile.save()

        client = APIClient()

        for _ in range(3):
            response = client.post(
                "/api/auth/login/",
                {
                    "identifier": "explorer",
                    "password": "incorrect",
                },
                format="json",
            )

            self.assertEqual(response.status_code, 400)

        response = client.post(
            "/api/auth/login/",
            {
                "identifier": "EXPLORER@example.com",
                "password": "incorrect",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 429)

    @override_settings(TRUST_PROXY_CLIENT_IP=False)
    def test_untrusted_forwarded_header_ignored(self):
        from django.test import RequestFactory

        request = RequestFactory().get(
            "/",
            REMOTE_ADDR="192.0.2.10",
            HTTP_X_FORWARDED_FOR="198.51.100.10",
        )

        self.assertEqual(
            get_client_ip(request),
            "192.0.2.10",
        )

    @override_settings(TRUST_PROXY_CLIENT_IP=True)
    def test_trusted_proxy_header_used(self):
        from django.test import RequestFactory

        request = RequestFactory().get(
            "/",
            HTTP_X_FORWARDED_FOR="198.51.100.10",
        )

        self.assertEqual(
            get_client_ip(request),
            "198.51.100.10",
        )

    @override_settings(TRUST_PROXY_CLIENT_IP=True)
    def test_forwarded_ip_chain_rejected(self):
        from django.test import RequestFactory

        request = RequestFactory().get(
            "/",
            HTTP_X_FORWARDED_FOR=(
                "198.51.100.10, 192.0.2.10"
            ),
        )

        self.assertEqual(
            get_client_ip(request),
            "unknown",
        )
