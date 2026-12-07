from rest_framework import serializers


class DuelCreateSerializer(serializers.Serializer):
    game_id = serializers.UUIDField()
    # Anciennes requêtes : accepté mais jamais utilisé pour sélectionner le défi.
    challenge_id = serializers.UUIDField(required=False, write_only=True)


class DuelJoinSerializer(serializers.Serializer):
    invite_code = serializers.CharField(
        min_length=12, max_length=12, trim_whitespace=True,
    )

    def validate_invite_code(self, value):
        value = value.upper()
        if any(character not in "0123456789ABCDEF" for character in value):
            raise serializers.ValidationError("Code d'invitation invalide.")
        return value


class DuelReadySerializer(serializers.Serializer):
    is_ready = serializers.BooleanField(required=True)
