from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Challenge, Game
from .serializers import (
    ChallengeSerializer,
    GameParticipantSerializer,
    GameSerializer,
    SoloCreateSerializer,
)
from apps.accounts.activity_throttles import (
    SoloCreateThrottle,
    GameMoveThrottle,
)
from .services import create_solo, get_solo, get_solo_leaderboard

from apps.graph.views import GraphAPIView

from .serializers import GameMoveCreateSerializer, LeaderboardEntrySerializer
from .services import move_solo, abandon_solo

from django.shortcuts import get_object_or_404

from .pagination import LeaderboardPagination


def game_response(game, participant, now):
    remaining_ms = 0
    starts_in_ms = 0

    if (
        game.status == Game.Status.RUNNING
        and game.deadline_at is not None
        and game.started_at is not None
    ):
        starts_in_ms = max(
            0,
            int(
                (game.started_at - now).total_seconds()
                * 1000
            ),
        )

        remaining_ms = max(
            0,
            int(
                (
                    game.deadline_at
                    - max(now, game.started_at)
                ).total_seconds() * 1000
            ),
        )

    return {
        "game": GameSerializer(game).data,
        "participant": GameParticipantSerializer(participant).data,
        "server_now": now.isoformat(),
        "remaining_ms": remaining_ms,
        "starts_in_ms": starts_in_ms,
    }


@method_decorator(never_cache, name="dispatch")
class ChallengeListView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def get(self, request):
        challenges = Challenge.objects.filter(is_active=True)

        return Response({
            "results": ChallengeSerializer(challenges, many=True).data,
        })


@method_decorator(never_cache, name="dispatch")
class SoloCreateView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [SoloCreateThrottle]

    def post(self, request):
        serializer = SoloCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        game, participant, created, now = create_solo(
            user=request.user,
            **serializer.validated_data,
        )

        return Response(
            game_response(game, participant, now),
            status=201 if created else 200,
        )


@method_decorator(never_cache, name="dispatch")
class SoloDetailView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, game_id):
        game, participant, now, navigation = get_solo(
            user=request.user,
            game_id=game_id,
        )

        payload = game_response(game, participant, now)
        payload["navigation"] = navigation

        return Response(payload)


@method_decorator(never_cache, name="dispatch")
class SoloMoveView(GraphAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [GameMoveThrottle]

    def post(self, request, game_id):
        serializer = GameMoveCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        game, participant, move, created, now, error = move_solo(
            user=request.user,
            game_id=game_id,
            **serializer.validated_data,
        )

        payload = game_response(game, participant, now)
        payload["move"] = (
            {
                "request_id": str(move.request_id),
                "position": move.position,
                "source_page_id": move.source_page_id,
                "target_page_id": move.target_page_id,
                "target_page_title": move.target_page_title,
                "kind": move.kind,
                "back_to_position": move.back_to_position,
            }
            if move is not None
            else None
        )
        payload["created"] = created

        if error is not None:
            payload["detail"] = error
            return Response(payload, status=409)

        return Response(payload, status=201 if created else 200)

@method_decorator(never_cache, name="dispatch")
class SoloAbandonView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, game_id):
        game, participant, abandoned_now, now = abandon_solo(
            user=request.user,
            game_id=game_id,
        )

        payload = game_response(game, participant, now)
        payload["abandoned_now"] = abandoned_now

        return Response(payload)

@method_decorator(never_cache, name="dispatch")
class SoloLeaderboardView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def get(self, request, challenge_id):
        challenge = get_object_or_404(Challenge, pk=challenge_id)
        queryset = get_solo_leaderboard(challenge)

        paginator = LeaderboardPagination()
        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self,
        )

        entries = LeaderboardEntrySerializer(page, many=True).data
        first_rank = paginator.page.start_index()

        results = [
            {"rank": first_rank + index, **entry}
            for index, entry in enumerate(entries)
        ]

        return paginator.get_paginated_response(results)