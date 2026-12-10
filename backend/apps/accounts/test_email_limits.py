
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings

from .emails import send_account_email
from .security import reserve_email_slot


@override_settings(
    AUTH_EMAIL_HOURLY_LIMIT=30,
    AUTH_EMAIL_DAILY_LIMIT=100,

    AUTH_EMAIL_CATEGORY_LIMITS={
        "verification": {
            "hourly": 10,
            "daily": 35,
        },
        "recovery": {
            "hourly": 8,
            "daily": 25,
        },
        "security": {
            "hourly": 8,
            "daily": 30,
        },
        "inactivity": {
            "hourly": 4,
            "daily": 10,
        },
    },

    EMAIL_BACKEND=(
        "django.core.mail.backends.locmem.EmailBackend"
    ),

    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem."
                "LocMemCache"
            ),
            "LOCATION": "email-limit-tests",
        },
    },
)
class EmailLimitTests(TestCase):

    def setUp(self):

        cache.clear()
        self.addCleanup(cache.clear)

        self.clock = patch(
            "apps.accounts.security.time.time",
            return_value=1800000001,
        )

        self.mock_time = self.clock.start()
        self.addCleanup(self.clock.stop)

    def send_email(self, category):

        return send_account_email(
            category=category,
            subject="Test Wikipath",
            message="Message de test.",
            from_email="contact@example.com",
            recipient_list=["explorer@example.com"],
            fail_silently=False,
        )

    def test_verification_hourly_limit(self):

        for _ in range(10):

            self.assertTrue(
                reserve_email_slot("verification")
            )

        self.assertFalse(
            reserve_email_slot("verification")
        )

    def test_recovery_hourly_limit(self):

        for _ in range(8):

            self.assertTrue(
                reserve_email_slot("recovery")
            )

        self.assertFalse(
            reserve_email_slot("recovery")
        )

    def test_security_hourly_limit(self):

        for _ in range(8):

            self.assertTrue(
                reserve_email_slot("security")
            )

        self.assertFalse(
            reserve_email_slot("security")
        )

    def test_inactivity_hourly_limit(self):

        for _ in range(4):

            self.assertTrue(
                reserve_email_slot("inactivity")
            )

        self.assertFalse(
            reserve_email_slot("inactivity")
        )

    def test_verification_does_not_block_recovery(self):

        for _ in range(10):

            reserve_email_slot("verification")

        for _ in range(20):

            self.assertFalse(
                reserve_email_slot("verification")
            )

        self.assertTrue(
            reserve_email_slot("recovery")
        )

    def test_inactivity_does_not_block_security(self):

        for _ in range(4):

            reserve_email_slot("inactivity")

        for _ in range(30):

            self.assertFalse(
                reserve_email_slot("inactivity")
            )

        self.assertTrue(
            reserve_email_slot("security")
        )

    @override_settings(AUTH_EMAIL_HOURLY_LIMIT=3)
    def test_global_hourly_limit(self):

        self.assertTrue(
            reserve_email_slot("verification")
        )

        self.assertTrue(
            reserve_email_slot("recovery")
        )

        self.assertTrue(
            reserve_email_slot("security")
        )

        self.assertFalse(
            reserve_email_slot("inactivity")
        )

    @override_settings(AUTH_EMAIL_DAILY_LIMIT=3)
    def test_global_daily_limit(self):

        self.assertTrue(
            reserve_email_slot("verification")
        )

        self.assertTrue(
            reserve_email_slot("recovery")
        )

        self.assertTrue(
            reserve_email_slot("security")
        )

        self.assertFalse(
            reserve_email_slot("inactivity")
        )

    def test_daily_category_limit(self):

        for hour in range(2):

            self.mock_time.return_value = (
                1800000001 + hour * 3600
            )

            for _ in range(4):

                self.assertTrue(
                    reserve_email_slot("inactivity")
                )

        self.mock_time.return_value = (
            1800000001 + 2 * 3600
        )

        for _ in range(2):

            self.assertTrue(
                reserve_email_slot("inactivity")
            )

        self.assertFalse(
            reserve_email_slot("inactivity")
        )

    def test_hourly_limit_resets(self):

        for _ in range(4):

            reserve_email_slot("inactivity")

        self.assertFalse(
            reserve_email_slot("inactivity")
        )

        self.mock_time.return_value += 3600

        self.assertTrue(
            reserve_email_slot("inactivity")
        )

    def test_daily_limit_resets(self):

        for hour in range(2):

            self.mock_time.return_value = (
                1800000001 + hour * 3600
            )

            for _ in range(4):

                reserve_email_slot("inactivity")

        self.mock_time.return_value = (
            1800000001 + 2 * 3600
        )

        for _ in range(2):

            reserve_email_slot("inactivity")

        self.assertFalse(
            reserve_email_slot("inactivity")
        )

        self.mock_time.return_value = (
            1800000001 + 86400
        )

        self.assertTrue(
            reserve_email_slot("inactivity")
        )

    def test_unknown_category_rejected(self):

        with self.assertRaises(ValueError):

            reserve_email_slot("unknown")

    def test_cache_failure_refuses_email(self):

        with patch.object(
            cache,
            "add",
            side_effect=ConnectionError,
        ):

            result = self.send_email("recovery")

        self.assertEqual(result, 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_email_sent_with_available_quota(self):

        result = self.send_email("verification")

        self.assertEqual(result, 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_email_not_sent_after_quota_exhausted(self):

        for _ in range(4):

            self.assertEqual(
                self.send_email("inactivity"),
                1,
            )

        self.assertEqual(
            self.send_email("inactivity"),
            0,
        )

        self.assertEqual(
            len(mail.outbox),
            4,
        )

    def test_multiple_recipients_rejected(self):

        with self.assertRaises(ValueError):

            send_account_email(
                category="verification",
                subject="Test",
                message="Test",
                from_email="contact@example.com",
                recipient_list=[
                    "first@example.com",
                    "second@example.com",
                ],
                fail_silently=False,
            )

        self.assertEqual(
            len(mail.outbox),
            0,
        )

    def test_failed_smtp_attempt_consumes_quota(self):

        with patch(
            "apps.accounts.emails.send_mail",
            side_effect=ConnectionError,
        ):

            for _ in range(4):

                with self.assertRaises(ConnectionError):

                    self.send_email("inactivity")

        self.assertEqual(
            self.send_email("inactivity"),
            0,
        )
