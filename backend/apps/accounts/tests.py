
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from .models import UserProfile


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
