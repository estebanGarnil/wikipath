
from django.contrib.auth import (
    HASH_SESSION_KEY,
    SESSION_KEY,
    get_user_model,
)
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from rest_framework.exceptions import PermissionDenied

from .models import UserProfile


User = get_user_model()


def protected_account(user):
    return user.is_staff or user.is_superuser


def session_matches(request, user):
    """
    Vérifie que la session correspond toujours
    au compte et à son hash d'authentification actuel.
    """

    session_user_id = request.session.get(
        SESSION_KEY,
        "",
    )

    session_hash = request.session.get(
        HASH_SESSION_KEY,
        "",
    )

    return (
        user.is_active
        and str(session_user_id) == str(user.pk)
        and bool(session_hash)
        and constant_time_compare(
            session_hash,
            user.get_session_auth_hash(),
        )
    )


def password_matches(user, password):
    """
    Vérifie le mot de passe sans modifier
    automatiquement son hash en base.

    À utiliser pour les opérations de confirmation
    qui ne doivent pas modifier les identifiants.
    """

    return check_password(
        password,
        user.password,
    )


def lock_account(user_id):
    """
    Verrouille le compte puis son profil.

    Doit être appelé dans une transaction atomic().
    """

    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError(
            "Le verrouillage du compte nécessite "
            "une transaction active."
        )

    user = (
        User.objects.select_for_update()
        .get(pk=user_id)
    )

    profile = (
        UserProfile.objects.select_for_update()
        .get(user_id=user.pk)
    )

    # Évite de charger une deuxième instance User
    # depuis la relation du profil.
    profile.user = user

    return user, profile


def mark_account_activity(profile):
    """
    Enregistre une activité effective du compte
    et interrompt une éventuelle procédure
    de suppression pour inactivité.
    """

    profile.last_activity_at = timezone.now()
    profile.inactivity_warning_sent_at = None

    profile.save(update_fields=[
        "last_activity_at",
        "inactivity_warning_sent_at",
    ])


def lock_session_account(
    request,
    *,
    allow_protected=False,
    require_verified=True,
):
    """
    Verrouille le compte associé à la session
    et revérifie son autorisation.
    """

    try:
        user, profile = lock_account(
            request.user.pk,
        )

    except (
        User.DoesNotExist,
        UserProfile.DoesNotExist,
    ) as exc:
        raise PermissionDenied(
            "Compte indisponible."
        ) from exc

    if not session_matches(request, user):
        raise PermissionDenied(
            "Votre session n'est plus valide."
        )

    if (
        protected_account(user)
        and not allow_protected
    ):
        raise PermissionDenied(
            "Cette opération est indisponible."
        )

    if (
        require_verified
        and not profile.email_is_verified
    ):
        raise PermissionDenied(
            "Votre adresse e-mail doit être vérifiée."
        )

    return user, profile


def lock_active_actor(user):
    """
    Coordonne les écritures applicatives avec
    la suppression et la modification des comptes.

    Doit être appelé dans une transaction atomic(),
    avant de verrouiller les ressources métier.
    """

    try:

        current_user, profile = lock_account(
            user.pk,
        )

    except (
        User.DoesNotExist,
        UserProfile.DoesNotExist,
    ) as exc:

        raise PermissionDenied(
            "Compte indisponible."
        ) from exc

    if not current_user.is_active:

        raise PermissionDenied(
            "Compte indisponible."
        )

    if not constant_time_compare(
        user.get_session_auth_hash(),
        current_user.get_session_auth_hash(),
    ):

        raise PermissionDenied(
            "Votre session n'est plus valide."
        )

    return current_user, profile
