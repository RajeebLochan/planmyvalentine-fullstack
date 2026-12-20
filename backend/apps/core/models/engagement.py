from __future__ import annotations

import secrets
import uuid

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models
from django.utils import timezone

from .base import (
    TimeStampedModel,
    UUIDModel,
    default_invitation_expiry,
    default_reminder_days,
    hash_secret,
    token_matches,
)
from .couples import Couple
from .planning import DatePlan


def memory_image_path(instance: MemoryImage, filename: str) -> str:
    extension = filename.rsplit(".", 1)[-1].lower()
    return f"memories/{instance.owner_id}/{instance.memory_id}/{uuid.uuid4().hex}.{extension}"


class SurpriseInvitation(UUIDModel):
    class RSVP(models.TextChoices):
        PENDING = "pending", "Pending"
        YES = "yes", "Yes"
        MAYBE = "maybe", "Maybe"
        NO = "no", "No"

    date_plan = models.ForeignKey(
        DatePlan, on_delete=models.CASCADE, related_name="surprise_invitations"
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="surprise_invitations",
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    theme = models.CharField(max_length=32, default="classic-romance")
    visible_fields = models.JSONField(default=list)
    pin_hash = models.CharField(max_length=128, blank=True, editable=False)
    recipient_name = models.CharField(max_length=120)
    sender_name = models.CharField(max_length=120)
    occasion = models.CharField(max_length=80, blank=True)
    dress_code = models.CharField(max_length=200, blank=True)
    what_to_bring = models.CharField(max_length=300, blank=True)
    meeting_location = models.CharField(max_length=300, blank=True)
    romantic_message = models.TextField(blank=True)
    clues = models.JSONField(default=list, blank=True)
    reveal_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(default=default_invitation_expiry, db_index=True)
    rsvp_status = models.CharField(max_length=16, choices=RSVP.choices, default=RSVP.PENDING)
    rsvp_name = models.CharField(max_length=120, blank=True)
    rsvp_message = models.TextField(blank=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=("creator", "-created_at")),
            models.Index(fields=("expires_at", "revoked_at")),
        ]

    @classmethod
    def issue(cls, *, pin: str = "", **kwargs):
        raw = secrets.token_urlsafe(48)
        invitation = cls(token_hash=hash_secret(raw), **kwargs)
        if pin:
            invitation.pin_hash = make_password(pin)
        invitation.save()
        return invitation, raw

    def matches(self, raw_token: str) -> bool:
        return token_matches(raw_token, self.token_hash)

    def check_pin(self, pin: str) -> bool:
        return not self.pin_hash or check_password(pin, self.pin_hash)

    @property
    def unavailable_reason(self) -> str:
        if self.revoked_at:
            return "revoked"
        if self.expires_at <= timezone.now():
            return "expired"
        return ""


class Milestone(UUIDModel):
    class Recurrence(models.TextChoices):
        NONE = "none", "Does not repeat"
        YEARLY = "yearly", "Yearly"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="milestones"
    )
    couple = models.ForeignKey(
        Couple,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="milestones",
    )
    title = models.CharField(max_length=160)
    occasion = models.CharField(max_length=80)
    note = models.TextField(blank=True)
    event_date = models.DateField(db_index=True)
    recurrence = models.CharField(
        max_length=16, choices=Recurrence.choices, default=Recurrence.YEARLY
    )
    reminder_days = models.JSONField(default=default_reminder_days)
    custom_reminder_at = models.DateTimeField(null=True, blank=True)
    email_enabled = models.BooleanField(default=True)
    in_app_enabled = models.BooleanField(default=True)
    active = models.BooleanField(default=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=("active", "event_date"))]
        ordering = ("event_date",)


class Memory(UUIDModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memories"
    )
    couple = models.ForeignKey(
        Couple,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="memories",
    )
    date_plan = models.OneToOneField(
        DatePlan,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="memory",
    )
    title = models.CharField(max_length=180)
    memory_date = models.DateField(db_index=True)
    location = models.CharField(max_length=240, blank=True)
    shared_note = models.TextField(blank=True)
    rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    favourite_moment = models.TextField(blank=True)
    total_amount_spent = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default="INR")
    tags = models.JSONField(default=list, blank=True)
    mood = models.JSONField(default=list, blank=True)
    would_do_again = models.BooleanField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=("owner", "-memory_date")),
            models.Index(fields=("couple", "-memory_date")),
        ]
        ordering = ("-memory_date", "-created_at")


class MemoryPrivateNote(UUIDModel):
    memory = models.ForeignKey(Memory, on_delete=models.CASCADE, related_name="private_notes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="private_memory_notes",
    )
    note = models.TextField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("memory", "user"), name="unique_private_note_per_user")
        ]


class MemoryImage(UUIDModel):
    memory = models.ForeignKey(Memory, on_delete=models.CASCADE, related_name="images")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memory_images",
    )
    image = models.ImageField(
        upload_to=memory_image_path,
        validators=[FileExtensionValidator(allowed_extensions=("jpg", "jpeg", "png", "webp"))],
    )
    original_name = models.CharField(max_length=255, blank=True)
    alt_text = models.CharField(max_length=300, blank=True)
    content_type = models.CharField(max_length=80, blank=True)
    byte_size = models.PositiveIntegerField(default=0)


class Notification(UUIDModel):
    class Channel(models.TextChoices):
        IN_APP = "in_app", "In app"
        EMAIL = "email", "Email"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    kind = models.CharField(max_length=64, db_index=True)
    channel = models.CharField(max_length=16, choices=Channel.choices, default=Channel.IN_APP)
    title = models.CharField(max_length=180)
    body = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.CharField(
        max_length=240, null=True, blank=True, unique=True, editable=False
    )

    class Meta:
        indexes = [models.Index(fields=("user", "read_at", "-created_at"))]
        ordering = ("-created_at",)


class Subscription(UUIDModel):
    class Plan(models.TextChoices):
        FREE = "free", "Free"
        PREMIUM = "premium", "Premium"
        FOUNDING_LIFETIME = "founding_lifetime", "Founding Lifetime"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past due"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subscription",
    )
    plan = models.CharField(max_length=32, choices=Plan.choices, default=Plan.FREE)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    billing_period_start = models.DateTimeField(null=True, blank=True)
    billing_period_end = models.DateTimeField(null=True, blank=True)
    provider = models.CharField(max_length=32, default="mock")
    provider_customer_ref = models.CharField(max_length=180, blank=True)
    provider_subscription_ref = models.CharField(max_length=180, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    @property
    def has_premium_access(self) -> bool:
        if self.status != self.Status.ACTIVE or self.plan == self.Plan.FREE:
            return False
        return not self.billing_period_end or self.billing_period_end > timezone.now()


class PaymentOrder(UUIDModel):
    class Status(models.TextChoices):
        INITIALIZED = "initialized", "Initialized"
        CREATED = "created", "Created"
        PAID = "paid", "Paid"
        REFUND_PENDING = "refund_pending", "Refund pending"
        DISPUTED = "disputed", "Disputed"
        REFUNDED = "refunded", "Refunded"
        CHARGEBACK = "chargeback", "Chargeback"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    class ReversalKind(models.TextChoices):
        REFUND = "refund", "Refund"
        CHARGEBACK = "chargeback", "Chargeback"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payment_orders",
    )
    plan = models.CharField(max_length=32, choices=Subscription.Plan.choices)
    amount_subunits = models.PositiveBigIntegerField(validators=[MinValueValidator(10)])
    currency = models.CharField(max_length=3)
    provider = models.CharField(max_length=32)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.INITIALIZED, db_index=True
    )
    idempotency_key = models.CharField(max_length=100)
    receipt = models.CharField(max_length=40, unique=True)
    provider_order_id = models.CharField(max_length=180, null=True, blank=True, unique=True)
    provider_payment_id = models.CharField(max_length=180, null=True, blank=True, unique=True)
    provider_event_id = models.CharField(max_length=180, null=True, blank=True, unique=True)
    failure_code = models.CharField(max_length=80, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    entitlement_applied_at = models.DateTimeField(null=True, blank=True)
    entitlement_period_end = models.DateTimeField(null=True, blank=True)
    previous_plan = models.CharField(max_length=32, choices=Subscription.Plan.choices, blank=True)
    previous_status = models.CharField(
        max_length=16, choices=Subscription.Status.choices, blank=True
    )
    previous_billing_period_start = models.DateTimeField(null=True, blank=True)
    previous_billing_period_end = models.DateTimeField(null=True, blank=True)
    previous_provider = models.CharField(max_length=32, blank=True)
    previous_provider_subscription_ref = models.CharField(max_length=180, blank=True)
    reversal_kind = models.CharField(max_length=16, choices=ReversalKind.choices, blank=True)
    reversal_amount_subunits = models.PositiveBigIntegerField(null=True, blank=True)
    reversed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "idempotency_key"),
                name="unique_user_payment_idempotency_key",
            )
        ]
        indexes = [
            models.Index(fields=("user", "-created_at")),
            models.Index(fields=("provider", "status", "-created_at")),
        ]
        ordering = ("-created_at",)


class PaymentWebhookEvent(UUIDModel):
    class EventType(models.TextChoices):
        REFUND_CREATED = "refund.created", "Refund created"
        REFUND_PROCESSED = "refund.processed", "Refund processed"
        REFUND_FAILED = "refund.failed", "Refund failed"
        DISPUTE_CREATED = "payment.dispute.created", "Dispute created"
        DISPUTE_UNDER_REVIEW = (
            "payment.dispute.under_review",
            "Dispute under review",
        )
        DISPUTE_ACTION_REQUIRED = (
            "payment.dispute.action_required",
            "Dispute action required",
        )
        DISPUTE_WON = "payment.dispute.won", "Dispute won"
        DISPUTE_LOST = "payment.dispute.lost", "Dispute lost"
        DISPUTE_CLOSED = "payment.dispute.closed", "Dispute closed"

    class EntitlementAction(models.TextChoices):
        NONE = "none", "No entitlement change"
        REVOKED = "revoked", "Entitlement revoked"
        RESTORED = "restored", "Entitlement restored"
        PRESERVED_NEWER = "preserved_newer", "Newer entitlement preserved"

    payment_order = models.ForeignKey(
        PaymentOrder,
        on_delete=models.CASCADE,
        related_name="webhook_events",
    )
    provider = models.CharField(max_length=32)
    provider_event_id = models.CharField(max_length=180, unique=True)
    event_type = models.CharField(max_length=40, choices=EventType.choices)
    provider_entity_id = models.CharField(max_length=180)
    provider_payment_id = models.CharField(max_length=180)
    amount_subunits = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3)
    provider_status = models.CharField(max_length=32)
    reason_code = models.CharField(max_length=80, blank=True)
    phase = models.CharField(max_length=32, blank=True)
    full_reversal = models.BooleanField(default=False)
    entitlement_action = models.CharField(
        max_length=24,
        choices=EntitlementAction.choices,
        default=EntitlementAction.NONE,
    )

    class Meta:
        indexes = [
            models.Index(fields=("payment_order", "-created_at")),
            models.Index(fields=("provider", "event_type", "-created_at")),
        ]
        ordering = ("-created_at",)


class AIUsageLog(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="ai_usage_logs",
    )
    feature = models.CharField(max_length=64, db_index=True)
    model = models.CharField(max_length=100, blank=True)
    request_id = models.CharField(max_length=180, blank=True, db_index=True)
    input_token_count = models.PositiveIntegerField(default=0)
    output_token_count = models.PositiveIntegerField(default=0)
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=6, default=0)
    success = models.BooleanField(default=False, db_index=True)
    latency_ms = models.PositiveIntegerField(default=0)
    error_code = models.CharField(max_length=80, blank=True)

    class Meta:
        indexes = [models.Index(fields=("user", "feature", "-created_at"))]
        ordering = ("-created_at",)


class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100, db_index=True)
    target_type = models.CharField(max_length=80, blank=True)
    target_id = models.CharField(max_length=80, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("-created_at",)
