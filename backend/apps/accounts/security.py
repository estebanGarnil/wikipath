
import logging
import time

from django.conf import settings
from django.core.cache import cache
from django.utils.crypto import salted_hmac


logger = logging.getLogger(__name__)


def security_key(scope, identity):
    digest = salted_hmac(
        "wikipath.accounts.security",
        str(identity),
        algorithm="sha256",
    ).hexdigest()

    return f"accounts:security:{scope}:{digest}"


def consume_limit(scope, identity, limit, window):
    """
    Consomme une tentative dans une fenêtre fixe.

    Retourne False si la limite est dépassée ou si
    le service de limitation est indisponible.
    """
    now = int(time.time())
    bucket = now // window
    timeout = window - (now % window) + 2

    key = security_key(
        scope,
        f"{identity}:{bucket}",
    )

    try:
        for _ in range(3):
            if cache.add(key, 1, timeout=timeout):
                return True

            try:
                count = cache.incr(key)
                return count <= limit
            except ValueError:
                continue

        return False

    except Exception as exc:
        logger.error(
            "Security counter unavailable: scope=%s error=%s",
            scope,
            type(exc).__name__,
        )

        return False


def allow_login_attempt(identity):
    return consume_limit(
        scope="login",
        identity=identity,
        limit=settings.LOGIN_ATTEMPT_LIMIT,
        window=settings.LOGIN_ATTEMPT_WINDOW,
    )


def reserve_email_slot():
    if not consume_limit(
        scope="smtp-hourly",
        identity="global",
        limit=settings.AUTH_EMAIL_HOURLY_LIMIT,
        window=3600,
    ):
        return False

    return consume_limit(
        scope="smtp-daily",
        identity="global",
        limit=settings.AUTH_EMAIL_DAILY_LIMIT,
        window=86400,
    )
