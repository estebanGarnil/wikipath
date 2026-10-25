from rest_framework.pagination import PageNumberPagination


class LeaderboardPagination(PageNumberPagination):
    page_size = 20