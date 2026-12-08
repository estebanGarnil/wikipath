
from datetime import datetime, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from rest_framework.test import APIClient
from urllib.parse import urlsplit, parse_qs


User = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PASSWORD_RESET_TIMEOUT=1800,
    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "password-reset-tests",
        },
    },
)
class PasswordResetTests(TestCase):

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        self.client = APIClient(enforce_csrf_checks=True)

        response = self.client.get("/api/auth/csrf/")

        self.client.credentials(
            HTTP_X_CSRFTOKEN=response.data["csrf_token"],
        )

        self.old_password = "Original-password-2026!"
        self.new_password = "Updated-password-2027!"

        self.user = User.objects.create_user(
            username="explorer",
            email="explorer@example.com",
            password=self.old_password,
        )

        profile = self.user.profile
        profile.email_verified_at = timezone.now()
        profile.email_verified_for = self.user.email
        profile.save()

    def request_reset(self, email=None):
        return self.client.post(
            "/api/auth/password-reset/",
            {
                "email": email or self.user.email,
            },
            format="json",
        )

    def confirm_reset(self, token=None, **extra):
        payload = {
            "uid": urlsafe_base64_encode(
                force_bytes(self.user.pk)
            ),
            "token": (
                token or
                default_token_generator.make_token(self.user)
            ),
            "password": self.new_password,
            "password_confirm": self.new_password,
        }

        payload.update(extra)

        return self.client.post(
            "/api/auth/password-reset/confirm/",
            payload,
            format="json",
        )

    def test_request_sends_email(self):
        response = self.request_reset()

        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            mail.outbox[0].to,
            [self.user.email],
        )

        self.assertIn(
            "/#/reinitialisation-mot-de-passe?",
            mail.outbox[0].body,
        )

    def test_unknown_email_generic_response(self):
        response = self.request_reset(
            "unknown@example.com",
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 0)

        known_response = self.request_reset()

        self.assertEqual(
            response.data,
            known_response.data,
        )

    def test_unverified_email_no_message(self):
        profile = self.user.profile
        profile.email_verified_at = None
        profile.save()

        response = self.request_reset()

        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 0)

    def test_inactive_account_no_message(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        self.request_reset()

        self.assertEqual(len(mail.outbox), 0)

    def test_staff_account_no_message(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])

        self.request_reset()

        self.assertEqual(len(mail.outbox), 0)

    def test_request_cooldown(self):
        self.request_reset()
        self.request_reset()

        self.assertEqual(len(mail.outbox), 1)

    def test_password_reset_success(self):
        response = self.confirm_reset()

        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(self.new_password)
        )

        self.assertFalse(
            self.user.check_password(self.old_password)
        )

    def test_token_cannot_be_reused(self):
        token = default_token_generator.make_token(
            self.user
        )

        self.assertEqual(
            self.confirm_reset(token).status_code,
            200,
        )

        self.assertEqual(
            self.confirm_reset(token).status_code,
            400,
        )

    def test_invalid_token(self):
        response = self.confirm_reset("invalid-token")

        self.assertEqual(response.status_code, 400)

    def test_invalid_uid(self):
        response = self.confirm_reset(uid="invalid-uid")

        self.assertEqual(response.status_code, 400)

    def test_expired_token(self):
        now = datetime.now()

        with patch.object(
            default_token_generator,
            "_now",
            return_value=now,
        ):
            token = default_token_generator.make_token(
                self.user
            )

        with patch.object(
            default_token_generator,
            "_now",
            return_value=now + timedelta(minutes=31),
        ):
            response = self.confirm_reset(token)

        self.assertEqual(response.status_code, 400)

    def test_password_mismatch(self):
        response = self.confirm_reset(
            password_confirm="Different-password!",
        )

        self.assertEqual(response.status_code, 400)

    def test_weak_password_rejected(self):
        response = self.confirm_reset(
            password="123",
            password_confirm="123",
        )

        self.assertEqual(response.status_code, 400)

    def test_request_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)

        response = client.post(
            "/api/auth/password-reset/",
            {"email": self.user.email},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_confirm_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)

        response = client.post(
            "/api/auth/password-reset/confirm/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_get_cannot_reset_password(self):
        response = self.client.get(
            "/api/auth/password-reset/confirm/",
        )

        self.assertEqual(response.status_code, 405)

    def test_previous_session_invalidated(self):
        other_client = APIClient()
        other_client.force_login(self.user)

        response = other_client.get("/api/auth/me/")
        self.assertTrue(response.data["authenticated"])

        self.assertEqual(
            self.confirm_reset().status_code,
            200,
        )

        response = other_client.get("/api/auth/me/")
        self.assertFalse(response.data["authenticated"])

    def test_unverified_account_cannot_reset(self):
        profile = self.user.profile
        profile.email_verified_at = None
        profile.save()

        response = self.confirm_reset()

        self.assertEqual(response.status_code, 400)

    def test_reset_email_contains_valid_url(self):
        self.request_reset()

        self.assertEqual(len(mail.outbox), 1)

        body = mail.outbox[0].body

        url = next(
            line.strip()
            for line in body.splitlines()
            if "/#/reinitialisation-mot-de-passe?" in line
        )

        fragment = urlsplit(url).fragment
        route, query = fragment.split("?", 1)

        params = parse_qs(query)

        self.assertEqual(
            route,
            "/reinitialisation-mot-de-passe",
        )

        self.assertEqual(
            set(params.keys()),
            {"uid", "token"},
        )

        self.assertEqual(
            params["uid"][0],
            urlsafe_base64_encode(
                force_bytes(self.user.pk)
            ),
        )

        self.assertTrue(
            default_token_generator.check_token(
                self.user,
                params["token"][0],
            )
        )