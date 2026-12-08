
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from rest_framework import serializers

from .serializers import normalize_email


User = get_user_model()


class CurrentPasswordSerializer(serializers.Serializer):

    current_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=128,
    )


class ChangeUsernameSerializer(CurrentPasswordSerializer):

    username = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
    )

    def validate_username(self, value):
        value = User.normalize_username(value)

        if "@" in value:
            raise serializers.ValidationError(
                "Le pseudonyme ne peut pas contenir @."
            )

        try:
            User._meta.get_field("username").clean(
                value,
                User(),
            )

        except ValidationError as exc:
            raise serializers.ValidationError(
                exc.messages
            ) from exc

        return value


class ChangeEmailSerializer(CurrentPasswordSerializer):

    email = serializers.EmailField(
        max_length=254,
    )

    def validate_email(self, value):
        return normalize_email(value)


class ConfirmEmailChangeSerializer(CurrentPasswordSerializer):

    token = serializers.CharField(
        max_length=2048,
        trim_whitespace=False,
    )


class ChangePasswordSerializer(CurrentPasswordSerializer):

    new_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=128,
    )

    new_password_confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        max_length=128,
    )

    def validate(self, attrs):
        if (
            attrs["new_password"]
            != attrs["new_password_confirm"]
        ):
            raise serializers.ValidationError({
                "new_password_confirm": (
                    "Les mots de passe ne correspondent pas."
                ),
            })

        if (
            attrs["current_password"]
            == attrs["new_password"]
        ):
            raise serializers.ValidationError({
                "new_password": (
                    "Le nouveau mot de passe doit être "
                    "différent du mot de passe actuel."
                ),
            })

        return attrs
