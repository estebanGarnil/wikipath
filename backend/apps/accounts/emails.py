
import logging

from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.tokens import (
    default_token_generator,
)
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .security import reserve_email_slot
from .tokens import make_verification_token


logger = logging.getLogger(__name__)


def send_account_email(*, category, **kwargs):
    """
    Envoie un courriel transactionnel après
    vérification des quotas SMTP.

    Chaque appel doit préciser sa catégorie.
    """

    recipients = kwargs.get("recipient_list", [])

    # Un appel correspond à un seul destinataire.
    # Cela permet de maintenir des quotas cohérents.
    if len(recipients) != 1:

        raise ValueError(
            "Un courriel transactionnel doit "
            "avoir exactement un destinataire."
        )

    if not reserve_email_slot(category):

        logger.warning(
            "Account email refused: "
            "category=%s quota unavailable",
            category,
        )

        return 0

    return send_mail(**kwargs)


def send_verification_email(user):

    token = make_verification_token(user)

    query = urlencode({
        "token": token,
    })

    verification_url = (
        f"{settings.PUBLIC_ORIGIN}"
        f"/#/verification-email?{query}"
    )

    message = render_to_string(
        "accounts/verification_email.txt",
        {
            "username": user.get_username(),
            "verification_url": verification_url,
            "validity_hours": (
                settings.EMAIL_VERIFICATION_TIMEOUT
                // 3600
            ),
        },
    )

    return send_account_email(
        category="verification",
        subject=(
            "Wikipath — Confirmez votre adresse e-mail"
        ),
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def try_send_verification_email(user):

    try:

        return send_verification_email(user) == 1

    except Exception as exc:

        logger.warning(
            "Verification email delivery failed: "
            "user_id=%s error=%s",
            user.pk,
            type(exc).__name__,
        )

        return False


def send_password_reset_email(user):

    uid = urlsafe_base64_encode(
        force_bytes(user.pk),
    )

    token = default_token_generator.make_token(
        user,
    )

    query = urlencode({
        "uid": uid,
        "token": token,
    })

    reset_url = (
        f"{settings.PUBLIC_ORIGIN}"
        f"/#/reinitialisation-mot-de-passe?{query}"
    )

    message = render_to_string(
        "accounts/password_reset_email.txt",
        {
            "username": user.get_username(),
            "reset_url": reset_url,
            "validity_minutes": (
                settings.PASSWORD_RESET_TIMEOUT
                // 60
            ),
        },
    )

    return send_account_email(
        category="recovery",
        subject=(
            "Wikipath — Réinitialisation "
            "de votre mot de passe"
        ),
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
