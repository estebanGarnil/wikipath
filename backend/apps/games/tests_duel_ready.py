import uuid
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .duel_services import create_duel, join_duel
from .models import Challenge, Game, GameParticipant


class DuelReadyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        users = get_user_model()
        self.host = users.objects.create_user(username="ready-host")
        self.guest = users.objects.create_user(username="ready-guest")
        self.outsider = users.objects.create_user(username="ready-outsider")

        self.challenge = Challenge.objects.create(
            start_page_id=63,
            start_page_title="Apple",
            target_page_id=233075,
            target_page_title="Larry Page",
            version=1,
            time_limit_seconds=300,
            neighbor_limit=20,
            shortest_path_length=2,
            validated_at=timezone.now(),
            semantic_version="test-version",
            is_active=True,
        )

        self.game_id = uuid.uuid4()
        payload, _ = create_duel(
            user=self.host,
            challenge_id=self.challenge.pk,
            game_id=self.game_id,
        )

        self.invite_code = payload["game"]["invite_code"]
        self.url = f"/api/games/duels/{self.game_id}/ready/"
        self.client = APIClient()

    def join_guest(self):
        join_duel(
            user=self.guest,
            invite_code=self.invite_code,
        )

    def ready(self, user, value=True):
        self.client.force_authenticate(user=user)
        return self.client.post(
            self.url,
            {"is_ready": value},
            format="json",
        )

    def test_single_player_ready_does_not_start(self):
        response = self.ready(self.host)
        self.assertEqual(response.status_code, 200)

        game = Game.objects.get(pk=self.game_id)
        self.assertEqual(game.status, Game.Status.WAITING)
        self.assertIsNone(game.started_at)
        self.assertIsNone(game.deadline_at)

        self.assertTrue(
            game.participants.get(user=self.host).is_ready,
        )

    def test_ready_can_be_withdrawn_before_start(self):
        self.join_guest()

        self.assertEqual(self.ready(self.host).status_code, 200)
        self.assertEqual(self.ready(self.host, False).status_code, 200)

        game = Game.objects.get(pk=self.game_id)
        self.assertEqual(game.status, Game.Status.WAITING)
        self.assertFalse(
            game.participants.get(user=self.host).is_ready,
        )

    def test_second_ready_schedules_common_start(self):
        self.join_guest()
        self.ready(self.host)

        now = timezone.now()

        with patch(
            "apps.games.duel_services.timezone.now",
            return_value=now,
        ):
            response = self.ready(self.guest)

        self.assertEqual(response.status_code, 200)

        game = Game.objects.get(pk=self.game_id)
        self.assertEqual(game.status, Game.Status.RUNNING)
        self.assertEqual(
            game.started_at,
            now + timedelta(seconds=3),
        )
        self.assertEqual(
            game.deadline_at,
            now + timedelta(seconds=303),
        )
        self.assertEqual(
            game.participants.filter(
                is_ready=True,
                status=GameParticipant.Status.PLAYING,
            ).count(),
            2,
        )

    def test_retry_preserves_timer_and_withdrawal_is_rejected(self):
        self.join_guest()
        self.ready(self.host)
        self.ready(self.guest)

        game = Game.objects.get(pk=self.game_id)
        started_at = game.started_at
        deadline_at = game.deadline_at

        self.assertEqual(self.ready(self.guest).status_code, 200)
        self.assertEqual(self.ready(self.host).status_code, 200)
        self.assertEqual(self.ready(self.host, False).status_code, 409)

        game.refresh_from_db()
        self.assertEqual(game.started_at, started_at)
        self.assertEqual(game.deadline_at, deadline_at)
        self.assertTrue(
            game.participants.get(user=self.host).is_ready,
        )

    def test_outsider_and_anonymous_are_rejected(self):
        self.assertEqual(self.ready(self.outsider).status_code, 404)

        self.client.force_authenticate(user=None)
        response = self.client.post(
            self.url,
            {"is_ready": True},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_session_write_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.host)

        response = client.post(
            self.url,
            {"is_ready": True},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_ready_value_is_required(self):
        self.client.force_authenticate(user=self.host)
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_cancelled_room_rejects_ready(self):
        Game.objects.filter(pk=self.game_id).update(
            status=Game.Status.CANCELLED,
        )

        self.assertEqual(self.ready(self.host).status_code, 409)

    def test_ready_notification_is_registered_after_commit(self):
        with patch(
            "apps.games.duel_events._notify_room_changed",
        ) as notify:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.ready(self.host)
                notify.assert_not_called()

            self.assertEqual(response.status_code, 200)
            notify.assert_called_once_with(str(self.game_id))