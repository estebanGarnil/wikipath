import json
import time
from collections import deque

from channels.generic.websocket import AsyncJsonWebsocketConsumer


class LimitedJsonWebsocketConsumer(AsyncJsonWebsocketConsumer):
    max_message_bytes = 4096
    message_limit = 20
    message_window_seconds = 10

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._received_at = deque()
        self._input_closed = False

    async def reject_input(self, code):
        self._input_closed = True
        await self.close(code=code)

    async def receive(self, text_data=None, bytes_data=None, **kwargs):
        if self._input_closed:
            return

        now = time.monotonic()
        cutoff = now - self.message_window_seconds

        while self._received_at and self._received_at[0] <= cutoff:
            self._received_at.popleft()

        if len(self._received_at) >= self.message_limit:
            await self.reject_input(1008)
            return

        self._received_at.append(now)

        if bytes_data is not None or text_data is None:
            await self.reject_input(1003)
            return

        # Le premier contrôle évite d'encoder une très grande chaîne.
        if (
            len(text_data) > self.max_message_bytes
            or len(text_data.encode("utf-8")) > self.max_message_bytes
        ):
            await self.reject_input(1009)
            return

        try:
            content = await self.decode_json(text_data)
        except (ValueError, RecursionError):
            await self.reject_input(1007)
            return

        if not isinstance(content, dict):
            await self.reject_input(1008)
            return

        await self.receive_json(content, **kwargs)

    @classmethod
    async def decode_json(cls, text_data):
        return json.loads(text_data)