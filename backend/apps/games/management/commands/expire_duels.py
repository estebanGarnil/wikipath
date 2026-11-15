import logging
import signal
from threading import Event

from django.core.management.base import BaseCommand, CommandError
from django.db import (
    InterfaceError,
    OperationalError,
    close_old_connections,
    connections,
)

from apps.games.duel_expiration import expire_due_duels


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Termine les duels dont l'échéance est dépassée."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            help="Traiter un lot puis quitter.",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=1,
            help="Intervalle entre deux passages, en secondes.",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=100,
            help="Nombre maximal de parties traitées par passage.",
        )

    def handle(self, *args, **options):
        interval = options["interval"]
        batch_size = options["batch_size"]

        if interval < 1:
            raise CommandError("--interval doit être supérieur ou égal à 1.")

        if batch_size < 1:
            raise CommandError("--batch-size doit être positif.")

        if options["once"]:
            count = expire_due_duels(batch_size=batch_size)
            self.stdout.write(f"Duels expirés : {count}")
            return

        stopping = Event()

        def request_stop(signum, frame):
            stopping.set()

        previous_handlers = {
            signum: signal.signal(signum, request_stop)
            for signum in (signal.SIGTERM, signal.SIGINT)
        }

        self.stdout.write(
            f"Surveillance des duels active : passage toutes les "
            f"{interval} seconde(s)."
        )

        try:
            while not stopping.is_set():
                try:
                    close_old_connections()
                    count = expire_due_duels(batch_size=batch_size)

                    if count:
                        self.stdout.write(f"Duels expirés : {count}")

                except (OperationalError, InterfaceError):
                    logger.exception(
                        "PostgreSQL temporairement indisponible. "
                        "Nouvelle tentative au prochain passage."
                    )
                    connections.close_all()

                finally:
                    close_old_connections()

                stopping.wait(interval)

        finally:
            for signum, handler in previous_handlers.items():
                signal.signal(signum, handler)

            connections.close_all()
            self.stdout.write("Surveillance des duels arrêtée.")