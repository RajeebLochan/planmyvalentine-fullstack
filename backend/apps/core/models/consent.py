from django.conf import settings
from django.db import models

from .base import UUIDModel


class ConsentRecord(UUIDModel):
    class Kind(models.TextChoices):
        TERMS_PRIVACY = "terms_privacy", "Terms and privacy"
        AI_PROCESSING = "ai_processing", "AI processing"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="consent_records",
    )
    kind = models.CharField(max_length=32, choices=Kind.choices)
    version = models.CharField(max_length=40)
    granted = models.BooleanField(default=False)
    granted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    source = models.CharField(max_length=32, default="api")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "kind", "version"),
                name="unique_user_consent_kind_version",
            )
        ]
        indexes = [models.Index(fields=("user", "kind", "-created_at"))]
        ordering = ("-created_at",)
