from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from . import tests_duel_play as play_tests
from .models import Game, GameParticipant


class DuelAbandonTests(TestCase):
    setUp = play_tests.DuelPlayTests.setUp
    body = play_tests.DuelPlayTests.body
    send = play_tests.DuelPlayTests.send

    def abandon(self, user):
        self.client.force_authenticate(user=user)
        return self.client.post(
            f"/api/games/duels/{self.game_id}/abandon/",
            {},
            format="json",
        )

    def test_abandon_awards_forfeit_without_time(self):
        response = self.abandon(self.host)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["participant"]["status"],
            "abandoned",
        )
        self.assertFalse(response.data["navigation"]["can_move"])

        opponent = GameParticipant.objects.get(
            game_id=self.game_id,
            user=self.guest,
        )
        self.assertEqual(opponent.status, "won_forfeit")
        self.assertIsNone(opponent.elapsed_ms)
        self.assertIsNotNone(opponent.finished_at)

        game = Game.objects.get(pk=self.game_id)
        self.assertEqual(game.status, "finished")
        self.assertEqual(game.finished_at, opponent.finished_at)

    def test_retry_preserves_result_and_blocks_moves(self):
        self.abandon(self.host)
        game = Game.objects.get(pk=self.game_id)
        finished_at = game.finished_at

        # Le gagnant ne doit pas pouvoir inverser le résultat
        # en envoyant ensuite sa propre demande d'abandon.
        self.assertEqual(self.abandon(self.host).status_code, 200)
        self.assertEqual(self.abandon(self.guest).status_code, 200)

        game.refresh_from_db()
        self.assertEqual(game.finished_at, finished_at)
        self.assertEqual(
            game.participants.get(user=self.guest).status,
            "won_forfeit",
        )

        with patch("apps.games.duel_play.read_query") as query:
            response = self.send(
                self.guest,
                self.body(1, 63, 1249),
            )

        self.assertEqual(response.status_code, 409)
        query.assert_not_called()

    def test_abandon_during_countdown_cancels_without_winner(self):
        Game.objects.filter(pk=self.game_id).update(
            started_at=timezone.now() + timedelta(seconds=30),
        )

        response = self.abandon(self.host)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["game"]["status"], "cancelled")
        self.assertFalse(
            GameParticipant.objects.filter(
                game_id=self.game_id,
                status__in=["succeeded", "won_forfeit"],
            ).exists()
        )

        self.client.force_authenticate(user=self.guest)
        state = self.client.get(self.state_url)
        self.assertFalse(state.data["navigation"]["can_move"])

    def test_abandon_in_waiting_room_cancels(self):
        Game.objects.filter(pk=self.game_id).update(
            status="waiting",
            started_at=None,
            deadline_at=None,
        )
        GameParticipant.objects.filter(
            game_id=self.game_id,
        ).update(status="waiting", is_ready=False)

        response = self.abandon(self.host)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["game"]["status"], "cancelled")
        self.assertFalse(
            GameParticipant.objects.filter(
                game_id=self.game_id,
                status__in=["succeeded", "won_forfeit"],
            ).exists()
        )

    def test_expired_game_stays_timed_out(self):
        now = timezone.now()
        Game.objects.filter(pk=self.game_id).update(
            started_at=now - timedelta(seconds=301),
            deadline_at=now - timedelta(seconds=1),
        )

        response = self.abandon(self.host)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            GameParticipant.objects.filter(
                game_id=self.game_id,
                status="timed_out",
            ).count(),
            2,
        )

        game = Game.objects.get(pk=self.game_id)
        self.assertEqual(game.finished_at, game.deadline_at)

    def test_abandon_does_not_replace_victory(self):
        with patch(
            "apps.games.duel_play.read_query",
            side_effect=[
                [{"title": "Google"}],
                [{"title": "Larry Page"}],
            ],
        ):
            first = self.send(self.host, self.body(1, 63, 1249))
            finish = self.send(self.host, self.body(2, 1249, 233075))

        self.assertEqual(first.status_code, 201)
        self.assertEqual(finish.status_code, 201)

        elapsed_ms = finish.data["participant"]["elapsed_ms"]

        self.abandon(self.guest)
        self.abandon(self.host)

        winner = GameParticipant.objects.get(
            game_id=self.game_id,
            user=self.host,
        )
        self.assertEqual(winner.status, "succeeded")
        self.assertEqual(winner.elapsed_ms, elapsed_ms)

        self.assertEqual(
            GameParticipant.objects.get(
                game_id=self.game_id,
                user=self.guest,
            ).status,
            "lost",
        )

    def test_outsider_and_anonymous_are_rejected(self):
        self.assertEqual(self.abandon(self.outsider).status_code, 404)
        self.assertEqual(self.abandon(None).status_code, 403)

        self.assertEqual(
            Game.objects.get(pk=self.game_id).status,
            "running",
        )

    def test_session_abandon_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.host)

        response = client.post(
            f"/api/games/duels/{self.game_id}/abandon/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            Game.objects.get(pk=self.game_id).status,
            "running",
        )