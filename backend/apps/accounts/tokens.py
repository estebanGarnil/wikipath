
import json

from django.conf import settings
from django.core import signing
from django.utils.crypto import salted_hmac, constant_time_compare


TOKEN_SALT = "wikipath.accounts.email-verification.v1"


def verification_state(user):
    value = json.dumps([
        user.pk,
        user.email.strip().lower(),
        user.password,
        user.is_active,
    ])

    return salted_hmac(
        TOKEN_SALT + ".state",
        value,
        algorithm="sha256",
    ).hexdigest()


def make_verification_token(user):
    return signing.dumps(
        {
            "uid": user.pk,
            "state": verification_state(user),
        },
        salt=TOKEN_SALT,
    )


def decode_verification_token(token):
    payload = signing.loads(
        token,
        salt=TOKEN_SALT,
        max_age=settings.EMAIL_VERIFICATION_TIMEOUT,
    )

    if (
        not isinstance(payload, dict)
        or type(payload.get("uid")) is not int
        or not isinstance(payload.get("state"), str)
    ):
        raise signing.BadSignature("Invalid token")

    return payload


def check_verification_state(user, payload):
    return (
        not user.is_active
        and bool(user.email)
        and constant_time_compare(
            payload["state"],
            verification_state(user),
        )
    )
