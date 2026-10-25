from rest_framework import serializers

from .models import Challenge, Game, GameParticipant


class ChallengeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Challenge
        fields = [
            "id",
            "start_page_id",
            "start_page_title",
            "target_page_id",
            "target_page_title",
            "version",
            "time_limit_seconds",
            "neighbor_limit",
            "shortest_path_length",
        ]


class SoloCreateSerializer(serializers.Serializer):
    challenge_id = serializers.UUIDField()

    # Généré une fois par le client, conservé lors d'un réessai.
    game_id = serializers.UUIDField()


class GameParticipantSerializer(serializers.ModelSerializer):
    class Meta:
        model = GameParticipant
        fields = [
            "status",
            "current_page_id",
            "current_page_title",
            "move_count",
            "elapsed_ms",
            "finished_at",
        ]


class GameSerializer(serializers.ModelSerializer):
    class Meta:
        model = Game
        fields = [
            "id",
            "challenge_id",
            "mode",
            "status",
            "rules_snapshot",
            "started_at",
            "deadline_at",
            "finished_at",
        ]

class GameMoveCreateSerializer(serializers.Serializer):
    request_id = serializers.UUIDField()
    position = serializers.IntegerField(
        min_value=1,
        max_value=2147483647,
    )
    source_page_id = serializers.IntegerField(
        min_value=1,
        max_value=9223372036854775807,
    )
    target_page_id = serializers.IntegerField(
        min_value=1,
        max_value=9223372036854775807,
    )
    kind = serializers.ChoiceField(
        choices=["link", "back"],
        default="link",
    )
    back_to_position = serializers.IntegerField(
        min_value=0,
        max_value=2147483647,
        required=False,
        allow_null=True,
        default=None,
    )

    def validate(self, attrs):
        if attrs["source_page_id"] == attrs["target_page_id"]:
            raise serializers.ValidationError(
                "La destination doit être différente de la page actuelle."
            )

        if attrs["kind"] == "back":
            if attrs["back_to_position"] is None:
                raise serializers.ValidationError({
                    "back_to_position": "Indiquez l'étape à rejoindre.",
                })
        elif attrs["back_to_position"] is not None:
            raise serializers.ValidationError({
                "back_to_position": "Ce champ est réservé aux retours.",
            })

        return attrs

class LeaderboardEntrySerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = GameParticipant
        fields = [
            "username",
            "elapsed_ms",
            "move_count",
            "finished_at",
        ]