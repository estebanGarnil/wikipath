
from django.conf import settings
from apps.accounts.emails import send_account_email
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.core.exceptions import ValidationError



class Command(BaseCommand):
    help = "Teste la configuration SMTP de Wikipath."

    def add_arguments(self, parser):
        parser.add_argument(
            "recipient",
            type=str,
            help="Adresse e-mail destinataire.",
        )

    def handle(self, *args, **options):
        recipient = options["recipient"].strip()

        try:
            validate_email(recipient)
        except ValidationError as exc:
            raise CommandError(
                "L'adresse e-mail destinataire est invalide."
            ) from exc

        self.stdout.write(
            f"Serveur SMTP : {settings.EMAIL_HOST}"
        )

        self.stdout.write(
            f"Port SMTP : {settings.EMAIL_PORT}"
        )

        try:
            sent = send_account_email(
                category="security",
                subject="Wikipath — Test de messagerie",
                message=(
                    "Bonjour,\n\n"
                    "Ce message confirme que le service "
                    "de messagerie de Wikipath fonctionne.\n\n"
                    "L'équipe Wikipath"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient],
                fail_silently=False,
            )
        except Exception as exc:
            raise CommandError(
                f"Échec de l'envoi SMTP ({type(exc).__name__})."
            ) from None

        if sent != 1:
            raise CommandError(
                "Le message n'a pas été envoyé."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Le serveur SMTP a accepté le message."
            )
        )
