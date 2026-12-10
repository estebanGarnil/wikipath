from django.db.models import Count, Max
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import NotAuthenticated, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.core.neo4j import read_query
from apps.graph.views import GraphAPIView

from .models import ExplorationVisit, LinkTraversal
from .serializers import (
    LinkStatisticsQuerySerializer,
    LinkTraversalCreateSerializer,
)
from django.db import transaction

from apps.accounts.account_access import (
    lock_active_actor,
    mark_account_activity,
)
from apps.accounts.activity_throttles import (
    LinkTraversalThrottle,
)

class LinkStatisticsPagination(PageNumberPagination):
    page_size = 20


@method_decorator(never_cache, name="dispatch")
class LinkTraversalCreateView(GraphAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [LinkTraversalThrottle]

    def post(self, request):
        serializer = LinkTraversalCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data

        source_visit = get_object_or_404(
            ExplorationVisit,
            pk=params["source_visit_id"],
            exploration__user=request.user,
        )

        source_id = source_visit.page_id
        target_id = params["target_page_id"]

        existing = LinkTraversal.objects.filter(
            user=request.user,
            event_id=params["event_id"],
        ).first()

        if existing is not None:
            return self.event_response(
                existing,
                source_id,
                target_id,
                created=False,
            )

        if source_id == target_id:
            raise ValidationError({
                "target_page_id": "La destination doit être une autre page.",
            })

        rows = read_query(
            """
            MATCH (source:Page {page_id: $source_id})
            MATCH (target:Page {page_id: $target_id})
            WHERE EXISTS {
                MATCH (source)-[:LINKS_TO]->(target)
            }
            RETURN source.title AS source_title,
                   target.title AS target_title
            LIMIT 1
            """,
            {
                "source_id": source_id,
                "target_id": target_id,
            },
        )

        if not rows:
            raise ValidationError({
                "target_page_id": (
                    "Aucun lien sortant ne relie ces deux pages."
                ),
            })

        # La contrainte unique protège aussi les requêtes concurrentes.
        with transaction.atomic():

            user, profile = lock_active_actor(
                request.user,
            )

            # Nouvelle vérification après acquisition du verrou.
            source_visit = get_object_or_404(
                ExplorationVisit,
                pk=params["source_visit_id"],
                exploration__user=user,
            )

            event, created = LinkTraversal.objects.get_or_create(
                user=user,
                event_id=params["event_id"],
                defaults={
                    "source_page_id": source_id,
                    "source_page_title": rows[0]["source_title"],
                    "target_page_id": target_id,
                    "target_page_title": rows[0]["target_title"],
                },
            )

            if created:
                mark_account_activity(profile)

        return self.event_response(
            event,
            source_id,
            target_id,
            created=created,
        )

    @staticmethod
    def event_response(event, source_id, target_id, created):
        if (
            event.source_page_id != source_id
            or event.target_page_id != target_id
        ):
            return Response(
                {
                    "detail": (
                        "Cet identifiant d'événement est déjà utilisé "
                        "pour un autre passage."
                    ),
                },
                status=409,
            )

        return Response(
            {
                "event_id": str(event.event_id),
                "source_page_id": event.source_page_id,
                "target_page_id": event.target_page_id,
                "created": created,
            },
            status=201 if created else 200,
        )


@method_decorator(never_cache, name="dispatch")
class LinkStatisticsView(GraphAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def get(self, request):
        serializer = LinkStatisticsQuerySerializer(
            data=request.query_params,
        )
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data["scope"]

        queryset = LinkTraversal.objects.all()

        if scope == "me":
            if not request.user.is_authenticated:
                raise NotAuthenticated(
                    "Connectez-vous pour consulter vos statistiques.",
                )

            queryset = queryset.filter(user=request.user)

        # Grouper par identifiants : un changement de titre ne doit
        # pas créer une seconde ligne pour le même lien.
        statistics = (
            queryset
            .order_by()
            .values("source_page_id", "target_page_id")
            .annotate(
                passages=Count("id"),
                source_page_title=Max("source_page_title"),
                target_page_title=Max("target_page_title"),
            )
            .order_by(
                "-passages",
                "source_page_id",
                "target_page_id",
            )
        )

        paginator = LinkStatisticsPagination()
        page = paginator.paginate_queryset(
            statistics,
            request,
            view=self,
        )

        return paginator.get_paginated_response(page)