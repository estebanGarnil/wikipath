
from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from .models import (
    Challenge,
    Game,
    GameParticipant,
    GameMove,
)


User = get_user_model()


class GameHistoryTests(TestCase):

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        self.user = User.objects.create_user(
            username="explorer",
            password="Secure-example-2026!",
        )

        self.other = User.objects.create_user(
            username="other",
            password="Secure-example-2026!",
        )

        self.client = APIClient()
        self.client.force_login(self.user)

        self.challenge = Challenge.objects.create(
            start_page_id=1,
            start_page_title="Python",
            target_page_id=2,
            target_page_title="Mathématiques",
        )

    def create_game(
        self,
        *,
        user=None,
        mode=Game.Mode.SOLO,
        status=Game.Status.FINISHED,
        result=GameParticipant.Status.SUCCEEDED,
    ):
        user = self.user if user is None else user

        now = timezone.now()

        started_at = (
            None
            if status in (
                Game.Status.WAITING,
                Game.Status.CANCELLED,
            )
            else now - timedelta(minutes=2)
        )

        game = Game.objects.create(
            challenge=self.challenge,
            created_by=user,
            mode=mode,
            status=status,
            started_at=started_at,
            deadline_at=(
                started_at + timedelta(minutes=5)
                if started_at
                else None
            ),
            finished_at=(
                now
                if status in (
                    Game.Status.FINISHED,
                    Game.Status.CANCELLED,
                )
                else None
            ),
            rules_snapshot={
                "start_page_id": 1,
                "start_page_title": "Python",
                "target_page_id": 2,
                "target_page_title": "Mathématiques",
                "time_limit_seconds": 300,
            },
        )

        participant = GameParticipant.objects.create(
            game=game,
            user=user,
            status=result,
            current_page_id=(
                2 if result == "succeeded" else 1
            ),
            current_page_title=(
                "Mathématiques"
                if result == "succeeded"
                else "Python"
            ),
            move_count=(
                1 if result == "succeeded" else 0
            ),
            elapsed_ms=(
                120000
                if result == "succeeded"
                else None
            ),
            finished_at=game.finished_at,
        )

        return game, participant

    def test_history_requires_authentication(self):
        response = APIClient().get(
            "/api/games/history/",
        )

        self.assertIn(
            response.status_code,
            (401, 403),
        )

    def test_history_only_returns_own_games(self):
        own, _ = self.create_game()

        self.create_game(user=self.other)

        response = self.client.get(
            "/api/games/history/",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

        self.assertEqual(
            response.data["results"][0]["id"],
            str(own.pk),
        )

    def test_solo_filter(self):
        self.create_game()
        self.create_game(mode=Game.Mode.DUEL)

        response = self.client.get(
            "/api/games/history/?mode=solo",
        )

        self.assertEqual(response.data["count"], 1)

        self.assertEqual(
            response.data["results"][0]["mode"],
            "solo",
        )

    def test_duel_filter(self):
        self.create_game()
        self.create_game(mode=Game.Mode.DUEL)

        response = self.client.get(
            "/api/games/history/?mode=duel",
        )

        self.assertEqual(response.data["count"], 1)

        self.assertEqual(
            response.data["results"][0]["mode"],
            "duel",
        )

    def test_invalid_filter(self):
        response = self.client.get(
            "/api/games/history/?mode=invalid",
        )

        self.assertEqual(response.status_code, 400)

    def test_running_game_excluded(self):
        self.create_game(
            status=Game.Status.RUNNING,
            result=GameParticipant.Status.PLAYING,
        )

        response = self.client.get(
            "/api/games/history/",
        )

        self.assertEqual(response.data["count"], 0)

    def test_cancelled_route_not_revealed(self):
        game, _ = self.create_game(
            status=Game.Status.CANCELLED,
            result=GameParticipant.Status.ABANDONED,
        )

        response = self.client.get(
            f"/api/games/history/{game.pk}/",
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsNone(
            response.data["start_page_title"]
        )

        self.assertIsNone(
            response.data["target_page_title"]
        )

        self.assertIsNone(
            response.data["current_page_title"]
        )

    def test_game_detail(self):
        game, _ = self.create_game()

        response = self.client.get(
            f"/api/games/history/{game.pk}/",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["elapsed_ms"],
            120000,
        )

        self.assertEqual(
            response.data["start_page_title"],
            "Python",
        )

    def test_other_user_detail_rejected(self):
        game, _ = self.create_game(
            user=self.other,
        )

        response = self.client.get(
            f"/api/games/history/{game.pk}/",
        )

        self.assertEqual(response.status_code, 404)

    def test_moves_returned_in_order(self):
        game, participant = self.create_game()

        GameMove.objects.create(
            participant=participant,
            request_id=uuid4(),
            position=1,
            source_page_id=1,
            target_page_id=3,
            target_page_title="Informatique",
        )

        GameMove.objects.create(
            participant=participant,
            request_id=uuid4(),
            position=2,
            source_page_id=3,
            target_page_id=1,
            target_page_title="Python",
            kind=GameMove.Kind.BACK,
            back_to_position=0,
        )

        response = self.client.get(
            f"/api/games/history/{game.pk}/moves/",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["count"],
            2,
        )

        self.assertEqual(
            response.data["results"][1]["kind"],
            "back",
        )

    def test_other_user_moves_rejected(self):
        game, _ = self.create_game(
            user=self.other,
        )

        response = self.client.get(
            f"/api/games/history/{game.pk}/moves/",
        )

        self.assertEqual(response.status_code, 404)

    def test_forfeit_has_no_success_time(self):
        self.create_game(
            mode=Game.Mode.DUEL,
            result=GameParticipant.Status.WON_BY_FORFEIT,
        )

        response = self.client.get(
            "/api/games/history/",
        )

        result = response.data["results"][0]

        self.assertIsNone(result["elapsed_ms"])

        self.assertEqual(
            result["status"],
            "won_forfeit",
        )

        self.assertEqual(
            response.data["summary"]["duels_won"],
            1,
        )

        self.assertEqual(
            response.data["summary"][
                "successful_participations"
            ],
            0,
        )

    def test_duel_without_opponent(self):
        game, _ = self.create_game(
            mode=Game.Mode.DUEL,
        )

        response = self.client.get(
            f"/api/games/history/{game.pk}/",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["opponent"])

    def test_duel_opponent_email_not_exposed(self):
        self.other.email = "private@example.com"
        self.other.save(update_fields=["email"])

        game, _ = self.create_game(
            mode=Game.Mode.DUEL,
        )

        GameParticipant.objects.create(
            game=game,
            user=self.other,
            status=GameParticipant.Status.LOST,
            current_page_id=1,
            current_page_title="Python",
        )

        response = self.client.get(
            f"/api/games/history/{game.pk}/",
        )

        self.assertEqual(
            response.data["opponent"]["username"],
            self.other.username,
        )

        self.assertNotContains(
            response,
            self.other.email,
        )

    def test_history_pagination(self):
        for _ in range(21):
            self.create_game()

        response = self.client.get(
            "/api/games/history/",
        )

        self.assertEqual(response.data["count"], 21)

        self.assertEqual(
            len(response.data["results"]),
            20,
        )

        self.assertIsNotNone(response.data["next"])

        response = self.client.get(
            "/api/games/history/?page=2",
        )

        self.assertEqual(
            len(response.data["results"]),
            1,
        )

    def test_private_invite_code_not_exposed(self):
        game, _ = self.create_game(
            mode=Game.Mode.DUEL,
        )

        game.invite_code = "PRIVATE123"
        game.save(update_fields=["invite_code"])

        response = self.client.get(
            f"/api/games/history/{game.pk}/",
        )

        self.assertNotContains(
            response,
            "PRIVATE123",
        )
