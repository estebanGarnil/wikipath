
import logging

from django.contrib.auth import get_user_model
from django.core import signing
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .account_access import (
    lock_session_account,
    mark_account_activity,
    password_matches,
    protected_account,
)

from .email_change import (
    check_email_change_state,
    decode_email_change_token,
    send_email_change_confirmation,
    send_email_change_notification,
)

from .models import UserProfile

from .security import (
    consume_limit_strict,
    reserve_cooldown,
    security_key,
)

from .settings_serializers import (
    ChangeEmailSerializer,
    ChangeUsernameSerializer,
    ConfirmEmailChangeSerializer,
)

from .throttles import AccountThrottle


User = get_user_model()
logger = logging.getLogger(__name__)


class AccountSettingsThrottle(AccountThrottle):

    scope = "account_settings"
    rate = "60/minute"


class AccountModificationThrottle(AccountThrottle):

    scope = "account_modification"
    rate = "10/minute"


def serialize_settings(user, profile):

    profile.user = user

    return {
        "id": user.pk,
        "username": user.get_username(),
        "email": user.email,
        "email_verified": profile.email_is_verified,

        "date_joined": (
            user.date_joined.isoformat()
        ),

        "last_activity_at": (
            profile.last_activity_at.isoformat()
            if profile.last_activity_at
            else None
        ),

        "last_login": (
            user.last_login.isoformat()
            if user.last_login
            else None
        ),
    }


def modification_limit(user):

    return consume_limit_strict(
        scope="account-modification",
        identity=f"user:{user.pk}",
        limit=10,
        window=900,
    )


def too_many_attempts():

    return Response({
        "detail": (
            "Trop de tentatives. "
            "Veuillez réessayer ultérieurement."
        ),
    }, status=429)


def incorrect_password():

    return Response({
        "detail": (
            "Le mot de passe actuel est incorrect."
        ),
    }, status=400)


def invalid_email_change():

    return Response({
        "detail": (
            "Ce lien est invalide, a expiré ou "
            "ne correspond pas à votre compte."
        ),
    }, status=400)


def notify_email_change_confirmation(
    user,
    profile,
    new_email,
):

    try:

        send_email_change_confirmation(
            user,
            profile,
            new_email,
        )

    except Exception as exc:

        logger.warning(
            "Email change delivery failed: "
            "user_id=%s error=%s",
            user.pk,
            type(exc).__name__,
        )


def notify_previous_email(user, old_email):

    try:

        send_email_change_notification(
            user,
            old_email,
        )

    except Exception as exc:

        logger.warning(
            "Email change notification failed: "
            "user_id=%s error=%s",
            user.pk,
            type(exc).__name__,
        )


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class AccountSettingsView(APIView):

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AccountSettingsThrottle]

    def get(self, request):

        profile, _ = UserProfile.objects.get_or_create(
            user=request.user,
        )

        return Response(
            serialize_settings(
                request.user,
                profile,
            )
        )


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class ChangeUsernameView(APIView):

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AccountModificationThrottle]

    def post(self, request):

        serializer = ChangeUsernameSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        if protected_account(request.user):

            return Response({
                "detail": (
                    "Cette modification est indisponible."
                ),
            }, status=403)

        if not modification_limit(request.user):
            return too_many_attempts()

        data = serializer.validated_data
        username = data["username"]

        try:

            with transaction.atomic():

                user, profile = lock_session_account(
                    request,
                    require_verified=False,
                )

                if not password_matches(
                    user,
                    data["current_password"],
                ):
                    return incorrect_password()

                if User.objects.filter(
                    username=username,
                ).exclude(pk=user.pk).exists():

                    return Response({
                        "username": (
                            "Ce pseudonyme est déjà utilisé."
                        ),
                    }, status=400)

                user.username = username

                user.save(update_fields=[
                    "username",
                ])

                mark_account_activity(profile)

                return Response(
                    serialize_settings(
                        user,
                        profile,
                    )
                )

        except IntegrityError:

            return Response({
                "username": (
                    "Ce pseudonyme est indisponible."
                ),
            }, status=400)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class ChangeEmailView(APIView):

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AccountModificationThrottle]

    def post(self, request):

        serializer = ChangeEmailSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        if protected_account(request.user):

            return Response({
                "detail": (
                    "Cette modification est indisponible."
                ),
            }, status=403)

        if not modification_limit(request.user):
            return too_many_attempts()

        data = serializer.validated_data
        new_email = data["email"]

        generic_response = {
            "detail": (
                "Si cette adresse peut être utilisée, "
                "un lien de confirmation pourra "
                "vous être envoyé."
            ),
        }

        with transaction.atomic():

            user, profile = lock_session_account(
                request,
                require_verified=False,
            )

            if not password_matches(
                user,
                data["current_password"],
            ):
                return incorrect_password()

            if not profile.email_is_verified:

                return Response({
                    "detail": (
                        "Votre adresse actuelle "
                        "doit être vérifiée."
                    ),
                }, status=400)

            if new_email == user.email.strip().lower():

                return Response({
                    "email": (
                        "Cette adresse est déjà "
                        "associée à votre compte."
                    ),
                }, status=400)

            if not consume_limit_strict(
                scope="email-change-request",
                identity=f"user:{user.pk}",
                limit=3,
                window=3600,
            ):
                return too_many_attempts()

            mark_account_activity(profile)

            if User.objects.filter(
                email__iexact=new_email,
            ).exclude(pk=user.pk).exists():

                return Response(
                    generic_response,
                    status=202,
                )

            cooldown_key = security_key(
                "email-change-recipient",
                new_email,
            )

            if not reserve_cooldown(
                cooldown_key,
                timeout=300,
            ):

                return Response(
                    generic_response,
                    status=202,
                )

            # L'envoi SMTP intervient après la
            # validation de la transaction.

            transaction.on_commit(
                lambda: notify_email_change_confirmation(
                    user,
                    profile,
                    new_email,
                )
            )

        return Response(
            generic_response,
            status=202,
        )


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class ConfirmEmailChangeView(APIView):

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AccountModificationThrottle]

    def post(self, request):

        serializer = ConfirmEmailChangeSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        if protected_account(request.user):
            return invalid_email_change()

        if not modification_limit(request.user):
            return too_many_attempts()

        data = serializer.validated_data

        try:

            payload = decode_email_change_token(
                data["token"],
            )

        except signing.BadSignature:

            return invalid_email_change()

        if payload["uid"] != request.user.pk:
            return invalid_email_change()

        try:

            with transaction.atomic():

                user, profile = lock_session_account(
                    request,
                    require_verified=False,
                )

                if not check_email_change_state(
                    user,
                    profile,
                    payload,
                ):
                    return invalid_email_change()

                if not password_matches(
                    user,
                    data["current_password"],
                ):
                    return incorrect_password()

                new_email = payload["email"]

                if User.objects.filter(
                    email__iexact=new_email,
                ).exclude(pk=user.pk).exists():

                    return invalid_email_change()

                old_email = user.email

                user.email = new_email

                user.save(update_fields=[
                    "email",
                ])

                now = timezone.now()

                profile.email_verified_at = now
                profile.email_verified_for = new_email
                profile.last_activity_at = now
                profile.inactivity_warning_sent_at = None

                profile.save(update_fields=[
                    "email_verified_at",
                    "email_verified_for",
                    "last_activity_at",
                    "inactivity_warning_sent_at",
                ])

                transaction.on_commit(
                    lambda: notify_previous_email(
                        user,
                        old_email,
                    )
                )

                return Response({
                    "updated": True,
                    "detail": (
                        "Votre adresse e-mail "
                        "a été modifiée."
                    ),
                    "account": serialize_settings(
                        user,
                        profile,
                    ),
                })

        except IntegrityError:

            return invalid_email_change()
