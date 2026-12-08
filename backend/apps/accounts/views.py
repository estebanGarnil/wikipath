
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
)
from django.core import signing
from django.core.cache import cache
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .emails import try_send_verification_email
from .models import UserProfile
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    ResendVerificationSerializer,
    VerifyEmailSerializer,
)
from .throttles import (
    LoginThrottle,
    RegisterThrottle,
    ResendVerificationThrottle,
    VerifyEmailThrottle,
)
from .tokens import (
    check_verification_state,
    decode_verification_token,
)


User = get_user_model()


def serialize_user(user):
    return {
        "id": user.pk,
        "username": user.get_username(),
    }


def verification_cooldown_key(email):
    digest = salted_hmac(
        "wikipath.verification.cooldown",
        email.strip().lower(),
        algorithm="sha256",
    ).hexdigest()

    return f"accounts:verification:{digest}"


def invalid_verification():
    return Response({
        "detail": (
            "Le lien ou le mot de passe est invalide, "
            "ou le lien a expiré."
        )
    }, status=400)


@method_decorator(never_cache, name="dispatch")
class CsrfView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            "csrf_token": get_token(request),
        })


@method_decorator(never_cache, name="dispatch")
class MeView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def get(self, request):
        if not request.user.is_authenticated:
            return Response({
                "authenticated": False,
                "user": None,
            })

        return Response({
            "authenticated": True,
            "user": serialize_user(request.user),
        })


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class RegisterView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [RegisterThrottle]

    def post(self, request):
        if request.user.is_authenticated:
            return Response({
                "detail": "Vous êtes déjà connecté."
            }, status=400)

        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        cache.add(
            verification_cooldown_key(user.email),
            True,
            timeout=60,
        )

        delivered = try_send_verification_email(user)

        return Response({
            "verification_required": True,
            "email_sent": delivered,
            "detail": (
                "Un e-mail de vérification vous a été envoyé."
                if delivered else
                "Compte créé. L'envoi a échoué. "
                "Vous pouvez demander un nouveau lien."
            ),
        }, status=201)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class VerifyEmailView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [VerifyEmailThrottle]

    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            payload = decode_verification_token(
                serializer.validated_data["token"]
            )
        except signing.BadSignature:
            return invalid_verification()

        with transaction.atomic():
            try:
                user = User.objects.select_for_update().get(
                    pk=payload["uid"],
                )

                profile = UserProfile.objects.select_for_update().get(
                    user=user,
                )
            except (
                User.DoesNotExist,
                UserProfile.DoesNotExist,
            ):
                return invalid_verification()

            if not check_verification_state(user, payload):
                return invalid_verification()

            if (
                not profile.terms_accepted_at
                or profile.email_verified_at is not None
            ):
                return invalid_verification()

            if not user.check_password(
                serializer.validated_data["password"]
            ):
                return invalid_verification()

            now = timezone.now()

            profile.email_verified_at = now
            profile.email_verified_for = user.email
            profile.last_activity_at = now

            profile.save(update_fields=[
                "email_verified_at",
                "email_verified_for",
                "last_activity_at",
            ])

            user.is_active = True
            user.save(update_fields=["is_active"])

        return Response({
            "verified": True,
            "detail": (
                "Votre adresse e-mail est confirmée. "
                "Vous pouvez maintenant vous connecter."
            ),
        })


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class ResendVerificationView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ResendVerificationThrottle]

    def post(self, request):
        serializer = ResendVerificationSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]

        response = {
            "detail": (
                "Si un compte en attente de vérification "
                "correspond à cette adresse, un e-mail "
                "pourra vous être envoyé."
            )
        }

        if not cache.add(
            verification_cooldown_key(email),
            True,
            timeout=60,
        ):
            return Response(response, status=202)

        user = User.objects.filter(
            email__iexact=email,
            is_active=False,
            profile__email_verified_at__isnull=True,
            profile__terms_accepted_at__isnull=False,
        ).first()

        if user is not None:
            try_send_verification_email(user)

        return Response(response, status=202)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        identifier = serializer.validated_data["identifier"]
        password = serializer.validated_data["password"]

        username = identifier

        if "@" in identifier:
            account = User.objects.filter(
                email__iexact=identifier,
                profile__email_verified_at__isnull=False,
            ).select_related("profile").first()

            if account is not None and account.profile.email_is_verified:
                username = account.get_username()

        user = authenticate(
            request=request,
            username=username,
            password=password,
        )

        if user is None:
            return Response({
                "detail": (
                    "Identifiants incorrects ou compte non activé."
                )
            }, status=400)

        login(request, user)

        UserProfile.objects.filter(user=user).update(
            last_activity_at=timezone.now(),
            inactivity_warning_sent_at=None,
        )

        return Response({
            "authenticated": True,
            "user": serialize_user(user),
            "csrf_token": get_token(request),
        })

@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):
        logout(request)

        return Response({
            "authenticated": False,
            "user": None,
            "csrf_token": get_token(request),
        })
