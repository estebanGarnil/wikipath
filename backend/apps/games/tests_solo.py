import uuid
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Challenge, Game, GameMove, GameParticipant
from .services import get_current_path


class SoloGameTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username="player")
        self.other_user = user_model.objects.create_user(username="other")

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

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

        # Aucun accès à Neo4j pendant ces tests.
        self.graph_mock = patch(
            "apps.games.services.read_query",
            side_effect=self.fake_graph,
        ).start()
        self.addCleanup(patch.stopall)

    @staticmethod
    def fake_graph(cypher, parameters=None, **kwargs):
        links = {
            (63, 1249): "Google",
            (1249, 233075): "Larry Page",
        }
        title = links.get((
            parameters["source_id"],
            parameters["target_id"],
        ))
        return [{"title": title}] if title is not None else []

    def start_game(self, *, skip_countdown=True):
        body = {
            "challenge_id": str(self.challenge.pk),
            "game_id": str(uuid.uuid4()),
        }

        response = self.client.post(
            "/api/games/solo/",
            body,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data,
        )

        game = Game.objects.get(pk=body["game_id"])

        if skip_countdown:
            duration = game.deadline_at - game.started_at

            game.started_at = (
                timezone.now() - timedelta(seconds=1)
            )

            game.deadline_at = game.started_at + duration

            game.save(update_fields=[
                "started_at",
                "deadline_at",
            ])

        return game, body, response

    @staticmethod
    def action(position, source, target, kind="link", back_to=None):
        return {
            "request_id": str(uuid.uuid4()),
            "position": position,
            "source_page_id": source,
            "target_page_id": target,
            "kind": kind,
            "back_to_position": back_to,
        }

    def send(self, game, body):
        return self.client.post(
            f"/api/games/solo/{game.pk}/moves/",
            body,
            format="json",
        )

    def assert_no_moves(self, game):
        participant = GameParticipant.objects.get(game=game)
        self.assertEqual(participant.current_page_id, 63)
        self.assertEqual(participant.move_count, 0)
        self.assertFalse(GameMove.objects.filter(participant=participant).exists())


    def test_creation_retry_preserves_timer(self):
        game, body, first = self.start_game(
            skip_countdown=False,
        )

        retry = self.client.post(
            "/api/games/solo/",
            body,
            format="json",
        )

        self.assertEqual(retry.status_code, 200)
        self.assertEqual(Game.objects.count(), 1)
        self.assertEqual(GameParticipant.objects.count(), 1)
        self.assertEqual(
            retry.data["game"]["started_at"],
            first.data["game"]["started_at"],
        )
        self.assertEqual(
            retry.data["game"]["deadline_at"],
            first.data["game"]["deadline_at"],
        )

    def test_inactive_challenge_cannot_start(self):
        self.challenge.is_active = False
        self.challenge.save(update_fields=["is_active"])

        response = self.client.post(
            "/api/games/solo/",
            {
                "challenge_id": str(self.challenge.pk),
                "game_id": str(uuid.uuid4()),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Game.objects.exists())

    def test_nonexistent_link_is_rejected(self):
        game, _, _ = self.start_game()

        response = self.send(game, self.action(1, 63, 999999))

        self.assertEqual(response.status_code, 409)
        self.assert_no_moves(game)

    def test_stale_position_or_source_is_rejected(self):
        game, _, _ = self.start_game()

        for body in [
            self.action(2, 63, 1249),
            self.action(1, 1249, 233075),
        ]:
            with self.subTest(body=body):
                response = self.send(game, body)
                self.assertEqual(response.status_code, 409)

        self.assert_no_moves(game)
        self.graph_mock.assert_not_called()

    def test_request_id_cannot_be_reused_for_another_action(self):
        game, _, _ = self.start_game()
        body = self.action(1, 63, 1249)

        first = self.send(game, body)
        self.assertEqual(first.status_code, 201)

        changed_body = {
            **body,
            "target_page_id": 233075,
        }
        response = self.send(game, changed_body)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(GameMove.objects.count(), 1)

        participant = GameParticipant.objects.get(game=game)
        self.assertEqual(participant.current_page_id, 1249)
        self.assertEqual(participant.move_count, 1)

    def test_victory_retry_preserves_result(self):
        game, _, _ = self.start_game()

        first = self.send(game, self.action(1, 63, 1249))
        self.assertEqual(first.status_code, 201)

        final_body = self.action(2, 1249, 233075)
        finish = self.send(game, final_body)
        retry = self.send(game, final_body)

        self.assertEqual(finish.status_code, 201)
        self.assertEqual(retry.status_code, 200)
        self.assertFalse(retry.data["created"])
        self.assertEqual(retry.data["game"]["status"], "finished")
        self.assertEqual(
            retry.data["participant"]["status"],
            "succeeded",
        )
        self.assertEqual(
            retry.data["participant"]["elapsed_ms"],
            finish.data["participant"]["elapsed_ms"],
        )
        self.assertEqual(
            retry.data["participant"]["finished_at"],
            finish.data["participant"]["finished_at"],
        )
        self.assertEqual(retry.data["participant"]["move_count"], 2)
        self.assertEqual(GameMove.objects.count(), 2)

    def test_new_action_after_victory_is_rejected(self):
        game, _, _ = self.start_game()

        self.assertEqual(
            self.send(game, self.action(1, 63, 1249)).status_code,
            201,
        )
        self.assertEqual(
            self.send(game, self.action(2, 1249, 233075)).status_code,
            201,
        )

        response = self.send(
            game,
            self.action(3, 233075, 1249, "back", 1),
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(GameMove.objects.count(), 2)

        participant = GameParticipant.objects.get(game=game)
        self.assertEqual(participant.status, "succeeded")
        self.assertEqual(participant.current_page_id, 233075)

    def test_expired_move_persists_timeout_without_recording_action(self):
        game, _, _ = self.start_game()

        # Simule une partie commencée il y a plus de cinq minutes.
        deadline = timezone.now() - timedelta(seconds=1)
        Game.objects.filter(pk=game.pk).update(
            started_at=deadline - timedelta(seconds=300),
            deadline_at=deadline,
        )

        response = self.send(game, self.action(1, 63, 1249))

        self.assertEqual(response.status_code, 409)
        game.refresh_from_db()
        participant = GameParticipant.objects.get(game=game)

        self.assertEqual(game.status, "finished")
        self.assertEqual(game.finished_at, deadline)
        self.assertEqual(participant.status, "timed_out")
        self.assertEqual(participant.finished_at, deadline)
        self.assertIsNone(participant.elapsed_ms)
        self.assert_no_moves(game)
        self.graph_mock.assert_not_called()

    def test_reading_expired_game_persists_timeout(self):
        game, _, _ = self.start_game()

        deadline = timezone.now() - timedelta(seconds=1)
        Game.objects.filter(pk=game.pk).update(
            started_at=deadline - timedelta(seconds=300),
            deadline_at=deadline,
        )

        response = self.client.get(
            f"/api/games/solo/{game.pk}/",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["remaining_ms"], 0)
        self.assertEqual(
            response.data["participant"]["status"],
            "timed_out",
        )

        game.refresh_from_db()
        self.assertEqual(game.status, "finished")

    def test_other_user_cannot_read_or_modify_game(self):
        game, _, _ = self.start_game()
        self.client.force_authenticate(user=self.other_user)

        detail = self.client.get(
            f"/api/games/solo/{game.pk}/",
        )
        move = self.send(game, self.action(1, 63, 1249))

        self.assertEqual(detail.status_code, 404)
        self.assertEqual(move.status_code, 404)
        self.assert_no_moves(game)
        self.graph_mock.assert_not_called()

    def test_anonymous_user_cannot_start_or_read_or_move(self):
        game, _, _ = self.start_game()
        self.client.force_authenticate(user=None)

        creation = self.client.post(
            "/api/games/solo/",
            {
                "challenge_id": str(self.challenge.pk),
                "game_id": str(uuid.uuid4()),
            },
            format="json",
        )
        detail = self.client.get(f"/api/games/solo/{game.pk}/")
        move = self.send(game, self.action(1, 63, 1249))

        self.assertEqual(creation.status_code, 403)
        self.assertEqual(detail.status_code, 403)
        self.assertEqual(move.status_code, 403)
        self.assertEqual(Game.objects.count(), 1)
        self.assert_no_moves(game)

    def test_session_requests_require_csrf(self):
        game, _, _ = self.start_game()

        # Ici, on utilise une vraie session plutôt que force_authenticate.
        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)

        creation = csrf_client.post(
            "/api/games/solo/",
            {
                "challenge_id": str(self.challenge.pk),
                "game_id": str(uuid.uuid4()),
            },
            format="json",
        )
        move = csrf_client.post(
            f"/api/games/solo/{game.pk}/moves/",
            self.action(1, 63, 1249),
            format="json",
        )

        self.assertEqual(creation.status_code, 403)
        self.assertEqual(move.status_code, 403)
        self.assert_no_moves(game)

    def test_backtracking_and_branch_reconstruction(self):
        game, _, _ = self.start_game()
        deadline = game.deadline_at

        first = self.send(game, self.action(1, 63, 1249))
        self.assertEqual(first.status_code, 201)

        back_body = self.action(2, 1249, 63, "back", 0)
        back = self.send(game, back_body)
        retry = self.send(game, back_body)

        self.assertEqual(back.status_code, 201)
        self.assertEqual(retry.status_code, 200)
        self.assertFalse(retry.data["created"])

        participant = GameParticipant.objects.get(game=game)
        game.refresh_from_db()

        self.assertEqual(participant.move_count, 1)
        self.assertEqual(game.deadline_at, deadline)
        self.assertEqual(
            get_current_path(game, participant),
            [{"position": 0, "page_id": 63, "title": "Apple"}],
        )

        # Google appartient à l'ancienne branche, pas aux ancêtres actuels.
        forbidden = self.send(
            game,
            self.action(3, 63, 1249, "back", 1),
        )
        self.assertEqual(forbidden.status_code, 409)
        self.assertEqual(GameMove.objects.count(), 2)

        # Suivre le lien crée une nouvelle occurrence de Google.
        forward = self.send(game, self.action(3, 63, 1249))
        self.assertEqual(forward.status_code, 201)

        participant.refresh_from_db()
        self.assertEqual(participant.move_count, 2)
        self.assertEqual(
            get_current_path(game, participant),
            [
                {"position": 0, "page_id": 63, "title": "Apple"},
                {"position": 3, "page_id": 1249, "title": "Google"},
            ],
        )

    def test_detail_restores_current_branch_after_backtracking(self):
        game, _, _ = self.start_game()

        first = self.send(game, self.action(1, 63, 1249))
        self.assertEqual(first.status_code, 201)

        back = self.send(game, self.action(2, 1249, 63, "back", 0))
        self.assertEqual(back.status_code, 201)

        response = self.client.get(
            f"/api/games/solo/{game.pk}/",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["navigation"],
            {
                "path": [
                    {
                        "position": 0,
                        "page_id": 63,
                        "title": "Apple",
                    },
                ],
                "last_action_position": 2,
                "next_position": 3,
                "can_move": True,
            },
        )
        self.assertEqual(
            response.data["participant"]["current_page_id"],
            63,
        )

    def test_finished_game_has_no_next_action(self):
        game, _, _ = self.start_game()

        first = self.send(game, self.action(1, 63, 1249))
        self.assertEqual(first.status_code, 201)

        finish = self.send(game, self.action(2, 1249, 233075))
        self.assertEqual(finish.status_code, 201)

        response = self.client.get(
            f"/api/games/solo/{game.pk}/",
        )

        self.assertEqual(response.status_code, 200)

        navigation = response.data["navigation"]
        self.assertFalse(navigation["can_move"])
        self.assertIsNone(navigation["next_position"])
        self.assertEqual(navigation["last_action_position"], 2)
        self.assertEqual(
            [step["page_id"] for step in navigation["path"]],
            [63, 1249, 233075],
        )

    def test_abandon_is_idempotent_and_blocks_moves(self):
        game, _, _ = self.start_game()
        url = f"/api/games/solo/{game.pk}/abandon/"

        first = self.client.post(url, {}, format="json")
        retry = self.client.post(url, {}, format="json")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(retry.status_code, 200)
        self.assertTrue(first.data["abandoned_now"])
        self.assertFalse(retry.data["abandoned_now"])
        self.assertEqual(first.data["game"]["status"], "finished")
        self.assertEqual(
            first.data["participant"]["status"],
            "abandoned",
        )
        self.assertIsNone(first.data["participant"]["elapsed_ms"])
        self.assertEqual(
            retry.data["participant"]["finished_at"],
            first.data["participant"]["finished_at"],
        )

        move = self.send(game, self.action(1, 63, 1249))
        self.assertEqual(move.status_code, 409)
        self.assert_no_moves(game)

        detail = self.client.get(f"/api/games/solo/{game.pk}/")
        self.assertFalse(detail.data["navigation"]["can_move"])
        self.assertIsNone(detail.data["navigation"]["next_position"])

    def test_abandon_does_not_replace_victory(self):
        game, _, _ = self.start_game()

        first = self.send(game, self.action(1, 63, 1249))
        self.assertEqual(first.status_code, 201)

        finish = self.send(game, self.action(2, 1249, 233075))
        self.assertEqual(finish.status_code, 201)

        response = self.client.post(
            f"/api/games/solo/{game.pk}/abandon/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["abandoned_now"])
        self.assertEqual(
            response.data["participant"]["status"],
            "succeeded",
        )
        self.assertEqual(
            response.data["participant"]["elapsed_ms"],
            finish.data["participant"]["elapsed_ms"],
        )
        self.assertEqual(
            response.data["participant"]["finished_at"],
            finish.data["participant"]["finished_at"],
        )

    def test_abandon_after_deadline_preserves_timeout(self):
        game, _, _ = self.start_game()

        deadline = timezone.now() - timedelta(seconds=1)
        Game.objects.filter(pk=game.pk).update(
            started_at=deadline - timedelta(seconds=300),
            deadline_at=deadline,
        )

        response = self.client.post(
            f"/api/games/solo/{game.pk}/abandon/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["abandoned_now"])
        self.assertEqual(
            response.data["participant"]["status"],
            "timed_out",
        )

        participant = GameParticipant.objects.get(game=game)
        self.assertEqual(participant.finished_at, deadline)
        self.assertIsNone(participant.elapsed_ms)

    def test_other_user_cannot_abandon_game(self):
        game, _, _ = self.start_game()
        self.client.force_authenticate(user=self.other_user)

        response = self.client.post(
            f"/api/games/solo/{game.pk}/abandon/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 404)

        game.refresh_from_db()
        self.assertEqual(game.status, "running")

        participant = GameParticipant.objects.get(game=game)
        self.assertEqual(participant.status, "playing")

    def test_anonymous_user_cannot_abandon_game(self):
        game, _, _ = self.start_game()
        self.client.force_authenticate(user=None)

        response = self.client.post(
            f"/api/games/solo/{game.pk}/abandon/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        game.refresh_from_db()
        self.assertEqual(game.status, "running")

    def test_abandon_requires_csrf_with_session_authentication(self):
        game, _, _ = self.start_game()

        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)

        response = csrf_client.post(
            f"/api/games/solo/{game.pk}/abandon/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        game.refresh_from_db()
        self.assertEqual(game.status, "running")

    def test_move_before_countdown_end_is_rejected(self):
        game, _, _ = self.start_game(
            skip_countdown=False,
        )

        before_start = game.started_at - timedelta(seconds=1)

        with patch(
            "apps.games.services.timezone.now",
            return_value=before_start,
        ):
            response = self.send(
                game,
                self.action(1, 63, 1249),
            )

        self.assertEqual(
            response.status_code,
            409,
            response.data,
        )

        self.assertEqual(
            response.data["detail"],
            "La partie n'a pas encore commencé.",
        )

        self.assert_no_moves(game)
        self.graph_mock.assert_not_called()