from __future__ import annotations

from django.db import transaction
from rest_framework import serializers

from ..models import Couple, DatePlan, DatePlanItem, Venue
from ..permissions import is_active_couple_member


class VenueSerializer(serializers.ModelSerializer):
    verification_label = serializers.SerializerMethodField()

    class Meta:
        model = Venue
        fields = (
            "id",
            "name",
            "slug",
            "country",
            "city",
            "area",
            "category",
            "description",
            "address",
            "latitude",
            "longitude",
            "price_level",
            "setting",
            "dietary_support",
            "accessibility_information",
            "opening_hours",
            "booking_url",
            "phone",
            "is_verified",
            "is_demo",
            "verification_label",
        )

    def get_verification_label(self, obj) -> str:
        return (
            "Verified"
            if obj.is_verified
            else "Unverified demo data"
            if obj.is_demo
            else "Unverified"
        )


class DatePlanItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = DatePlanItem
        fields = (
            "id",
            "order",
            "venue",
            "title",
            "category",
            "description",
            "start_time",
            "end_time",
            "estimated_cost",
            "actual_cost",
            "travel_minutes",
            "booking_required",
            "map_query",
            "what_to_carry",
            "backup_option",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start and end and end == start:
            raise serializers.ValidationError({"end_time": "End time must differ from start time."})
        venue = attrs.get("venue")
        if venue and (not venue.is_verified or not venue.is_active):
            raise serializers.ValidationError(
                {"venue": "Only active, verified venues can be attached to an itinerary."}
            )
        return attrs


class DatePlanSerializer(serializers.ModelSerializer):
    itinerary = DatePlanItemSerializer(source="items", many=True, required=False)
    mood = serializers.ListField(
        source="moods", child=serializers.CharField(max_length=80), required=False
    )
    date = serializers.DateField(source="plan_date", required=False, allow_null=True)
    preferences_snapshot = serializers.JSONField(read_only=True)

    class Meta:
        model = DatePlan
        fields = (
            "id",
            "owner",
            "couple",
            "title",
            "summary",
            "occasion",
            "status",
            "country",
            "city",
            "area",
            "date",
            "start_time",
            "end_time",
            "budget",
            "currency",
            "mood",
            "preferences_snapshot",
            "is_ai_generated",
            "ai_model",
            "estimated_total",
            "actual_total",
            "budget_status",
            "assumptions",
            "checklist",
            "dress_suggestion",
            "gift_suggestion",
            "romantic_message",
            "conversation_prompt",
            "surprise_clue",
            "backup_plan",
            "weather_independent_alternative",
            "safety_notes",
            "completed_at",
            "itinerary",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "owner",
            "is_ai_generated",
            "ai_model",
            "estimated_total",
            "budget_status",
            "completed_at",
            "created_at",
            "updated_at",
        )

    def validate_couple(self, value):
        if value and not is_active_couple_member(self.context["request"].user, value.pk):
            raise serializers.ValidationError("You are not a member of this couple space.")
        return value

    def validate_currency(self, value):
        value = value.upper()
        if len(value) != 3 or not value.isalpha():
            raise serializers.ValidationError("Currency must be a three-letter ISO code.")
        return value

    def validate(self, attrs):
        if self.instance and "couple" in attrs and attrs["couple"] != self.instance.couple:
            raise serializers.ValidationError(
                {"couple": "A date plan's sharing scope cannot be changed."}
            )
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start and end and end == start:
            raise serializers.ValidationError({"end_time": "End time must differ from start time."})
        city = attrs.get("city", getattr(self.instance, "city", ""))
        for item in attrs.get("items", []):
            venue = item.get("venue")
            if venue and venue.city.casefold() != city.casefold():
                raise serializers.ValidationError(
                    {"itinerary": (f"{venue.name} is not in the selected plan city.")}
                )
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request and request.user.id != instance.owner_id:
            data.pop("preferences_snapshot", None)
        return data

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop("items", [])
        plan = DatePlan.objects.create(owner=self.context["request"].user, **validated_data)
        for item in items:
            DatePlanItem.objects.create(date_plan=plan, **item)
        plan.recalculate_estimated_total()
        return plan

    @transaction.atomic
    def update(self, instance, validated_data):
        marker = object()
        items = validated_data.pop("items", marker)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        instance.save()
        if items is not marker:
            instance.items.all().delete()
            for item in items:
                DatePlanItem.objects.create(date_plan=instance, **item)
        instance.recalculate_estimated_total()
        return instance


class PlanGenerationInputSerializer(serializers.Serializer):
    couple_id = serializers.PrimaryKeyRelatedField(
        source="couple",
        queryset=Couple.objects.filter(status=Couple.Status.ACTIVE),
        required=False,
        allow_null=True,
    )
    ai_processing_consent = serializers.BooleanField(required=False, default=False)
    occasion = serializers.CharField(max_length=80)
    country = serializers.CharField(max_length=80, default="India")
    city = serializers.CharField(max_length=120, default="Bhubaneswar")
    area = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    start_location = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default=""
    )
    setting = serializers.ChoiceField(choices=("home", "online", "outside"), default="outside")
    travel_radius_km = serializers.IntegerField(min_value=0, max_value=100, default=10)
    date = serializers.DateField()
    start_time = serializers.TimeField()
    duration_minutes = serializers.IntegerField(min_value=30, max_value=1440, default=180)
    timing_flexibility = serializers.ChoiceField(choices=("fixed", "flexible"), default="fixed")
    day_part = serializers.ChoiceField(
        choices=("morning", "afternoon", "evening", "night"), default="evening"
    )
    total_budget = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    currency = serializers.CharField(min_length=3, max_length=3, default="INR")
    transport_included = serializers.BooleanField(default=True)
    spending_level = serializers.CharField(max_length=40, default="balanced")
    moods = serializers.ListField(
        child=serializers.CharField(max_length=80), required=False, default=list
    )
    interests = serializers.ListField(
        child=serializers.CharField(max_length=80), required=False, default=list
    )
    food_preferences = serializers.ListField(
        child=serializers.CharField(max_length=80), required=False, default=list
    )
    dietary_preference = serializers.CharField(
        max_length=80, required=False, allow_blank=True, default=""
    )
    allergies = serializers.ListField(
        child=serializers.CharField(max_length=120), required=False, default=list
    )
    activities_to_avoid = serializers.ListField(
        child=serializers.CharField(max_length=120), required=False, default=list
    )
    accessibility_requirements = serializers.ListField(
        child=serializers.CharField(max_length=200), required=False, default=list
    )
    transportation_mode = serializers.CharField(max_length=80, default="walking/cab")
    indoor_outdoor = serializers.CharField(max_length=40, default="either")
    alcohol_free = serializers.BooleanField(default=False)
    privacy_preference = serializers.CharField(max_length=80, default="balanced")
    surprise_mode = serializers.BooleanField(default=False)
    additional_notes = serializers.CharField(
        max_length=1200, required=False, allow_blank=True, default=""
    )

    def validate_currency(self, value):
        return value.upper()

    def validate_couple_id(self, value):
        request = self.context.get("request")
        if value and (not request or not is_active_couple_member(request.user, value.pk)):
            raise serializers.ValidationError("You are not an active member of this couple space.")
        return value
