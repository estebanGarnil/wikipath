
from django.urls import path

from .views import (
    ChallengeListView,
    SoloCreateView,
    SoloDetailView,
    SoloLeaderboardView,
    SoloMoveView,
    SoloAbandonView,
)

from .duel_views import (
    DuelCreateView,
    DuelDetailView,
    DuelJoinView,
    DuelReadyView,
    DuelStateView,
    DuelMoveView,
    DuelAbandonView,
)

from .history_views import (
    GameHistoryListView,
    GameHistoryDetailView,
    GameHistoryMovesView,
)


app_name = "games"


urlpatterns = [
    path(
        "challenges/",
        ChallengeListView.as_view(),
        name="challenges",
    ),

    path(
        "solo/",
        SoloCreateView.as_view(),
        name="solo-create",
    ),

    path(
        "solo/<uuid:game_id>/",
        SoloDetailView.as_view(),
        name="solo-detail",
    ),

    path(
        "solo/<uuid:game_id>/moves/",
        SoloMoveView.as_view(),
        name="solo-move",
    ),

    path(
        "solo/<uuid:game_id>/abandon/",
        SoloAbandonView.as_view(),
        name="solo-abandon",
    ),

    path(
        "challenges/<uuid:challenge_id>/leaderboard/",
        SoloLeaderboardView.as_view(),
        name="solo-leaderboard",
    ),

    path(
        "duels/",
        DuelCreateView.as_view(),
        name="duel-create",
    ),

    path(
        "duels/join/",
        DuelJoinView.as_view(),
        name="duel-join",
    ),

    path(
        "duels/<uuid:game_id>/",
        DuelDetailView.as_view(),
        name="duel-detail",
    ),

    path(
        "duels/<uuid:game_id>/ready/",
        DuelReadyView.as_view(),
        name="duel-ready",
    ),

    path(
        "duels/<uuid:game_id>/state/",
        DuelStateView.as_view(),
        name="duel-state",
    ),

    path(
        "duels/<uuid:game_id>/moves/",
        DuelMoveView.as_view(),
        name="duel-moves",
    ),

    path(
        "duels/<uuid:game_id>/abandon/",
        DuelAbandonView.as_view(),
        name="duel-abandon",
    ),

    path(
        "history/",
        GameHistoryListView.as_view(),
        name="history",
    ),

    path(
        "history/<uuid:game_id>/",
        GameHistoryDetailView.as_view(),
        name="history-detail",
    ),

    path(
        "history/<uuid:game_id>/moves/",
        GameHistoryMovesView.as_view(),
        name="history-moves",
    ),
]
