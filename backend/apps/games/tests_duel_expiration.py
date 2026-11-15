from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from . import tests_duel_play as play_tests
from .duel_expiration import expire_due_duels
from .models import Game, GameParticipant


class DuelExpirationTests(TestCase):
    setUp = play_tests.DuelPlayTests.setUp

    def make_expired(self):
        deadline = timezone.now() - timedelta(seconds=10)

        Game.objects.filter(pk=self.game_id).update(
            started_at=deadline - timedelta(seconds=300),
            deadline_at=deadline,
        )
        return deadline

    def test_expiration_persists_result_and_notifies_once(self):
        deadline = self.make_expired()

        with patch(
            "apps.games.duel_events._notify_room_changed",
        ) as notify:
            with self.captureOnCommitCallbacks(execute=True):
                self.assertEqual(expire_due_duels(), 1)
                notify.assert_not_called()

            notify.assert_called_once_with(str(self.game_id))

            with self.captureOnCommitCallbacks(execute=True):
                self.assertEqual(expire_due_duels(), 0)

            # Le deuxième passage n'émet pas une seconde notification.
            notify.assert_called_once_with(str(self.game_id))

        game = Game.objects.get(pk=self.game_id)
        self.assertEqual(game.status, "finished")
        self.assertEqual(game.finished_at, deadline)

        for participant in game.participants.all():
            self.assertEqual(participant.status, "timed_out")
            self.assertEqual(participant.finished_at, deadline)
            self.assertIsNone(participant.elapsed_ms)

    def test_future_and_waiting_games_are_ignored(self):
        # La préparation commune crée une partie encore dans les temps.
        self.assertEqual(expire_due_duels(), 0)

        game = Game.objects.get(pk=self.game_id)
        self.assertEqual(game.status, "running")

        Game.objects.filter(pk=self.game_id).update(
            status="waiting",
            started_at=None,
            deadline_at=None,
        )

        self.assertEqual(expire_due_duels(), 0)
        game.refresh_from_db()
        self.assertEqual(game.status, "waiting")

    def test_finished_victory_is_preserved(self):
        deadline = self.make_expired()
        finished_at = deadline - timedelta(seconds=1)

        Game.objects.filter(pk=self.game_id).update(
            status="finished",
            finished_at=finished_at,
        )
        GameParticipant.objects.filter(
            game_id=self.game_id,
            user=self.host,
        ).update(
            status="succeeded",
            current_page_id=233075,
            current_page_title="Larry Page",
            elapsed_ms=299000,
            finished_at=finished_at,
        )
        GameParticipant.objects.filter(
            game_id=self.game_id,
            user=self.guest,
        ).update(
            status="lost",
            finished_at=finished_at,
        )

        self.assertEqual(expire_due_duels(), 0)

        winner = GameParticipant.objects.get(
            game_id=self.game_id,
            user=self.host,
        )
        self.assertEqual(winner.status, "succeeded")
        self.assertEqual(winner.elapsed_ms, 299000)
        self.assertEqual(winner.finished_at, finished_at)

    def test_solo_games_are_ignored(self):
        self.make_expired()
        Game.objects.filter(pk=self.game_id).update(mode="solo")

        self.assertEqual(expire_due_duels(), 0)
        self.assertEqual(
            Game.objects.get(pk=self.game_id).status,
            "running",
        )

    def test_command_once_processes_expired_game(self):
        self.make_expired()
        output = StringIO()

        call_command("expire_duels", once=True, stdout=output)

        self.assertIn("Duels expirés : 1", output.getvalue())
        self.assertEqual(
            Game.objects.get(pk=self.game_id).status,
            "finished",
        )