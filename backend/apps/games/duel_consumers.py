import json
import logging
from importlib import import_module
from types import SimpleNamespace

from channels.db import database_sync_to_async
from .websocket_limits import LimitedJsonWebsocketConsumer
from django.conf import settings
from django.contrib.auth import get_user
from django.core.serializers.json import DjangoJSONEncoder
from rest_framework.exceptions import NotFound

from .duel_events import duel_group_name
from .duel_services import get_duel_room


logger = logging.getLogger(__name__)


class SessionRequired(Exception):
    pass


@database_sync_to_async
def read_authorized_room(session_key, game_id):
    if not session_key:
        raise SessionRequired

    session_engine = import_module(settings.SESSION_ENGINE)
    session = session_engine.SessionStore(session_key=session_key)
    user = get_user(SimpleNamespace(session=session))

    if not user.is_authenticated or not user.is_active:
        raise SessionRequired

    return get_duel_room(user=user, game_id=game_id)


class DuelRoomConsumer(LimitedJsonWebsocketConsumer):
    @classmethod
    async def encode_json(cls, content):
        return json.dumps(
            content,
            cls=DjangoJSONEncoder,
            ensure_ascii=False,
        )

    async def connect(self):
        self.joined_group = False
        self.game_id = self.scope["url_route"]["kwargs"]["game_id"]
        self.group_name = duel_group_name(self.game_id)

        session = self.scope.get("session")
        self.session_key = session.session_key if session else None

        # Contrôle avant toute inscription au groupe.
        state = await self.authorized_state()
        if state is None:
            return

        try:
            await self.channel_layer.group_add(
                self.group_name,
                self.channel_name,
            )
            self.joined_group = True
        except Exception:
            logger.exception(
                "Connexion au groupe du salon %s impossible.",
                self.game_id,
            )
            await self.close(code=1011)
            return

        await self.accept()

        # Nouvelle lecture après inscription : une arrivée intervenue
        # pendant la connexion sera incluse dans cet état ou notifiée.
        await self.send_room_state()

    async def disconnect(self, close_code):
        if not self.joined_group:
            return

        try:
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name,
            )
        except Exception:
            logger.exception(
                "Désinscription du salon %s impossible.",
                self.game_id,
            )

    async def authorized_state(self):
        try:
            return await read_authorized_room(
                self.session_key,
                self.game_id,
            )
        except SessionRequired:
            await self.close(code=4401)
        except NotFound:
            await self.close(code=4404)

        return None

    async def send_room_state(self):
        state = await self.authorized_state()
        if state is not None:
            await self.send_json({
                "type": "duel.room_state",
                "state": state,
            })

    async def receive_json(self, content, **kwargs):
        if not isinstance(content, dict):
            await self.send_json({
                "type": "error",
                "detail": "Message invalide.",
            })
            return

        message_type = content.get("type")

        if message_type == "room.sync":
            await self.send_room_state()
            return

        if message_type == "ping":
            state = await self.authorized_state()
            if state is not None:
                await self.send_json({"type": "pong"})
            return

        await self.send_json({
            "type": "error",
            "detail": "Action WebSocket non prise en charge.",
        })

    async def duel_room_changed(self, event):
        await self.send_room_state()