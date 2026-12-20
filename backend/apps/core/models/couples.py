from __future__ import annotations

import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .base import UUIDModel, default_invitation_expiry, hash_secret, token_matches


class Couple(UUIDModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    name = models.CharField(max_length=120)
    relationship_start_date = models.DateField(null=True, blank=True)
    city = models.CharField(max_length=120, blank=True, default="Bhubaneswar")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="created_couples",
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return self.name


class CoupleMembership(UUIDModel):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        PARTNER = "partner", "Partner"

    class JoinStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        LEFT = "left", "Left"

    couple = models.ForeignKey(Couple, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="couple_memberships",
    )
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.PARTNER)
    join_status = models.CharField(
        max_length=16,
        choices=JoinStatus.choices,
        default=JoinStatus.ACTIVE,
        db_index=True,
    )
    joined_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("couple", "user"), name="unique_couple_user_membership")
        ]
        indexes = [models.Index(fields=("couple", "join_status"))]

    def clean(self):
        if self.join_status != self.JoinStatus.ACTIVE or not self.couple_id:
            return
        active = CoupleMembership.objects.filter(
            couple_id=self.couple_id, join_status=self.JoinStatus.ACTIVE
        )
        if self.pk:
            active = active.exclude(pk=self.pk)
        if active.count() >= 2:
            raise ValidationError(
                {"couple": "A standard couple space can have at most two active members."}
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class PartnerInvitation(UUIDModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REVOKED = "revoked", "Revoked"
        EXPIRED = "expired", "Expired"

    couple = models.ForeignKey(Couple, on_delete=models.CASCADE, related_name="partner_invitations")
    email = models.EmailField(db_index=True)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField(default=default_invitation_expiry, db_index=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_partner_invitations",
    )
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="accepted_partner_invitations",
    )

    class Meta:
        indexes = [
            models.Index(fields=("email", "status")),
            models.Index(fields=("status", "expires_at")),
        ]

    @classmethod
    def issue(cls, **kwargs):
        raw = secrets.token_urlsafe(48)
        invitation = cls.objects.create(token_hash=hash_secret(raw), **kwargs)
        return invitation, raw

    @property
    def is_expired(self) -> bool:
        return self.expires_at <= timezone.now()

    def matches(self, raw_token: str) -> bool:
        return token_matches(raw_token, self.token_hash)


class UserPreference(UUIDModel):
    class Visibility(models.TextChoices):
        PRIVATE = "private", "Private"
        SHARED = "shared", "Shared with partner"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="preferences"
    )
    couple = models.ForeignKey(
        Couple, null=True, blank=True, on_delete=models.CASCADE, related_name="preferences"
    )
    food_preferences = models.JSONField(default=list, blank=True)
    interests = models.JSONField(default=list, blank=True)
    avoided_activities = models.JSONField(default=list, blank=True)
    dietary_restrictions = models.JSONField(default=list, blank=True)
    accessibility_requirements = models.JSONField(default=list, blank=True)
    typical_budget = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    preferred_date_moods = models.JSONField(default=list, blank=True)
    visibility = models.CharField(
        max_length=16, choices=Visibility.choices, default=Visibility.PRIVATE
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "couple"), name="unique_user_couple_preference"
            ),
            models.UniqueConstraint(
                fields=("user",),
                condition=Q(couple__isnull=True),
                name="unique_solo_preference",
            ),
        ]
