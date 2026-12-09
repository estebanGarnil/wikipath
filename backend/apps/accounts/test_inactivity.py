
from datetime import datetime, timedelta, timezone as dt_timezone
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from .inactivity import (
    add_calendar_months,
    inactivity_action,
    process_inactive_account,
)


User = get_user_model()


@override_settings(
    INACTIVITY_WARNING_MONTHS=11,
    INACTIVITY_DELETION_MONTHS=12,
    INACTIVITY_GRACE_DAYS=30,
    INACTIVITY_MAX_WARNINGS_PER_RUN=10,
)
class InactivityTests(TestCase):

    def setUp(self):
        self.now = timezone.now()

    def create_account(
        self,
        *,
        months=13,
        warning_days=None,
        staff=False,
        active=True,
        verified=True,
        accepted_terms=True,
    ):
        activity = add_calendar_months(
            self.now,
            -months,
        ) - timedelta(days=1)

        user = User.objects.create_user(
            username="explorer",
            email="explorer@example.com",
            password="Secure-example-2026!",
            is_active=active,
            is_staff=staff,
        )

        user.date_joined = activity
        user.last_login = activity

        user.save(update_fields=[
            "date_joined",
            "last_login",
        ])

        profile = user.profile

        profile.last_activity_at = activity

        if accepted_terms:
            profile.terms_accepted_at = activity
            profile.terms_version = "2026-12-08"

        if verified:
            profile.email_verified_at = activity
            profile.email_verified_for = user.email

        if warning_days is not None:
            profile.inactivity_warning_sent_at = (
                self.now
                - timedelta(days=warning_days)
            )

        profile.save()

        return user

    def process(self, user, **options):
        return process_inactive_account(
            user.pk,
            now=self.now,
            **options,
        )

    def assert_user_exists(self, user_id):
        self.assertTrue(
            User.objects.filter(pk=user_id).exists()
        )

    def test_calendar_month_end(self):
        value = datetime(
            2025, 1, 31, 12, 0,
            tzinfo=dt_timezone.utc,
        )

        result = add_calendar_months(value, 1)

        self.assertEqual(result.month, 2)
        self.assertEqual(result.day, 28)

    def test_calendar_leap_year(self):
        value = datetime(
            2024, 1, 31, 12, 0,
            tzinfo=dt_timezone.utc,
        )

        result = add_calendar_months(value, 1)

        self.assertEqual(result.day, 29)

    def test_recent_account_ignored(self):
        user = self.create_account(months=3)

        self.assertEqual(
            self.process(user),
            "ignored",
        )

    def test_warning_after_eleven_months(self):
        user = self.create_account(months=11)

        self.assertEqual(
            self.process(user),
            "would_warn",
        )

    def test_old_account_requires_warning(self):
        user = self.create_account(months=24)

        self.assertEqual(
            self.process(user),
            "would_warn",
        )

        self.assert_user_exists(user.pk)

    @patch(
        "apps.accounts.inactivity.send_inactivity_warning",
        return_value=True,
    )
    def test_warning_recorded_after_success(
        self,
        send_warning,
    ):
        user = self.create_account(months=11)

        result = self.process(
            user,
            execute=True,
        )

        self.assertEqual(result, "warned")
        send_warning.assert_called_once()

        user.profile.refresh_from_db()

        self.assertIsNotNone(
            user.profile.inactivity_warning_sent_at
        )

    @patch(
        "apps.accounts.inactivity.send_inactivity_warning",
        return_value=False,
    )
    def test_failed_warning_not_recorded(
        self,
        send_warning,
    ):
        user = self.create_account(months=24)

        result = self.process(
            user,
            execute=True,
            allow_deletion=True,
        )

        self.assertEqual(
            result,
            "warning_failed",
        )

        user.profile.refresh_from_db()

        self.assertIsNone(
            user.profile.inactivity_warning_sent_at
        )

        self.assert_user_exists(user.pk)

    def test_grace_period_respected(self):
        user = self.create_account(
            months=15,
            warning_days=10,
        )

        result = self.process(
            user,
            execute=True,
            allow_deletion=True,
        )

        self.assertEqual(result, "waiting")
        self.assert_user_exists(user.pk)

    def test_twelve_months_required(self):
        user = self.create_account(
            months=11,
            warning_days=31,
        )

        result = self.process(
            user,
            execute=True,
            allow_deletion=True,
        )

        self.assertEqual(result, "waiting")
        self.assert_user_exists(user.pk)

    def test_dry_run_never_deletes(self):
        user = self.create_account(
            months=13,
            warning_days=40,
        )

        self.assertEqual(
            self.process(user),
            "would_delete",
        )

        self.assert_user_exists(user.pk)

    def test_deletion_requires_explicit_permission(self):
        user = self.create_account(
            months=13,
            warning_days=40,
        )

        result = self.process(
            user,
            execute=True,
        )

        self.assertEqual(
            result,
            "deletion_disabled",
        )

        self.assert_user_exists(user.pk)

    def test_eligible_account_deleted(self):
        user = self.create_account(
            months=13,
            warning_days=40,
        )

        user_id = user.pk

        result = self.process(
            user,
            execute=True,
            allow_deletion=True,
        )

        self.assertEqual(result, "deleted")

        self.assertFalse(
            User.objects.filter(
                pk=user_id,
            ).exists()
        )

    def test_staff_account_preserved(self):
        user = self.create_account(
            staff=True,
            warning_days=40,
        )

        self.assertEqual(
            self.process(
                user,
                execute=True,
                allow_deletion=True,
            ),
            "ignored",
        )

    def test_disabled_account_preserved(self):
        user = self.create_account(
            active=False,
            warning_days=40,
        )

        self.assertEqual(
            self.process(user),
            "ignored",
        )

    def test_unverified_account_preserved(self):
        user = self.create_account(
            verified=False,
            warning_days=40,
        )

        self.assertEqual(
            self.process(user),
            "ignored",
        )

    def test_legacy_account_preserved(self):
        user = self.create_account(
            accepted_terms=False,
            warning_days=40,
        )

        self.assertEqual(
            self.process(user),
            "ignored",
        )

    def test_recent_activity_prevents_deletion(self):
        user = self.create_account(
            warning_days=40,
        )

        profile = user.profile
        profile.last_activity_at = self.now
        profile.save()

        self.assertEqual(
            self.process(
                user,
                execute=True,
                allow_deletion=True,
            ),
            "ignored",
        )

        self.assert_user_exists(user.pk)

    def test_recent_login_prevents_deletion(self):
        user = self.create_account(
            warning_days=40,
        )

        user.last_login = self.now
        user.save(update_fields=["last_login"])

        self.assertEqual(
            self.process(user),
            "ignored",
        )

    def test_recent_email_verification_prevents_deletion(self):
        user = self.create_account(
            warning_days=40,
        )

        profile = user.profile

        profile.email_verified_at = self.now
        profile.save()

        self.assertEqual(
            self.process(user),
            "ignored",
        )

    def test_previous_warning_invalid_after_activity(self):
        user = self.create_account(
            months=13,
            warning_days=500,
        )

        self.assertEqual(
            self.process(user),
            "would_warn",
        )

    @patch(
        "apps.accounts.inactivity.send_inactivity_warning",
    )
    def test_simulation_never_sends_email(
        self,
        send_warning,
    ):
        user = self.create_account()

        self.assertEqual(
            self.process(user),
            "would_warn",
        )

        send_warning.assert_not_called()

    def test_warning_can_be_deferred(self):
        user = self.create_account()

        result = self.process(
            user,
            execute=True,
            allow_warning=False,
        )

        self.assertEqual(
            result,
            "warning_deferred",
        )

    def test_command_dry_run_overrides_execute(self):
        user = self.create_account(
            warning_days=40,
        )

        call_command(
            "maintain_inactive_accounts",
            dry_run=True,
            execute=True,
            delete_inactive=True,
            stdout=StringIO(),
        )

        self.assert_user_exists(user.pk)
