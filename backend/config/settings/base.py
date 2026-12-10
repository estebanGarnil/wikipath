from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "wikipath-django-dev-secret-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "False").lower() in ("true", "1", "yes")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "DJANGO_ALLOWED_HOSTS",
        "127.0.0.1,localhost",
    ).split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.core",
    "rest_framework",
    "apps.articles.apps.ArticlesConfig",
    "django.contrib.postgres",
    "apps.reader.apps.ReaderConfig",
    "apps.accounts.apps.AccountsConfig",
    "apps.explorations.apps.ExplorationsConfig",
    "apps.games.apps.GamesConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.LastActivityMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": (
            "django.template.backends.django.DjangoTemplates"
        ),
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                (
                    "django.template.context_processors."
                    "request"
                ),
                (
                    "django.contrib.auth.context_processors."
                    "auth"
                ),
                (
                    "django.contrib.messages."
                    "context_processors.messages"
                ),
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME", "wikipath"),
        "USER": os.getenv("DB_USER", "wikipath"),
        "PASSWORD": os.getenv("DB_PASSWORD","wikipath-postgres-dev",),
        "HOST": os.getenv("DB_HOST", "db"),
        "PORT": os.getenv("DB_PORT", "5432"),
    }
}

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Europe/Paris"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://neo4j:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ["NEO4J_PASSWORD"]
NEO4J_DATABASE = os.environ.get("NEO4J_DATABASE", "neo4j")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
}

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
        "OPTIONS": {"min_length": 12},
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [
                {
                    "address": os.getenv(
                        "REDIS_URL",
                        "redis://redis:6379/0",
                    ),
                    "socket_connect_timeout": 5,
                    "socket_timeout": None,
                },
            ],
        },
    },
}

WEBSOCKET_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "DJANGO_WEBSOCKET_ALLOWED_ORIGINS",
        ",".join(CSRF_TRUSTED_ORIGINS),
    ).split(",")
    if origin.strip()
]

# Email configuration

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

EMAIL_HOST = os.getenv("EMAIL_HOST", "mailpit")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "1025"))

EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")

EMAIL_USE_TLS = os.getenv(
    "EMAIL_USE_TLS", "False"
).lower() in ("true", "1", "yes")

EMAIL_USE_SSL = os.getenv(
    "EMAIL_USE_SSL", "False"
).lower() in ("true", "1", "yes")

EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "10"))

DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL",
    "Wikipath <contact@explorewikipath.com>",
)

SERVER_EMAIL = DEFAULT_FROM_EMAIL

PUBLIC_ORIGIN = os.getenv(
    "PUBLIC_ORIGIN",
    "http://localhost:5173",
).rstrip("/")

# Authentication token lifetimes (seconds)

EMAIL_VERIFICATION_TIMEOUT = 24 * 60 * 60
PASSWORD_RESET_TIMEOUT = 30 * 60

# Account security

TRUST_PROXY_CLIENT_IP = False

# Login security

LOGIN_ATTEMPT_LIMIT = 30
LOGIN_ATTEMPT_PER_IP_LIMIT = 5
LOGIN_ATTEMPT_WINDOW = 15 * 60

AUTH_EMAIL_HOURLY_LIMIT = 30
AUTH_EMAIL_DAILY_LIMIT = 100
AUTH_EMAIL_CATEGORY_LIMITS = {
    "verification": {
        "hourly": 10,
        "daily": 35,
    },
    "recovery": {
        "hourly": 8,
        "daily": 25,
    },
    "security": {
        "hourly": 8,
        "daily": 30,
    },
    "inactivity": {
        "hourly": 4,
        "daily": 10,
    },
}

# Account lifecycle

LAST_ACTIVITY_UPDATE_INTERVAL = 15 * 60

UNVERIFIED_ACCOUNT_RETENTION_DAYS = 7

# Account settings

EMAIL_CHANGE_TIMEOUT = 30 * 60

# Automatic maintenance

WAITING_DUEL_RETENTION_HOURS = 24

INACTIVITY_WARNING_MONTHS = 11
INACTIVITY_DELETION_MONTHS = 12
INACTIVITY_GRACE_DAYS = 30

INACTIVITY_MAX_WARNINGS_PER_RUN = 4