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