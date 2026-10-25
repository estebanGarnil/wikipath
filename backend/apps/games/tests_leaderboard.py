from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Challenge, Game, GameParticipant


class SoloLeaderboardTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        user_model = get_user_model()
        self.alice = user_model.objects.create_user(username="alice")
        self.bob = user_model.objects.create_user(username="bob")
        self.charlie = user_model.objects.create_user(username="charlie")

        self.challenge = self.make_challenge(version=1)
        self.reference_time = timezone.now() - timedelta(hours=1)

    @staticmethod
    def make_challenge(version):
        return Challenge.objects.create(
            start_page_id=63,
            start_page_title="Apple",
            target_page_id=233075,
            target_page_title="Larry Page",
            version=version,
            time_limit_seconds=300,
            neighbor_limit=20,
            shortest_path_length=2,
            validated_at=timezone.now(),
            semantic_version="test-version",
            is_active=True,
        )

    def result(
        self,
        user,
        elapsed_ms=1000,
        moves=2,
        seconds=0,
        status="succeeded",
        mode="solo",
        challenge=None,
    ):
        challenge = challenge or self.challenge
        finished_at = self.reference_time + timedelta(seconds=seconds)
        started_at = finished_at - timedelta(
            milliseconds=elapsed_ms or 0,
        )

        game = Game.objects.create(
            challenge=challenge,
            created_by=user,
            mode=mode,
            status="finished",
            rules_snapshot={
                "challenge_version": challenge.version,
            },
            started_at=started_at,
            deadline_at=started_at + timedelta(seconds=300),
            finished_at=finished_at,
        )

        return GameParticipant.objects.create(
            game=game,
            user=user,
            status=status,
            current_page_id=233075,
            current_page_title="Larry Page",
            move_count=moves,
            elapsed_ms=elapsed_ms,
            finished_at=finished_at,
        )

    def fetch(self):
        response = self.client.get(
            f"/api/games/challenges/{self.challenge.pk}/leaderboard/"
        )
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_empty_leaderboard_is_public(self):
        data = self.fetch()
        self.assertEqual(data["count"], 0)
        self.assertEqual(data["results"], [])

    def test_keeps_only_best_result_per_player(self):
        self.result(self.alice, elapsed_ms=3000)
        self.result(self.alice, elapsed_ms=1000)
        self.result(self.bob, elapsed_ms=2000)

        data = self.fetch()

        self.assertEqual(data["count"], 2)
        self.assertEqual(
            [entry["username"] for entry in data["results"]],
            ["alice", "bob"],
        )
        self.assertEqual(
            [entry["elapsed_ms"] for entry in data["results"]],
            [1000, 2000],
        )
        self.assertEqual(
            [entry["rank"] for entry in data["results"]],
            [1, 2],
        )

    def test_ties_use_moves_then_finish_date(self):
        self.result(self.alice, moves=3, seconds=0)
        self.result(self.bob, moves=2, seconds=20)
        self.result(self.charlie, moves=2, seconds=10)

        data = self.fetch()

        self.assertEqual(
            [entry["username"] for entry in data["results"]],
            ["charlie", "bob", "alice"],
        )

    def test_personal_best_uses_same_tie_breaking(self):
        self.result(self.alice, moves=4, seconds=0)
        self.result(self.alice, moves=2, seconds=20)
        best = self.result(self.alice, moves=2, seconds=10)

        data = self.fetch()

        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["move_count"], 2)

        from .services import get_solo_leaderboard

        self.assertEqual(
            get_solo_leaderboard(self.challenge).get().pk,
            best.pk,
        )

    def test_excludes_failures_duels_and_other_versions(self):
        self.result(self.alice, status="abandoned", elapsed_ms=None)
        self.result(self.bob, status="timed_out", elapsed_ms=None)
        self.result(self.charlie, mode="duel")

        other_version = self.make_challenge(version=2)
        self.result(self.alice, challenge=other_version)

        data = self.fetch()
        self.assertEqual(data["count"], 0)

    def test_pagination_keeps_global_rank(self):
        user_model = get_user_model()

        for index in range(21):
            user = user_model.objects.create_user(
                username=f"player{index:02d}",
            )
            self.result(user, elapsed_ms=1000 + index)

        response = self.client.get(
            f"/api/games/challenges/{self.challenge.pk}/leaderboard/?page=2"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 21)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["rank"], 21)
        self.assertEqual(
            response.data["results"][0]["username"],
            "player20",
        )