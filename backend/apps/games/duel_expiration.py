from django.db import transaction
from django.utils import timezone

from .duel_play import expire_duel
from .models import Game


def expire_due_duels(*, batch_size=100):
    if batch_size < 1:
        raise ValueError("batch_size doit être positif.")

    expired_count = 0

    for _ in range(batch_size):
        # Une transaction par partie : les autres salons
        # ne restent pas verrouillés pendant tout le lot.
        with transaction.atomic():
            now = timezone.now()

            game = (
                Game.objects.select_for_update(skip_locked=True)
                .filter(
                    mode=Game.Mode.DUEL,
                    status=Game.Status.RUNNING,
                    deadline_at__lte=now,
                )
                .order_by("deadline_at", "pk")
                .first()
            )

            if game is None:
                break

            if expire_duel(game, now):
                expired_count += 1

    return expired_count