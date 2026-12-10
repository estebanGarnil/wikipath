
import json

from urllib.parse import urlencode

from django.conf import settings
from django.core import signing
from django.template.loader import render_to_string
from django.utils.crypto import (
    constant_time_compare,
    salted_hmac,
)

from .emails import send_account_email


TOKEN_SALT = "wikipath.accounts.email-change.v1"


def email_change_state(user, profile):
    value = json.dumps([
        user.pk,
        user.email.strip().lower(),
        user.password,
        user.is_active,
        (
            profile.email_verified_at.isoformat()
            if profile.email_verified_at
            else None
        ),
    ])

    return salted_hmac(
        TOKEN_SALT + ".state",
        value,
        algorithm="sha256",
    ).hexdigest()


def make_email_change_token(user, profile, new_email):
    return signing.dumps(
        {
            "uid": user.pk,
            "email": new_email,
            "state": email_change_state(user, profile),
        },
        salt=TOKEN_SALT,
    )


def decode_email_change_token(token):
    payload = signing.loads(
        token,
        salt=TOKEN_SALT,
        max_age=settings.EMAIL_CHANGE_TIMEOUT,
    )

    if (
        not isinstance(payload, dict)
        or type(payload.get("uid")) is not int
        or not isinstance(payload.get("email"), str)
        or not isinstance(payload.get("state"), str)
    ):
        raise signing.BadSignature(
            "Invalid email change token"
        )

    return payload


def check_email_change_state(user, profile, payload):
    return (
        user.is_active
        and profile.email_is_verified
        and payload["uid"] == user.pk
        and constant_time_compare(
            payload["state"],
            email_change_state(user, profile),
        )
    )


def send_email_change_confirmation(
    user,
    profile,
    new_email,
):
    token = make_email_change_token(
        user,
        profile,
        new_email,
    )

    query = urlencode({
        "token": token,
    })

    confirmation_url = (
        f"{settings.PUBLIC_ORIGIN}"
        f"/#/confirmation-adresse-email?{query}"
    )

    message = render_to_string(
        "accounts/email_change.txt",
        {
            "username": user.get_username(),
            "confirmation_url": confirmation_url,
            "validity_minutes": (
                settings.EMAIL_CHANGE_TIMEOUT // 60
            ),
        },
    )

    return send_account_email(
        category="security",
        subject="Wikipath — Confirmez votre nouvelle adresse",
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[new_email],
        fail_silently=False,
    )


def send_email_change_notification(user, old_email):
    message = (
        f"Bonjour {user.get_username()},\n\n"
        "L'adresse e-mail associée à votre compte "
        "Wikipath vient d'être modifiée.\n\n"
        "Si vous n'êtes pas à l'origine de cette "
        "modification, contactez-nous à "
        "contact@explorewikipath.com.\n\n"
        "Wikipath\n"
        "https://explorewikipath.com"
    )

    return send_account_email(
        category="security",
        subject="Wikipath — Adresse e-mail modifiée",
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[old_email],
        fail_silently=False,
    )
