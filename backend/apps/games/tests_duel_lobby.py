import uuid

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Challenge, Game, GameParticipant


class DuelLobbyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        users = get_user_model()
        self.host = users.objects.create_user(username="host")
        self.guest = users.objects.create_user(username="guest")
        self.third = users.objects.create_user(username="third")

        self.client = APIClient()
        self.client.force_authenticate(user=self.host)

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

    def create_room(self):
        body = {
            "challenge_id": str(self.challenge.pk),
            "game_id": str(uuid.uuid4()),
        }
        response = self.client.post(
            "/api/games/duels/", body, format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return body, response.data

    def join(self, code):
        return self.client.post(
            "/api/games/duels/join/",
            {"invite_code": code},
            format="json",
        )

    def test_creation_retry_preserves_room_and_code(self):
        body, room = self.create_room()

        retry = self.client.post(
            "/api/games/duels/", body, format="json",
        )

        self.assertEqual(retry.status_code, 200)
        self.assertEqual(
            retry.data["game"]["invite_code"],
            room["game"]["invite_code"],
        )
        self.assertEqual(Game.objects.count(), 1)
        self.assertEqual(GameParticipant.objects.count(), 1)
        self.assertEqual(room["game"]["status"], "waiting")
        self.assertIsNone(room["game"]["started_at"])
        self.assertIsNone(room["game"]["deadline_at"])

    def test_join_retry_does_not_duplicate_participant(self):
        _, room = self.create_room()
        self.client.force_authenticate(user=self.guest)

        first = self.join(room["game"]["invite_code"].lower())
        retry = self.join(room["game"]["invite_code"])

        self.assertEqual(first.status_code, 201)
        self.assertTrue(first.data["joined_now"])
        self.assertEqual(retry.status_code, 200)
        self.assertFalse(retry.data["joined_now"])
        self.assertEqual(GameParticipant.objects.count(), 2)
        self.assertEqual(first.data["game"]["status"], "waiting")

    def test_third_player_is_rejected(self):
        _, room = self.create_room()
        self.client.force_authenticate(user=self.guest)
        self.assertEqual(
            self.join(room["game"]["invite_code"]).status_code,
            201,
        )

        self.client.force_authenticate(user=self.third)
        response = self.join(room["game"]["invite_code"])

        self.assertEqual(response.status_code, 409)
        self.assertEqual(GameParticipant.objects.count(), 2)

    def test_only_members_can_read_room(self):
        _, room = self.create_room()
        url = f"/api/games/duels/{room['game']['id']}/"

        self.client.force_authenticate(user=self.guest)
        self.assertEqual(self.client.get(url).status_code, 404)

        self.assertEqual(
            self.join(room["game"]["invite_code"]).status_code,
            201,
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        for participant in response.data["participants"]:
            self.assertNotIn("current_page_id", participant)
            self.assertNotIn("current_page_title", participant)
            self.assertNotIn("moves", participant)

    def test_closed_room_rejects_new_player(self):
        _, room = self.create_room()
        Game.objects.filter(pk=room["game"]["id"]).update(
            status=Game.Status.CANCELLED,
        )

        self.client.force_authenticate(user=self.guest)
        response = self.join(room["game"]["invite_code"])

        self.assertEqual(response.status_code, 409)
        self.assertEqual(GameParticipant.objects.count(), 1)

    def test_anonymous_access_is_rejected(self):
        _, room = self.create_room()
        self.client.force_authenticate(user=None)

        self.assertEqual(
            self.join(room["game"]["invite_code"]).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                f"/api/games/duels/{room['game']['id']}/",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/games/duels/",
                {
                    "challenge_id": str(self.challenge.pk),
                    "game_id": str(uuid.uuid4()),
                },
                format="json",
            ).status_code,
            403,
        )

    def test_session_writes_require_csrf(self):
        _, room = self.create_room()

        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.guest)

        self.assertEqual(
            client.post(
                "/api/games/duels/join/",
                {"invite_code": room["game"]["invite_code"]},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                "/api/games/duels/",
                {
                    "challenge_id": str(self.challenge.pk),
                    "game_id": str(uuid.uuid4()),
                },
                format="json",
            ).status_code,
            403,
        )

    def test_inactive_challenge_is_rejected(self):
        self.challenge.is_active = False
        self.challenge.save(update_fields=["is_active"])

        response = self.client.post(
            "/api/games/duels/",
            {
                "challenge_id": str(self.challenge.pk),
                "game_id": str(uuid.uuid4()),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Game.objects.exists())


    def test_active_duel_limit(self):

        for _ in range(3):
            self.create_room()

        response = self.client.post(
            "/api/games/duels/",
            {
                "game_id": str(uuid.uuid4()),
                "challenge_id": str(self.challenge.pk),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            409,
            response.data,
        )

        self.assertEqual(
            Game.objects.count(),
            3,
        )

    def test_existing_room_retry_at_limit(self):

        body, room = self.create_room()

        self.create_room()
        self.create_room()

        response = self.client.post(
            "/api/games/duels/",
            body,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.assertEqual(
            response.data["game"]["id"],
            room["game"]["id"],
        )

    def test_finished_room_releases_capacity(self):

        _, room = self.create_room()

        self.create_room()
        self.create_room()

        Game.objects.filter(
            pk=room["game"]["id"],
        ).update(
            status=Game.Status.CANCELLED,
            finished_at=timezone.now(),
        )

        self.create_room()

        self.assertEqual(
            Game.objects.filter(
                status=Game.Status.WAITING,
            ).count(),
            3,
        )
