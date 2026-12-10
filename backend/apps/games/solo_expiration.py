
from django.db import transaction
from django.utils import timezone

from .models import Game, GameParticipant


def expire_due_solos(*, batch_size=100):
    """
    Termine les parties solo dont le délai
    est dépassé, même si le joueur est déconnecté.
    """

    if batch_size < 1:
        raise ValueError(
            "batch_size doit être positif."
        )

    expired_count = 0

    for _ in range(batch_size):

        with transaction.atomic():

            now = timezone.now()

            game = (
                Game.objects
                .select_for_update(skip_locked=True)
                .filter(
                    mode=Game.Mode.SOLO,
                    status=Game.Status.RUNNING,
                    deadline_at__lte=now,
                )
                .order_by("deadline_at", "pk")
                .first()
            )

            if game is None:
                break

            GameParticipant.objects.filter(
                game=game,
                status=GameParticipant.Status.PLAYING,
            ).update(
                status=GameParticipant.Status.TIMED_OUT,
                finished_at=game.deadline_at,
                elapsed_ms=None,
            )

            game.status = Game.Status.FINISHED
            game.finished_at = game.deadline_at

            game.save(update_fields=[
                "status",
                "finished_at",
            ])

            expired_count += 1

    return expired_count
