
import logging

from datetime import timedelta

from django.conf import settings
from django.db import DatabaseError
from django.db.models import Q
from django.utils import timezone

from .models import UserProfile


logger = logging.getLogger(__name__)


ACTIVITY_ROUTES = {
    "explorations:list-create": {"GET", "POST"},
    "explorations:detail": {"GET"},
    "explorations:visits": {"GET", "POST"},
    "explorations:traversal-create": {"POST"},
    "explorations:page-visit-create": {"POST"},
    "explorations:dashboard": {"GET"},
    "explorations:page-statistics": {"GET"},
    "explorations:statistics": {"GET"},

    "games:solo-create": {"POST"},
    "games:solo-detail": {"GET"},
    "games:solo-move": {"POST"},
    "games:solo-abandon": {"POST"},

    "games:duel-create": {"POST"},
    "games:duel-join": {"POST"},
    "games:duel-detail": {"GET"},
    "games:duel-ready": {"POST"},
    "games:duel-moves": {"POST"},
    "games:duel-abandon": {"POST"},

    "accounts:settings": {"GET"},
    "accounts:change-username": {"POST"},
    "accounts:change-email": {"POST"},
    "accounts:confirm-email-change": {"POST"},

    "accounts:change-password": {"POST"},
    "accounts:revoke-other-sessions": {"POST"},

    "accounts:export-personal-data": {"POST"},

    "games:history": {"GET"},
    "games:history-detail": {"GET"},
    "games:history-moves": {"GET"},
}


class LastActivityMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if not 200 <= response.status_code < 300:
            return response

        route = request.resolver_match

        if route is None:
            return response

        methods = ACTIVITY_ROUTES.get(route.view_name)

        if methods is None or request.method not in methods:
            return response

        user = getattr(request, "user", None)

        if (
            user is None
            or not user.is_authenticated
            or not user.is_active
        ):
            return response

        now = timezone.now()

        cutoff = now - timedelta(
            seconds=settings.LAST_ACTIVITY_UPDATE_INTERVAL,
        )

        try:
            UserProfile.objects.filter(
                user_id=user.pk,
            ).filter(
                Q(last_activity_at__isnull=True)
                | Q(last_activity_at__lte=cutoff)
                | Q(inactivity_warning_sent_at__isnull=False)
            ).update(
                last_activity_at=now,
                inactivity_warning_sent_at=None,
            )

        except DatabaseError as exc:
            logger.warning(
                "Activity update failed: user_id=%s error=%s",
                user.pk,
                type(exc).__name__,
            )

        return response
