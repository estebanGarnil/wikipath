
from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    email_verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    email_verified_for = models.EmailField(
        max_length=254,
        blank=True,
        default="",
        editable=False,
    )

    last_activity_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    inactivity_warning_sent_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    terms_accepted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    terms_version = models.CharField(
        max_length=32,
        blank=True,
        default="",
    )

    @property
    def email_is_verified(self):
        email = self.user.email.strip().lower()

        return bool(
            email
            and self.email_verified_at is not None
            and self.email_verified_for.strip().lower() == email
        )

    def __str__(self):
        return f"Profil de {self.user.get_username()}"
