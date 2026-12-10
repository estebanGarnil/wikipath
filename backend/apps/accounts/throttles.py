
from ipaddress import ip_address

from django.conf import settings

from rest_framework.throttling import BaseThrottle

from .security import (
    consume_limit_strict,
    window_remaining,
)


def get_client_ip(request):

    if getattr(
        settings,
        "TRUST_PROXY_CLIENT_IP",
        False,
    ):
        value = request.META.get(
            "HTTP_X_FORWARDED_FOR",
            "",
        ).strip()

    else:
        value = request.META.get(
            "REMOTE_ADDR",
            "",
        ).strip()

    try:
        return str(ip_address(value))

    except ValueError:
        return "unknown"


class AccountThrottle(BaseThrottle):
    """
    Limitation réseau atomique reposant sur
    les compteurs de sécurité du projet.

    Compatible avec les attributs scope et rate
    de nos classes existantes.
    """

    scope = None
    rate = None

    PERIODS = {
        "second": 1,
        "minute": 60,
        "hour": 3600,
        "day": 86400,
    }

    def __init__(self):
        self.retry_after = None

    def parse_rate(self):

        if not self.rate:
            raise ValueError(
                "Aucune limite configurée."
            )

        count, period = self.rate.split("/", 1)

        limit = int(count)
        window = self.PERIODS[period]

        if limit < 1:
            raise ValueError(
                "La limite doit être positive."
            )

        return limit, window

    def allow_request(self, request, view):

        limit, window = self.parse_rate()

        identity = get_client_ip(request)

        allowed = consume_limit_strict(
            scope=f"throttle-{self.scope}",
            identity=identity,
            limit=limit,
            window=window,
        )

        if not allowed:
            self.retry_after = window_remaining(
                window,
            )

        return allowed

    def wait(self):
        return self.retry_after


class RegisterThrottle(AccountThrottle):

    scope = "account_register"
    rate = "5/hour"


class VerifyEmailThrottle(AccountThrottle):

    scope = "account_verify"
    rate = "20/hour"


class ResendVerificationThrottle(AccountThrottle):

    scope = "account_resend"
    rate = "5/hour"


class LoginThrottle(AccountThrottle):

    scope = "account_login"
    rate = "15/minute"


class PasswordResetRequestThrottle(AccountThrottle):

    scope = "account_password_reset_request"
    rate = "5/hour"


class PasswordResetConfirmThrottle(AccountThrottle):

    scope = "account_password_reset_confirm"
    rate = "10/hour"
