from importlib import import_module
from types import SimpleNamespace

from channels.db import database_sync_to_async
from django.conf import settings
from django.contrib.auth import get_user

from .websocket_limits import LimitedJsonWebsocketConsumer


@database_sync_to_async
def read_session_user(session_key):
    if not session_key:
        return None

    session_engine = import_module(settings.SESSION_ENGINE)
    session = session_engine.SessionStore(session_key=session_key)
    user = get_user(SimpleNamespace(session=session))

    if not user.is_authenticated or not user.is_active:
        return None

    return {
        "id": user.pk,
        "username": user.get_username(),
    }


class GameConnectionConsumer(LimitedJsonWebsocketConsumer):
    async def connect(self):
        session = self.scope.get("session")
        self.session_key = session.session_key if session is not None else None

        user = await read_session_user(self.session_key)

        if user is None:
            await self.reject_input(4401)
            return

        await self.accept()
        await self.send_json({
            "type": "connection.ready",
            "user": user,
        })

    async def receive_json(self, content, **kwargs):
        # Nouvelle lecture du stockage, sans réutiliser la session en cache.
        user = await read_session_user(self.session_key)

        if user is None:
            await self.reject_input(4401)
            return

        if content.get("type") == "ping":
            await self.send_json({"type": "pong"})
            return

        await self.send_json({
            "type": "error",
            "detail": "Type de message non pris en charge.",
        })