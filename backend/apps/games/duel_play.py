from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound

from apps.core.neo4j import read_query

from .duel_events import notify_room_after_commit
from .duel_services import room_payload
from .models import Game, GameMove, GameParticipant
from .serializers import GameParticipantSerializer
from .services import GameConflict, get_current_path


def lock_duel(user, game_id):
    # Tous les changements d'une partie doivent verrouiller
    # Game avant ses participants, toujours dans cet ordre.
    game = (
        Game.objects.select_for_update()
        .filter(pk=game_id, mode=Game.Mode.DUEL)
        .first()
    )

    if game is None:
        raise NotFound("Partie introuvable.")

    participant = (
        GameParticipant.objects.select_for_update()
        .filter(game=game, user=user)
        .first()
    )

    if participant is None:
        raise NotFound("Partie introuvable.")

    return game, participant


def expire_duel(game, now):
    # Cette fonction doit être appelée avec le verrou sur Game.
    if (
        game.status != Game.Status.RUNNING
        or game.deadline_at is None
        or now < game.deadline_at
    ):
        return False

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
    game.save(update_fields=["status", "finished_at"])

    notify_room_after_commit(game.pk)
    return True


def player_payload(game, participant, now):
    payload = room_payload(game)
    payload["game"]["finished_at"] = game.finished_at
    payload["server_now"] = now.isoformat()

    can_move = (
        game.status == Game.Status.RUNNING
        and participant.status == GameParticipant.Status.PLAYING
        and game.started_at is not None
        and game.deadline_at is not None
        and game.started_at <= now < game.deadline_at
    )

    last_position = (
        participant.moves.order_by("-position")
        .values_list("position", flat=True)
        .first()
    ) or 0

    # Ces informations privées sont uniquement renvoyées par HTTP
    # au joueur qui les demande, jamais au groupe WebSocket.
    payload["participant"] = GameParticipantSerializer(participant).data
    payload["navigation"] = {
        "path": get_current_path(game, participant),
        "last_action_position": last_position,
        "next_position": last_position + 1 if can_move else None,
        "can_move": can_move,
    }

    payload["starts_in_ms"] = 0
    payload["remaining_ms"] = 0

    if game.status == Game.Status.RUNNING:
        payload["starts_in_ms"] = max(
            0,
            int((game.started_at - now).total_seconds() * 1000),
        )
        payload["remaining_ms"] = max(
            0,
            int(
                (
                    game.deadline_at - max(now, game.started_at)
                ).total_seconds() * 1000
            ),
        )

    return payload


def action_response(
    game,
    participant,
    now,
    *,
    move=None,
    created=False,
    error=None,
):
    payload = player_payload(game, participant, now)
    payload["created"] = created
    payload["move"] = (
        {
            "request_id": str(move.request_id),
            "position": move.position,
            "source_page_id": move.source_page_id,
            "target_page_id": move.target_page_id,
            "target_page_title": move.target_page_title,
            "kind": move.kind,
            "back_to_position": move.back_to_position,
        }
        if move is not None
        else None
    )

    if error is not None:
        payload["detail"] = error
        return payload, 409

    return payload, 201 if created else 200


@transaction.atomic
def get_duel_state(*, user, game_id):
    game, participant = lock_duel(user, game_id)
    now = timezone.now()

    if expire_duel(game, now):
        participant.refresh_from_db()

    return player_payload(game, participant, now)


@transaction.atomic
def move_duel(
    *,
    user,
    game_id,
    request_id,
    position,
    source_page_id,
    target_page_id,
    kind="link",
    back_to_position=None,
):
    game, participant = lock_duel(user, game_id)

    previous = participant.moves.filter(
        request_id=request_id,
    ).first()

    if previous is not None:
        if (
            previous.position != position
            or previous.source_page_id != source_page_id
            or previous.target_page_id != target_page_id
            or previous.kind != kind
            or previous.back_to_position != back_to_position
        ):
            raise GameConflict(
                "Cet identifiant de requête appartient à une autre action."
            )

        now = timezone.now()
        if expire_duel(game, now):
            participant.refresh_from_db()

        return action_response(
            game, participant, now, move=previous,
        )

    now = timezone.now()

    if expire_duel(game, now):
        participant.refresh_from_db()

    if (
        game.status != Game.Status.RUNNING
        or participant.status != GameParticipant.Status.PLAYING
    ):
        # Retour normal pour conserver une éventuelle expiration.
        return action_response(
            game, participant, now,
            error="La partie n'est pas en cours ou est terminée.",
        )

    if now < game.started_at:
        return action_response(
            game, participant, now,
            error="Le départ n'a pas encore eu lieu.",
        )

    last_position = (
        participant.moves.order_by("-position")
        .values_list("position", flat=True)
        .first()
    ) or 0

    if (
        position != last_position + 1
        or source_page_id != participant.current_page_id
    ):
        return action_response(
            game, participant, now,
            error="Le parcours a changé. Rechargez l'état de la partie.",
        )

    target_title = None
    error = None

    if source_page_id == target_page_id:
        error = "La destination doit être différente de la page actuelle."

    elif kind == GameMove.Kind.BACK:
        if not game.rules_snapshot.get("allow_backtracking", False):
            error = "Les retours ne sont pas autorisés."
        else:
            path = get_current_path(game, participant)
            ancestor = next(
                (
                    step
                    for step in path[:-1]
                    if step["position"] == back_to_position
                    and step["page_id"] == target_page_id
                ),
                None,
            )

            if ancestor is None:
                error = "Cette étape n'appartient pas aux ancêtres du parcours."
            else:
                target_title = ancestor["title"]

    elif kind == GameMove.Kind.LINK:
        if back_to_position is not None:
            error = "Une nouvelle visite ne peut pas indiquer une étape de retour."
        else:
            rows = read_query(
                """
                MATCH (source:Page {page_id: $source_id})
                      -[:LINKS_TO]->
                      (target:Page {page_id: $target_id})
                RETURN target.title AS title
                LIMIT 1
                """,
                {
                    "source_id": source_page_id,
                    "target_id": target_page_id,
                },
            )

            if rows:
                target_title = rows[0]["title"]
            else:
                error = "Aucun lien sortant ne relie ces deux pages."

    else:
        error = "Type d'action invalide."

    # Le temps continue pendant la vérification Neo4j.
    now = timezone.now()

    if expire_duel(game, now):
        participant.refresh_from_db()
        return action_response(
            game, participant, now,
            error="Le temps est écoulé.",
        )

    if error is not None:
        return action_response(
            game, participant, now, error=error,
        )

    move = GameMove.objects.create(
        participant=participant,
        request_id=request_id,
        position=position,
        source_page_id=source_page_id,
        target_page_id=target_page_id,
        target_page_title=target_title,
        kind=kind,
        back_to_position=back_to_position,
    )

    participant.current_page_id = target_page_id
    participant.current_page_title = target_title

    if kind == GameMove.Kind.LINK:
        participant.move_count += 1

    if target_page_id == game.rules_snapshot["target_page_id"]:
        duration = now - game.started_at

        participant.status = GameParticipant.Status.SUCCEEDED
        participant.elapsed_ms = (
            (duration.days * 86400 + duration.seconds) * 1000
            + duration.microseconds // 1000
        )
        participant.finished_at = now

        GameParticipant.objects.filter(
            game=game,
            status=GameParticipant.Status.PLAYING,
        ).exclude(pk=participant.pk).update(
            status=GameParticipant.Status.LOST,
            finished_at=now,
            elapsed_ms=None,
        )

        game.status = Game.Status.FINISHED
        game.finished_at = now
        game.save(update_fields=["status", "finished_at"])

        notify_room_after_commit(game.pk)

    participant.save(
        update_fields=[
            "current_page_id",
            "current_page_title",
            "move_count",
            "status",
            "elapsed_ms",
            "finished_at",
        ],
    )

    return action_response(
        game, participant, now, move=move, created=True,
    )

@transaction.atomic
def abandon_duel(*, user, game_id):
    game, participant = lock_duel(user, game_id)
    now = timezone.now()

    # Le temps écoulé reste prioritaire sur un abandon tardif.
    if expire_duel(game, now):
        participant.refresh_from_db()

    # Un réessai ne remplace jamais un résultat déjà enregistré.
    if game.status in (
        Game.Status.FINISHED,
        Game.Status.CANCELLED,
    ):
        return player_payload(game, participant, now)

    before_start = (
        game.status == Game.Status.WAITING
        or (
            game.status == Game.Status.RUNNING
            and now < game.started_at
        )
    )

    if before_start:
        game.status = Game.Status.CANCELLED
        game.finished_at = now
        game.save(update_fields=["status", "finished_at"])

        participant.status = GameParticipant.Status.ABANDONED
        participant.is_ready = False
        participant.finished_at = now
        participant.elapsed_ms = None
        participant.save(
            update_fields=[
                "status",
                "is_ready",
                "finished_at",
                "elapsed_ms",
            ],
        )

        # L'autre joueur n'a ni perdu ni abandonné.
        # Le statut CANCELLED de la partie indique l'annulation.
        GameParticipant.objects.filter(game=game).exclude(
            pk=participant.pk,
        ).update(
            status=GameParticipant.Status.WAITING,
            is_ready=False,
            finished_at=now,
            elapsed_ms=None,
        )

    else:
        opponent = (
            GameParticipant.objects.select_for_update()
            .filter(
                game=game,
                status=GameParticipant.Status.PLAYING,
            )
            .exclude(pk=participant.pk)
            .first()
        )

        if (
            game.status != Game.Status.RUNNING
            or participant.status != GameParticipant.Status.PLAYING
            or opponent is None
        ):
            raise GameConflict(
                "L'état de cette partie ne permet pas cet abandon."
            )

        participant.status = GameParticipant.Status.ABANDONED
        participant.finished_at = now
        participant.elapsed_ms = None
        participant.save(
            update_fields=["status", "finished_at", "elapsed_ms"],
        )

        opponent.status = GameParticipant.Status.WON_BY_FORFEIT
        opponent.finished_at = now
        opponent.elapsed_ms = None
        opponent.save(
            update_fields=["status", "finished_at", "elapsed_ms"],
        )

        game.status = Game.Status.FINISHED
        game.finished_at = now
        game.save(update_fields=["status", "finished_at"])

    notify_room_after_commit(game.pk)
    return player_payload(game, participant, now)