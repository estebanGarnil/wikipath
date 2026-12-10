
import calendar
import logging

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .emails import send_account_email
from .models import UserProfile
from .personal_data import (
    ActiveGamesError,
    delete_personal_data,
)


User = get_user_model()
logger = logging.getLogger(__name__)


def add_calendar_months(value, months):
    """
    Ajoute des mois calendaires en tenant compte
    du nombre de jours du mois de destination.
    """

    month_index = value.month - 1 + months

    year = value.year + month_index // 12
    month = month_index % 12 + 1

    last_day = calendar.monthrange(year, month)[1]

    return value.replace(
        year=year,
        month=month,
        day=min(value.day, last_day),
    )


def last_known_activity(user, profile):
    dates = [
        user.date_joined,
        user.last_login,
        profile.last_activity_at,
        profile.email_verified_at,
    ]

    return max(
        value
        for value in dates
        if value is not None
    )


def eligible_account(user, profile):
    return (
        user.is_active
        and not user.is_staff
        and not user.is_superuser
        and profile.email_is_verified
        and profile.terms_accepted_at is not None
    )


def valid_warning(user, profile):
    warning = profile.inactivity_warning_sent_at

    if warning is None:
        return False

    return warning >= last_known_activity(
        user,
        profile,
    )


def inactivity_action(user, profile, now):
    """
    Détermine l'action à réaliser sans modifier
    les données.
    """

    if not eligible_account(user, profile):
        return "ignore"

    last_activity = last_known_activity(
        user,
        profile,
    )

    warning_at = add_calendar_months(
        last_activity,
        settings.INACTIVITY_WARNING_MONTHS,
    )

    deletion_at = add_calendar_months(
        last_activity,
        settings.INACTIVITY_DELETION_MONTHS,
    )

    if now < warning_at:
        return "ignore"

    if not valid_warning(user, profile):
        return "warn"

    grace_period_end = (
        profile.inactivity_warning_sent_at
        + timedelta(
            days=settings.INACTIVITY_GRACE_DAYS,
        )
    )

    if now >= max(deletion_at, grace_period_end):
        return "delete"

    return "wait"


def earliest_deletion_date(user, profile, warning_at):
    last_activity = last_known_activity(
        user,
        profile,
    )

    return max(
        add_calendar_months(
            last_activity,
            settings.INACTIVITY_DELETION_MONTHS,
        ),
        warning_at + timedelta(
            days=settings.INACTIVITY_GRACE_DAYS,
        ),
    )


def send_inactivity_warning(user, profile, now):
    deletion_at = earliest_deletion_date(
        user,
        profile,
        now,
    )

    date_label = timezone.localtime(
        deletion_at,
    ).strftime("%d/%m/%Y")

    message = (
        f"Bonjour {user.get_username()},\n\n"
        "Votre compte Wikipath est inactif "
        "depuis plusieurs mois.\n\n"
        "Conformément à notre politique de "
        "conservation des données, votre compte "
        "et les données personnelles associées "
        "pourront être supprimés à partir du "
        f"{date_label}.\n\n"
        "Pour conserver votre compte, il vous "
        "suffit de vous reconnecter à Wikipath "
        "avant cette date.\n\n"
        "Vous pourrez également exporter vos "
        "données depuis les paramètres du compte.\n\n"
        f"{settings.PUBLIC_ORIGIN}\n\n"
        "Si vous ne souhaitez plus utiliser "
        "Wikipath, aucune action n'est nécessaire.\n\n"
        "Wikipath\n"
        "contact@explorewikipath.com"
    )

    try:
        delivered = send_account_email(
            category="inactivity",
            subject=(
                "Wikipath — Votre compte est inactif"
            ),
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )

        return delivered == 1

    except Exception as exc:
        logger.warning(
            "Inactivity warning failed: "
            "user_id=%s error=%s",
            user.pk,
            type(exc).__name__,
        )

        return False


@transaction.atomic
def process_inactive_account(
    user_id,
    *,
    now,
    execute=False,
    allow_deletion=False,
    allow_warning=True,
):
    """
    Traite un compte après verrouillage et
    nouvelle vérification de son état.
    """

    user = (
        User.objects.select_for_update()
        .filter(pk=user_id)
        .first()
    )

    if user is None:
        return "ignored"

    profile = (
        UserProfile.objects.select_for_update()
        .filter(user_id=user_id)
        .first()
    )

    if profile is None:
        return "ignored"

    action = inactivity_action(
        user,
        profile,
        now,
    )

    if action == "ignore":
        return "ignored"

    if action == "wait":
        return "waiting"

    if action == "warn":

        if not execute:
            return "would_warn"

        if not allow_warning:
            return "warning_deferred"

        if not send_inactivity_warning(
            user,
            profile,
            now,
        ):
            return "warning_failed"

        profile.inactivity_warning_sent_at = (
            timezone.now()
        )

        profile.save(update_fields=[
            "inactivity_warning_sent_at",
        ])

        return "warned"

    if action == "delete":

        if not execute:
            return "would_delete"

        if not allow_deletion:
            return "deletion_disabled"

        try:
            delete_personal_data(user)

        except ActiveGamesError:
            return "active_games"

        return "deleted"

    return "ignored"
