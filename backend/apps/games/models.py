import uuid

from django.conf import settings
from django.db import models


class Challenge(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    start_page_id = models.PositiveBigIntegerField()
    start_page_title = models.TextField()
    target_page_id = models.PositiveBigIntegerField()
    target_page_title = models.TextField()

    version = models.PositiveIntegerField(default=1)
    time_limit_seconds = models.PositiveIntegerField(default=300)

    # Restriction utilisée pour vérifier qu'un chemin existe.
    # Le joueur pourra toujours charger davantage de voisins.
    neighbor_limit = models.PositiveSmallIntegerField(default=20)

    shortest_path_length = models.PositiveIntegerField(
        null=True,
        blank=True,
    )
    validated_at = models.DateTimeField(null=True, blank=True)
    semantic_version = models.CharField(max_length=200, blank=True)

    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_page_title", "target_page_title", "version"]
        constraints = [
            models.UniqueConstraint(
                fields=["start_page_id", "target_page_id", "version"],
                name="game_unique_challenge_version",
            ),
            models.CheckConstraint(
                condition=~models.Q(
                    start_page_id=models.F("target_page_id"),
                ),
                name="game_challenge_distinct_pages",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(start_page_id__gt=0)
                    & models.Q(target_page_id__gt=0)
                    & models.Q(version__gt=0)
                    & models.Q(time_limit_seconds__gt=0)
                    & models.Q(neighbor_limit__gt=0)
                ),
                name="game_challenge_positive_rules",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_active=False)
                    | (
                        models.Q(validated_at__isnull=False)
                        & models.Q(shortest_path_length__isnull=False)
                        & models.Q(shortest_path_length__gt=0)
                        & ~models.Q(semantic_version="")
                    )
                ),
                name="game_active_challenge_validated",
            ),
        ]

    def __str__(self):
        return (
            f"{self.start_page_title} → {self.target_page_title} "
            f"(v{self.version})"
        )


class Game(models.Model):
    class Mode(models.TextChoices):
        SOLO = "solo", "Contre-la-montre"
        DUEL = "duel", "Duel"

    class Status(models.TextChoices):
        WAITING = "waiting", "En attente"
        RUNNING = "running", "En cours"
        FINISHED = "finished", "Terminée"
        CANCELLED = "cancelled", "Annulée"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    challenge = models.ForeignKey(
        Challenge,
        on_delete=models.PROTECT,
        related_name="games",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_games",
    )

    mode = models.CharField(
        max_length=10,
        choices=Mode.choices,
        default=Mode.SOLO,
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.WAITING,
    )

    # Copie des règles au moment de la création de la partie.
    # Elle sera remplie par le service de création.
    rules_snapshot = models.JSONField(default=dict)

    # Réservé aux salons privés ; généré côté serveur.
    invite_code = models.CharField(
        max_length=32,
        unique=True,
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    deadline_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["status", "deadline_at"],
                name="game_status_deadline_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    ~models.Q(status="running")
                    | (
                        models.Q(started_at__isnull=False)
                        & models.Q(deadline_at__isnull=False)
                        & models.Q(
                            deadline_at__gt=models.F("started_at"),
                        )
                    )
                ),
                name="game_running_has_timer",
            ),
        ]


class GameParticipant(models.Model):
    class Status(models.TextChoices):
        WAITING = "waiting", "En attente"
        PLAYING = "playing", "En cours"
        SUCCEEDED = "succeeded", "Cible atteinte"
        WON_BY_FORFEIT = "won_forfeit", "Victoire par forfait"
        LOST = "lost", "Duel perdu"
        TIMED_OUT = "timed_out", "Temps écoulé"
        ABANDONED = "abandoned", "Abandon"

    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
        related_name="participants",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="game_participations",
    )

    is_ready = models.BooleanField(default=False)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.WAITING,
    )

    current_page_id = models.PositiveBigIntegerField()
    current_page_title = models.TextField()

    # Nombre de nouveaux déplacements, hors retours dans l'historique.
    move_count = models.PositiveIntegerField(default=0)

    # Durée calculée par le serveur, jamais fournie par le navigateur.
    elapsed_ms = models.PositiveBigIntegerField(null=True, blank=True)

    joined_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["game", "user"],
                name="game_unique_participant",
            ),
            models.CheckConstraint(
                condition=models.Q(current_page_id__gt=0),
                name="game_participant_positive_page",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(status="succeeded")
                    | (
                        models.Q(elapsed_ms__isnull=False)
                        & models.Q(finished_at__isnull=False)
                    )
                ),
                name="game_success_has_result",
            ),
            models.UniqueConstraint(
                fields=["game"],
                condition=models.Q(
                    status__in=["succeeded", "won_forfeit"],
                ),
                name="game_unique_winner",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(status="won_forfeit")
                    | (
                        models.Q(finished_at__isnull=False)
                        & models.Q(elapsed_ms__isnull=True)
                    )
                ),
                name="game_forfeit_has_no_time",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "-joined_at"],
                name="game_participant_user_idx",
            ),
            models.Index(
                fields=["game", "status", "elapsed_ms"],
                name="game_participant_result_idx",
            ),
        ]


class GameMove(models.Model):
    class Kind(models.TextChoices):
        LINK = "link", "Lien suivi"
        BACK = "back", "Retour dans le parcours"

    participant = models.ForeignKey(
        GameParticipant,
        on_delete=models.CASCADE,
        related_name="moves",
    )

    # Réutilisé par le client lorsqu'il réessaie la même requête.
    request_id = models.UUIDField()

    # Ordre de toutes les actions, retours compris.
    position = models.PositiveIntegerField()

    source_page_id = models.PositiveBigIntegerField()
    target_page_id = models.PositiveBigIntegerField()
    target_page_title = models.TextField()

    back_to_position = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    kind = models.CharField(
        max_length=8,
        choices=Kind.choices,
        default=Kind.LINK,
    )
    created_at = models.DateTimeField(auto_now_add=True)


    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["participant", "request_id"],
                name="game_unique_move_request",
            ),
            models.UniqueConstraint(
                fields=["participant", "position"],
                name="game_unique_move_position",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(position__gt=0)
                    & models.Q(source_page_id__gt=0)
                    & models.Q(target_page_id__gt=0)
                ),
                name="game_move_positive_values",
            ),
            models.CheckConstraint(
                condition=~models.Q(
                    source_page_id=models.F("target_page_id"),
                ),
                name="game_move_distinct_pages",
            ),
        ]