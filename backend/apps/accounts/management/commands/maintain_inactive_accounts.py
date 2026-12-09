
from collections import Counter

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import (
    BaseCommand,
    CommandError,
)
from django.db.models import Q
from django.utils import timezone

from apps.accounts.inactivity import (
    add_calendar_months,
    process_inactive_account,
)


User = get_user_model()


class Command(BaseCommand):

    help = (
        "Avertit les comptes inactifs et permet "
        "leur suppression après expiration "
        "du délai de conservation."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
        )

        parser.add_argument(
            "--execute",
            action="store_true",
        )

        parser.add_argument(
            "--delete-inactive",
            action="store_true",
            help=(
                "Autorise la suppression définitive "
                "des comptes inactifs."
            ),
        )

    def handle(self, *args, **options):

        execute = (
            options["execute"]
            and not options["dry_run"]
        )

        allow_deletion = (
            execute
            and options["delete_inactive"]
        )

        if (
            settings.INACTIVITY_WARNING_MONTHS < 1
            or settings.INACTIVITY_DELETION_MONTHS
            <= settings.INACTIVITY_WARNING_MONTHS
            or settings.INACTIVITY_GRACE_DAYS < 30
            or settings.INACTIVITY_MAX_WARNINGS_PER_RUN < 1
        ):
            raise CommandError(
                "Configuration d'inactivité invalide."
            )

        now = timezone.now()

        # Préfiltre large. Les dates exactes seront
        # contrôlées dans le service après verrouillage.
        cutoff = add_calendar_months(
            now,
            -settings.INACTIVITY_WARNING_MONTHS,
        )

        # Marge pour les différences de fin de mois.
        from datetime import timedelta

        cutoff += timedelta(days=3)

        candidates = (
            User.objects.filter(
                is_active=True,
                is_staff=False,
                is_superuser=False,
                date_joined__lte=cutoff,
                profile__terms_accepted_at__isnull=False,
                profile__email_verified_at__isnull=False,
            )
            .filter(
                Q(last_login__isnull=True)
                | Q(last_login__lte=cutoff),
            )
            .filter(
                Q(profile__last_activity_at__isnull=True)
                | Q(profile__last_activity_at__lte=cutoff),
            )
            .order_by("pk")
        )

        candidate_ids = candidates.values_list(
            "pk",
            flat=True,
        ).iterator(chunk_size=200)

        results = Counter()

        warning_attempts = 0

        self.stdout.write(
            "Maintenance des comptes inactifs"
        )

        if not execute:
            self.stdout.write(
                self.style.WARNING(
                    "Mode simulation."
                )
            )

        if execute and not allow_deletion:
            self.stdout.write(
                "Suppression automatique désactivée."
            )

        for user_id in candidate_ids:

            result = process_inactive_account(
                user_id,
                now=now,
                execute=execute,
                allow_deletion=allow_deletion,
                allow_warning=(
                    warning_attempts
                    < settings.INACTIVITY_MAX_WARNINGS_PER_RUN
                ),
            )

            results[result] += 1

            if result in (
                "warned",
                "warning_failed",
            ):
                warning_attempts += 1

        labels = {
            "ignored": "Comptes non concernés",
            "waiting": "Comptes en période de préavis",
            "would_warn": "Avertissements à envoyer",
            "would_delete": "Suppressions possibles",
            "warned": "Avertissements envoyés",
            "warning_failed": "Échecs d'envoi",
            "warning_deferred": "Avertissements reportés",
            "deletion_disabled": "Suppressions désactivées",
            "active_games": "Suppressions reportées (parties ouvertes)",
            "deleted": "Comptes supprimés",
        }

        for key, label in labels.items():
            self.stdout.write(
                f"{label} : {results[key]}"
            )
