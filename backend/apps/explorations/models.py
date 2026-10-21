import uuid

from django.conf import settings
from django.db import models


class Exploration(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="explorations",
    )

    start_page_id = models.PositiveBigIntegerField()
    start_page_title = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["user", "-created_at", "-id"],
                name="exploration_user_created_idx",
            ),
        ]

    def __str__(self):
        return self.start_page_title


class ExplorationVisit(models.Model):
    exploration = models.ForeignKey(
        Exploration,
        on_delete=models.CASCADE,
        related_name="visits",
    )

    position = models.PositiveIntegerField()
    page_id = models.PositiveBigIntegerField()
    page_title = models.TextField()
    visited_at = models.DateTimeField(auto_now_add=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
    )

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["exploration", "position"],
                name="unique_exploration_position",
            ),
        ]

    def __str__(self):
        return f"{self.position} - {self.page_title}"

class LinkTraversal(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="link_traversals",
    )

    # Même identifiant lors du réessai d'une navigation.
    event_id = models.UUIDField()

    source_page_id = models.PositiveBigIntegerField()
    source_page_title = models.TextField()

    target_page_id = models.PositiveBigIntegerField()
    target_page_title = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event_id"],
                name="unique_user_link_event",
            ),
        ]
        indexes = [
            models.Index(
                fields=["source_page_id", "target_page_id"],
                name="traversal_link_idx",
            ),
            models.Index(
                fields=["user", "source_page_id", "target_page_id"],
                name="traversal_user_link_idx",
            ),
        ]

class PageVisitCounter(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="page_visit_counters",
    )

    page_id = models.PositiveBigIntegerField()
    page_title = models.TextField()
    visits = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "page_id"],
                name="unique_user_page_counter",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "-visits", "page_id"],
                name="page_counter_user_rank_idx",
            ),
            models.Index(
                fields=["page_id"],
                name="page_counter_page_idx",
            ),
        ]

    def __str__(self):
        return f"{self.page_title}: {self.visits}"


class PageVisitReceipt(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="page_visit_receipts",
    )

    event_id = models.UUIDField()
    page_id = models.PositiveBigIntegerField()
    received_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event_id"],
                name="unique_user_page_receipt",
            ),
        ]