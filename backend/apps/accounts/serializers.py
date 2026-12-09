
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework import serializers

from .models import UserProfile


User = get_user_model()

TERMS_VERSION = "2026-12-09"


def normalize_email(value):
    return value.strip().lower()


class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        required=True,
        max_length=254,
    )

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=128,
    )

    password_confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=128,
    )

    terms_accepted = serializers.BooleanField(
        write_only=True,
        required=True,
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "password",
            "password_confirm",
            "terms_accepted",
        ]
        read_only_fields = ["id"]

    def validate_username(self, value):
        value = User.normalize_username(value)
        if "@" in value:
            raise serializers.ValidationError(
                "Le pseudonyme ne peut pas contenir le caractère @."
            )

        if len(value) > 150:
            raise serializers.ValidationError(
                "Le nom d'utilisateur est trop long."
            )

        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError(
                "Ce nom d'utilisateur est déjà utilisé."
            )

        return value

    def validate_email(self, value):
        value = normalize_email(value)

        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "Impossible de créer un compte avec ces informations."
            )

        return value

    def validate_terms_accepted(self, value):
        if not value:
            raise serializers.ValidationError(
                "Vous devez accepter les conditions d'utilisation."
            )

        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({
                "password_confirm":
                    "Les mots de passe ne correspondent pas."
            })

        user = User(
            username=attrs["username"],
            email=attrs["email"],
        )

        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                "password": list(exc.messages),
            }) from exc

        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        validated_data.pop("terms_accepted")

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    **validated_data,
                    is_active=False,
                )

                profile, _ = UserProfile.objects.get_or_create(
                    user=user,
                )

                profile.terms_accepted_at = timezone.now()
                profile.terms_version = TERMS_VERSION

                profile.save(update_fields=[
                    "terms_accepted_at",
                    "terms_version",
                ])

                return user

        except IntegrityError as exc:
            if (
                User.objects.filter(
                    username=validated_data["username"]
                ).exists()
                or User.objects.filter(
                    email__iexact=validated_data["email"]
                ).exists()
            ):
                raise serializers.ValidationError({
                    "detail":
                        "Impossible de créer un compte avec ces informations."
                }) from exc

            raise


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(
        max_length=254,
        trim_whitespace=True,
    )

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=128,
    )


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField(
        max_length=1024,
        trim_whitespace=False,
    )

    password = serializers.CharField(
        write_only=True,
        max_length=128,
        trim_whitespace=False,
    )


class ResendVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return normalize_email(value)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return normalize_email(value)


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=128)

    token = serializers.CharField(max_length=256)

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=128,
    )

    password_confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=128,
    )

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({
                "password_confirm":
                    "Les mots de passe ne correspondent pas."
            })

        return attrs
