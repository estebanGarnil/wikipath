from datetime import timedelta
from random import choice

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.db.models import OuterRef, Subquery
from rest_framework.exceptions import APIException, NotFound

from .models import Challenge, Game, GameMove, GameParticipant
from apps.core.neo4j import read_query
from apps.accounts.account_access import (
    lock_active_actor,
)
from django.db import IntegrityError, transaction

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
def create_solo(*, user, game_id, challenge_id=None):

    user, _ = lock_active_actor(user)

    # Une requête répétée doit retrouver la même partie
    # et ne jamais provoquer un nouveau tirage.
    existing = (
        Game.objects.select_for_update()
        .filter(pk=game_id)
        .first()
    )

    if existing is not None:
        if (
            existing.created_by_id != user.pk
            or existing.mode != Game.Mode.SOLO
            or (
                challenge_id is not None
                and existing.challenge_id != challenge_id
            )
        ):
            raise GameConflict()

        participant = (
            GameParticipant.objects.select_for_update()
            .get(game=existing, user=user)
        )

        now = timezone.now()
        expire_solo(existing, participant, now)

        return existing, participant, False, now

    # Empêcher le lancement de plusieurs parties simultanées.
    current_game = (
        Game.objects.select_for_update()
        .filter(
            created_by=user,
            mode=Game.Mode.SOLO,
            status=Game.Status.RUNNING,
        )
        .first()
    )

    if current_game is not None:
        current_participant = (
            GameParticipant.objects.select_for_update()
            .get(game=current_game, user=user)
        )

        expire_solo(
            current_game,
            current_participant,
            timezone.now(),
        )

        if current_game.status == Game.Status.RUNNING:
            raise GameConflict(
                "Une partie est déjà en cours."
            )

    # Sélection exclusivement parmi les défis actifs.
    challenges = Challenge.objects.filter(is_active=True)

    if challenge_id is not None:
        # Compatibilité avec les anciennes requêtes.
        challenge = (
            challenges.select_for_update()
            .filter(pk=challenge_id)
            .first()
        )
    else:
        challenge_ids = list(
            challenges.filter(
                time_limit_seconds=300,
            ).values_list("id", flat=True)
        )

        if not challenge_ids:
            raise NotFound(
                "Aucun parcours validé n'est disponible."
            )

        challenge = (
            challenges.select_for_update()
            .filter(pk=choice(challenge_ids))
            .first()
        )

    if challenge is None:
        raise NotFound(
            "Défi absent ou indisponible."
        )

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

    # Trois secondes de préparation avant le début du jeu.
    started_at = now + timedelta(seconds=3)

    deadline_at = started_at + timedelta(
        seconds=challenge.time_limit_seconds
    )

    try:
        with transaction.atomic():

            game = Game.objects.create(
                id=game_id,
                challenge=challenge,
                created_by=user,
                mode=Game.Mode.SOLO,
                status=Game.Status.RUNNING,
                rules_snapshot=rules,
                started_at=started_at,
                deadline_at=deadline_at,
            )

    except IntegrityError as exc:

        if Game.objects.filter(pk=game_id).exists():

            raise GameConflict(
                "Cet identifiant de partie est déjà utilisé."
            ) from exc

        raise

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

    path = get_current_path(game, participant)

    last_position = (
        participant.moves.order_by("-position")
        .values_list("position", flat=True)
        .first()
    ) or 0

    can_move = (
        game.status == Game.Status.RUNNING
        and participant.status == GameParticipant.Status.PLAYING
        and game.started_at is not None
        and now >= game.started_at
    )

    navigation = {
        "path": path,
        "last_action_position": last_position,
        "next_position": last_position + 1 if can_move else None,
        "can_move": can_move,
    }

    return game, participant, now, navigation

def get_current_path(game, participant):
    """Reconstruit la branche courante à partir des actions enregistrées."""
    rules = game.rules_snapshot

    path = [{
        "position": 0,
        "page_id": rules["start_page_id"],
        "title": rules["start_page_title"],
    }]

    moves = participant.moves.order_by("position").values(
        "position",
        "kind",
        "target_page_id",
        "target_page_title",
        "back_to_position",
    )

    for move in moves:
        if move["kind"] == GameMove.Kind.LINK:
            path.append({
                "position": move["position"],
                "page_id": move["target_page_id"],
                "title": move["target_page_title"],
            })
            continue

        ancestor_index = next(
            (
                index
                for index, step in enumerate(path)
                if step["position"] == move["back_to_position"]
            ),
            None,
        )

        if ancestor_index is None:
            raise GameConflict(
                "L'historique de cette partie est incohérent."
            )

        path = path[:ancestor_index + 1]

    return path

@transaction.atomic
def move_solo(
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
    user, _ = lock_active_actor(user)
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

    previous = participant.moves.filter(request_id=request_id).first()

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
        expire_solo(game, participant, now)
        return game, participant, previous, False, now, None

    now = timezone.now()
    expire_solo(game, participant, now)

    if (
        game.status != Game.Status.RUNNING
        or participant.status != GameParticipant.Status.PLAYING
    ):
        return (
            game, participant, None, False, now,
            "La partie est terminée.",
        )

    if game.started_at is None or now < game.started_at:
        return (
            game,
            participant,
            None,
            False,
            now,
            "La partie n'a pas encore commencé.",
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
        raise GameConflict(
            "Le parcours a déjà changé. Rechargez l'état de la partie."
        )

    target_title = None
    error = None

    if kind == GameMove.Kind.BACK:
        if not game.rules_snapshot.get("allow_backtracking", False):
            error = "Les retours ne sont pas autorisés dans cette partie."
        else:
            path = get_current_path(game, participant)

            # La dernière étape est la position actuelle :
            # seules les étapes précédentes sont des destinations valides.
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
                error = "Cette étape n'est pas un ancêtre du parcours courant."
            else:
                target_title = ancestor["title"]

    elif kind == GameMove.Kind.LINK:
        rows = read_query(
            """
            MATCH (source:Page {page_id: $source_id})
                  -[:LINKS_TO]->
                  (target:Page {page_id: $target_id})
            RETURN target.title AS title
            LIMIT 1
            """,
            {
                "source_id": participant.current_page_id,
                "target_id": target_page_id,
            },
        )

        if rows:
            target_title = rows[0]["title"]
        else:
            error = "Aucun lien sortant ne relie ces deux pages."

    else:
        error = "Type d'action invalide."

    # Le délai continue pendant les vérifications.
    now = timezone.now()
    expire_solo(game, participant, now)

    if game.status != Game.Status.RUNNING:
        return (
            game, participant, None, False, now,
            "Le temps est écoulé.",
        )

    if error is not None:
        return game, participant, None, False, now, error

    move = GameMove.objects.create(
        participant=participant,
        request_id=request_id,
        position=position,
        source_page_id=participant.current_page_id,
        target_page_id=target_page_id,
        target_page_title=target_title,
        kind=kind,
        back_to_position=back_to_position,
    )

    participant.current_page_id = target_page_id
    participant.current_page_title = target_title

    participant_fields = [
        "current_page_id",
        "current_page_title",
    ]

    # Un retour n'ajoute aucun déplacement au score.
    if kind == GameMove.Kind.LINK:
        participant.move_count += 1
        participant_fields.append("move_count")

    if target_page_id == game.rules_snapshot["target_page_id"]:
        duration = now - game.started_at
        elapsed_ms = (
            (duration.days * 86400 + duration.seconds) * 1000
            + duration.microseconds // 1000
        )

        participant.status = GameParticipant.Status.SUCCEEDED
        participant.elapsed_ms = elapsed_ms
        participant.finished_at = now

        participant_fields.extend([
            "status",
            "elapsed_ms",
            "finished_at",
        ])

        game.status = Game.Status.FINISHED
        game.finished_at = now
        game.save(update_fields=["status", "finished_at"])

    participant.save(update_fields=participant_fields)

    return game, participant, move, True, now, None

@transaction.atomic
def abandon_solo(*, user, game_id):
    user, _ = lock_active_actor(user)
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

    # Si le délai est déjà dépassé, l'expiration prend priorité.
    expire_solo(game, participant, now)

    abandoned_now = False

    if (
        game.status == Game.Status.RUNNING
        and participant.status == GameParticipant.Status.PLAYING
    ):
        participant.status = GameParticipant.Status.ABANDONED
        participant.finished_at = now
        participant.save(update_fields=["status", "finished_at"])

        game.status = Game.Status.FINISHED
        game.finished_at = now
        game.save(update_fields=["status", "finished_at"])

        abandoned_now = True

    return game, participant, abandoned_now, now

def get_solo_leaderboard(challenge):
    ordering = [
        "elapsed_ms",
        "move_count",
        "finished_at",
        "pk",
    ]

    candidates = GameParticipant.objects.filter(
        game__challenge=challenge,
        game__mode=Game.Mode.SOLO,
        game__status=Game.Status.FINISHED,
        game__rules_snapshot__challenge_version=challenge.version,
        status=GameParticipant.Status.SUCCEEDED,
        elapsed_ms__isnull=False,
        finished_at__isnull=False,
    )

    best_for_user = (
        candidates
        .filter(user_id=OuterRef("user_id"))
        .order_by(*ordering)
        .values("pk")[:1]
    )

    return (
        candidates
        .filter(pk=Subquery(best_for_user))
        .select_related("user")
        .order_by(*ordering)
    )