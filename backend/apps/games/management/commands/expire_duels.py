
import logging
import signal

from threading import Event

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from django.db import (
    InterfaceError,
    OperationalError,
    close_old_connections,
    connections,
)

from apps.games.duel_expiration import expire_due_duels
from apps.games.solo_expiration import expire_due_solos


logger = logging.getLogger(__name__)


class Command(BaseCommand):

    help = (
        "Termine les parties solo et les duels "
        "dont l'échéance est dépassée."
    )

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
            help="Intervalle entre deux passages.",
        )

        parser.add_argument(
            "--batch-size",
            type=int,
            default=100,
            help="Nombre maximal de parties par mode.",
        )

    def expire_games(self, batch_size):

        duels = expire_due_duels(
            batch_size=batch_size,
        )

        solos = expire_due_solos(
            batch_size=batch_size,
        )

        return duels, solos

    def handle(self, *args, **options):

        interval = options["interval"]
        batch_size = options["batch_size"]

        if interval < 1:

            raise CommandError(
                "--interval doit être supérieur "
                "ou égal à 1."
            )

        if batch_size < 1:

            raise CommandError(
                "--batch-size doit être positif."
            )

        if options["once"]:

            duels, solos = self.expire_games(
                batch_size,
            )

            self.stdout.write(
                f"Duels expirés : {duels}"
            )

            self.stdout.write(
                f"Solos expirés : {solos}"
            )

            return

        stopping = Event()

        def request_stop(signum, frame):
            stopping.set()

        previous_handlers = {
            signum: signal.signal(
                signum,
                request_stop,
            )
            for signum in (
                signal.SIGTERM,
                signal.SIGINT,
            )
        }

        self.stdout.write(
            "Surveillance des parties active : "
            f"passage toutes les {interval} seconde(s)."
        )

        try:

            while not stopping.is_set():

                try:

                    close_old_connections()

                    duels, solos = self.expire_games(
                        batch_size,
                    )

                    if duels:

                        self.stdout.write(
                            f"Duels expirés : {duels}"
                        )

                    if solos:

                        self.stdout.write(
                            f"Solos expirés : {solos}"
                        )

                except (
                    OperationalError,
                    InterfaceError,
                ):

                    logger.exception(
                        "PostgreSQL temporairement "
                        "indisponible. Nouvelle tentative "
                        "au prochain passage."
                    )

                    connections.close_all()

                finally:

                    close_old_connections()

                stopping.wait(interval)

        finally:

            for signum, handler in (
                previous_handlers.items()
            ):

                signal.signal(signum, handler)

            connections.close_all()

            self.stdout.write(
                "Surveillance des parties arrêtée."
            )
