
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from rest_framework.test import APIClient

from .email_change import (
    check_email_change_state,
    decode_email_change_token,
    make_email_change_token,
)


User = get_user_model()


@override_settings(
    EMAIL_BACKEND=(
        "django.core.mail.backends.locmem.EmailBackend"
    ),
    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "password-security-tests",
        },
    },
)
class PasswordSecurityTests(TestCase):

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
        self.client.force_login(self.user)

        self.other_client = APIClient()
        self.other_client.force_login(self.user)

    def change_password(self, client=None, **extra):
        client = (
            self.client if client is None else client
        )

        payload = {
            "current_password": self.password,
            "new_password": self.new_password,
            "new_password_confirm": self.new_password,
        }

        payload.update(extra)

        return client.post(
            "/api/auth/settings/password/",
            payload,
            format="json",
        )

    def revoke_sessions(self, password=None, client=None):
        client = (
            self.client if client is None else client
        )

        return client.post(
            "/api/auth/settings/sessions/revoke/",
            {
                "current_password": (
                    self.password
                    if password is None
                    else password
                ),
            },
            format="json",
        )

    def authenticated(self, client):
        response = client.get("/api/auth/me/")

        return response.data["authenticated"]

    def test_password_change_success(self):
        response = self.change_password()

        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(self.new_password)
        )

        self.assertFalse(
            self.user.check_password(self.password)
        )

    def test_current_session_preserved(self):
        self.assertTrue(
            self.authenticated(self.client)
        )

        response = self.change_password()
        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            self.authenticated(self.client)
        )

    def test_other_session_invalidated(self):
        self.assertTrue(
            self.authenticated(self.other_client)
        )

        response = self.change_password()
        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            self.authenticated(self.other_client)
        )

    def test_wrong_current_password(self):
        response = self.change_password(
            current_password="incorrect",
        )

        self.assertEqual(response.status_code, 400)

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(self.password)
        )

    def test_password_mismatch(self):
        response = self.change_password(
            new_password_confirm="Different-password!",
        )

        self.assertEqual(response.status_code, 400)

    def test_same_password_rejected(self):
        response = self.change_password(
            new_password=self.password,
            new_password_confirm=self.password,
        )

        self.assertEqual(response.status_code, 400)

    def test_weak_password_rejected(self):
        response = self.change_password(
            new_password="123",
            new_password_confirm="123",
        )

        self.assertEqual(response.status_code, 400)

    def test_password_change_requires_session(self):
        response = self.change_password(
            client=APIClient(),
        )

        self.assertIn(response.status_code, (401, 403))

    def test_password_change_requires_csrf(self):
        client = APIClient(
            enforce_csrf_checks=True,
        )

        client.force_login(self.user)

        response = self.change_password(
            client=client,
        )

        self.assertEqual(response.status_code, 403)

    def test_security_notification_sent(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.change_password()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

        self.assertEqual(
            mail.outbox[0].to,
            [self.user.email],
        )

        self.assertNotIn(
            self.new_password,
            mail.outbox[0].body,
        )

        self.assertNotIn(
            self.password,
            mail.outbox[0].body,
        )

    def test_revoke_other_sessions(self):
        self.assertTrue(
            self.authenticated(self.other_client)
        )

        response = self.revoke_sessions()

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            self.authenticated(self.other_client)
        )

        self.assertTrue(
            self.authenticated(self.client)
        )

    def test_revoke_preserves_password(self):
        original_hash = self.user.password

        response = self.revoke_sessions()
        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        self.assertNotEqual(
            self.user.password,
            original_hash,
        )

        self.assertTrue(
            self.user.check_password(self.password)
        )

    def test_revoke_wrong_password(self):
        response = self.revoke_sessions(
            password="incorrect",
        )

        self.assertEqual(response.status_code, 400)

        self.assertTrue(
            self.authenticated(self.other_client)
        )

    def test_revoke_requires_session(self):
        response = self.revoke_sessions(
            client=APIClient(),
        )

        self.assertIn(response.status_code, (401, 403))

    def test_revoke_requires_csrf(self):
        client = APIClient(
            enforce_csrf_checks=True,
        )

        client.force_login(self.user)

        response = self.revoke_sessions(
            client=client,
        )

        self.assertEqual(response.status_code, 403)

    def test_revoked_session_cannot_modify_password(self):
        response = self.revoke_sessions()
        self.assertEqual(response.status_code, 200)

        response = self.change_password(
            client=self.other_client,
        )

        self.assertIn(response.status_code, (401, 403))

    def test_password_reset_token_invalidated(self):
        token = default_token_generator.make_token(
            self.user,
        )

        response = self.change_password()
        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        self.assertFalse(
            default_token_generator.check_token(
                self.user,
                token,
            )
        )

    def test_email_change_token_invalidated(self):
        token = make_email_change_token(
            self.user,
            self.user.profile,
            "new@example.com",
        )

        response = self.change_password()
        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        payload = decode_email_change_token(token)

        self.assertFalse(
            check_email_change_state(
                self.user,
                self.user.profile,
                payload,
            )
        )

    def test_revoke_invalidates_password_reset_token(self):
        token = default_token_generator.make_token(
            self.user,
        )

        response = self.revoke_sessions()
        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        self.assertFalse(
            default_token_generator.check_token(
                self.user,
                token,
            )
        )

    def test_staff_account_protected(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])

        response = self.change_password()

        self.assertEqual(response.status_code, 403)
