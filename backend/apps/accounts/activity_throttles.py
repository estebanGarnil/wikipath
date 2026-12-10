
from .throttles import AccountThrottle

from .security import (
    consume_limit_strict,
    window_remaining,
)


class AuthenticatedWriteThrottle(AccountThrottle):

    def allow_request(self, request, view):

        if request.method in (
            "GET",
            "HEAD",
            "OPTIONS",
        ):
            return True

        if not request.user.is_authenticated:
            return True

        limit, window = self.parse_rate()

        allowed = consume_limit_strict(
            scope=f"activity-{self.scope}",
            identity=f"user:{request.user.pk}",
            limit=limit,
            window=window,
        )

        if not allowed:

            self.retry_after = window_remaining(
                window,
            )

        return allowed


class ExplorationCreateThrottle(
    AuthenticatedWriteThrottle,
):

    scope = "exploration-create"
    rate = "20/minute"


class ExplorationVisitThrottle(
    AuthenticatedWriteThrottle,
):

    scope = "exploration-visit"
    rate = "120/minute"


class PageVisitThrottle(
    AuthenticatedWriteThrottle,
):

    scope = "page-visit"
    rate = "120/minute"


class LinkTraversalThrottle(
    AuthenticatedWriteThrottle,
):

    scope = "link-traversal"
    rate = "120/minute"


class SoloCreateThrottle(
    AuthenticatedWriteThrottle,
):

    scope = "solo-create"
    rate = "15/minute"


class GameMoveThrottle(
    AuthenticatedWriteThrottle,
):

    scope = "game-move"
    rate = "120/minute"


class DuelLobbyThrottle(
    AuthenticatedWriteThrottle,
):

    scope = "duel-lobby"
    rate = "30/minute"
