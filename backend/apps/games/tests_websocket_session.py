from channels.auth import AuthMiddlewareStack
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings

from .consumers import GameConnectionConsumer


@override_settings(
    SESSION_ENGINE="django.contrib.sessions.backends.db",
    AUTHENTICATION_BACKENDS=[
        "django.contrib.auth.backends.ModelBackend",
    ],
    CHANNEL_LAYERS={
        "default": {
            "BACKEND": "channels.layers.InMemoryChannelLayer",
        },
    },
)
class WebsocketSessionTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="websocket_session_test",
            password="Temporary-test-password-548!",
        )
        self.client.force_login(self.user)

        cookie = self.client.cookies[settings.SESSION_COOKIE_NAME].value
        self.cookie_header = (
            f"{settings.SESSION_COOKIE_NAME}={cookie}".encode("ascii")
        )

    async def open_socket(self):
        socket = WebsocketCommunicator(
            AuthMiddlewareStack(GameConnectionConsumer.as_asgi()),
            "/ws/games/connection/",
            headers=[(b"cookie", self.cookie_header)],
        )
        connected, _ = await socket.connect()
        self.assertTrue(connected)

        ready = await socket.receive_json_from()
        self.assertEqual(ready["type"], "connection.ready")
        self.assertEqual(ready["user"]["id"], self.user.pk)
        return socket

    async def assert_closed_on_ping(self, socket):
        await socket.send_json_to({"type": "ping"})
        response = await socket.receive_output(timeout=1)

        self.assertEqual(response["type"], "websocket.close")
        self.assertEqual(response["code"], 4401)

    async def test_authenticated_ping(self):
        socket = await self.open_socket()
        try:
            await socket.send_json_to({"type": "ping"})
            self.assertEqual(
                await socket.receive_json_from(),
                {"type": "pong"},
            )
        finally:
            await socket.disconnect()

    async def test_logout_invalidates_open_socket(self):
        socket = await self.open_socket()
        try:
            # Supprime la session comme une déconnexion HTTP.
            await database_sync_to_async(self.client.logout)()
            await self.assert_closed_on_ping(socket)
        finally:
            await socket.disconnect()

    async def test_disabled_account_invalidates_open_socket(self):
        socket = await self.open_socket()
        try:
            await database_sync_to_async(
                get_user_model().objects.filter(pk=self.user.pk).update
            )(is_active=False)

            await self.assert_closed_on_ping(socket)
        finally:
            await socket.disconnect()