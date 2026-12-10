
from django.db import transaction
from django.utils import timezone

from apps.explorations.models import (
    Exploration,
    ExplorationVisit,
    LinkTraversal,
    PageVisitCounter,
    PageVisitReceipt,
)

from apps.games.models import (
    Game,
    GameParticipant,
    GameMove,
)

from apps.games.duel_events import (
    notify_room_after_commit,
)


class ActiveGamesError(Exception):
    pass


def export_game_participations(user):
    participations = list(
        GameParticipant.objects.filter(
            user=user,
        ).order_by(
            "joined_at",
            "pk",
        ).values(
            "id",
            "game_id",
            "status",
            "is_ready",
            "current_page_id",
            "current_page_title",
            "move_count",
            "elapsed_ms",
            "joined_at",
            "finished_at",
            "game__mode",
            "game__status",
            "game__started_at",
        )
    )

    for participation in participations:

        mode = participation.pop("game__mode")
        status = participation.pop("game__status")
        started_at = participation.pop("game__started_at")

        hidden_duel = (
            mode == Game.Mode.DUEL
            and (
                status == Game.Status.WAITING
                or started_at is None
            )
        )

        if hidden_duel:
            participation["current_page_id"] = None
            participation["current_page_title"] = None

    return participations

def export_personal_data(user):
    profile = user.profile

    return {
        "schema_version": 1,
        "exported_at": timezone.now(),

        "account": {
            "id": user.pk,
            "username": user.get_username(),
            "email": user.email,
            "date_joined": user.date_joined,
            "last_login": user.last_login,
            "email_verified": profile.email_is_verified,
            "email_verified_at": profile.email_verified_at,
            "email_verified_for": profile.email_verified_for,
            "last_activity_at": profile.last_activity_at,
            "inactivity_warning_sent_at": (
                profile.inactivity_warning_sent_at
            ),
            "terms_accepted_at": profile.terms_accepted_at,
            "terms_version": profile.terms_version,
        },

        "explorations": list(
            Exploration.objects.filter(
                user=user,
            ).order_by("created_at", "pk").values(
                "id",
                "start_page_id",
                "start_page_title",
                "created_at",
                "updated_at",
            )
        ),

        "exploration_visits": list(
            ExplorationVisit.objects.filter(
                exploration__user=user,
            ).order_by(
                "exploration_id",
                "position",
            ).values(
                "id",
                "exploration_id",
                "parent_id",
                "position",
                "page_id",
                "page_title",
                "visited_at",
            )
        ),

        "link_traversals": list(
            LinkTraversal.objects.filter(
                user=user,
            ).order_by("created_at", "pk").values(
                "event_id",
                "source_page_id",
                "source_page_title",
                "target_page_id",
                "target_page_title",
                "created_at",
            )
        ),

        "page_visit_counters": list(
            PageVisitCounter.objects.filter(
                user=user,
            ).order_by("page_id").values(
                "page_id",
                "page_title",
                "visits",
            )
        ),

        "page_visit_receipts": list(
            PageVisitReceipt.objects.filter(
                user=user,
            ).order_by("received_at", "pk").values(
                "event_id",
                "page_id",
                "received_at",
            )
        ),

        "games": list(
            Game.objects.filter(
                participants__user=user,
            ).distinct().order_by(
                "created_at",
                "pk",
            ).values(
                "id",
                "mode",
                "status",
                "created_at",
                "started_at",
                "deadline_at",
                "finished_at",
            )
        ),

        "game_participations": export_game_participations(user),

        "game_moves": list(
            GameMove.objects.filter(
                participant__user=user,
            ).order_by(
                "participant_id",
                "position",
            ).values(
                "participant_id",
                "request_id",
                "position",
                "source_page_id",
                "target_page_id",
                "target_page_title",
                "back_to_position",
                "kind",
                "created_at",
            )
        ),
    }


@transaction.atomic
def delete_personal_data(user):
    """
    Supprime les données personnelles d'un utilisateur.

    L'appelant doit avoir verrouillé le compte et
    vérifié son autorisation avant d'appeler ce service.
    """

    game_ids = list(
        GameParticipant.objects.filter(
            user=user,
        ).values_list("game_id", flat=True)
    )

    created_game_ids = list(
        Game.objects.filter(
            created_by=user,
        ).values_list("pk", flat=True)
    )

    affected_ids = set(game_ids) | set(created_game_ids)

    games = list(
        Game.objects.select_for_update()
        .filter(pk__in=affected_ids)
        .order_by("pk")
    )

    if any(
        game.status in (
            Game.Status.WAITING,
            Game.Status.RUNNING,
        )
        for game in games
    ):
        raise ActiveGamesError(
            "Vous devez terminer ou abandonner "
            "vos parties en cours avant de "
            "supprimer votre compte."
        )

    # Supprimer les parties n'ayant aucun autre
    # participant. Les duels partagés sont conservés.
    for game in games:
        has_other_participants = (
            GameParticipant.objects.filter(
                game=game,
            ).exclude(
                user=user,
            ).exists()
        )

        if not has_other_participants:
            game.delete()
        else:
            if game.created_by_id == user.pk:
                game.created_by = None

                game.save(
                    update_fields=["created_by"],
                )

            if game.mode == Game.Mode.DUEL:
                notify_room_after_commit(game.pk)

    # La relation parent des visites utilise PROTECT.
    # Supprimer d'abord les liens internes aux parcours.
    exploration_ids = list(
        Exploration.objects.select_for_update()
        .filter(user=user)
        .order_by("pk")
        .values_list("pk", flat=True)
    )

    ExplorationVisit.objects.filter(
        exploration_id__in=exploration_ids,
    ).update(parent=None)

    # Les relations CASCADE suppriment notamment :
    # - le profil utilisateur ;
    # - les explorations et leurs visites ;
    # - les statistiques individuelles ;
    # - les participations et déplacements en jeu.
    user.delete()
