
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from .models import UserProfile
from unittest.mock import patch

from django.core import mail, signing
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient

from .tokens import make_verification_token


User = get_user_model()


class UserProfileTests(TestCase):

    def test_profile_created_with_user(self):
        user = User.objects.create_user(
            username="explorer",
            password="Example-password-2026!",
        )

        self.assertTrue(
            UserProfile.objects.filter(user=user).exists()
        )

    def test_email_is_not_verified_by_default(self):
        user = User.objects.create_user(
            username="explorer",
            email="explorer@example.com",
        )

        self.assertFalse(user.profile.email_is_verified)

    def test_verified_email(self):
        user = User.objects.create_user(
            username="explorer",
            email="explorer@example.com",
        )

        profile = user.profile
        profile.email_verified_at = timezone.now()
        profile.email_verified_for = "explorer@example.com"
        profile.save()

        self.assertTrue(profile.email_is_verified)

    def test_changed_email_is_not_verified(self):
        user = User.objects.create_user(
            username="explorer",
            email="explorer@example.com",
        )

        profile = user.profile
        profile.email_verified_at = timezone.now()
        profile.email_verified_for = user.email
        profile.save()

        user.email = "new@example.com"
        user.save(update_fields=["email"])

        self.assertFalse(profile.email_is_verified)

    def test_profile_deleted_with_user(self):
        user = User.objects.create_user(username="explorer")
        profile_id = user.profile.pk

        user.delete()

        self.assertFalse(
            UserProfile.objects.filter(pk=profile_id).exists()
        )

    def test_duplicate_email_rejected(self):
        User.objects.create_user(
            username="first",
            email="explorer@example.com",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    username="second",
                    email="EXPLORER@example.com",
                )

    def test_legacy_empty_emails_allowed(self):
        User.objects.create_user(username="first")
        User.objects.create_user(username="second")

        self.assertEqual(
            User.objects.filter(email="").count(),
            2,
        )


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class EmailVerificationTests(TestCase):

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        self.client = APIClient(enforce_csrf_checks=True)

        response = self.client.get("/api/auth/csrf/")

        self.client.credentials(
            HTTP_X_CSRFTOKEN=response.data["csrf_token"],
        )

        self.password = "Secure-example-2026!"

        self.registration_data = {
            "username": "explorer",
            "email": "explorer@example.com",
            "password": self.password,
            "password_confirm": self.password,
            "terms_accepted": True,
        }

    def register(self):
        return self.client.post(
            "/api/auth/register/",
            self.registration_data,
            format="json",
        )

    def verify(self, token, password=None):
        return self.client.post(
            "/api/auth/verify-email/",
            {
                "token": token,
                "password": (
                    self.password if password is None else password
                ),
            },
            format="json",
        )

    def test_registration_creates_inactive_user(self):
        response = self.register()

        self.assertEqual(response.status_code, 202)
        self.assertTrue(response.data["verification_required"])
        self.assertNotIn("email_sent", response.data)

        user = User.objects.get(username="explorer")

        self.assertFalse(user.is_active)
        self.assertTrue(user.check_password(self.password))
        self.assertFalse(user.profile.email_is_verified)
        self.assertEqual(len(mail.outbox), 1)

    def test_email_required(self):
        self.registration_data.pop("email")

        response = self.register()

        self.assertEqual(response.status_code, 400)

    def test_terms_required(self):
        self.registration_data["terms_accepted"] = False

        response = self.register()

        self.assertEqual(response.status_code, 400)

    def test_duplicate_email(self):

        first_response = self.register()

        self.assertEqual(
            first_response.status_code,
            202,
        )

        self.registration_data["username"] = "other"

        self.registration_data["email"] = (
            "EXPLORER@example.com"
        )

        second_response = self.register()

        self.assertEqual(
            second_response.status_code,
            202,
        )

        self.assertEqual(
            first_response.data,
            second_response.data,
        )

        self.assertEqual(
            User.objects.count(),
            1,
        )

        self.assertEqual(
            len(mail.outbox),
            1,
        )
    
    def test_inactive_user_cannot_login(self):

        self.register()

        response = self.client.post(
            "/api/auth/login/",
            {
                "identifier": "explorer",
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            403,
        )

        self.assertTrue(
            response.data["verification_required"],
        )

        session = self.client.get(
            "/api/auth/me/",
        )

        self.assertFalse(
            session.data["authenticated"],
        )

    def test_activation(self):
        self.register()

        user = User.objects.get(username="explorer")

        token = make_verification_token(user)
        response = self.verify(token)

        self.assertEqual(response.status_code, 200)

        user.refresh_from_db()

        self.assertTrue(user.is_active)
        self.assertTrue(user.profile.email_is_verified)

    def test_token_cannot_be_reused(self):
        self.register()

        user = User.objects.get(username="explorer")
        token = make_verification_token(user)

        self.assertEqual(self.verify(token).status_code, 200)
        self.assertEqual(self.verify(token).status_code, 400)

    def test_invalid_token(self):
        response = self.verify("invalid-token")

        self.assertEqual(response.status_code, 400)

    def test_wrong_password_cannot_activate(self):
        self.register()

        user = User.objects.get(username="explorer")

        response = self.verify(
            make_verification_token(user),
            "wrong-password",
        )

        self.assertEqual(response.status_code, 400)

        user.refresh_from_db()
        self.assertFalse(user.is_active)

    def test_expired_token(self):
        self.register()

        user = User.objects.get(username="explorer")

        with patch(
            "django.core.signing.time.time",
            return_value=1000000,
        ):
            token = make_verification_token(user)

        with patch(
            "django.core.signing.time.time",
            return_value=1100000,
        ):
            response = self.verify(token)

        self.assertEqual(response.status_code, 400)

    def test_verification_requires_post(self):
        response = self.client.get(
            "/api/auth/verify-email/",
        )

        self.assertEqual(response.status_code, 405)

    def test_registration_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)

        response = client.post(
            "/api/auth/register/",
            self.registration_data,
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_resend_unknown_email(self):
        response = self.client.post(
            "/api/auth/resend-verification/",
            {"email": "unknown@example.com"},
            format="json",
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 0)

    def test_smtp_failure_preserves_account(self):

        with patch(
            "apps.accounts.views.try_send_verification_email",
            return_value=False,
        ):

            response = self.register()

        self.assertEqual(
            response.status_code,
            202,
        )

        self.assertTrue(
            response.data["verification_required"],
        )

        self.assertNotIn(
            "email_sent",
            response.data,
        )

        self.assertTrue(
            User.objects.filter(
                username="explorer",
                is_active=False,
            ).exists()
        )

    def test_login_with_username(self):
        self.register()

        user = User.objects.get(username="explorer")
        self.verify(make_verification_token(user))

        response = self.client.post(
            "/api/auth/login/",
            {
                "identifier": "explorer",
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["authenticated"])


    def test_login_with_email(self):
        self.register()

        user = User.objects.get(username="explorer")
        self.verify(make_verification_token(user))

        response = self.client.post(
            "/api/auth/login/",
            {
                "identifier": "explorer@example.com",
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["authenticated"])


    def test_login_with_uppercase_email(self):
        self.register()

        user = User.objects.get(username="explorer")
        self.verify(make_verification_token(user))

        response = self.client.post(
            "/api/auth/login/",
            {
                "identifier": "EXPLORER@EXAMPLE.COM",
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["authenticated"])