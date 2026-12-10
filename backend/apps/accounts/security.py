
import logging
import time

from django.conf import settings
from django.core.cache import cache
from django.utils.crypto import salted_hmac

from rest_framework.exceptions import APIException


logger = logging.getLogger(__name__)


class SecurityUnavailable(APIException):

    status_code = 503

    default_detail = (
        "Le service de sécurité est temporairement "
        "indisponible. Veuillez réessayer ultérieurement."
    )

    default_code = "security_unavailable"


def security_key(scope, identity):
    digest = salted_hmac(
        "wikipath.accounts.security",
        str(identity),
        algorithm="sha256",
    ).hexdigest()

    return f"accounts:security:{scope}:{digest}"


def window_remaining(window):
    now = int(time.time())

    return window - (now % window)


def consume_limit_strict(
    scope,
    identity,
    limit,
    window,
):
    """
    Consomme une tentative dans une fenêtre fixe.

    Retourne :
        True : tentative autorisée.
        False : limite dépassée.

    Lève SecurityUnavailable si le cache
    de sécurité est indisponible.
    """

    if limit < 1 or window < 1:
        raise ValueError(
            "Configuration de limitation invalide."
        )

    now = int(time.time())
    bucket = now // window
    timeout = window - (now % window) + 2

    key = security_key(
        scope,
        f"{identity}:{bucket}",
    )

    try:
        for _ in range(3):

            if cache.add(
                key,
                1,
                timeout=timeout,
            ):
                return True

            try:
                count = cache.incr(key)

                return count <= limit

            except ValueError:
                # La clé a éventuellement expiré
                # entre add() et incr().
                continue

        raise RuntimeError(
            "Impossible d'initialiser le compteur."
        )

    except Exception as exc:
        logger.error(
            "Security counter unavailable: "
            "scope=%s error=%s",
            scope,
            type(exc).__name__,
        )

        raise SecurityUnavailable() from exc


def consume_limit(
    scope,
    identity,
    limit,
    window,
):
    """
    Variante compatible avec les services existants.

    Refuse l'opération en cas d'indisponibilité
    du compteur.
    """

    try:
        return consume_limit_strict(
            scope,
            identity,
            limit,
            window,
        )

    except SecurityUnavailable:
        return False


def reserve_cooldown(key, timeout):
    """
    Réserve un délai entre deux opérations.

    Une indisponibilité du cache ne doit jamais
    permettre de contourner ce délai.
    """

    try:
        return cache.add(
            key,
            True,
            timeout=timeout,
        )

    except Exception as exc:
        logger.error(
            "Security cooldown unavailable: error=%s",
            type(exc).__name__,
        )

        raise SecurityUnavailable() from exc


def allow_login_attempt(
    identity,
    client_ip=None,
    *,
    strict=False,
):
    """
    Limite les tentatives par combinaison compte/IP,
    puis globalement pour le compte.
    """

    consume = (
        consume_limit_strict
        if strict
        else consume_limit
    )

    window = settings.LOGIN_ATTEMPT_WINDOW

    if client_ip is not None:

        allowed = consume(
            scope="login-account-ip",
            identity=f"{identity}:{client_ip}",
            limit=settings.LOGIN_ATTEMPT_PER_IP_LIMIT,
            window=window,
        )

        if not allowed:
            return False

    return consume(
        scope="login",
        identity=identity,
        limit=settings.LOGIN_ATTEMPT_LIMIT,
        window=window,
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
