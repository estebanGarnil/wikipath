
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import (
    Challenge,
    Game,
    GameParticipant,
)


User = get_user_model()


@override_settings(
    WAITING_DUEL_RETENTION_HOURS=24,
)
class LobbyMaintenanceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="explorer",
        )

        self.challenge = Challenge.objects.create(
            start_page_id=1,
            start_page_title="Python",
            target_page_id=2,
            target_page_title="Mathématiques",
        )

    def create_game(
        self,
        *,
        age_hours=48,
        mode=Game.Mode.DUEL,
        status=Game.Status.WAITING,
    ):
        now = timezone.now()

        started_at = (
            now - timedelta(minutes=1)
            if status == Game.Status.RUNNING
            else None
        )

        game = Game.objects.create(
            challenge=self.challenge,
            created_by=self.user,
            mode=mode,
            status=status,
            invite_code="PRIVATE123",
            started_at=started_at,
            deadline_at=(
                now + timedelta(minutes=4)
                if started_at
                else None
            ),
        )

        Game.objects.filter(pk=game.pk).update(
            created_at=(
                now - timedelta(hours=age_hours)
            ),
        )

        GameParticipant.objects.create(
            game=game,
            user=self.user,
            current_page_id=1,
            current_page_title="Python",
            is_ready=True,
            status=(
                GameParticipant.Status.PLAYING
                if status == Game.Status.RUNNING
                else GameParticipant.Status.WAITING
            ),
        )

        game.refresh_from_db()

        return game

    def maintain(self, **options):
        call_command(
            "expire_waiting_duels",
            stdout=StringIO(),
            **options,
        )

    def test_old_waiting_duel_cancelled(self):
        game = self.create_game()

        self.maintain(execute=True)

        game.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.CANCELLED,
        )

        self.assertIsNotNone(game.finished_at)
        self.assertIsNone(game.invite_code)

    def test_participants_preserved(self):
        game = self.create_game()

        self.maintain(execute=True)

        participant = game.participants.get(
            user=self.user,
        )

        self.assertFalse(participant.is_ready)

        self.assertIsNotNone(
            participant.finished_at
        )

        self.assertIsNone(
            participant.elapsed_ms
        )

    def test_recent_lobby_preserved(self):
        game = self.create_game(age_hours=2)

        self.maintain(execute=True)

        game.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.WAITING,
        )

    def test_running_duel_preserved(self):
        game = self.create_game(
            status=Game.Status.RUNNING,
        )

        self.maintain(execute=True)

        game.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.RUNNING,
        )

    def test_solo_game_not_affected(self):
        game = self.create_game(
            mode=Game.Mode.SOLO,
        )

        self.maintain(execute=True)

        game.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.WAITING,
        )

    def test_default_mode_is_simulation(self):
        game = self.create_game()

        self.maintain()

        game.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.WAITING,
        )

    def test_dry_run_overrides_execute(self):
        game = self.create_game()

        self.maintain(
            dry_run=True,
            execute=True,
        )

        game.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.WAITING,
        )

    def test_maintenance_is_idempotent(self):
        game = self.create_game()

        self.maintain(execute=True)

        game.refresh_from_db()

        finished_at = game.finished_at

        self.maintain(execute=True)

        game.refresh_from_db()

        self.assertEqual(
            game.finished_at,
            finished_at,
        )
