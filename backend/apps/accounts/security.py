
import logging
import time

from django.conf import settings
from django.utils.crypto import salted_hmac

from rest_framework.exceptions import APIException
from django.core.cache import cache, caches

def get_security_cache():

    if "security" in settings.CACHES:
        return caches["security"]

    return cache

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
        cache = get_security_cache()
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
        cache = get_security_cache()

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



def reserve_email_slot(category):
    """
    Réserve un envoi SMTP dans les quotas
    de sa catégorie et les quotas globaux.

    Les quotas correspondent à des tentatives
    d'envoi et non aux messages effectivement reçus.
    """

    categories = settings.AUTH_EMAIL_CATEGORY_LIMITS

    if category not in categories:

        raise ValueError(
            f"Catégorie SMTP inconnue : {category}"
        )

    limits = categories[category]

    checks = [
        (
            "smtp-category-hourly",
            category,
            limits["hourly"],
            3600,
        ),
        (
            "smtp-category-daily",
            category,
            limits["daily"],
            86400,
        ),
        (
            "smtp-hourly",
            "global",
            settings.AUTH_EMAIL_HOURLY_LIMIT,
            3600,
        ),
        (
            "smtp-daily",
            "global",
            settings.AUTH_EMAIL_DAILY_LIMIT,
            86400,
        ),
    ]

    for scope, identity, limit, window in checks:

        if not consume_limit(
            scope=scope,
            identity=identity,
            limit=limit,
            window=window,
        ):
            return False

    return True
