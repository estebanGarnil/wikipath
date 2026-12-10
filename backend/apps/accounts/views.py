import logging
from django.contrib.auth import (
    get_user_model,
    login,
    logout,
)
from django.core import signing
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.contrib.auth.hashers import make_password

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
from .security import (
    SecurityUnavailable,
    allow_login_attempt,
    reserve_cooldown,
    window_remaining,
)
from .account_access import (
    lock_account,
    mark_account_activity,
)
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    RegistrationUnavailable,
    ResendVerificationSerializer,
    VerifyEmailSerializer,
)
from .throttles import get_client_ip
from django.conf import settings


User = get_user_model()
logger = logging.getLogger(__name__)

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
                "detail": (
                    "Vous êtes déjà connecté."
                ),
            }, status=400)

        serializer = RegisterSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        generic_response = {
            "verification_required": True,

            "detail": (
                "Si les informations fournies "
                "permettent de créer un compte, "
                "un e-mail de vérification pourra "
                "vous être envoyé. "
                "Si vous possédez déjà un compte, "
                "vous pouvez vous connecter ou "
                "réinitialiser votre mot de passe."
            ),
        }

        try:

            user = serializer.save()

        except RegistrationUnavailable:

            # Réduit certaines différences de temps
            # de réponse entre les inscriptions
            # acceptées et les adresses indisponibles.

            make_password(
                serializer.validated_data["password"],
            )

            return Response(
                generic_response,
                status=202,
            )

        try:

            reserved = reserve_cooldown(
                verification_cooldown_key(user.email),
                timeout=60,
            )

        except SecurityUnavailable:

            reserved = False

        delivered = (
            try_send_verification_email(user)
            if reserved
            else False
        )

        if not delivered:

            logger.warning(
                "Registration verification email "
                "not delivered: user_id=%s",
                user.pk,
            )

        return Response(
            generic_response,
            status=202,
        )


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

        if not reserve_cooldown(
            verification_cooldown_key(email),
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

        serializer = LoginSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        identifier = serializer.validated_data[
            "identifier"
        ]

        password = serializer.validated_data[
            "password"
        ]

        if "@" in identifier:

            lookup = {
                "email__iexact": identifier,
            }

        else:

            lookup = {
                "username": User.normalize_username(
                    identifier,
                ),
            }

        account_id = (
            User.objects.filter(**lookup)
            .values_list("pk", flat=True)
            .first()
        )

        identity = (
            f"user:{account_id}"
            if account_id is not None
            else f"unknown:{identifier.lower()}"
        )

        if not allow_login_attempt(
            identity,
            client_ip=get_client_ip(request),
            strict=True,
        ):
            return Response(
                {
                    "detail": (
                        "Trop de tentatives de connexion. "
                        "Veuillez réessayer ultérieurement."
                    ),
                },
                status=429,
                headers={
                    "Retry-After": str(
                        window_remaining(
                            settings.LOGIN_ATTEMPT_WINDOW,
                        )
                    ),
                },
            )

        invalid_response = {
            "detail": (
                "Identifiants incorrects "
                "ou compte non activé."
            ),
        }

        if account_id is None:

            make_password(password)

            return Response(
                invalid_response,
                status=400,
            )

        try:

            with transaction.atomic():

                user, profile = lock_account(
                    account_id,
                )

                # Le pseudonyme ou l'adresse a pu
                # changer depuis la recherche initiale.

                if "@" in identifier:

                    identifier_matches = (
                        user.email.strip().lower()
                        == identifier.strip().lower()
                    )

                else:

                    identifier_matches = (
                        user.get_username()
                        == User.normalize_username(
                            identifier,
                        )
                    )

                if not identifier_matches:

                    make_password(password)

                    return Response(
                        invalid_response,
                        status=400,
                    )

                # Une seule vérification du mot de passe.
                # La mise à niveau éventuelle du hash
                # intervient sous verrouillage.

                if not user.check_password(password):

                    return Response(
                        invalid_response,
                        status=400,
                    )

                if not user.is_active:

                    pending_verification = (
                        bool(user.email)
                        and profile.terms_accepted_at is not None
                        and profile.email_verified_at is None
                        and not user.is_staff
                        and not user.is_superuser
                    )

                    if pending_verification:

                        return Response({
                            "detail": (
                                "Vous devez confirmer votre "
                                "adresse e-mail avant de "
                                "vous connecter."
                            ),
                            "verification_required": True,
                            "email": user.email,
                        }, status=403)

                    return Response(
                        invalid_response,
                        status=400,
                    )

                if not profile.email_is_verified:

                    return Response(
                        invalid_response,
                        status=400,
                    )

                login(
                    request,
                    user,
                    backend=(
                        "django.contrib.auth.backends."
                        "ModelBackend"
                    ),
                )

                mark_account_activity(profile)

        except (
            User.DoesNotExist,
            UserProfile.DoesNotExist,
        ):

            make_password(password)

            return Response(
                invalid_response,
                status=400,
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
