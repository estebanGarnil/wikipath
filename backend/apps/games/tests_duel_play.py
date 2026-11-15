import uuid
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .duel_services import create_duel, join_duel, set_duel_ready
from .models import Challenge, Game, GameMove, GameParticipant


class DuelPlayTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        users = get_user_model()
        self.host = users.objects.create_user(username="play-host")
        self.guest = users.objects.create_user(username="play-guest")
        self.outsider = users.objects.create_user(username="play-outsider")

        challenge = Challenge.objects.create(
            start_page_id=63,
            start_page_title="Apple",
            target_page_id=233075,
            target_page_title="Larry Page",
            is_active=True,
            validated_at=timezone.now(),
            shortest_path_length=2,
            semantic_version="test-version",
        )

        self.game_id = uuid.uuid4()
        room, _ = create_duel(
            user=self.host,
            challenge_id=challenge.pk,
            game_id=self.game_id,
        )
        join_duel(
            user=self.guest,
            invite_code=room["game"]["invite_code"],
        )
        set_duel_ready(
            user=self.host, game_id=self.game_id, is_ready=True,
        )
        set_duel_ready(
            user=self.guest, game_id=self.game_id, is_ready=True,
        )

        now = timezone.now()
        Game.objects.filter(pk=self.game_id).update(
            started_at=now - timedelta(seconds=10),
            deadline_at=now + timedelta(seconds=290),
        )

        self.client = APIClient()
        self.moves_url = f"/api/games/duels/{self.game_id}/moves/"
        self.state_url = f"/api/games/duels/{self.game_id}/state/"

    def body(self, position, source, target, **extra):
        return {
            "request_id": str(uuid.uuid4()),
            "position": position,
            "source_page_id": source,
            "target_page_id": target,
            **extra,
        }

    def send(self, user, body):
        self.client.force_authenticate(user=user)
        return self.client.post(self.moves_url, body, format="json")

    def test_link_and_retry_do_not_duplicate(self):
        body = self.body(1, 63, 1249)

        with patch(
            "apps.games.duel_play.read_query",
            return_value=[{"title": "Google"}],
        ) as query:
            first = self.send(self.host, body)
            retry = self.send(self.host, body)

        self.assertEqual(first.status_code, 201)
        self.assertEqual(retry.status_code, 200)
        self.assertFalse(retry.data["created"])
        self.assertEqual(retry.data["participant"]["move_count"], 1)
        self.assertEqual(GameMove.objects.count(), 1)
        self.assertEqual(query.call_count, 1)

    def test_before_start_is_rejected(self):
        Game.objects.filter(pk=self.game_id).update(
            started_at=timezone.now() + timedelta(seconds=30),
        )

        with patch("apps.games.duel_play.read_query") as query:
            response = self.send(self.host, self.body(1, 63, 1249))

        self.assertEqual(response.status_code, 409)
        query.assert_not_called()
        self.assertFalse(GameMove.objects.exists())

    def test_nonexistent_link_is_rejected(self):
        with patch(
            "apps.games.duel_play.read_query", return_value=[],
        ):
            response = self.send(self.host, self.body(1, 63, 1249))

        self.assertEqual(response.status_code, 409)
        self.assertFalse(GameMove.objects.exists())

    def test_victory_blocks_opponent_and_retry_preserves_result(self):
        first_body = self.body(1, 63, 1249)
        finish_body = self.body(2, 1249, 233075)

        with patch(
            "apps.games.duel_play.read_query",
            side_effect=[
                [{"title": "Google"}],
                [{"title": "Larry Page"}],
            ],
        ):
            self.assertEqual(
                self.send(self.host, first_body).status_code, 201,
            )
            finish = self.send(self.host, finish_body)

        retry = self.send(self.host, finish_body)
        loser = self.send(self.guest, self.body(1, 63, 1249))

        self.assertEqual(finish.status_code, 201)
        self.assertEqual(
            finish.data["participant"]["status"], "succeeded",
        )
        self.assertEqual(loser.status_code, 409)
        self.assertEqual(loser.data["participant"]["status"], "lost")
        self.assertEqual(retry.status_code, 200)
        self.assertFalse(retry.data["created"])
        self.assertEqual(
            retry.data["participant"]["elapsed_ms"],
            finish.data["participant"]["elapsed_ms"],
        )
        self.assertEqual(GameMove.objects.count(), 2)
        self.assertEqual(
            GameParticipant.objects.filter(status="succeeded").count(),
            1,
        )

    def test_expired_move_persists_timeout(self):
        now = timezone.now()
        Game.objects.filter(pk=self.game_id).update(
            started_at=now - timedelta(seconds=301),
            deadline_at=now - timedelta(seconds=1),
        )

        response = self.send(self.host, self.body(1, 63, 1249))

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            Game.objects.get(pk=self.game_id).status, "finished",
        )
        self.assertEqual(
            GameParticipant.objects.filter(status="timed_out").count(),
            2,
        )
        self.assertFalse(GameMove.objects.exists())

    def test_expiration_during_link_validation_rejects_move(self):
        deadline = Game.objects.get(pk=self.game_id).deadline_at

        with (
            patch(
                "apps.games.duel_play.timezone.now",
                side_effect=[
                    deadline - timedelta(seconds=1),
                    deadline,
                    deadline,
                ],
            ),
            patch(
                "apps.games.duel_play.read_query",
                return_value=[{"title": "Google"}],
            ),
        ):
            response = self.send(self.host, self.body(1, 63, 1249))

        self.assertEqual(response.status_code, 409)
        self.assertFalse(GameMove.objects.exists())
        self.assertEqual(
            GameParticipant.objects.filter(status="timed_out").count(),
            2,
        )

    def test_backtracking_does_not_add_to_move_count(self):
        with patch(
            "apps.games.duel_play.read_query",
            return_value=[{"title": "Google"}],
        ):
            self.send(self.host, self.body(1, 63, 1249))

        back = self.send(
            self.host,
            self.body(
                2, 1249, 63, kind="back", back_to_position=0,
            ),
        )
        invalid = self.send(
            self.host,
            self.body(
                3, 63, 1249, kind="back", back_to_position=1,
            ),
        )

        self.assertEqual(back.status_code, 201)
        self.assertEqual(back.data["participant"]["move_count"], 1)
        self.assertEqual(
            back.data["navigation"]["path"],
            [{"position": 0, "page_id": 63, "title": "Apple"}],
        )
        self.assertEqual(invalid.status_code, 409)

    def test_private_state_does_not_expose_opponent_path(self):
        with patch(
            "apps.games.duel_play.read_query",
            return_value=[{"title": "Google"}],
        ):
            self.send(self.host, self.body(1, 63, 1249))

        self.client.force_authenticate(user=self.guest)
        response = self.client.get(self.state_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["participant"]["current_page_id"], 63)
        self.assertEqual(len(response.data["navigation"]["path"]), 1)

        for participant in response.data["participants"]:
            self.assertNotIn("current_page_id", participant)
            self.assertNotIn("moves", participant)

    def test_outsider_and_anonymous_are_rejected(self):
        self.client.force_authenticate(user=self.outsider)
        self.assertEqual(self.client.get(self.state_url).status_code, 404)
        self.assertEqual(
            self.send(self.outsider, self.body(1, 63, 1249)).status_code,
            404,
        )

        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(self.state_url).status_code, 403)

    def test_session_move_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.host)

        response = client.post(
            self.moves_url,
            self.body(1, 63, 1249),
            format="json",
        )
        self.assertEqual(response.status_code, 403)