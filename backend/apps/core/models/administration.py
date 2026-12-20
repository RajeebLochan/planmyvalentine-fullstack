from __future__ import annotations

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

from .base import UUIDModel


class ReportedContent(UUIDModel):
    class Reason(models.TextChoices):
        SPAM = "spam", "Spam or misleading"
        HARASSMENT = "harassment", "Harassment"
        HATE_SPEECH = "hate_speech", "Hate speech"
        SEXUAL_CONTENT = "sexual_content", "Sexual content"
        VIOLENCE = "violence", "Violence or threats"
        PRIVACY = "privacy", "Privacy concern"
        INTELLECTUAL_PROPERTY = "intellectual_property", "Intellectual property"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        UNDER_REVIEW = "under_review", "Under review"
        RESOLVED = "resolved", "Resolved"
        DISMISSED = "dismissed", "Dismissed"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="content_reports",
    )
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        related_name="+",
    )
    object_id = models.UUIDField()
    content_object = GenericForeignKey("content_type", "object_id")
    reason = models.CharField(max_length=32, choices=Reason.choices)
    details = models.TextField(blank=True)
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.OPEN,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_content_reports",
        limit_choices_to={"is_staff": True},
    )
    resolution_note = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = (
            models.Index(
                fields=("status", "-created_at"),
                name="core_report_status_created_idx",
            ),
            models.Index(
                fields=("content_type", "object_id"),
                name="core_report_target_idx",
            ),
            models.Index(
                fields=("assigned_to", "status"),
                name="core_report_assignee_idx",
            ),
        )
        constraints = (
            models.UniqueConstraint(
                fields=("reporter", "content_type", "object_id"),
                condition=models.Q(
                    reporter__isnull=False,
                    status__in=("open", "under_review"),
                ),
                name="unique_active_report_per_reporter_target",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        status__in=("open", "under_review"),
                        resolved_at__isnull=True,
                    )
                    | models.Q(
                        status__in=("resolved", "dismissed"),
                        resolved_at__isnull=False,
                    )
                ),
                name="reported_resolution_matches_status",
            ),
        )

    def _sync_resolution_timestamp(self) -> None:
        if self.status in (self.Status.RESOLVED, self.Status.DISMISSED):
            self.resolved_at = self.resolved_at or timezone.now()
        else:
            self.resolved_at = None

    def clean(self) -> None:
        super().clean()
        self._sync_resolution_timestamp()
        if self.assigned_to_id and not self.assigned_to.is_staff:
            raise ValidationError({"assigned_to": "Content reports can only be assigned to staff."})

    def save(self, *args, **kwargs) -> None:
        self._sync_resolution_timestamp()
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"resolved_at"}
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.get_reason_display()} report {self.id}"


class PromotionalPackage(UUIDModel):
    class Plan(models.TextChoices):
        PREMIUM = "premium", "Premium"
        FOUNDING_LIFETIME = "founding_lifetime", "Founding Lifetime"

    name = models.CharField(max_length=120)
    code = models.CharField(max_length=40, unique=True)
    description = models.TextField(blank=True)
    plan = models.CharField(max_length=32, choices=Plan.choices)
    price_subunits = models.PositiveBigIntegerField(validators=(MinValueValidator(10),))
    currency = models.CharField(
        max_length=3,
        default="INR",
        validators=(
            RegexValidator(
                regex=r"^[A-Za-z]{3}$",
                message="Currency must be a three-letter ISO code.",
            ),
        ),
    )
    access_days = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=(MinValueValidator(1),),
        help_text="Required for Premium packages; leave empty for lifetime access.",
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    redemption_limit = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=(MinValueValidator(1),),
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("-starts_at", "name")
        indexes = (
            models.Index(
                fields=("is_active", "starts_at", "ends_at"),
                name="core_promo_active_window_idx",
            ),
            models.Index(
                fields=("plan", "is_active"),
                name="core_promo_plan_active_idx",
            ),
        )
        constraints = (
            models.CheckConstraint(
                condition=models.Q(price_subunits__gte=10),
                name="promo_price_at_least_ten",
            ),
            models.CheckConstraint(
                condition=~models.Q(code=""),
                name="promo_code_not_blank",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__isnull=True)
                | models.Q(ends_at__gt=models.F("starts_at")),
                name="promo_valid_availability_window",
            ),
            models.CheckConstraint(
                condition=models.Q(redemption_limit__isnull=True)
                | models.Q(redemption_limit__gte=1),
                name="promo_redemption_limit_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        plan="premium",
                        access_days__gte=1,
                    )
                    | models.Q(
                        plan="founding_lifetime",
                        access_days__isnull=True,
                    )
                ),
                name="promo_access_matches_plan",
            ),
        )

    def clean(self) -> None:
        super().clean()
        self.code = self.code.strip().upper()
        self.currency = self.currency.strip().upper()
        errors = {}
        if not self.code:
            errors["code"] = "Enter a promotional code."
        if self.ends_at and self.ends_at <= self.starts_at:
            errors["ends_at"] = "The package must end after it starts."
        if self.plan == self.Plan.PREMIUM and not self.access_days:
            errors["access_days"] = "Premium packages require an access duration."
        if self.plan == self.Plan.FOUNDING_LIFETIME and self.access_days is not None:
            errors["access_days"] = "Lifetime packages cannot have an access duration."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs) -> None:
        self.code = self.code.strip().upper()
        self.currency = self.currency.strip().upper()
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {
                "code",
                "currency",
            }
        super().save(*args, **kwargs)

    @property
    def is_currently_available(self) -> bool:
        now = timezone.now()
        return (
            self.is_active
            and self.starts_at <= now
            and (self.ends_at is None or self.ends_at > now)
        )

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"
