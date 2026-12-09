
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.games.duel_events import notify_room_after_commit
from apps.games.models import Game, GameParticipant


class Command(BaseCommand):

    help = "Annule les salons de duel restés en attente trop longtemps."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simule les annulations.",
        )

        parser.add_argument(
            "--execute",
            action="store_true",
            help="Autorise effectivement les annulations.",
        )

    def handle(self, *args, **options):
        now = timezone.now()

        cutoff = now - timedelta(
            hours=settings.WAITING_DUEL_RETENTION_HOURS,
        )

        candidates = Game.objects.filter(
            mode=Game.Mode.DUEL,
            status=Game.Status.WAITING,
            created_at__lte=cutoff,
        )

        count = candidates.count()

        self.stdout.write(
            f"Salons de duel expirés : {count}"
        )

        if options["dry_run"] or not options["execute"]:
            self.stdout.write(
                self.style.WARNING(
                    "Mode simulation : aucune annulation."
                )
            )
            return

        cancelled = 0

        candidate_ids = (
            candidates.order_by("pk")
            .values_list("pk", flat=True)
            .iterator(chunk_size=200)
        )

        for game_id in candidate_ids:

            with transaction.atomic():

                game = (
                    Game.objects.select_for_update()
                    .filter(
                        pk=game_id,
                        mode=Game.Mode.DUEL,
                        status=Game.Status.WAITING,
                        created_at__lte=cutoff,
                    )
                    .first()
                )

                if game is None:
                    continue

                game.status = Game.Status.CANCELLED
                game.finished_at = now
                game.invite_code = None

                game.save(update_fields=[
                    "status",
                    "finished_at",
                    "invite_code",
                ])

                GameParticipant.objects.filter(
                    game=game,
                ).update(
                    status=GameParticipant.Status.WAITING,
                    is_ready=False,
                    finished_at=now,
                    elapsed_ms=None,
                )

                notify_room_after_commit(game.pk)

                cancelled += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{cancelled} salon(s) annulé(s)."
            )
        )
