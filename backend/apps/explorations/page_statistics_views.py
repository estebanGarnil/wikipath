from django.db import transaction
from django.db.models import F, Max, Sum
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import NotAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.graph.views import GraphAPIView

from .models import PageVisitCounter, PageVisitReceipt
from .serializers import (
    PageStatisticsQuerySerializer,
    PageVisitCreateSerializer,
)
from apps.accounts.account_access import (
    lock_active_actor,
    mark_account_activity,
)
from apps.accounts.activity_throttles import (
    PageVisitThrottle,
)


class PageStatisticsPagination(PageNumberPagination):
    page_size = 20


@method_decorator(never_cache, name="dispatch")
class PageVisitCreateView(GraphAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [PageVisitThrottle]

    def post(self, request):
        serializer = PageVisitCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data

        # Un réessai déjà traité ne nécessite pas de consulter Neo4j.
        existing = PageVisitReceipt.objects.filter(
            user=request.user,
            event_id=params["event_id"],
        ).first()

        if existing is not None:
            return self.receipt_response(
                existing,
                params["page_id"],
                created=False,
            )

        # Vérifier la page et récupérer son titre côté serveur.
        page = self.get_page_or_404(params["page_id"])

        # Le reçu et l'incrément sont validés ensemble.
        with transaction.atomic():

            user, profile = lock_active_actor(
                request.user,
            )

            receipt, created = PageVisitReceipt.objects.get_or_create(
                user=user,
                event_id=params["event_id"],
                defaults={
                    "page_id": page["page_id"],
                },
            )

            if not created:

                return self.receipt_response(
                    receipt,
                    params["page_id"],
                    created=False,
                )

            counter, _ = PageVisitCounter.objects.get_or_create(
                user=user,
                page_id=page["page_id"],
                defaults={
                    "page_title": page["title"],
                    "visits": 0,
                },
            )

            PageVisitCounter.objects.filter(
                pk=counter.pk,
            ).update(
                visits=F("visits") + 1,
                page_title=page["title"],
            )

            mark_account_activity(profile)

        return self.receipt_response(
            receipt,
            params["page_id"],
            created=True,
        )

    @staticmethod
    def receipt_response(receipt, page_id, created):
        if receipt.page_id != page_id:
            return Response(
                {
                    "detail": (
                        "Cet identifiant d'événement a déjà été utilisé "
                        "pour une autre page."
                    ),
                },
                status=409,
            )

        return Response(
            {
                "event_id": str(receipt.event_id),
                "page_id": receipt.page_id,
                "created": created,
            },
            status=201 if created else 200,
        )


@method_decorator(never_cache, name="dispatch")
class PageStatisticsView(GraphAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def get(self, request):
        serializer = PageStatisticsQuerySerializer(
            data=request.query_params,
        )
        serializer.is_valid(raise_exception=True)
        scope = serializer.validated_data["scope"]

        queryset = PageVisitCounter.objects.filter(visits__gt=0)

        if scope == "me":
            if not request.user.is_authenticated:
                raise NotAuthenticated(
                    "Connectez-vous pour consulter vos statistiques.",
                )

            queryset = queryset.filter(user=request.user)

        statistics = (
            queryset
            .order_by()
            .values("page_id")
            .annotate(
                title=Max("page_title"),
                total_visits=Sum("visits"),
            )
            .order_by("-total_visits", "page_id")
        )

        paginator = PageStatisticsPagination()
        page = paginator.paginate_queryset(
            statistics,
            request,
            view=self,
        )

        return paginator.get_paginated_response(page)