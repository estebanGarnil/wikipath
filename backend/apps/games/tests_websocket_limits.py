from channels.testing import WebsocketCommunicator
from django.test import SimpleTestCase, override_settings

from .websocket_limits import LimitedJsonWebsocketConsumer


class EchoConsumer(LimitedJsonWebsocketConsumer):
    async def connect(self):
        await self.accept()

    async def receive_json(self, content, **kwargs):
        await self.send_json(content)


@override_settings(
    CHANNEL_LAYERS={
        "default": {
            "BACKEND": "channels.layers.InMemoryChannelLayer",
        },
    },
)
class WebsocketLimitsTests(SimpleTestCase):
    async def open_socket(self):
        socket = WebsocketCommunicator(EchoConsumer.as_asgi(), "/")
        connected, _ = await socket.connect()
        self.assertTrue(connected)
        return socket

    async def assert_rejected(self, *, code, **message):
        socket = await self.open_socket()
        try:
            await socket.send_to(**message)
            response = await socket.receive_output(timeout=1)
            self.assertEqual(response["type"], "websocket.close")
            self.assertEqual(response["code"], code)
        finally:
            await socket.disconnect()

    async def test_valid_message_is_accepted(self):
        socket = await self.open_socket()
        try:
            await socket.send_json_to({"type": "ping"})
            response = await socket.receive_json_from()
            self.assertEqual(response, {"type": "ping"})
        finally:
            await socket.disconnect()

    async def test_invalid_json_is_rejected(self):
        await self.assert_rejected(
            text_data="{",
            code=1007,
        )

    async def test_non_object_is_rejected(self):
        await self.assert_rejected(
            text_data="[]",
            code=1008,
        )

    async def test_binary_message_is_rejected(self):
        await self.assert_rejected(
            bytes_data=b"ping",
            code=1003,
        )

    async def test_utf8_byte_limit_is_enforced(self):
        # Moins de 4096 caractères, mais plus de 4096 octets.
        await self.assert_rejected(
            text_data='{"value":"' + "\u00e9" * 2100 + '"}',
            code=1009,
        )

    async def test_message_flood_is_rejected(self):
        socket = await self.open_socket()
        try:
            for _ in range(EchoConsumer.message_limit):
                await socket.send_json_to({"type": "ping"})
                await socket.receive_json_from()

            await socket.send_json_to({"type": "ping"})
            response = await socket.receive_output(timeout=1)

            self.assertEqual(response["type"], "websocket.close")
            self.assertEqual(response["code"], 1008)
        finally:
            await socket.disconnect()