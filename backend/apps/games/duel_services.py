import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound

from .models import Challenge, Game, GameParticipant
from .services import GameConflict
from .duel_events import notify_room_after_commit
from apps.accounts.account_access import (
    lock_active_actor,
)

def route_revealed(game):
    return game.started_at is not None and game.status != Game.Status.WAITING


def room_payload(game):
    """À appeler pendant que la ligne Game est verrouillée."""
    participants = game.participants.select_related("user").order_by("joined_at", "pk")
    revealed = route_revealed(game)
    return {
        "game": {
            "id": str(game.pk),
            "challenge_id": str(game.challenge_id) if revealed else None,
            "host_user_id": game.created_by_id,
            "mode": game.mode,
            "status": game.status,
            "invite_code": game.invite_code,
            "rules_snapshot": game.rules_snapshot if revealed else {},
            "started_at": game.started_at,
            "deadline_at": game.deadline_at,
        },
        "participants": [
            {
                "user_id": participant.user_id,
                "username": participant.user.get_username(),
                "is_host": participant.user_id == game.created_by_id,
                "is_ready": participant.is_ready,
                "status": participant.status,
            }
            for participant in participants
        ],
        "server_now": timezone.now().isoformat(),
    }

def check_active_duel_limit(user):

    active_count = GameParticipant.objects.filter(
        user=user,
        game__mode=Game.Mode.DUEL,
        game__status__in=[
            Game.Status.WAITING,
            Game.Status.RUNNING,
        ],
    ).count()

    if active_count >= 3:

        raise GameConflict(
            "Vous avez déjà trois duels non terminés. "
            "Terminez ou abandonnez une partie "
            "avant de continuer."
        )


@transaction.atomic
def create_duel(*, user, game_id, challenge_id=None):

    user, _ = lock_active_actor(user)

    existing = (
        Game.objects.select_for_update()
        .filter(pk=game_id)
        .first()
    )

    if existing is not None:

        if (
            existing.mode != Game.Mode.DUEL
            or existing.created_by_id != user.pk
            or not existing.participants.filter(
                user=user
            ).exists()
        ):
            raise GameConflict()

        return room_payload(existing), False

    check_active_duel_limit(user)

    # Catalogue validé uniquement.
    candidates = Challenge.objects.filter(
        is_active=True,
        time_limit_seconds=300,
    )

    ids = list(candidates.values_list("pk", flat=True))
    if not ids:
        raise NotFound("Aucun parcours validé n'est disponible.")
    challenge = candidates.select_for_update().filter(pk=secrets.choice(ids)).first()
    if challenge is None:
        raise NotFound("Défi absent ou indisponible. Réessayez.")

    rules = {
        "schema": 1,
        "challenge_id": str(challenge.pk),
        "challenge_version": challenge.version,
        "start_page_id": challenge.start_page_id,
        "start_page_title": challenge.start_page_title,
        "target_page_id": challenge.target_page_id,
        "target_page_title": challenge.target_page_title,
        "time_limit_seconds": challenge.time_limit_seconds,
        "validation_neighbor_limit": challenge.neighbor_limit,
        "shortest_path_length": challenge.shortest_path_length,
        "semantic_version": challenge.semantic_version,
        "navigation": "outgoing_links",
        "allow_backtracking": True,
    }
    game = None
    for _ in range(5):
        try:
            with transaction.atomic():
                game = Game.objects.create(
                    id=game_id,
                    challenge=challenge,
                    created_by=user,
                    mode=Game.Mode.DUEL,
                    status=Game.Status.WAITING,
                    invite_code=secrets.token_hex(6).upper(),
                    rules_snapshot=rules,
                )
            break
        except IntegrityError:
            if Game.objects.filter(pk=game_id).exists():
                raise GameConflict("Cet identifiant de partie est déjà utilisé.")
    if game is None:
        raise GameConflict("Impossible de générer un code. Réessayez.")
    GameParticipant.objects.create(
        game=game,
        user=user,
        status=GameParticipant.Status.WAITING,
        current_page_id=challenge.start_page_id,
        current_page_title=challenge.start_page_title,
    )
    return room_payload(game), True


@transaction.atomic
def join_duel(*, user, invite_code):

    user, _ = lock_active_actor(user)

    game = (
        Game.objects.select_for_update()
        .filter(mode=Game.Mode.DUEL, invite_code=invite_code)
        .first()
    )
    if game is None:
        raise NotFound("Salon introuvable.")
    if game.participants.filter(user=user).exists():
        return room_payload(game), False
    if game.status != Game.Status.WAITING:
        raise GameConflict("Ce salon n'accepte plus de joueurs.")
    if game.participants.count() >= 2:
        raise GameConflict("Ce salon est complet.")
    check_active_duel_limit(user)
    rules = game.rules_snapshot
    GameParticipant.objects.create(
        game=game,
        user=user,
        status=GameParticipant.Status.WAITING,
        current_page_id=rules["start_page_id"],
        current_page_title=rules["start_page_title"],
    )
    notify_room_after_commit(game.pk)
    return room_payload(game), True


@transaction.atomic
def get_duel_room(*, user, game_id):
    game = Game.objects.select_for_update().filter(pk=game_id, mode=Game.Mode.DUEL).first()
    if game is None or not game.participants.filter(user=user).exists():
        raise NotFound("Salon introuvable.")
    return room_payload(game)


@transaction.atomic
def set_duel_ready(*, user, game_id, is_ready):

    user, _ = lock_active_actor(user)

    game = Game.objects.select_for_update().filter(pk=game_id, mode=Game.Mode.DUEL).first()
    if game is None:
        raise NotFound("Salon introuvable.")
    participants = list(
        GameParticipant.objects.select_for_update().filter(game=game).order_by("pk")
    )
    participant = next((item for item in participants if item.user_id == user.pk), None)
    if participant is None:
        raise NotFound("Salon introuvable.")
    if game.status == Game.Status.RUNNING:
        if is_ready and participant.is_ready:
            return room_payload(game)
        raise GameConflict(
            "Le départ est déjà programmé. "
            "Il n'est plus possible de modifier votre préparation."
        )
    if game.status != Game.Status.WAITING:
        raise GameConflict("Ce salon n'est plus en attente.")
    changed = participant.is_ready != is_ready
    if changed:
        participant.is_ready = is_ready
        participant.save(update_fields=["is_ready"])
    if len(participants) == 2 and all(item.is_ready for item in participants):
        now = timezone.now()
        game.started_at = now + timedelta(seconds=3)
        game.deadline_at = game.started_at + timedelta(seconds=game.rules_snapshot["time_limit_seconds"])
        game.status = Game.Status.RUNNING
        game.save(update_fields=["status", "started_at", "deadline_at"])
        GameParticipant.objects.filter(game=game).update(status=GameParticipant.Status.PLAYING)
        changed = True
    if changed:
        notify_room_after_commit(game.pk)
    return room_payload(game)
