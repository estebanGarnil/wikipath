
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import (
    default_token_generator,
)
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from rest_framework.test import APIClient

from .security import reserve_email_slot


User = get_user_model()


@override_settings(
    EMAIL_BACKEND=(
        "django.core.mail.backends.locmem.EmailBackend"
    ),

    AUTH_EMAIL_HOURLY_LIMIT=30,
    AUTH_EMAIL_DAILY_LIMIT=100,

    AUTH_EMAIL_CATEGORY_LIMITS={
        "security": {
            "hourly": 8,
            "daily": 30,
        },
    },

    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem."
                "LocMemCache"
            ),
            "LOCATION": "reset-notification-tests",
        },
    },
)
class PasswordResetNotificationTests(TestCase):

    def setUp(self):

        cache.clear()
        self.addCleanup(cache.clear)

        self.password = "Original-password-2026!"
        self.new_password = "Updated-password-2027!"

        self.user = User.objects.create_user(
            username="explorer",
            email="explorer@example.com",
            password=self.password,
        )

        profile = self.user.profile

        profile.email_verified_at = timezone.now()
        profile.email_verified_for = self.user.email
        profile.save()

        self.client = APIClient()

        self.uid = urlsafe_base64_encode(
            force_bytes(self.user.pk),
        )

        self.token = default_token_generator.make_token(
            self.user,
        )

    def reset_password(self, **extra):

        payload = {
            "uid": self.uid,
            "token": self.token,
            "password": self.new_password,
            "password_confirm": self.new_password,
        }

        payload.update(extra)

        with self.captureOnCommitCallbacks(execute=True):

            response = self.client.post(
                "/api/auth/password-reset/confirm/",
                payload,
                format="json",
            )

        return response

    def test_reset_sends_notification(self):

        response = self.reset_password()

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.assertEqual(
            len(mail.outbox),
            1,
        )

        message = mail.outbox[0]

        self.assertEqual(
            message.to,
            [self.user.email],
        )

        self.assertIn(
            "réinitialisé",
            message.subject,
        )

        self.assertNotIn(
            self.new_password,
            message.body,
        )

    def test_invalid_token_sends_no_notification(self):

        response = self.reset_password(
            token="invalid-token",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assertEqual(
            len(mail.outbox),
            0,
        )

    def test_reused_token_sends_no_second_notification(self):

        first = self.reset_password()

        self.assertEqual(
            first.status_code,
            200,
        )

        second = self.reset_password()

        self.assertEqual(
            second.status_code,
            400,
        )

        self.assertEqual(
            len(mail.outbox),
            1,
        )

    def test_smtp_failure_does_not_cancel_reset(self):

        with patch(
            "apps.accounts.password_security.send_account_email",
            side_effect=ConnectionError,
        ):

            response = self.reset_password()

        self.assertEqual(
            response.status_code,
            200,
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(
                self.new_password,
            )
        )

    def test_exhausted_quota_does_not_cancel_reset(self):

        for _ in range(8):

            self.assertTrue(
                reserve_email_slot("security")
            )

        response = self.reset_password()

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            len(mail.outbox),
            0,
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(
                self.new_password,
            )
        )
