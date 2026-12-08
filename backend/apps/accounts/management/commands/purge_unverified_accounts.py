
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import UserProfile


User = get_user_model()


class Command(BaseCommand):

    help = (
        "Supprime les inscriptions abandonnées "
        "dont l'adresse e-mail n'a jamais été vérifiée."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Affiche le nombre de comptes concernés.",
        )

        parser.add_argument(
            "--execute",
            action="store_true",
            help="Autorise effectivement la suppression.",
        )

    def handle(self, *args, **options):
        retention = (
            settings.UNVERIFIED_ACCOUNT_RETENTION_DAYS
        )

        cutoff = timezone.now() - timedelta(
            days=retention,
        )

        candidates = User.objects.filter(
            is_active=False,
            is_staff=False,
            is_superuser=False,
            last_login__isnull=True,
            date_joined__lt=cutoff,
            profile__email_verified_at__isnull=True,
            profile__email_verified_for="",
            profile__terms_accepted_at__isnull=False,
            profile__last_activity_at__isnull=True,
        ).exclude(email="")

        count = candidates.count()

        self.stdout.write(
            f"Inscriptions abandonnées : {count}"
        )

        self.stdout.write(
            f"Durée de conservation : {retention} jours"
        )

        if options["dry_run"] or not options["execute"]:
            self.stdout.write(
                self.style.WARNING(
                    "Mode simulation : aucune suppression."
                )
            )
            return

        deleted = 0

        candidate_ids = (
            candidates.order_by("pk")
            .values_list("pk", flat=True)
            .iterator(chunk_size=200)
        )

        for user_id in candidate_ids:

            with transaction.atomic():

                # Même ordre de verrouillage que lors
                # de l'activation d'un compte.
                user = (
                    User.objects.select_for_update()
                    .filter(pk=user_id)
                    .first()
                )

                if user is None:
                    continue

                profile = (
                    UserProfile.objects.select_for_update()
                    .filter(user_id=user_id)
                    .first()
                )

                if profile is None:
                    continue

                # Revérifier les conditions après verrouillage.
                if (
                    user.is_active
                    or user.is_staff
                    or user.is_superuser
                    or user.last_login is not None
                    or user.date_joined >= cutoff
                    or not user.email
                    or profile.email_verified_at is not None
                    or profile.email_verified_for
                    or profile.terms_accepted_at is None
                    or profile.last_activity_at is not None
                ):
                    continue

                user.delete()
                deleted += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{deleted} inscription(s) supprimée(s)."
            )
        )
