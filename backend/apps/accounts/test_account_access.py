
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import (
    HASH_SESSION_KEY,
    SESSION_KEY,
    get_user_model,
)

from django.contrib.auth.hashers import (
    PBKDF2PasswordHasher,
)

from django.core.cache import cache
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APIClient

from .account_access import (
    lock_account,
    lock_active_actor,
    lock_session_account,
    mark_account_activity,
    password_matches,
    session_matches,
)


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
            "LOCATION": "account-access-tests",
        },
    },
)
class AccountAccessTests(TestCase):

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

    def make_request(self):

        return SimpleNamespace(
            user=self.user,
            session={
                SESSION_KEY: str(self.user.pk),
                HASH_SESSION_KEY: (
                    self.user.get_session_auth_hash()
                ),
            },
        )

    def test_valid_session_matches(self):

        request = self.make_request()

        self.assertTrue(
            session_matches(
                request,
                self.user,
            )
        )

    def test_missing_session_hash_rejected(self):

        request = self.make_request()

        request.session.pop(
            HASH_SESSION_KEY,
        )

        self.assertFalse(
            session_matches(
                request,
                self.user,
            )
        )

    def test_other_account_session_rejected(self):

        request = self.make_request()

        request.session[SESSION_KEY] = str(
            self.user.pk + 100,
        )

        self.assertFalse(
            session_matches(
                request,
                self.user,
            )
        )

    def test_disabled_account_session_rejected(self):

        request = self.make_request()

        self.user.is_active = False

        self.assertFalse(
            session_matches(
                request,
                self.user,
            )
        )

    def test_password_change_invalidates_old_hash(self):

        request = self.make_request()

        self.user.set_password(
            "New-secure-password-2027!",
        )

        self.user.save(update_fields=[
            "password",
        ])

        self.assertFalse(
            session_matches(
                request,
                self.user,
            )
        )

    def test_locked_account_rejects_stale_session(self):

        request = self.make_request()

        updated_user = User.objects.get(
            pk=self.user.pk,
        )

        updated_user.set_password(
            "New-secure-password-2027!",
        )

        updated_user.save(update_fields=[
            "password",
        ])

        # L'objet request.user contient encore
        # l'ancien hash du mot de passe.

        self.assertTrue(
            session_matches(
                request,
                request.user,
            )
        )

        with transaction.atomic():

            with self.assertRaises(PermissionDenied):

                lock_session_account(request)

    def test_locked_account_rejects_deleted_user(self):

        request = self.make_request()

        User.objects.filter(
            pk=self.user.pk,
        ).delete()

        with transaction.atomic():

            with self.assertRaises(PermissionDenied):

                lock_session_account(request)

    def test_staff_account_protected(self):

        self.user.is_staff = True

        self.user.save(update_fields=[
            "is_staff",
        ])

        request = self.make_request()

        with transaction.atomic():

            with self.assertRaises(PermissionDenied):

                lock_session_account(request)

    def test_protected_account_can_be_explicitly_allowed(
        self,
    ):

        self.user.is_staff = True

        self.user.save(update_fields=[
            "is_staff",
        ])

        request = self.make_request()

        with transaction.atomic():

            user, profile = lock_session_account(
                request,
                allow_protected=True,
            )

        self.assertEqual(
            user.pk,
            self.user.pk,
        )

        self.assertTrue(
            user.is_staff,
        )

    def test_unverified_account_rejected(self):

        profile = self.user.profile

        profile.email_verified_at = None
        profile.save()

        request = self.make_request()

        with transaction.atomic():

            with self.assertRaises(PermissionDenied):

                lock_session_account(request)

    def test_password_check_has_no_side_effect(self):

        hasher = PBKDF2PasswordHasher()

        old_hash = hasher.encode(
            self.password,
            hasher.salt(),
            iterations=1000,
        )

        self.user.password = old_hash

        self.user.save(update_fields=[
            "password",
        ])

        self.assertTrue(
            password_matches(
                self.user,
                self.password,
            )
        )

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.password,
            old_hash,
        )

    def test_incorrect_password_rejected(self):

        self.assertFalse(
            password_matches(
                self.user,
                "incorrect",
            )
        )

    def test_activity_clears_previous_warning(self):

        profile = self.user.profile

        profile.last_activity_at = (
            timezone.now()
            - timedelta(days=400)
        )

        profile.inactivity_warning_sent_at = (
            timezone.now()
            - timedelta(days=40)
        )

        profile.save()

        with transaction.atomic():

            _, profile = lock_account(
                self.user.pk,
            )

            mark_account_activity(profile)

        profile.refresh_from_db()

        self.assertIsNone(
            profile.inactivity_warning_sent_at,
        )

        self.assertGreater(
            profile.last_activity_at,
            timezone.now() - timedelta(seconds=5),
        )

    def test_login_checks_password_only_once(self):

        original_check = User.check_password

        with patch.object(
            User,
            "check_password",
            autospec=True,
            side_effect=original_check,
        ) as check:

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
            200,
            response.data,
        )

        self.assertEqual(
            check.call_count,
            1,
        )

    def test_login_upgrades_legacy_password_hash(self):

        hasher = PBKDF2PasswordHasher()

        old_hash = hasher.encode(
            self.password,
            hasher.salt(),
            iterations=1000,
        )

        self.user.password = old_hash

        self.user.save(update_fields=[
            "password",
        ])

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
            200,
            response.data,
        )

        self.user.refresh_from_db()

        self.assertNotEqual(
            self.user.password,
            old_hash,
        )

        self.assertTrue(
            self.client.get(
                "/api/auth/me/",
            ).data["authenticated"]
        )

    def test_profile_uses_locked_user_instance(self):

        with transaction.atomic():

            user, profile = lock_account(
                self.user.pk,
            )

        self.assertIs(
            profile.user,
            user,
        )


    def test_active_actor_can_write(self):
        with transaction.atomic():
            user, profile = lock_active_actor(self.user)

        self.assertEqual(user.pk, self.user.pk)
        self.assertEqual(profile.user_id, self.user.pk)

    def test_deleted_actor_cannot_write(self):
        User.objects.filter(pk=self.user.pk).delete()

        with transaction.atomic():
            with self.assertRaises(PermissionDenied):
                lock_active_actor(self.user)

    def test_disabled_actor_cannot_write(self):
        User.objects.filter(
            pk=self.user.pk,
        ).update(is_active=False)

        with transaction.atomic():
            with self.assertRaises(PermissionDenied):
                lock_active_actor(self.user)

    def test_actor_with_stale_password_cannot_write(self):
        current = User.objects.get(pk=self.user.pk)

        current.set_password("New-secure-password-2027!")
        current.save(update_fields=["password"])

        with transaction.atomic():
            with self.assertRaises(PermissionDenied):
                lock_active_actor(self.user)
