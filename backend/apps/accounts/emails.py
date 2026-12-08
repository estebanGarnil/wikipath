
import logging

from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

from .tokens import make_verification_token


logger = logging.getLogger(__name__)


def send_verification_email(user):
    token = make_verification_token(user)

    query = urlencode({"token": token})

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
                settings.EMAIL_VERIFICATION_TIMEOUT // 3600
            ),
        },
    )

    return send_mail(
        subject="Wikipath — Confirmez votre adresse e-mail",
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
            "Verification email delivery failed: user_id=%s error=%s",
            user.pk,
            type(exc).__name__,
        )
        return False
