
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from rest_framework.test import APIClient

from apps.explorations.models import (
    Exploration,
    ExplorationVisit,
    LinkTraversal,
    PageVisitCounter,
    PageVisitReceipt,
)

from apps.games.models import (
    Challenge,
    Game,
    GameParticipant,
    GameMove,
)

from uuid import uuid4


User = get_user_model()


@override_settings(
    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "personal-data-tests",
        },
    },
)
class PersonalDataTests(TestCase):

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        self.password = "Secure-example-2026!"

        self.user = self.create_user("explorer")
        self.other = self.create_user("other")

        self.user_id = self.user.pk

        self.client = APIClient()
        self.client.force_login(self.user)

        self.other_client = APIClient()
        self.other_client.force_login(self.other)

    def create_user(self, username):
        user = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password=self.password,
        )

        profile = user.profile
        profile.email_verified_at = timezone.now()
        profile.email_verified_for = user.email
        profile.save()

        return user

    def export(self, client=None, **extra):
        client = (
            self.client if client is None else client
        )

        payload = {
            "current_password": self.password,
        }

        payload.update(extra)

        return client.post(
            "/api/auth/settings/data/export/",
            payload,
            format="json",
        )

    def delete(self, client=None, **extra):
        client = (
            self.client if client is None else client
        )

        payload = {
            "current_password": self.password,
            "confirmation": "SUPPRIMER",
        }

        payload.update(extra)

        return client.post(
            "/api/auth/settings/delete/",
            payload,
            format="json",
        )

    def create_exploration(self, user):
        exploration = Exploration.objects.create(
            user=user,
            start_page_id=1,
            start_page_title="Informatique",
        )

        root = ExplorationVisit.objects.create(
            exploration=exploration,
            position=1,
            page_id=1,
            page_title="Informatique",
        )

        ExplorationVisit.objects.create(
            exploration=exploration,
            position=2,
            page_id=2,
            page_title="Algorithmique",
            parent=root,
        )

        return exploration

    def create_game(
        self,
        mode=Game.Mode.SOLO,
        status=Game.Status.FINISHED,
    ):
        challenge = Challenge.objects.create(
            start_page_id=1,
            start_page_title="Informatique",
            target_page_id=2,
            target_page_title="Algorithmique",
        )

        now = timezone.now()

        game = Game.objects.create(
            challenge=challenge,
            created_by=self.user,
            mode=mode,
            status=status,
            finished_at=(
                now
                if status == Game.Status.FINISHED
                else None
            ),
        )

        GameParticipant.objects.create(
            game=game,
            user=self.user,
            current_page_id=1,
            current_page_title="Informatique",
            status=GameParticipant.Status.ABANDONED,
            finished_at=now,
        )

        return game

    def test_export_account(self):
        response = self.export()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["account"]["username"],
            self.user.username,
        )

        self.assertEqual(
            data["account"]["email"],
            self.user.email,
        )

        self.assertEqual(
            data["schema_version"],
            1,
        )

    def test_export_download_headers(self):
        response = self.export()

        self.assertIn(
            "attachment",
            response["Content-Disposition"],
        )

        self.assertIn(
            "no-store",
            response["Cache-Control"],
        )

    def test_export_excludes_password_hash(self):
        response = self.export()

        self.assertNotContains(
            response,
            self.user.password,
        )

        self.assertNotContains(
            response,
            self.password,
        )

    def test_export_only_own_explorations(self):
        own = self.create_exploration(self.user)
        self.create_exploration(self.other)

        response = self.export()
        data = response.json()

        self.assertEqual(
            len(data["explorations"]),
            1,
        )

        self.assertEqual(
            data["explorations"][0]["id"],
            str(own.pk),
        )

        self.assertEqual(
            len(data["exploration_visits"]),
            2,
        )

    def test_export_requires_password(self):
        response = self.export(
            current_password="incorrect",
        )

        self.assertEqual(response.status_code, 400)

    def test_export_requires_authentication(self):
        response = self.export(
            client=APIClient(),
        )

        self.assertIn(response.status_code, (401, 403))

    def test_export_requires_csrf(self):
        client = APIClient(
            enforce_csrf_checks=True,
        )

        client.force_login(self.user)

        response = self.export(client=client)

        self.assertEqual(response.status_code, 403)

    def test_export_excludes_other_players(self):
        game = self.create_game(mode=Game.Mode.DUEL)

        GameParticipant.objects.create(
            game=game,
            user=self.other,
            current_page_id=1,
            current_page_title="Informatique",
        )

        response = self.export()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            len(data["game_participations"]),
            1,
        )

        self.assertNotContains(
            response,
            self.other.email,
        )

    def test_delete_account_success(self):
        response = self.delete()

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["deleted"])

        self.assertFalse(
            User.objects.filter(
                pk=self.user_id,
            ).exists()
        )

    def test_delete_wrong_password(self):
        response = self.delete(
            current_password="incorrect",
        )

        self.assertEqual(response.status_code, 400)

        self.assertTrue(
            User.objects.filter(
                pk=self.user_id,
            ).exists()
        )

    def test_delete_confirmation_required(self):
        response = self.delete(
            confirmation="incorrect",
        )

        self.assertEqual(response.status_code, 400)

        self.assertTrue(
            User.objects.filter(
                pk=self.user_id,
            ).exists()
        )

    def test_delete_requires_authentication(self):
        response = self.delete(
            client=APIClient(),
        )

        self.assertIn(response.status_code, (401, 403))

    def test_delete_requires_csrf(self):
        client = APIClient(
            enforce_csrf_checks=True,
        )

        client.force_login(self.user)

        response = self.delete(client=client)

        self.assertEqual(response.status_code, 403)

    def test_delete_exploration_with_children(self):
        exploration = self.create_exploration(self.user)

        exploration_id = exploration.pk

        response = self.delete()

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            Exploration.objects.filter(
                pk=exploration_id,
            ).exists()
        )

        self.assertFalse(
            ExplorationVisit.objects.filter(
                exploration_id=exploration_id,
            ).exists()
        )

    def test_delete_preserves_other_explorations(self):
        self.create_exploration(self.user)

        other = self.create_exploration(self.other)

        response = self.delete()

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            Exploration.objects.filter(
                pk=other.pk,
            ).exists()
        )

        self.assertEqual(other.visits.count(), 2)

    def test_delete_statistics(self):
        PageVisitCounter.objects.create(
            user=self.user,
            page_id=1,
            page_title="Informatique",
            visits=10,
        )

        PageVisitReceipt.objects.create(
            user=self.user,
            event_id=uuid4(),
            page_id=1,
        )

        LinkTraversal.objects.create(
            user=self.user,
            event_id=uuid4(),
            source_page_id=1,
            source_page_title="Informatique",
            target_page_id=2,
            target_page_title="Algorithmique",
        )

        response = self.delete()

        self.assertEqual(response.status_code, 200)

        for model in (
            PageVisitCounter,
            PageVisitReceipt,
            LinkTraversal,
        ):
            self.assertFalse(
                model.objects.filter(
                    user_id=self.user_id,
                ).exists()
            )

    def test_delete_solo_game(self):
        game = self.create_game()
        game_id = game.pk

        participant = game.participants.get(
            user=self.user,
        )

        GameMove.objects.create(
            participant=participant,
            request_id=uuid4(),
            position=1,
            source_page_id=1,
            target_page_id=2,
            target_page_title="Algorithmique",
        )

        participant_id = participant.pk

        response = self.delete()

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            Game.objects.filter(pk=game_id).exists()
        )

        self.assertFalse(
            GameMove.objects.filter(
                participant_id=participant_id,
            ).exists()
        )

    def test_delete_preserves_duel_opponent(self):
        game = self.create_game(mode=Game.Mode.DUEL)

        opponent = GameParticipant.objects.create(
            game=game,
            user=self.other,
            current_page_id=2,
            current_page_title="Algorithmique",
            status=GameParticipant.Status.WON_BY_FORFEIT,
            finished_at=timezone.now(),
        )

        response = self.delete()

        self.assertEqual(response.status_code, 200)

        game.refresh_from_db()

        self.assertIsNone(game.created_by_id)

        self.assertEqual(
            game.participants.count(),
            1,
        )

        opponent.refresh_from_db()

        self.assertEqual(
            opponent.status,
            GameParticipant.Status.WON_BY_FORFEIT,
        )

    def test_active_game_prevents_deletion(self):
        self.create_game(
            mode=Game.Mode.DUEL,
            status=Game.Status.WAITING,
        )

        response = self.delete()

        self.assertEqual(response.status_code, 409)

        self.assertTrue(
            User.objects.filter(
                pk=self.user_id,
            ).exists()
        )

    def test_delete_invalidates_sessions(self):
        second_session = APIClient()
        second_session.force_login(self.user)

        response = self.delete()

        self.assertEqual(response.status_code, 200)

        for client in (self.client, second_session):
            response = client.get("/api/auth/me/")

            self.assertFalse(
                response.data["authenticated"]
            )

    def test_other_account_stays_authenticated(self):
        response = self.delete()

        self.assertEqual(response.status_code, 200)

        response = self.other_client.get(
            "/api/auth/me/",
        )

        self.assertTrue(
            response.data["authenticated"]
        )

    def test_staff_account_protected(self):
        self.user.is_staff = True

        self.user.save(
            update_fields=["is_staff"],
        )

        response = self.delete()

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            User.objects.filter(
                pk=self.user_id,
            ).exists()
        )



    def test_export_hides_waiting_duel_challenge(self):
        game = self.create_game(
            mode=Game.Mode.DUEL,
            status=Game.Status.WAITING,
        )

        response = self.export()

        self.assertEqual(response.status_code, 200)

        participation = next(
            item
            for item in response.json()["game_participations"]
            if item["game_id"] == str(game.pk)
        )

        self.assertIsNone(participation["current_page_id"])
        self.assertIsNone(participation["current_page_title"])

    def test_export_preserves_solo_page(self):
        game = self.create_game(
            mode=Game.Mode.SOLO,
            status=Game.Status.FINISHED,
        )

        participant = GameParticipant.objects.get(
            game=game,
            user=self.user,
        )

        response = self.export()

        self.assertEqual(response.status_code, 200)

        participation = next(
            item
            for item in response.json()["game_participations"]
            if item["game_id"] == str(game.pk)
        )

        self.assertEqual(
            participation["current_page_id"],
            participant.current_page_id,
        )

        self.assertEqual(
            participation["current_page_title"],
            participant.current_page_title,
        )
