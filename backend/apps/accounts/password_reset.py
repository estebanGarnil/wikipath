
import logging

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils.crypto import salted_hmac
from django.utils.decorators import method_decorator
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .emails import send_password_reset_email
from .models import UserProfile
from .serializers import (
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
)
from .throttles import (
    PasswordResetRequestThrottle,
    PasswordResetConfirmThrottle,
)


User = get_user_model()
logger = logging.getLogger(__name__)


def reset_cooldown_key(email):
    digest = salted_hmac(
        "wikipath.password-reset.cooldown",
        email.strip().lower(),
        algorithm="sha256",
    ).hexdigest()

    return f"accounts:password-reset:{digest}"


def invalid_token_response():
    return Response({
        "detail": (
            "Ce lien de réinitialisation est invalide "
            "ou a expiré."
        )
    }, status=400)


def generic_request_response():
    return Response({
        "detail": (
            "Si un compte éligible correspond à cette "
            "adresse, un e-mail de réinitialisation "
            "pourra vous être envoyé."
        )
    }, status=202)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class PasswordResetRequestView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetRequestThrottle]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]

        if not cache.add(
            reset_cooldown_key(email),
            True,
            timeout=300,
        ):
            return generic_request_response()

        user = (
            User.objects
            .select_related("profile")
            .filter(
                email__iexact=email,
                is_active=True,
                profile__email_verified_at__isnull=False,
            )
            .first()
        )

        if (
            user is not None
            and user.has_usable_password()
            and user.profile.email_is_verified
            and not user.is_staff
            and not user.is_superuser
        ):
            try:
                send_password_reset_email(user)

            except Exception as exc:
                logger.warning(
                    "Password reset delivery failed: "
                    "user_id=%s error=%s",
                    user.pk,
                    type(exc).__name__,
                )

        return generic_request_response()


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class PasswordResetConfirmView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetConfirmThrottle]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        try:
            uid = int(
                urlsafe_base64_decode(
                    data["uid"]
                ).decode("ascii")
            )

            if not 0 < uid <= 2147483647:
                return invalid_token_response()

        except (ValueError, TypeError, OverflowError):
            return invalid_token_response()

        with transaction.atomic():
            try:
                user = User.objects.select_for_update().get(
                    pk=uid,
                    is_active=True,
                )

                profile = (
                    UserProfile.objects
                    .select_for_update()
                    .get(user=user)
                )

            except (
                User.DoesNotExist,
                UserProfile.DoesNotExist,
            ):
                return invalid_token_response()

            if (
                user.is_staff
                or user.is_superuser
                or not user.has_usable_password()
                or not profile.email_is_verified
            ):
                return invalid_token_response()

            if not default_token_generator.check_token(
                user,
                data["token"],
            ):
                return invalid_token_response()

            try:
                validate_password(
                    data["password"],
                    user=user,
                )

            except DjangoValidationError as exc:
                return Response({
                    "password": list(exc.messages),
                }, status=400)

            user.set_password(data["password"])
            user.save(update_fields=["password"])

        return Response({
            "reset": True,
            "detail": (
                "Votre mot de passe a été modifié. "
                "Vous pouvez maintenant vous reconnecter."
            ),
        })

    def test_reset_email_contains_valid_url(self):
        self.request_reset()

        self.assertEqual(len(mail.outbox), 1)

        body = mail.outbox[0].body

        url = next(
            line.strip()
            for line in body.splitlines()
            if "/#/reinitialisation-mot-de-passe?" in line
        )

        fragment = urlsplit(url).fragment
        route, query = fragment.split("?", 1)

        params = parse_qs(query)

        self.assertEqual(
            route,
            "/reinitialisation-mot-de-passe",
        )

        self.assertEqual(
            set(params.keys()),
            {"uid", "token"},
        )

        self.assertEqual(
            params["uid"][0],
            urlsafe_base64_encode(
                force_bytes(self.user.pk)
            ),
        )

        self.assertTrue(
            default_token_generator.check_token(
                self.user,
                params["token"][0],
            )
        )