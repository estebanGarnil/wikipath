from django.urls import path

from .views import ExplorationDetailView, ExplorationListCreateView, ExplorationVisitsView
from .statistics_views import LinkStatisticsView, LinkTraversalCreateView
from .page_statistics_views import PageStatisticsView, PageVisitCreateView
from .dashboard_views import DashboardView

app_name = 'explorations'

urlpatterns = [
    path('', ExplorationListCreateView.as_view(), name='list-create'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('<uuid:exploration_id>/', ExplorationDetailView.as_view(), name='detail'),
    path('<uuid:exploration_id>/visits/', ExplorationVisitsView.as_view(), name='visits'),
    path('traversals/', LinkTraversalCreateView.as_view(), name='traversal-create'),
    path('statistics/', LinkStatisticsView.as_view(), name='statistics'),
    path('page-visits/', PageVisitCreateView.as_view(), name='page-visit-create'),
    path('page-statistics/', PageStatisticsView.as_view(), name='page-statistics'),
]
