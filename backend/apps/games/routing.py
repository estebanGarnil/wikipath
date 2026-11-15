from django.urls import path

from .consumers import GameConnectionConsumer
from .duel_consumers import DuelRoomConsumer


websocket_urlpatterns = [
    path(
        "ws/games/connection/",
        GameConnectionConsumer.as_asgi(),
    ),
    path(
        "ws/games/duels/<uuid:game_id>/",
        DuelRoomConsumer.as_asgi(),
    ),
]
