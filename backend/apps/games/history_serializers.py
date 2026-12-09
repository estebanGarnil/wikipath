
from django.utils import timezone
from rest_framework import serializers

from .models import Game, GameMove, GameParticipant


def route_is_visible(game):
    return (
        game.started_at is not None
        and game.started_at <= timezone.now()
        and game.status == Game.Status.FINISHED
    )


class GameHistorySerializer(serializers.ModelSerializer):

    id = serializers.UUIDField(
        source="game_id",
        read_only=True,
    )

    mode = serializers.CharField(
        source="game.mode",
        read_only=True,
    )

    game_status = serializers.CharField(
        source="game.status",
        read_only=True,
    )

    started_at = serializers.DateTimeField(
        source="game.started_at",
        read_only=True,
    )

    start_page_title = serializers.SerializerMethodField()
    target_page_title = serializers.SerializerMethodField()
    result_label = serializers.SerializerMethodField()
    mode_label = serializers.SerializerMethodField()

    class Meta:
        model = GameParticipant

        fields = [
            "id",
            "mode",
            "mode_label",
            "game_status",
            "status",
            "result_label",
            "start_page_title",
            "target_page_title",
            "move_count",
            "elapsed_ms",
            "joined_at",
            "started_at",
            "finished_at",
        ]

    def get_start_page_title(self, participant):
        game = participant.game

        if not route_is_visible(game):
            return None

        return game.rules_snapshot.get(
            "start_page_title",
            game.challenge.start_page_title,
        )

    def get_target_page_title(self, participant):
        game = participant.game

        if not route_is_visible(game):
            return None

        return game.rules_snapshot.get(
            "target_page_title",
            game.challenge.target_page_title,
        )

    def get_result_label(self, participant):
        if participant.game.status == Game.Status.CANCELLED:
            return "Partie annulée"

        return participant.get_status_display()

    def get_mode_label(self, participant):
        return participant.game.get_mode_display()


class GameHistoryDetailSerializer(GameHistorySerializer):

    current_page_title = serializers.SerializerMethodField()
    opponent = serializers.SerializerMethodField()
    time_limit_seconds = serializers.SerializerMethodField()

    class Meta(GameHistorySerializer.Meta):

        fields = GameHistorySerializer.Meta.fields + [
            "current_page_title",
            "opponent",
            "time_limit_seconds",
        ]

    def get_current_page_title(self, participant):
        if not route_is_visible(participant.game):
            return None

        return participant.current_page_title

    def get_time_limit_seconds(self, participant):
        if not route_is_visible(participant.game):
            return None

        return participant.game.rules_snapshot.get(
            "time_limit_seconds",
            participant.game.challenge.time_limit_seconds,
        )

    def get_opponent(self, participant):
        if participant.game.mode != Game.Mode.DUEL:
            return None

        opponent = (
            participant.game.participants
            .select_related("user")
            .exclude(pk=participant.pk)
            .first()
        )

        if opponent is None:
            return None

        return {
            "username": opponent.user.get_username(),
            "status": opponent.status,
        }


class GameHistoryMoveSerializer(serializers.ModelSerializer):

    class Meta:
        model = GameMove

        fields = [
            "position",
            "source_page_id",
            "target_page_id",
            "target_page_title",
            "back_to_position",
            "kind",
            "created_at",
        ]
