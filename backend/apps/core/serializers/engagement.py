from __future__ import annotations

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers

from ..models import (
    AIUsageLog,
    InvitationTheme,
    Memory,
    MemoryImage,
    MemoryPrivateNote,
    Milestone,
    Notification,
    Subscription,
    SurpriseInvitation,
    User,
)
from ..models.base import default_invitation_expiry, default_reminder_days
from ..permissions import is_active_couple_member
from ..services import memory_accessible_to, sanitise_image


class SurpriseInvitationSerializer(serializers.ModelSerializer):
    pin = serializers.CharField(
        write_only=True, required=False, allow_blank=True, min_length=4, max_length=12
    )
    has_pin = serializers.SerializerMethodField()
    clues = serializers.ListField(
        child=serializers.CharField(max_length=240),
        required=False,
        max_length=12,
    )

    ALLOWED_VISIBLE_FIELDS = {
        "occasion",
        "date",
        "time",
        "countdown",
        "dress_code",
        "what_to_bring",
        "meeting_location",
        "romantic_message",
        "clues",
        "calendar",
        "itinerary",
    }

    class Meta:
        model = SurpriseInvitation
        fields = (
            "id",
            "date_plan",
            "creator",
            "theme",
            "visible_fields",
            "pin",
            "has_pin",
            "recipient_name",
            "sender_name",
            "occasion",
            "dress_code",
            "what_to_bring",
            "meeting_location",
            "romantic_message",
            "clues",
            "reveal_at",
            "expires_at",
            "rsvp_status",
            "rsvp_name",
            "rsvp_message",
            "responded_at",
            "revoked_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "creator",
            "has_pin",
            "rsvp_status",
            "rsvp_name",
            "rsvp_message",
            "responded_at",
            "revoked_at",
            "created_at",
            "updated_at",
        )

    def get_has_pin(self, obj) -> bool:
        return bool(obj.pin_hash)

    def validate_visible_fields(self, value):
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise serializers.ValidationError("Visible fields must be a list of field names.")
        invalid = set(value) - self.ALLOWED_VISIBLE_FIELDS
        if invalid:
            raise serializers.ValidationError(
                f"Unsupported visible fields: {', '.join(sorted(invalid))}."
            )
        return list(dict.fromkeys(value))

    def validate_expires_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Expiry must be in the future.")
        return value

    def validate_date_plan(self, value):
        request = self.context["request"]
        allowed = (
            is_active_couple_member(request.user, value.couple_id)
            if value.couple_id
            else value.owner_id == request.user.id
        )
        if not allowed:
            raise serializers.ValidationError("You cannot invite someone to this plan.")
        return value

    def validate_clues(self, value):
        return list(dict.fromkeys(value))

    def validate_theme(self, value):
        theme = InvitationTheme.objects.filter(slug=value, active=True).first()
        if not theme:
            raise serializers.ValidationError("Choose an available invitation theme.")
        if theme.premium:
            subscription, _ = Subscription.objects.get_or_create(user=self.context["request"].user)
            if not subscription.has_premium_access:
                raise serializers.ValidationError(
                    "This invitation theme requires an active Premium subscription."
                )
        return value

    def validate(self, attrs):
        reveal_at = attrs.get("reveal_at", getattr(self.instance, "reveal_at", None))
        expires_at = attrs.get(
            "expires_at",
            getattr(self.instance, "expires_at", None) or default_invitation_expiry(),
        )
        if reveal_at and reveal_at >= expires_at:
            raise serializers.ValidationError(
                {"reveal_at": "Reveal time must be earlier than the invitation expiry."}
            )
        return attrs

    def update(self, instance, validated_data):
        pin = validated_data.pop("pin", None)
        instance = super().update(instance, validated_data)
        if pin is not None:
            instance.pin_hash = make_password(pin) if pin else ""
            instance.save(update_fields=("pin_hash", "updated_at"))
        return instance


class PublicRSVPSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=(
            SurpriseInvitation.RSVP.YES,
            SurpriseInvitation.RSVP.MAYBE,
            SurpriseInvitation.RSVP.NO,
        )
    )
    name = serializers.CharField(max_length=120, required=False, allow_blank=True)
    message = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    pin = serializers.CharField(max_length=12, required=False, allow_blank=True, write_only=True)


class MilestoneSerializer(serializers.ModelSerializer):
    date = serializers.DateField(source="event_date")
    reminder_days = serializers.JSONField(required=False)

    class Meta:
        model = Milestone
        fields = (
            "id",
            "couple",
            "title",
            "occasion",
            "date",
            "recurrence",
            "reminder_days",
            "note",
            "custom_reminder_at",
            "email_enabled",
            "in_app_enabled",
            "active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_couple(self, value):
        if value and not is_active_couple_member(self.context["request"].user, value.pk):
            raise serializers.ValidationError("You are not a member of this couple space.")
        return value

    def validate(self, attrs):
        request = self.context["request"]
        email_enabled = attrs.get(
            "email_enabled",
            getattr(self.instance, "email_enabled", True),
        )
        if email_enabled and not request.user.email_verified:
            raise serializers.ValidationError(
                {"email_enabled": "Verify your email before enabling email reminders."}
            )
        reminder_days = attrs.get(
            "reminder_days",
            getattr(self.instance, "reminder_days", default_reminder_days()),
        )
        custom_reminder_at = attrs.get(
            "custom_reminder_at",
            getattr(self.instance, "custom_reminder_at", None),
        )
        uses_advanced_reminders = custom_reminder_at or not set(reminder_days).issubset(
            default_reminder_days()
        )
        if uses_advanced_reminders:
            subscription, _ = Subscription.objects.get_or_create(user=request.user)
            if not subscription.has_premium_access:
                raise serializers.ValidationError(
                    {"reminders": "Custom milestone reminders require Premium."}
                )
        if self.instance and "couple" in attrs and attrs["couple"] != self.instance.couple:
            raise serializers.ValidationError(
                {"couple": "A milestone's sharing scope cannot be changed."}
            )
        return attrs

    def validate_reminder_days(self, value):
        if isinstance(value, int) and not isinstance(value, bool):
            value = [value]
        if not isinstance(value, list) or any(
            isinstance(day, bool) or not isinstance(day, int) or day < 0 or day > 366
            for day in value
        ):
            raise serializers.ValidationError("Reminder days must be integers from 0 to 366.")
        return sorted(set(value), reverse=True)


class MemoryImageSerializer(serializers.ModelSerializer):
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = MemoryImage
        fields = (
            "id",
            "memory",
            "image",
            "download_url",
            "original_name",
            "alt_text",
            "content_type",
            "byte_size",
            "created_at",
        )
        read_only_fields = (
            "id",
            "original_name",
            "content_type",
            "byte_size",
            "created_at",
            "download_url",
        )
        extra_kwargs = {"image": {"write_only": True}}

    def get_download_url(self, obj) -> str:
        request = self.context.get("request")
        path = f"/api/v1/memory-images/{obj.id}/download/"
        return request.build_absolute_uri(path) if request else path

    def validate_memory(self, value):
        if not memory_accessible_to(value, self.context["request"].user):
            raise serializers.ValidationError("You cannot add an image to this memory.")
        return value

    def create(self, validated_data):
        upload = validated_data.pop("image")
        user = self.context["request"].user
        if not user.email_verified:
            raise serializers.ValidationError(
                {"image": "Verify your email before uploading images."}
            )
        original_name = upload.name[:255]
        content_type = getattr(upload, "content_type", "")[:80]
        clean = sanitise_image(upload)
        with transaction.atomic():
            User.objects.select_for_update().get(pk=user.pk)
            subscription, _ = Subscription.objects.get_or_create(user=user)
            premium = subscription.has_premium_access
            per_memory_limit = 50 if premium else 10
            storage_limit = 1024 * 1024 * 1024 if premium else 100 * 1024 * 1024
            memory = validated_data["memory"]
            if memory.images.count() >= per_memory_limit:
                raise serializers.ValidationError(
                    {"image": "This memory has reached its image limit."}
                )
            used = (
                MemoryImage.objects.filter(owner=user).aggregate(total=Sum("byte_size"))["total"]
                or 0
            )
            if used + clean.size > storage_limit:
                raise serializers.ValidationError(
                    {"image": "Your memory image storage limit has been reached."}
                )
            return MemoryImage.objects.create(
                owner=user,
                image=clean,
                original_name=original_name,
                content_type=content_type,
                byte_size=clean.size,
                **validated_data,
            )


class MemorySerializer(serializers.ModelSerializer):
    images = MemoryImageSerializer(many=True, read_only=True)
    private_note = serializers.CharField(
        required=False, allow_blank=True, write_only=True, max_length=10000
    )
    my_private_note = serializers.SerializerMethodField()
    date = serializers.DateField(source="memory_date")
    story = serializers.CharField(source="shared_note", required=False, allow_blank=True)
    photo_urls = serializers.SerializerMethodField()
    cover_url = serializers.SerializerMethodField()

    class Meta:
        model = Memory
        fields = (
            "id",
            "couple",
            "date_plan",
            "title",
            "date",
            "location",
            "story",
            "private_note",
            "my_private_note",
            "rating",
            "favourite_moment",
            "total_amount_spent",
            "currency",
            "tags",
            "mood",
            "would_do_again",
            "images",
            "photo_urls",
            "cover_url",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "images",
            "my_private_note",
            "photo_urls",
            "cover_url",
            "created_at",
            "updated_at",
        )

    def get_photo_urls(self, obj) -> list[str]:
        return [
            MemoryImageSerializer(image, context=self.context).get_download_url(image)
            for image in obj.images.all()
        ]

    def get_cover_url(self, obj) -> str | None:
        urls = self.get_photo_urls(obj)
        return urls[0] if urls else None

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["private_note"] = data.pop("my_private_note", "")
        return data

    def get_my_private_note(self, obj) -> str:
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return ""
        note = next(
            (item for item in obj.private_notes.all() if item.user_id == request.user.id),
            None,
        )
        return note.note if note else ""

    def validate_couple(self, value):
        if value and not is_active_couple_member(self.context["request"].user, value.pk):
            raise serializers.ValidationError("You are not a member of this couple space.")
        return value

    def validate_date_plan(self, value):
        if value and value.status != value.Status.COMPLETED:
            raise serializers.ValidationError("Complete the date plan before creating a memory.")
        request = self.context["request"]
        if (
            value
            and value.owner_id != request.user.id
            and not is_active_couple_member(request.user, value.couple_id)
        ):
            raise serializers.ValidationError("You cannot create a memory for this plan.")
        return value

    def validate(self, attrs):
        couple = attrs.get("couple", getattr(self.instance, "couple", None))
        plan = attrs.get("date_plan", getattr(self.instance, "date_plan", None))
        if self.instance and "couple" in attrs and attrs["couple"] != self.instance.couple:
            raise serializers.ValidationError(
                {"couple": "A memory's sharing scope cannot be changed."}
            )
        if plan and plan.couple_id != getattr(couple, "id", None):
            raise serializers.ValidationError(
                {
                    "date_plan": (
                        "The memory and associated plan must use the same couple sharing scope."
                    )
                }
            )
        return attrs

    def _save_private_note(self, memory, text):
        user = self.context["request"].user
        if text:
            MemoryPrivateNote.objects.update_or_create(
                memory=memory, user=user, defaults={"note": text}
            )
        else:
            MemoryPrivateNote.objects.filter(memory=memory, user=user).delete()

    @transaction.atomic
    def create(self, validated_data):
        note = validated_data.pop("private_note", None)
        memory = Memory.objects.create(owner=self.context["request"].user, **validated_data)
        if note is not None:
            self._save_private_note(memory, note)
        return memory

    @transaction.atomic
    def update(self, instance, validated_data):
        note = validated_data.pop("private_note", None)
        instance = super().update(instance, validated_data)
        if note is not None:
            self._save_private_note(instance, note)
        return instance


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = (
            "id",
            "kind",
            "channel",
            "title",
            "body",
            "data",
            "read_at",
            "sent_at",
            "created_at",
        )
        read_only_fields = fields


class SubscriptionSerializer(serializers.ModelSerializer):
    entitlement_active = serializers.BooleanField(source="has_premium_access", read_only=True)

    class Meta:
        model = Subscription
        fields = (
            "id",
            "plan",
            "status",
            "billing_period_start",
            "billing_period_end",
            "provider",
            "entitlement_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class AIUsageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIUsageLog
        fields = (
            "id",
            "feature",
            "model",
            "request_id",
            "input_token_count",
            "output_token_count",
            "success",
            "latency_ms",
            "error_code",
            "created_at",
        )
        read_only_fields = fields
