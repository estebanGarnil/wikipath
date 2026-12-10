
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from rest_framework import serializers


User = get_user_model()


def normalize_username(value):
    """
    Normalise le pseudonyme Unicode avant
    d'appliquer les règles de validation Django.
    """

    return User.normalize_username(
        value.strip(),
    )


def validate_account_username(value):
    """
    Validation commune des pseudonymes lors
    de l'inscription et de leur modification.
    """

    value = normalize_username(value)

    if not value:

        raise serializers.ValidationError(
            "Le pseudonyme est obligatoire."
        )

    if "@" in value:

        raise serializers.ValidationError(
            "Le pseudonyme ne peut pas contenir @."
        )

    try:

        value = User._meta.get_field(
            "username",
        ).clean(
            value,
            User(),
        )

    except ValidationError as exc:

        raise serializers.ValidationError(
            exc.messages,
        ) from exc

    return value
