from rest_framework import serializers


class DuelCreateSerializer(serializers.Serializer):
    challenge_id = serializers.UUIDField()
    game_id = serializers.UUIDField()


class DuelJoinSerializer(serializers.Serializer):
    invite_code = serializers.CharField(
        min_length=12,
        max_length=12,
        trim_whitespace=True,
    )

    def validate_invite_code(self, value):
        value = value.upper()

        if any(character not in "0123456789ABCDEF" for character in value):
            raise serializers.ValidationError("Code d'invitation invalide.")

        return value

class DuelReadySerializer(serializers.Serializer):
    is_ready = serializers.BooleanField(required=True)