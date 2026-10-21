from django.urls import path

from .views import ChallengeListView, SoloCreateView, SoloDetailView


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
]