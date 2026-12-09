
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):

    help = "Exécute les tâches de maintenance de Wikipath."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
        )

        parser.add_argument(
            "--execute",
            action="store_true",
        )

        parser.add_argument(
            "--delete-inactive",
            action="store_true",
            help=(
                "Autorise la suppression des comptes "
                "inactifs éligibles."
            ),
        )

    def handle(self, *args, **options):
        execute = (
            options["execute"]
            and not options["dry_run"]
        )

        common_options = {
            "execute": execute,
            "dry_run": not execute,
            "stdout": self.stdout,
            "stderr": self.stderr,
        }

        self.stdout.write(
            self.style.SUCCESS(
                "Maintenance Wikipath"
            )
        )

        if not execute:
            self.stdout.write(
                self.style.WARNING(
                    "Simulation : aucune modification."
                )
            )

        self.stdout.write(
            "\n1. Salons de duel abandonnés"
        )

        call_command(
            "expire_waiting_duels",
            **common_options,
        )

        self.stdout.write(
            "\n2. Inscriptions non confirmées"
        )

        call_command(
            "purge_unverified_accounts",
            **common_options,
        )

        self.stdout.write(
            "\n3. Comptes inactifs"
        )

        call_command(
            "maintain_inactive_accounts",
            delete_inactive=options["delete_inactive"],
            **common_options,
        )

        self.stdout.write(
            "\n4. Sessions expirées"
        )

        if execute:
            call_command(
                "clearsessions",
                stdout=self.stdout,
                stderr=self.stderr,
            )
        else:
            self.stdout.write(
                "Nettoyage ignoré en mode simulation."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "\nMaintenance terminée."
            )
        )
