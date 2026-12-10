
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from rest_framework.test import APIClient


User = get_user_model()


@override_settings(
    EMAIL_BACKEND=(
        "django.core.mail.backends.locmem.EmailBackend"
    ),

    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem."
                "LocMemCache"
            ),
            "LOCATION": "registration-privacy-tests",
        },
    },
)
class RegistrationPrivacyTests(TestCase):

    def setUp(self):

        cache.clear()
        self.addCleanup(cache.clear)

        self.client = APIClient()

        self.password = "Secure-example-2026!"

    def register(
        self,
        username="explorer",
        email="explorer@example.com",
        **extra,
    ):

        payload = {
            "username": username,
            "email": email,
            "password": self.password,
            "password_confirm": self.password,
            "terms_accepted": True,
        }

        payload.update(extra)

        return self.client.post(
            "/api/auth/register/",
            payload,
            format="json",
        )

    def create_existing_user(
        self,
        *,
        active=True,
    ):

        user = User.objects.create_user(
            username="existing",
            email="existing@example.com",
            password=self.password,
            is_active=active,
        )

        profile = user.profile

        profile.terms_accepted_at = timezone.now()

        if active:

            profile.email_verified_at = timezone.now()

            profile.email_verified_for = user.email

        profile.save()

        return user

    def test_existing_active_email_has_generic_response(
        self,
    ):

        self.create_existing_user()

        duplicate = self.register(
            username="candidate",
            email="existing@example.com",
        )

        new = self.register(
            username="candidate",
            email="new@example.com",
        )

        self.assertEqual(
            duplicate.status_code,
            202,
        )

        self.assertEqual(
            new.status_code,
            202,
        )

        self.assertEqual(
            duplicate.data,
            new.data,
        )

    def test_existing_pending_email_has_generic_response(
        self,
    ):

        self.create_existing_user(
            active=False,
        )

        duplicate = self.register(
            username="candidate",
            email="existing@example.com",
        )

        new = self.register(
            username="candidate",
            email="new@example.com",
        )

        self.assertEqual(
            duplicate.status_code,
            202,
        )

        self.assertEqual(
            duplicate.data,
            new.data,
        )

    def test_duplicate_email_does_not_create_account(self):

        self.create_existing_user()

        response = self.register(
            username="candidate",
            email="EXISTING@example.com",
        )

        self.assertEqual(
            response.status_code,
            202,
        )

        self.assertFalse(
            User.objects.filter(
                username="candidate",
            ).exists()
        )

        self.assertEqual(
            User.objects.count(),
            1,
        )

    def test_duplicate_email_does_not_send_message(self):

        self.create_existing_user()

        response = self.register(
            email="existing@example.com",
        )

        self.assertEqual(
            response.status_code,
            202,
        )

        self.assertEqual(
            len(mail.outbox),
            0,
        )

    def test_duplicate_email_does_not_modify_account(self):

        user = self.create_existing_user(
            active=False,
        )

        old_password = user.password

        response = self.register(
            username="candidate",
            email=user.email,
        )

        self.assertEqual(
            response.status_code,
            202,
        )

        user.refresh_from_db()

        self.assertEqual(
            user.username,
            "existing",
        )

        self.assertEqual(
            user.password,
            old_password,
        )

        self.assertFalse(
            user.is_active,
        )

    def test_smtp_failure_has_generic_response(self):

        with patch(
            "apps.accounts.views.try_send_verification_email",
            return_value=False,
        ):

            failed = self.register(
                username="first",
                email="first@example.com",
            )

        successful = self.register(
            username="second",
            email="second@example.com",
        )

        self.assertEqual(
            failed.status_code,
            202,
        )

        self.assertEqual(
            successful.status_code,
            202,
        )

        self.assertEqual(
            failed.data,
            successful.data,
        )

    def test_duplicate_username_remains_explicit(self):

        self.create_existing_user()

        response = self.register(
            username="existing",
            email="new@example.com",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assertIn(
            "username",
            response.data,
        )

    def test_invalid_password_still_rejected(self):

        response = self.register(
            password="123",
            password_confirm="123",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assertIn(
            "password",
            response.data,
        )

    def test_normalized_username_is_stored(self):

        response = self.register(
            username="Ｅｘｐｌｏｒｅｒ",
        )

        self.assertEqual(
            response.status_code,
            202,
        )

        self.assertTrue(
            User.objects.filter(
                username="Explorer",
            ).exists()
        )

    def test_normalized_duplicate_username_rejected(self):

        self.create_existing_user()

        response = self.register(
            username="ｅｘｉｓｔｉｎｇ",
            email="new@example.com",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assertIn(
            "username",
            response.data,
        )
