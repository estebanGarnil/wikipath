import os
import re

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403


def required_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(
            f"La variable {name} est obligatoire en production."
        )
    return value


DEBUG = False

# Une clé propre à la production, différente de celle du développement.
SECRET_KEY = required_env("DJANGO_SECRET_KEY")

if (
    len(SECRET_KEY) < 50
    or len(set(SECRET_KEY)) < 5
    or SECRET_KEY.startswith("django-insecure-")
    or SECRET_KEY == "wikipath-django-dev-secret-change-me"
):
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY doit être une longue clé aléatoire."
    )


# Exemple : wikipath.io ou www.wikipath.io.
# Un seul domaine canonique ; Nginx gérera les autres redirections.
PUBLIC_HOST = required_env("DJANGO_PUBLIC_HOST").lower()

hostname_pattern = (
    r"(?=.{1,253}\Z)"
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+"
)

if not re.fullmatch(hostname_pattern, PUBLIC_HOST):
    raise ImproperlyConfigured(
        "DJANGO_PUBLIC_HOST doit contenir uniquement un nom de domaine, "
        "sans protocole, port, chemin ou joker."
    )

ALLOWED_HOSTS = [PUBLIC_HOST]
PUBLIC_ORIGIN = f"https://{PUBLIC_HOST}"

CSRF_TRUSTED_ORIGINS = [PUBLIC_ORIGIN]
WEBSOCKET_ALLOWED_ORIGINS = [PUBLIC_ORIGIN]


# Caddy termine HTTPS ; Nginx transmet son en-tête au backend.
# Aucun port du backend ou de Nginx n'est publié sur l'hôte.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = False
SECURE_SSL_REDIRECT = True

# Commencer avec une durée courte, puis augmenter après validation HTTPS.
SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"


SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_DOMAIN = None
SESSION_COOKIE_PATH = "/"
SESSION_COOKIE_NAME = "__Host-wikipath-session"
SESSION_COOKIE_AGE = 14 * 24 * 60 * 60

CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_DOMAIN = None
CSRF_COOKIE_PATH = "/"
CSRF_COOKIE_NAME = "__Host-wikipath-csrf"

# Le frontend récupère le jeton via /api/auth/csrf/.
# Il n'a pas besoin de lire directement le cookie.


# Aucune valeur de secours pour le mot de passe de production.
DATABASES["default"]["PASSWORD"] = required_env("DB_PASSWORD")

# Connexions persistantes désactivées pour ASGI.
DATABASES["default"]["CONN_MAX_AGE"] = 0
DATABASES["default"]["OPTIONS"] = {
    **DATABASES["default"].get("OPTIONS", {}),
    "connect_timeout": 5,
}

NEO4J_PASSWORD = required_env("NEO4J_PASSWORD")


# Redis pour Channels ; conserver l'absence de timeout de lecture,
# nécessaire aux attentes bloquantes du channel layer.
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [
                {
                    "address": required_env("REDIS_URL"),
                    "socket_connect_timeout": 5,
                    "socket_timeout": None,
                },
            ],
        },
    },
}

# Cache partagé, sur une base Redis distincte de Channels.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": required_env("REDIS_CACHE_URL"),
        "KEY_PREFIX": "wikipath",
        "TIMEOUT": 300,
        "OPTIONS": {
            "socket_connect_timeout": 5,
            "socket_timeout": 5,
        },
    },
}

CACHES["security"] = {
    "BACKEND": (
        "django.core.cache.backends.redis.RedisCache"
    ),
    "LOCATION": required_env("REDIS_SECURITY_URL"),
    "KEY_PREFIX": "wikipath-security",
    "TIMEOUT": 300,
    "OPTIONS": {
        "socket_connect_timeout": 5,
        "socket_timeout": 5,
    },
}

# Les sessions restent dans PostgreSQL.
SESSION_ENGINE = "django.contrib.sessions.backends.db"


# Les écritures API ne transportent que de petits objets JSON.
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 100

# Pas d'interface navigable DRF en production.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
}

# Transactional emails

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

EMAIL_HOST = required_env("EMAIL_HOST")
EMAIL_HOST_USER = required_env("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = required_env("EMAIL_HOST_PASSWORD")

EMAIL_PORT = int(os.getenv("EMAIL_PORT", "465"))
DEFAULT_FROM_EMAIL = required_env("DEFAULT_FROM_EMAIL")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

if EMAIL_USE_TLS == EMAIL_USE_SSL:
    raise ImproperlyConfigured(
        "Activez exactement un mode de chiffrement SMTP : TLS ou SSL."
    )

if EMAIL_USE_SSL and EMAIL_PORT != 465:
    raise ImproperlyConfigured(
        "Le port SMTP SSL attendu est 465."
    )

if EMAIL_USE_TLS and EMAIL_PORT != 587:
    raise ImproperlyConfigured(
        "Le port SMTP STARTTLS attendu est 587."
    )

if EMAIL_TIMEOUT <= 0:
    raise ImproperlyConfigured(
        "EMAIL_TIMEOUT doit être strictement positif."
    )

TRUST_PROXY_CLIENT_IP = True