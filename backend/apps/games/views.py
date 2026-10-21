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
from .services import create_solo, get_solo


def game_response(game, participant, now):
    remaining_ms = 0

    if game.status == Game.Status.RUNNING and game.deadline_at is not None:
        remaining_ms = max(
            0,
            int((game.deadline_at - now).total_seconds() * 1000),
        )

    return {
        "game": GameSerializer(game).data,
        "participant": GameParticipantSerializer(participant).data,
        "server_now": now.isoformat(),
        "remaining_ms": remaining_ms,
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
        game, participant, now = get_solo(
            user=request.user,
            game_id=game_id,
        )

        return Response(game_response(game, participant, now))