from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from .duel_serializers import DuelCreateSerializer, DuelJoinSerializer, DuelReadySerializer
from .duel_services import create_duel, get_duel_room, join_duel, set_duel_ready

from apps.graph.views import GraphAPIView

from .duel_play import get_duel_state, move_duel, abandon_duel
from .serializers import GameMoveCreateSerializer


class DuelLobbyThrottle(UserRateThrottle):
    scope = "duel_lobby"
    rate = "30/min"


@method_decorator(never_cache, name="dispatch")
class DuelAPIView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]


class DuelCreateView(DuelAPIView):
    throttle_classes = [DuelLobbyThrottle]

    def post(self, request):
        serializer = DuelCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payload, created = create_duel(
            user=request.user,
            **serializer.validated_data,
        )

        return Response(payload, status=201 if created else 200)


class DuelJoinView(DuelAPIView):
    throttle_classes = [DuelLobbyThrottle]

    def post(self, request):
        serializer = DuelJoinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payload, joined = join_duel(
            user=request.user,
            **serializer.validated_data,
        )

        payload["joined_now"] = joined
        return Response(payload, status=201 if joined else 200)


class DuelDetailView(DuelAPIView):
    def get(self, request, game_id):
        return Response(
            get_duel_room(user=request.user, game_id=game_id)
        )

class DuelReadyView(DuelAPIView):
    throttle_classes = [DuelLobbyThrottle]

    def post(self, request, game_id):
        serializer = DuelReadySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payload = set_duel_ready(
            user=request.user,
            game_id=game_id,
            is_ready=serializer.validated_data["is_ready"],
        )

        return Response(payload)

class DuelStateView(DuelAPIView):
    def get(self, request, game_id):
        return Response(
            get_duel_state(
                user=request.user,
                game_id=game_id,
            )
        )


@method_decorator(never_cache, name="dispatch")
class DuelMoveView(GraphAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, game_id):
        serializer = GameMoveCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payload, status_code = move_duel(
            user=request.user,
            game_id=game_id,
            **serializer.validated_data,
        )

        return Response(payload, status=status_code)

class DuelAbandonView(DuelAPIView):
    throttle_classes = [DuelLobbyThrottle]

    def post(self, request, game_id):
        return Response(
            abandon_duel(
                user=request.user,
                game_id=game_id,
            )
        )