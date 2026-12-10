
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from .models import (
    Challenge,
    Game,
    GameParticipant,
)

from .solo_expiration import expire_due_solos


User = get_user_model()


class SoloExpirationTests(TestCase):

    def setUp(self):

        self.user = User.objects.create_user(
            username="explorer",
        )

        self.challenge = Challenge.objects.create(
            start_page_id=1,
            start_page_title="Python",
            target_page_id=2,
            target_page_title="Informatique",
        )

    def create_game(
        self,
        *,
        expired=True,
        status=Game.Status.RUNNING,
        mode=Game.Mode.SOLO,
    ):

        now = timezone.now()

        deadline = (
            now - timedelta(seconds=10)
            if expired
            else now + timedelta(seconds=60)
        )

        game = Game.objects.create(
            challenge=self.challenge,
            created_by=self.user,
            mode=mode,
            status=status,
            started_at=(
                deadline - timedelta(seconds=300)
            ),
            deadline_at=deadline,
        )

        participant = GameParticipant.objects.create(
            game=game,
            user=self.user,
            status=GameParticipant.Status.PLAYING,
            current_page_id=1,
            current_page_title="Python",
        )

        return game, participant

    def test_expired_solo_is_finished(self):

        game, participant = self.create_game()

        self.assertEqual(expire_due_solos(), 1)

        game.refresh_from_db()
        participant.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.FINISHED,
        )

        self.assertEqual(
            participant.status,
            GameParticipant.Status.TIMED_OUT,
        )

        self.assertEqual(
            game.finished_at,
            game.deadline_at,
        )

        self.assertEqual(
            participant.finished_at,
            game.deadline_at,
        )

        self.assertIsNone(
            participant.elapsed_ms,
        )

    def test_future_game_is_preserved(self):

        game, _ = self.create_game(
            expired=False,
        )

        self.assertEqual(expire_due_solos(), 0)

        game.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.RUNNING,
        )

    def test_duel_is_ignored(self):

        game, _ = self.create_game(
            mode=Game.Mode.DUEL,
        )

        self.assertEqual(expire_due_solos(), 0)

        game.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.RUNNING,
        )

    def test_expiration_is_idempotent(self):

        self.create_game()

        self.assertEqual(expire_due_solos(), 1)
        self.assertEqual(expire_due_solos(), 0)

    def test_finished_result_is_preserved(self):

        game, participant = self.create_game(
            status=Game.Status.FINISHED,
        )

        participant.status = (
            GameParticipant.Status.SUCCEEDED
        )

        participant.elapsed_ms = 15000
        participant.finished_at = game.deadline_at

        participant.save(update_fields=[
            "status",
            "elapsed_ms",
            "finished_at",
        ])

        self.assertEqual(expire_due_solos(), 0)

        participant.refresh_from_db()

        self.assertEqual(
            participant.status,
            GameParticipant.Status.SUCCEEDED,
        )

        self.assertEqual(
            participant.elapsed_ms,
            15000,
        )

    def test_batch_size_is_respected(self):

        self.create_game()
        self.create_game()

        self.assertEqual(
            expire_due_solos(batch_size=1),
            1,
        )

        self.assertEqual(
            expire_due_solos(batch_size=1),
            1,
        )

        self.assertEqual(expire_due_solos(), 0)

    def test_command_processes_solo(self):

        game, _ = self.create_game()

        output = StringIO()

        call_command(
            "expire_duels",
            once=True,
            stdout=output,
        )

        game.refresh_from_db()

        self.assertEqual(
            game.status,
            Game.Status.FINISHED,
        )

        self.assertIn(
            "Solos expirés : 1",
            output.getvalue(),
        )
