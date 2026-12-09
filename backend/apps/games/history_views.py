
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from .history_serializers import (
    GameHistorySerializer,
    GameHistoryDetailSerializer,
    GameHistoryMoveSerializer,
    route_is_visible,
)

from .models import Game, GameParticipant


class GameHistoryThrottle(UserRateThrottle):

    scope = "game_history"
    rate = "60/minute"


class GameHistoryPagination(PageNumberPagination):

    page_size = 20


class GameMovePagination(PageNumberPagination):

    page_size = 100


def history_queryset(user):
    return (
        GameParticipant.objects
        .filter(
            user=user,
            game__status__in=[
                Game.Status.FINISHED,
                Game.Status.CANCELLED,
            ],
        )
        .select_related(
            "game",
            "game__challenge",
        )
        .order_by(
            "-joined_at",
            "-pk",
        )
    )


def history_summary(user):
    played = GameParticipant.objects.filter(
        user=user,
        game__started_at__lte=timezone.now(),
    ).exclude(
        game__status=Game.Status.CANCELLED,
    )

    return {
        "games_played": played.count(),

        "successful_participations": played.filter(
            status=GameParticipant.Status.SUCCEEDED,
        ).count(),

        "duels_won": played.filter(
            game__mode=Game.Mode.DUEL,
            status__in=[
                GameParticipant.Status.SUCCEEDED,
                GameParticipant.Status.WON_BY_FORFEIT,
            ],
        ).count(),
    }


@method_decorator(never_cache, name="dispatch")
class GameHistoryAPIView(APIView):

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [GameHistoryThrottle]


class GameHistoryListView(GameHistoryAPIView):

    def get(self, request):

        mode = request.query_params.get("mode", "all")

        if mode not in ("all", "solo", "duel"):
            raise ValidationError({
                "mode": "Utilisez all, solo ou duel.",
            })

        queryset = history_queryset(request.user)

        if mode != "all":
            queryset = queryset.filter(
                game__mode=mode,
            )

        paginator = GameHistoryPagination()

        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self,
        )

        data = GameHistorySerializer(
            page,
            many=True,
        ).data

        response = paginator.get_paginated_response(
            data,
        )

        response.data["summary"] = history_summary(
            request.user,
        )

        return response


class GameHistoryDetailView(GameHistoryAPIView):

    def get(self, request, game_id):

        participant = get_object_or_404(
            history_queryset(request.user),
            game_id=game_id,
        )

        return Response(
            GameHistoryDetailSerializer(
                participant,
            ).data
        )


class GameHistoryMovesView(GameHistoryAPIView):

    def get(self, request, game_id):

        participant = get_object_or_404(
            history_queryset(request.user),
            game_id=game_id,
        )

        queryset = participant.moves.order_by(
            "position",
        )

        if not route_is_visible(participant.game):
            queryset = queryset.none()

        paginator = GameMovePagination()

        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self,
        )

        serializer = GameHistoryMoveSerializer(
            page,
            many=True,
        )

        return paginator.get_paginated_response(
            serializer.data,
        )
