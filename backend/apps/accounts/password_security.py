
import logging

from django.conf import settings
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import (
    validate_password,
)
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
from django.db import transaction
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .emails import send_account_email
from .settings_serializers import (
    ChangePasswordSerializer,
    CurrentPasswordSerializer,
)
from .settings_views import (
    AccountModificationThrottle,
    incorrect_password,
    modification_limit,
    protected_account,
    too_many_attempts,
)
from .account_access import (
    lock_session_account,
    mark_account_activity,
    password_matches,
)


logger = logging.getLogger(__name__)



def notify_security_change(user, action):

    notifications = {
        "password": {
            "subject": (
                "Wikipath — Votre mot de passe "
                "a été modifié"
            ),
            "description": (
                "Le mot de passe associé à votre "
                "compte Wikipath vient d'être modifié "
                "depuis les paramètres du compte."
            ),
        },

        "password_reset": {
            "subject": (
                "Wikipath — Votre mot de passe "
                "a été réinitialisé"
            ),
            "description": (
                "Le mot de passe associé à votre "
                "compte Wikipath vient d'être "
                "réinitialisé à l'aide d'un lien "
                "de récupération. Vos anciennes "
                "sessions ont été invalidées."
            ),
        },

        "sessions": {
            "subject": (
                "Wikipath — Vos autres sessions "
                "ont été invalidées"
            ),
            "description": (
                "Une demande de déconnexion "
                "de vos autres sessions Wikipath "
                "a été effectuée."
            ),
        },
    }

    if action not in notifications:

        raise ValueError(
            f"Notification de sécurité inconnue : {action}"
        )

    if not user.email:
        return False

    notification = notifications[action]

    subject = notification["subject"]
    description = notification["description"]

    message = (
        f"Bonjour {user.get_username()},\n\n"
        f"{description}\n\n"

        "Si vous êtes à l'origine de cette action, "
        "aucune intervention n'est nécessaire.\n\n"

        "Dans le cas contraire, nous vous recommandons "
        "de réinitialiser votre mot de passe et de "
        "contacter l'équipe Wikipath.\n\n"

        f"{settings.PUBLIC_ORIGIN}\n\n"

        "Contact : contact@explorewikipath.com\n\n"

        "Wikipath"
    )

    try:

        delivered = send_account_email(
            category="security",
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )

        if delivered != 1:

            logger.warning(
                "Security notification not delivered: "
                "user_id=%s action=%s",
                user.pk,
                action,
            )

            return False

        return True

    except Exception as exc:

        logger.warning(
            "Security notification failed: "
            "user_id=%s action=%s error=%s",
            user.pk,
            action,
            type(exc).__name__,
        )

        return False

def unavailable_account():
    return Response({
        "detail": (
            "Cette opération est indisponible "
            "ou votre session n'est plus valide."
        ),
    }, status=403)



def change_credentials(request, data, action):

    if action not in ("password", "sessions"):

        raise ValueError(
            "Action de sécurité inconnue."
        )

    if protected_account(request.user):
        return unavailable_account()

    if not modification_limit(request.user):
        return too_many_attempts()

    with transaction.atomic():

        user, profile = lock_session_account(
            request,
        )

        if not password_matches(
            user,
            data["current_password"],
        ):
            return incorrect_password()

        if action == "password":

            password = data["new_password"]

            try:

                validate_password(
                    password,
                    user=user,
                )

            except DjangoValidationError as exc:

                return Response({
                    "new_password": list(exc.messages),
                }, status=400)

        else:

            # Nouveau sel pour invalider les autres
            # sessions, sans changer le mot de passe.

            password = data["current_password"]

        user.set_password(password)

        user.save(update_fields=[
            "password",
        ])

        mark_account_activity(profile)

        # La session courante reçoit le nouveau hash.

        update_session_auth_hash(
            request,
            user,
        )

        transaction.on_commit(
            lambda: notify_security_change(
                user,
                action,
            )
        )

    if action == "password":

        detail = (
            "Votre mot de passe a été modifié. "
            "Vos autres sessions ont été invalidées."
        )

    else:

        detail = (
            "Vos autres sessions ont été invalidées. "
            "Vous restez connecté sur cet appareil."
        )

    return Response({
        "updated": True,
        "detail": detail,
    })


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class ChangePasswordView(APIView):

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AccountModificationThrottle]

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        return change_credentials(
            request,
            serializer.validated_data,
            action="password",
        )


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class RevokeOtherSessionsView(APIView):

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AccountModificationThrottle]

    def post(self, request):
        serializer = CurrentPasswordSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        return change_credentials(
            request,
            serializer.validated_data,
            action="sessions",
        )
