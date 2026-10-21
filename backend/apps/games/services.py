from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound

from .models import Challenge, Game, GameParticipant


class GameConflict(APIException):
    status_code = 409
    default_detail = "Cette demande ne correspond pas à la partie existante."
    default_code = "game_conflict"


def expire_solo(game, participant, now):
    """À appeler avec les lignes verrouillées dans une transaction."""
    if (
        game.status == Game.Status.RUNNING
        and game.deadline_at is not None
        and now >= game.deadline_at
    ):
        game.status = Game.Status.FINISHED
        game.finished_at = game.deadline_at
        game.save(update_fields=["status", "finished_at"])

        if participant.status == GameParticipant.Status.PLAYING:
            participant.status = GameParticipant.Status.TIMED_OUT
            participant.finished_at = game.deadline_at
            participant.save(update_fields=["status", "finished_at"])


@transaction.atomic
def create_solo(*, user, challenge_id, game_id):
    # Sérialise les demandes de création du même utilisateur,
    # notamment deux réessais simultanés.
    user_model = get_user_model()
    user_model.objects.select_for_update().get(pk=user.pk)

    existing = Game.objects.select_for_update().filter(pk=game_id).first()

    if existing is not None:
        if (
            existing.created_by_id != user.pk
            or existing.mode != Game.Mode.SOLO
            or existing.challenge_id != challenge_id
        ):
            raise GameConflict()

        participant = (
            GameParticipant.objects.select_for_update()
            .get(game=existing, user=user)
        )

        now = timezone.now()
        expire_solo(existing, participant, now)
        return existing, participant, False, now

    challenge = (
        Challenge.objects.select_for_update()
        .filter(pk=challenge_id, is_active=True)
        .first()
    )

    if challenge is None:
        raise NotFound("Défi absent ou indisponible.")

    rules = {
        "schema": 1,
        "challenge_id": str(challenge.id),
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

    now = timezone.now()

    game = Game.objects.create(
        id=game_id,
        challenge=challenge,
        created_by=user,
        mode=Game.Mode.SOLO,
        status=Game.Status.RUNNING,
        rules_snapshot=rules,
        started_at=now,
        deadline_at=now + timedelta(seconds=challenge.time_limit_seconds),
    )

    participant = GameParticipant.objects.create(
        game=game,
        user=user,
        is_ready=True,
        status=GameParticipant.Status.PLAYING,
        current_page_id=challenge.start_page_id,
        current_page_title=challenge.start_page_title,
    )

    return game, participant, True, now


@transaction.atomic
def get_solo(*, user, game_id):
    # Une partie privée n'est consultable que par son propriétaire.
    game = (
        Game.objects.select_for_update()
        .filter(
            pk=game_id,
            created_by=user,
            mode=Game.Mode.SOLO,
        )
        .first()
    )

    if game is None:
        raise NotFound("Partie introuvable.")

    participant = (
        GameParticipant.objects.select_for_update()
        .get(game=game, user=user)
    )

    now = timezone.now()
    expire_solo(game, participant, now)

    return game, participant, now