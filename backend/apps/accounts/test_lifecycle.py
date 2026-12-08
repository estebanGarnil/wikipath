
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.http import HttpResponse
from django.test import (
    RequestFactory,
    TestCase,
    override_settings,
)
from django.urls import resolve
from django.utils import timezone

from .middleware import LastActivityMiddleware


User = get_user_model()


@override_settings(LAST_ACTIVITY_UPDATE_INTERVAL=900)
class LastActivityTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="explorer",
            email="explorer@example.com",
            password="Secure-password-2026!",
        )

        self.factory = RequestFactory()

    def run_middleware(
        self,
        path="/api/explorations/",
        method="GET",
        status=200,
        user=None,
    ):
        request = self.factory.generic(
            method,
            path,
        )

        request.user = (
            self.user if user is None else user
        )

        request.resolver_match = resolve(path)

        middleware = LastActivityMiddleware(
            lambda request: HttpResponse(status=status)
        )

        middleware(request)

        self.user.profile.refresh_from_db()

    def test_activity_initialized(self):
        self.run_middleware()

        self.assertIsNotNone(
            self.user.profile.last_activity_at
        )

    def test_recent_activity_not_updated(self):
        previous = timezone.now() - timedelta(minutes=5)

        profile = self.user.profile
        profile.last_activity_at = previous
        profile.save()

        self.run_middleware()

        self.assertEqual(
            profile.last_activity_at,
            previous,
        )

    def test_old_activity_updated(self):
        previous = timezone.now() - timedelta(minutes=30)

        profile = self.user.profile
        profile.last_activity_at = previous
        profile.save()

        self.run_middleware()

        self.assertGreater(
            profile.last_activity_at,
            previous,
        )

    def test_warning_reset_after_activity(self):
        profile = self.user.profile
        profile.inactivity_warning_sent_at = timezone.now()
        profile.last_activity_at = timezone.now()
        profile.save()

        self.run_middleware()

        self.assertIsNone(
            profile.inactivity_warning_sent_at
        )

    def test_session_check_ignored(self):
        self.run_middleware(
            path="/api/auth/me/",
        )

        self.assertIsNone(
            self.user.profile.last_activity_at
        )

    def test_failed_request_ignored(self):
        self.run_middleware(status=403)

        self.assertIsNone(
            self.user.profile.last_activity_at
        )

    def test_anonymous_activity_ignored(self):
        from django.contrib.auth.models import AnonymousUser

        self.run_middleware(
            user=AnonymousUser(),
        )

        self.assertIsNone(
            self.user.profile.last_activity_at
        )

    def test_duel_polling_ignored(self):
        self.run_middleware(
            path=(
                "/api/games/duels/"
                "12345678-1234-1234-1234-123456789abc/"
                "state/"
            ),
        )

        self.assertIsNone(
            self.user.profile.last_activity_at
        )


@override_settings(
    UNVERIFIED_ACCOUNT_RETENTION_DAYS=7,
)
class UnverifiedAccountPurgeTests(TestCase):

    def create_account(
        self,
        username,
        age_days=10,
        active=False,
        verified=False,
        staff=False,
        registered=True,
    ):
        user = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="Secure-password-2026!",
            is_active=active,
            is_staff=staff,
        )

        user.date_joined = (
            timezone.now()
            - timedelta(days=age_days)
        )

        user.save(update_fields=["date_joined"])

        profile = user.profile

        if registered:
            profile.terms_accepted_at = user.date_joined
            profile.terms_version = "2026-12-08"

        if verified:
            profile.email_verified_at = user.date_joined
            profile.email_verified_for = user.email

        profile.save()

        return user

    def purge(self, **options):
        call_command(
            "purge_unverified_accounts",
            stdout=StringIO(),
            **options,
        )

    def assert_user_exists(self, user_id):
        self.assertTrue(
            User.objects.filter(pk=user_id).exists()
        )

    def test_old_unverified_account_deleted(self):
        user = self.create_account("abandoned")
        user_id = user.pk

        self.purge(execute=True)

        self.assertFalse(
            User.objects.filter(pk=user_id).exists()
        )

    def test_recent_account_preserved(self):
        user = self.create_account(
            "recent",
            age_days=2,
        )

        self.purge(execute=True)
        self.assert_user_exists(user.pk)

    def test_active_account_preserved(self):
        user = self.create_account(
            "active",
            active=True,
        )

        self.purge(execute=True)
        self.assert_user_exists(user.pk)

    def test_verified_account_preserved(self):
        user = self.create_account(
            "verified",
            verified=True,
        )

        self.purge(execute=True)
        self.assert_user_exists(user.pk)

    def test_staff_account_preserved(self):
        user = self.create_account(
            "staff",
            staff=True,
        )

        self.purge(execute=True)
        self.assert_user_exists(user.pk)

    def test_legacy_account_preserved(self):
        user = self.create_account(
            "legacy",
            registered=False,
        )

        self.purge(execute=True)
        self.assert_user_exists(user.pk)

    def test_previously_logged_in_account_preserved(self):
        user = self.create_account("previous-login")

        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])

        self.purge(execute=True)
        self.assert_user_exists(user.pk)

    def test_account_with_activity_preserved(self):
        user = self.create_account("activity")

        profile = user.profile
        profile.last_activity_at = timezone.now()
        profile.save()

        self.purge(execute=True)
        self.assert_user_exists(user.pk)

    def test_dry_run_never_deletes(self):
        user = self.create_account("simulation")

        self.purge(dry_run=True)
        self.assert_user_exists(user.pk)

    def test_default_mode_never_deletes(self):
        user = self.create_account("default-mode")

        self.purge()
        self.assert_user_exists(user.pk)
