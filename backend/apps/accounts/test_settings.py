
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.core import mail, signing
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from rest_framework.test import APIClient

from .email_change import (
    decode_email_change_token,
    make_email_change_token,
)


User = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_CHANGE_TIMEOUT=1800,
    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "account-settings-tests",
        },
    },
)
class AccountSettingsTests(TestCase):

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        self.password = "Secure-example-2026!"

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
        self.client.force_login(self.user)

    def change_username(self, username, password=None):
        return self.client.post(
            "/api/auth/settings/username/",
            {
                "username": username,
                "current_password": (
                    self.password
                    if password is None
                    else password
                ),
            },
            format="json",
        )

    def request_email_change(self, email):

        with self.captureOnCommitCallbacks(execute=True):

            response = self.client.post(
                "/api/auth/settings/email/",
                {
                    "email": email,
                    "current_password": self.password,
                },
                format="json",
            )

        return response
    
    def make_token(self, email="new@example.com"):
        self.user.refresh_from_db()

        return make_email_change_token(
            self.user,
            self.user.profile,
            email,
        )

    def confirm_email(self, token, password=None):
        return self.client.post(
            "/api/auth/settings/email/confirm/",
            {
                "token": token,
                "current_password": (
                    self.password
                    if password is None
                    else password
                ),
            },
            format="json",
        )

    def test_account_settings(self):
        response = self.client.get(
            "/api/auth/settings/",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["username"],
            self.user.username,
        )

        self.assertEqual(
            response.data["email"],
            self.user.email,
        )

        self.assertTrue(
            response.data["email_verified"]
        )

        self.assertNotIn(
            "password",
            response.data,
        )

    def test_anonymous_settings_rejected(self):
        client = APIClient()

        response = client.get(
            "/api/auth/settings/",
        )

        self.assertIn(
            response.status_code,
            (401, 403),
        )

    def test_settings_only_returns_current_user(self):
        other = User.objects.create_user(
            username="other",
            email="other@example.com",
        )

        response = self.client.get(
            f"/api/auth/settings/?user_id={other.pk}",
        )

        self.assertEqual(
            response.data["id"],
            self.user.pk,
        )

    def test_username_change(self):
        response = self.change_username(
            "new-explorer",
        )

        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.username,
            "new-explorer",
        )

        response = self.client.get("/api/auth/me/")

        self.assertTrue(
            response.data["authenticated"]
        )

    def test_username_wrong_password(self):
        response = self.change_username(
            "new-explorer",
            password="incorrect",
        )

        self.assertEqual(response.status_code, 400)

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.username,
            "explorer",
        )

    def test_username_with_at_rejected(self):
        response = self.change_username(
            "test@example.com",
        )

        self.assertEqual(response.status_code, 400)

    def test_username_invalid_characters_rejected(self):
        response = self.change_username(
            "invalid username",
        )

        self.assertEqual(response.status_code, 400)

    def test_duplicate_username_rejected(self):
        User.objects.create_user(
            username="taken",
            email="taken@example.com",
        )

        response = self.change_username("taken")

        self.assertEqual(response.status_code, 400)

    def test_email_request_preserves_old_email(self):
        response = self.request_email_change(
            "new@example.com",
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            mail.outbox[0].to,
            ["new@example.com"],
        )

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.email,
            "explorer@example.com",
        )

        self.assertTrue(
            self.user.profile.email_is_verified
        )

    def test_email_request_contains_valid_token(self):
        self.request_email_change(
            "new@example.com",
        )

        url = next(
            line.strip()
            for line in mail.outbox[0].body.splitlines()
            if "/#/confirmation-adresse-email?" in line
        )

        fragment = urlsplit(url).fragment
        route, query = fragment.split("?", 1)

        self.assertEqual(
            route,
            "/confirmation-adresse-email",
        )

        token = parse_qs(query)["token"][0]

        payload = decode_email_change_token(token)

        self.assertEqual(
            payload["email"],
            "new@example.com",
        )

        self.assertEqual(
            payload["uid"],
            self.user.pk,
        )

    def test_email_confirmation(self):
        token = self.make_token()

        with self.captureOnCommitCallbacks(execute=True):
            response = self.confirm_email(token)

        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.email,
            "new@example.com",
        )

        self.assertTrue(
            self.user.profile.email_is_verified
        )

        self.assertEqual(
            self.user.profile.email_verified_for,
            "new@example.com",
        )

        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            mail.outbox[0].to,
            ["explorer@example.com"],
        )

    def test_email_token_cannot_be_reused(self):
        token = self.make_token()

        response = self.confirm_email(token)
        self.assertEqual(response.status_code, 200)

        response = self.confirm_email(token)
        self.assertEqual(response.status_code, 400)

    def test_email_confirmation_wrong_password(self):
        response = self.confirm_email(
            self.make_token(),
            password="incorrect",
        )

        self.assertEqual(response.status_code, 400)

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.email,
            "explorer@example.com",
        )

    def test_email_confirmation_requires_session(self):
        token = self.make_token()

        client = APIClient()

        response = client.post(
            "/api/auth/settings/email/confirm/",
            {
                "token": token,
                "current_password": self.password,
            },
            format="json",
        )

        self.assertIn(response.status_code, (401, 403))

    def test_other_account_cannot_use_token(self):
        token = self.make_token()

        other = User.objects.create_user(
            username="other",
            email="other@example.com",
            password=self.password,
        )

        self.client.force_login(other)

        response = self.confirm_email(token)

        self.assertEqual(response.status_code, 400)

    def test_email_already_taken(self):
        User.objects.create_user(
            username="other",
            email="new@example.com",
        )

        response = self.request_email_change(
            "new@example.com",
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 0)

    def test_email_taken_before_confirmation(self):
        token = self.make_token()

        User.objects.create_user(
            username="other",
            email="NEW@example.com",
        )

        response = self.confirm_email(token)

        self.assertEqual(response.status_code, 400)

    def test_expired_email_change_token(self):
        from unittest.mock import patch

        with patch(
            "django.core.signing.time.time",
            return_value=1800000000,
        ):
            token = self.make_token()

        with patch(
            "django.core.signing.time.time",
            return_value=1800001801,
        ):
            with self.assertRaises(
                signing.SignatureExpired
            ):
                decode_email_change_token(token)

    def test_username_change_requires_csrf(self):
        client = APIClient(
            enforce_csrf_checks=True,
        )

        client.force_login(self.user)

        response = client.post(
            "/api/auth/settings/username/",
            {
                "username": "new-explorer",
                "current_password": self.password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)
