import asyncio
import logging
from functools import partial

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction


logger = logging.getLogger(__name__)


def duel_group_name(game_id):
    return f"duel.{game_id}"


async def _publish_room_changed(game_id):
    layer = get_channel_layer()
    if layer is None:
        raise RuntimeError("Aucune couche Channels configurée.")

    await asyncio.wait_for(
        layer.group_send(
            duel_group_name(game_id),
            {"type": "duel.room_changed"},
        ),
        timeout=3,
    )


def _notify_room_changed(game_id):
    try:
        async_to_sync(_publish_room_changed)(game_id)
    except Exception:
        logger.exception(
            "Notification impossible pour le salon %s. "
            "La modification reste enregistrée en base.",
            game_id,
        )


def notify_room_after_commit(game_id):
    transaction.on_commit(
        partial(_notify_room_changed, str(game_id)),
    )