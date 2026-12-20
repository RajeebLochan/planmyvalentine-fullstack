from __future__ import annotations

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify

from .base import TimeStampedModel, UUIDModel
from .couples import Couple


class TaxonomyTerm(UUIDModel):
    class Kind(models.TextChoices):
        CATEGORY = "category", "Date category"
        MOOD = "mood", "Mood"
        INTEREST = "interest", "Interest"
        OCCASION = "occasion", "Occasion"

    kind = models.CharField(max_length=16, choices=Kind.choices, db_index=True)
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=100)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("kind", "slug"), name="unique_taxonomy_kind_slug")
        ]
        ordering = ("kind", "name")

    def save(self, *args, **kwargs):
        self.slug = self.slug or slugify(self.name)
        return super().save(*args, **kwargs)


class InvitationTheme(UUIDModel):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    premium = models.BooleanField(default=False)
    active = models.BooleanField(default=True)


class DateTemplate(UUIDModel):
    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    occasion = models.CharField(max_length=80)
    city = models.CharField(max_length=120, blank=True)
    estimated_budget = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    content = models.JSONField(default=dict)
    is_demo = models.BooleanField(default=True)
    active = models.BooleanField(default=True)


class Venue(TimeStampedModel):
    class Setting(models.TextChoices):
        INDOOR = "indoor", "Indoor"
        OUTDOOR = "outdoor", "Outdoor"
        BOTH = "both", "Both"

    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=220)
    country = models.CharField(max_length=80, default="India")
    city = models.CharField(max_length=120, db_index=True)
    area = models.CharField(max_length=120, blank=True)
    category = models.CharField(max_length=80, db_index=True)
    description = models.TextField(blank=True)
    address = models.TextField(blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    price_level = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(4)],
    )
    setting = models.CharField(max_length=16, choices=Setting.choices, default=Setting.BOTH)
    dietary_support = models.JSONField(default=list, blank=True)
    accessibility_information = models.TextField(blank=True)
    opening_hours = models.JSONField(default=dict, blank=True)
    booking_url = models.URLField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    is_verified = models.BooleanField(default=False, db_index=True)
    is_demo = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("city", "slug"), name="unique_venue_city_slug")
        ]
        indexes = [models.Index(fields=("city", "category", "is_active"))]
        ordering = ("name",)

    def save(self, *args, **kwargs):
        self.slug = self.slug or slugify(self.name)
        return super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name}{'' if self.is_verified else ' (unverified)'}"


class DatePlan(UUIDModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PLANNED = "planned", "Planned"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="date_plans"
    )
    couple = models.ForeignKey(
        Couple, null=True, blank=True, on_delete=models.SET_NULL, related_name="date_plans"
    )
    title = models.CharField(max_length=180)
    summary = models.TextField(blank=True)
    occasion = models.CharField(max_length=80, db_index=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    country = models.CharField(max_length=80, default="India")
    city = models.CharField(max_length=120, default="Bhubaneswar", db_index=True)
    area = models.CharField(max_length=120, blank=True)
    plan_date = models.DateField(null=True, blank=True, db_index=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    budget = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    currency = models.CharField(max_length=3, default="INR")
    moods = models.JSONField(default=list, blank=True)
    preferences_snapshot = models.JSONField(default=dict, blank=True)
    is_ai_generated = models.BooleanField(default=False)
    ai_model = models.CharField(max_length=100, blank=True)
    estimated_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    actual_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    budget_status = models.CharField(max_length=32, blank=True)
    assumptions = models.JSONField(default=list, blank=True)
    checklist = models.JSONField(default=list, blank=True)
    dress_suggestion = models.TextField(blank=True)
    gift_suggestion = models.TextField(blank=True)
    romantic_message = models.TextField(blank=True)
    conversation_prompt = models.TextField(blank=True)
    surprise_clue = models.TextField(blank=True)
    backup_plan = models.TextField(blank=True)
    weather_independent_alternative = models.TextField(blank=True)
    safety_notes = models.JSONField(default=list, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=("owner", "status", "-updated_at")),
            models.Index(fields=("couple", "plan_date")),
        ]
        ordering = ("-updated_at",)

    def recalculate_estimated_total(self):
        total = self.items.aggregate(total=models.Sum("estimated_cost"))["total"] or 0
        self.estimated_total = total
        self.budget_status = (
            "within_budget" if self.estimated_total <= self.budget else "over_budget"
        )
        self.save(update_fields=("estimated_total", "budget_status", "updated_at"))


class DatePlanItem(UUIDModel):
    date_plan = models.ForeignKey(DatePlan, on_delete=models.CASCADE, related_name="items")
    order = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    venue = models.ForeignKey(
        Venue, null=True, blank=True, on_delete=models.SET_NULL, related_name="plan_items"
    )
    title = models.CharField(max_length=160)
    category = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    estimated_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    actual_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    travel_minutes = models.PositiveSmallIntegerField(default=0)
    booking_required = models.BooleanField(default=False)
    map_query = models.CharField(max_length=300, blank=True)
    what_to_carry = models.JSONField(default=list, blank=True)
    backup_option = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("date_plan", "order"), name="unique_plan_item_order")
        ]
        ordering = ("order",)
