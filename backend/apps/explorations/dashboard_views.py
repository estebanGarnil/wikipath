import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import NotAuthenticated, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.articles.models import Article
from apps.core.neo4j import read_query
from apps.games.models import Game, GameParticipant
from .models import Exploration, PageVisitCounter, PageVisitReceipt

logger = logging.getLogger(__name__)
PARIS = ZoneInfo('Europe/Paris')


def month_start(now, offset=0):
    index = now.year * 12 + now.month - 1 + offset
    year, month = divmod(index, 12)
    return datetime(year, month + 1, 1, tzinfo=PARIS)


def encyclopedia():
    # Expensive counts are independent of activity and shared by every visitor.
    articles = cache.get('dashboard:v1:articles')
    if articles is None:
        articles = {'count': Article.objects.count(), 'measured_at': timezone.now().isoformat()}
        cache.set('dashboard:v1:articles', articles, 86400)
    graph = cache.get('dashboard:v1:graph')
    if graph is None:
        try:
            nodes = read_query('MATCH (n) RETURN count(n) AS total', timeout=5)[0]['total']
            relationships = read_query('MATCH ()-[r]->() RETURN count(r) AS total', timeout=5)[0]['total']
            graph = {'nodes': nodes, 'relationships': relationships,
                     'relationships_per_node': round(relationships / nodes, 2) if nodes else None,
                     'measured_at': timezone.now().isoformat()}
            cache.set('dashboard:v1:graph', graph, 86400)
        except Exception:
            logger.warning('Dashboard graph counts unavailable', exc_info=True)
            graph = {'nodes': None, 'relationships': None, 'relationships_per_node': None, 'measured_at': None}
            cache.set('dashboard:v1:graph', graph, 300)
    return {'articles': articles['count'], 'articles_measured_at': articles['measured_at'], **graph}


def monthly_counts(queryset, field, start, end):
    return {row['month'].strftime('%Y-%m'): row['total'] for row in (
        queryset.filter(**{field + '__gte': start, field + '__lt': end})
        .order_by().annotate(month=TruncMonth(field, tzinfo=PARIS))
        .values('month').annotate(total=Count('pk'))
    )}


def activity(user=None):
    now = timezone.now()
    local = now.astimezone(PARIS)
    start = month_start(local, -11)
    counters = PageVisitCounter.objects.filter(visits__gt=0)
    receipts = PageVisitReceipt.objects.all()
    explorations = Exploration.objects.all()
    games = Game.objects.filter(started_at__lte=now).exclude(status=Game.Status.CANCELLED)
    participants = GameParticipant.objects.filter(game__in=games)
    if user is not None:
        counters = counters.filter(user=user)
        receipts = receipts.filter(user=user)
        explorations = explorations.filter(user=user)
        games = games.filter(participants__user=user)
        participants = participants.filter(user=user)
    totals = counters.aggregate(visits=Sum('visits'), distinct_articles=Count('page_id', distinct=True))
    visit_months = monthly_counts(receipts, 'received_at', start, now)
    exploration_months = monthly_counts(explorations, 'created_at', start, now)
    first_receipt = receipts.order_by('received_at').values_list('received_at', flat=True).first()
    first_exploration = explorations.order_by('created_at').values_list('created_at', flat=True).first()
    def observed(value, first, month):
        if first is None or month < first.astimezone(PARIS).strftime('%Y-%m'):
            return None
        return value.get(month, 0)
    series = []
    for offset in range(-11, 1):
        month = month_start(local, offset).strftime('%Y-%m')
        series.append({'month': month, 'visits': observed(visit_months, first_receipt, month),
                       'explorations': observed(exploration_months, first_exploration, month), 'partial': offset == 0})
    return {'visits': totals['visits'] or 0, 'distinct_articles': totals['distinct_articles'],
            'explorations': explorations.count(), 'solo_games': games.filter(mode=Game.Mode.SOLO).count(),
            'duels': games.filter(mode=Game.Mode.DUEL).count(),
            'successful_participations': participants.filter(status=GameParticipant.Status.SUCCEEDED).count(),
            'monthly': series, 'measured_at': now.isoformat()}


@method_decorator(never_cache, name='dispatch')
class DashboardView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]

    def get(self, request):
        scope = request.query_params.get('scope', 'all')
        if scope not in ('all', 'me'):
            raise ValidationError({'scope': 'Utilisez all ou me.'})
        if scope == 'me' and not request.user.is_authenticated:
            raise NotAuthenticated('Connectez-vous pour consulter vos statistiques.')
        if scope == 'me':
            return Response({'scope': scope, 'encyclopedia': None, 'activity': activity(request.user)})
        data = cache.get('dashboard:v1:activity:all')
        if data is None:
            data = activity()
            cache.set('dashboard:v1:activity:all', data, 300)
        return Response({'scope': scope, 'encyclopedia': encyclopedia(), 'activity': data})
