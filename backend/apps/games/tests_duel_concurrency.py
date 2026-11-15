import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from queue import Queue
from threading import Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection, connections
from django.test import TransactionTestCase
from django.utils import timezone

from .duel_play import move_duel
from .models import Challenge, Game, GameMove, GameParticipant


class DuelConcurrencyTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest("Ce test exige PostgreSQL.")

        users = get_user_model()
        self.host = users.objects.create_user(username="race-host")
        self.guest = users.objects.create_user(username="race-guest")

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

        now = timezone.now()

        self.game = Game.objects.create(
            challenge=challenge,
            created_by=self.host,
            mode=Game.Mode.DUEL,
            status=Game.Status.RUNNING,
            started_at=now - timedelta(seconds=10),
            deadline_at=now + timedelta(seconds=290),
            rules_snapshot={
                "schema": 1,
                "challenge_id": str(challenge.pk),
                "challenge_version": 1,
                "start_page_id": 63,
                "start_page_title": "Apple",
                "target_page_id": 233075,
                "target_page_title": "Larry Page",
                "time_limit_seconds": 300,
                "validation_neighbor_limit": 20,
                "shortest_path_length": 2,
                "semantic_version": "test-version",
                "navigation": "outgoing_links",
                "allow_backtracking": True,
            },
        )

        # Les deux joueurs ont déjà effectué Apple -> Google.
        for user in (self.host, self.guest):
            participant = GameParticipant.objects.create(
                game=self.game,
                user=user,
                status=GameParticipant.Status.PLAYING,
                is_ready=True,
                current_page_id=1249,
                current_page_title="Google",
                move_count=1,
            )

            GameMove.objects.create(
                participant=participant,
                request_id=uuid.uuid4(),
                position=1,
                source_page_id=63,
                target_page_id=1249,
                target_page_title="Google",
                kind=GameMove.Kind.LINK,
            )

    def test_concurrent_arrivals_have_exactly_one_winner(self):
        first_is_validating = Event()
        release_validation = Event()
        first_pid_queue = Queue()
        second_pid_queue = Queue()

        game_id = self.game.pk
        host_id = self.host.pk
        guest_id = self.guest.pk

        def controlled_neo4j_query(*args, **kwargs):
            # move_duel a déjà verrouillé Game lorsqu'il arrive ici.
            first_is_validating.set()

            if not release_validation.wait(timeout=15):
                raise AssertionError(
                    "La validation n'a pas été libérée dans le délai prévu."
                )

            return [{"title": "Larry Page"}]

        def attempt_arrival(user_id, pid_queue):
            # Les connexions Django sont propres à chaque thread.
            connections.close_all()

            try:
                with connection.cursor() as cursor:
                    cursor.execute("SET lock_timeout = '10s'")
                    cursor.execute("SET statement_timeout = '12s'")
                    cursor.execute("SELECT pg_backend_pid()")
                    pid_queue.put(cursor.fetchone()[0])

                user = get_user_model().objects.get(pk=user_id)

                return move_duel(
                    user=user,
                    game_id=game_id,
                    request_id=uuid.uuid4(),
                    position=2,
                    source_page_id=1249,
                    target_page_id=233075,
                    kind="link",
                    back_to_position=None,
                )
            finally:
                connections.close_all()

        with (
            patch(
                "apps.games.duel_play.read_query",
                side_effect=controlled_neo4j_query,
            ) as neo4j_query,
            patch(
                "apps.games.duel_play.notify_room_after_commit",
            ) as notify,
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            first_future = executor.submit(
                attempt_arrival,
                host_id,
                first_pid_queue,
            )

            try:
                first_pid = first_pid_queue.get(timeout=5)

                self.assertTrue(
                    first_is_validating.wait(timeout=5),
                    "Le premier joueur n'a pas atteint la validation.",
                )

                second_future = executor.submit(
                    attempt_arrival,
                    guest_id,
                    second_pid_queue,
                )
                second_pid = second_pid_queue.get(timeout=5)

                self.assertNotEqual(first_pid, second_pid)

                # Vérifier une vraie attente de verrou, sans supposer
                # que le lancement de deux threads suffit à la prouver.
                observed_blocking = False
                observation_deadline = time.monotonic() + 5

                while time.monotonic() < observation_deadline:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SELECT pg_blocking_pids(%s)",
                            [second_pid],
                        )
                        blockers = cursor.fetchone()[0]

                    if first_pid in blockers:
                        observed_blocking = True
                        break

                    if second_future.done():
                        break

                    time.sleep(0.02)

                self.assertTrue(
                    observed_blocking,
                    "La deuxième arrivée n'a pas attendu le verrou "
                    "détenu par la première.",
                )
                self.assertFalse(second_future.done())

            finally:
                # Libérer aussi les threads si une assertion échoue.
                release_validation.set()

            first_payload, first_status = first_future.result(timeout=15)
            second_payload, second_status = second_future.result(timeout=15)

            self.assertEqual(first_status, 201)
            self.assertEqual(second_status, 409)
            self.assertTrue(first_payload["created"])
            self.assertFalse(second_payload["created"])

            self.assertEqual(
                first_payload["participant"]["status"],
                "succeeded",
            )
            self.assertEqual(
                second_payload["participant"]["status"],
                "lost",
            )

            # Le deuxième joueur doit être refusé avant même
            # de consulter Neo4j, car la partie est déjà terminée.
            self.assertEqual(neo4j_query.call_count, 1)
            notify.assert_called_once_with(game_id)

        self.game.refresh_from_db()
        self.assertEqual(self.game.status, Game.Status.FINISHED)

        winner = self.game.participants.get(user=self.host)
        loser = self.game.participants.get(user=self.guest)

        self.assertEqual(winner.status, GameParticipant.Status.SUCCEEDED)
        self.assertEqual(winner.current_page_id, 233075)
        self.assertEqual(winner.move_count, 2)
        self.assertIsNotNone(winner.elapsed_ms)

        self.assertEqual(loser.status, GameParticipant.Status.LOST)
        self.assertEqual(loser.current_page_id, 1249)
        self.assertEqual(loser.move_count, 1)
        self.assertIsNone(loser.elapsed_ms)

        self.assertEqual(
            self.game.participants.filter(
                status__in=["succeeded", "won_forfeit"],
            ).count(),
            1,
        )

        # Deux déplacements initiaux, une seule arrivée enregistrée.
        self.assertEqual(
            GameMove.objects.filter(participant__game=self.game).count(),
            3,
        )
        self.assertEqual(
            GameMove.objects.filter(
                participant__game=self.game,
                target_page_id=233075,
            ).count(),
            1,
        )

        self.assertEqual(winner.finished_at, self.game.finished_at)
        self.assertEqual(loser.finished_at, self.game.finished_at)