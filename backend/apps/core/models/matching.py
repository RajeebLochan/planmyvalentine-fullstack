from django.conf import settings
from django.db import models

from .base import UUIDModel, default_invitation_expiry
from .couples import Couple


class MatchSession(UUIDModel):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        REVEALED = "revealed", "Revealed"
        EXPIRED = "expired", "Expired"
        CLOSED = "closed", "Closed"

    couple = models.ForeignKey(
        Couple,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="match_sessions",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_match_sessions",
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.OPEN, db_index=True
    )
    expires_at = models.DateTimeField(default=default_invitation_expiry, db_index=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        ordering = ("-created_at",)


class MatchOption(UUIDModel):
    session = models.ForeignKey(MatchSession, on_delete=models.CASCADE, related_name="options")
    category = models.CharField(max_length=40, db_index=True)
    label = models.CharField(max_length=120)
    value = models.JSONField(default=dict, blank=True)
    order = models.PositiveSmallIntegerField(default=1)
    demo_partner_response = models.CharField(max_length=16, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("session", "category", "label"), name="unique_match_option"
            )
        ]
        ordering = ("category", "order", "label")


class MatchResponse(UUIDModel):
    class Choice(models.TextChoices):
        LIKE = "like", "Like"
        DISLIKE = "dislike", "Dislike"
        SKIP = "skip", "Skip"
        MAYBE = "maybe", "Maybe"

    option = models.ForeignKey(MatchOption, on_delete=models.CASCADE, related_name="responses")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="match_responses",
    )
    choice = models.CharField(max_length=16, choices=Choice.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("option", "user"), name="unique_user_match_response")
        ]
        indexes = [models.Index(fields=("user", "choice"))]


class MatchSubmission(UUIDModel):
    session = models.ForeignKey(MatchSession, on_delete=models.CASCADE, related_name="submissions")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="match_submissions",
    )
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("session", "user"), name="unique_match_submission")
        ]
