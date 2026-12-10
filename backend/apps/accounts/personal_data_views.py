
from django.contrib.auth import (
    HASH_SESSION_KEY,
    get_user_model,
    logout,
)
from django.db import transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils.crypto import constant_time_compare
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect

from rest_framework import serializers
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import UserProfile

from .personal_data import (
    ActiveGamesError,
    delete_personal_data,
    export_personal_data,
)

from .security import consume_limit_strict

from .settings_serializers import (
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


class DeleteAccountSerializer(CurrentPasswordSerializer):

    confirmation = serializers.CharField(
        max_length=32,
        trim_whitespace=True,
    )

    def validate_confirmation(self, value):
        if value != "SUPPRIMER":
            raise serializers.ValidationError(
                "Saisissez SUPPRIMER pour confirmer."
            )

        return value


def session_matches(request, user):
    return constant_time_compare(
        request.session.get(HASH_SESSION_KEY, ""),
        user.get_session_auth_hash(),
    )


def unavailable_account():
    return Response({
        "detail": (
            "Cette opération est indisponible "
            "ou votre session n'est plus valide."
        ),
    }, status=403)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class PersonalDataExportView(APIView):

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AccountModificationThrottle]

    def post(self, request):
        serializer = CurrentPasswordSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        if not modification_limit(request.user):
            return too_many_attempts()

        try:
            user = User.objects.select_related(
                "profile",
            ).get(
                pk=request.user.pk,
                is_active=True,
            )

            if not session_matches(request, user):
                return unavailable_account()

            if not user.check_password(
                serializer.validated_data["current_password"]
            ):
                return incorrect_password()

            if not consume_limit_strict(
                scope="personal-data-export",
                identity=f"user:{user.pk}",
                limit=3,
                window=3600,
            ):
                return too_many_attempts()

            data = export_personal_data(user)

        except (
            User.DoesNotExist,
            UserProfile.DoesNotExist,
        ):
            return unavailable_account()

        response = JsonResponse(
            data,
            json_dumps_params={
                "ensure_ascii": False,
                "indent": 2,
            },
        )

        response["Content-Disposition"] = (
            'attachment; filename="wikipath-data.json"'
        )

        response["Cache-Control"] = (
            "private, no-store, no-cache, max-age=0"
        )

        return response


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class DeleteAccountView(APIView):

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [AccountModificationThrottle]

    def post(self, request):
        serializer = DeleteAccountSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        if protected_account(request.user):
            return unavailable_account()

        if not modification_limit(request.user):
            return too_many_attempts()

        try:
            with transaction.atomic():

                user = User.objects.select_for_update().get(
                    pk=request.user.pk,
                    is_active=True,
                )

                UserProfile.objects.select_for_update().get(
                    user=user,
                )

                if protected_account(user):
                    return unavailable_account()

                if not session_matches(request, user):
                    return unavailable_account()

                if not user.check_password(
                    serializer.validated_data["current_password"]
                ):
                    return incorrect_password()

                delete_personal_data(user)

        except ActiveGamesError as exc:
            return Response({
                "detail": str(exc),
            }, status=409)

        except (
            User.DoesNotExist,
            UserProfile.DoesNotExist,
        ):
            return unavailable_account()

        logout(request)

        return Response({
            "deleted": True,
            "authenticated": False,
            "user": None,
            "csrf_token": get_token(request),
            "detail": "Votre compte a été supprimé.",
        })
