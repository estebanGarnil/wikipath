from django.urls import path

from .views import ChallengeListView, SoloCreateView, SoloDetailView, SoloLeaderboardView, SoloMoveView, SoloAbandonView


app_name = "games"

urlpatterns = [
    path("challenges/",ChallengeListView.as_view(),name="challenges"),
    path("solo/",SoloCreateView.as_view(),name="solo-create"),
    path("solo/<uuid:game_id>/",SoloDetailView.as_view(),name="solo-detail"),
    path("solo/<uuid:game_id>/moves/",SoloMoveView.as_view(),name="solo-move"),
    path("solo/<uuid:game_id>/abandon/",SoloAbandonView.as_view(),name="solo-abandon"),
    path("challenges/<uuid:challenge_id>/leaderboard/",SoloLeaderboardView.as_view(),name="solo-leaderboard"),
]