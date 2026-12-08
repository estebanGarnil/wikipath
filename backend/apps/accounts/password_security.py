
import logging

from django.conf import settings
from django.contrib.auth import (
    HASH_SESSION_KEY,
    get_user_model,
    update_session_auth_hash,
)
from django.contrib.auth.password_validation import (
    validate_password,
)
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .emails import send_account_email
from .models import UserProfile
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


User = get_user_model()
logger = logging.getLogger(__name__)


def notify_security_change(user, action):
    if not user.email:
        return

    if action == "password":
        subject = (
            "Wikipath — Votre mot de passe a été modifié"
        )

        description = (
            "Le mot de passe associé à votre compte "
            "Wikipath vient d'être modifié."
        )

    else:
        subject = (
            "Wikipath — Vos autres sessions ont été invalidées"
        )

        description = (
            "Une demande de déconnexion de vos autres "
            "sessions Wikipath a été effectuée."
        )

    message = (
        f"Bonjour {user.get_username()},\n\n"
        f"{description}\n\n"
        "Si vous n'êtes pas à l'origine de cette action, "
        "nous vous recommandons de réinitialiser "
        "votre mot de passe.\n\n"
        f"{settings.PUBLIC_ORIGIN}\n\n"
        "Vous pouvez également nous contacter à "
        "contact@explorewikipath.com.\n\n"
        "Wikipath"
    )

    try:
        delivered = send_account_email(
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

    except Exception as exc:
        logger.warning(
            "Security notification failed: "
            "user_id=%s error=%s",
            user.pk,
            type(exc).__name__,
        )


def unavailable_account():
    return Response({
        "detail": (
            "Cette opération est indisponible "
            "ou votre session n'est plus valide."
        ),
    }, status=403)


def change_credentials(request, data, action):
    if protected_account(request.user):
        return unavailable_account()

    if not modification_limit(request.user):
        return too_many_attempts()

    try:
        with transaction.atomic():
            user = (
                User.objects
                .select_for_update()
                .get(
                    pk=request.user.pk,
                    is_active=True,
                )
            )

            profile = (
                UserProfile.objects
                .select_for_update()
                .get(user=user)
            )

            if (
                protected_account(user)
                or not profile.email_is_verified
            ):
                return unavailable_account()

            session_hash = request.session.get(
                HASH_SESSION_KEY,
                "",
            )

            # Revérifier la session sous verrou.
            # Une autre requête a pu modifier le mot
            # de passe depuis l'authentification initiale.
            if not constant_time_compare(
                session_hash,
                user.get_session_auth_hash(),
            ):
                return unavailable_account()

            if not user.check_password(
                data["current_password"]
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
                # Même mot de passe, nouveau sel.
                password = data["current_password"]

            user.set_password(password)
            user.save(update_fields=["password"])

            profile.last_activity_at = timezone.now()
            profile.inactivity_warning_sent_at = None

            profile.save(update_fields=[
                "last_activity_at",
                "inactivity_warning_sent_at",
            ])

        # La session courante reçoit le nouveau hash
        # et une nouvelle clé de session.
        update_session_auth_hash(request, user)

        transaction.on_commit(
            lambda: notify_security_change(user, action)
        )

    except (
        User.DoesNotExist,
        UserProfile.DoesNotExist,
    ):
        return unavailable_account()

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
