from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from drf_spectacular.utils import OpenApiTypes, extend_schema_field
from rest_framework import serializers

from ..consents import record_consent
from ..models import Subscription, User, UserPreference
from ..models.consent import ConsentRecord
from ..permissions import is_active_couple_member


@extend_schema_field(OpenApiTypes.BOOL)
class OnboardingCompletedField(serializers.Field):
    def to_representation(self, user):
        return bool(user.onboarding_completed_at)

    def to_internal_value(self, value):
        if not isinstance(value, bool):
            raise serializers.ValidationError("Must be a boolean.")
        return {"onboarding_completed_at": timezone.now() if value else None}


class UserSerializer(serializers.ModelSerializer):
    timezone = serializers.CharField(source="time_zone")
    avatar_url = serializers.ImageField(source="avatar", read_only=True)
    has_completed_onboarding = OnboardingCompletedField(source="*", required=False)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "display_name",
            "avatar",
            "avatar_url",
            "city",
            "country",
            "timezone",
            "relationship_status",
            "relationship_start_date",
            "email_verified",
            "has_completed_onboarding",
            "notification_preferences",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "email",
            "avatar",
            "email_verified",
            "created_at",
            "updated_at",
        )

    def validate_timezone(self, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise serializers.ValidationError(
                "Choose a valid IANA time zone, such as Asia/Kolkata."
            ) from exc
        return value


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "display_name", "avatar")


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    terms_privacy_consent = serializers.BooleanField(write_only=True)

    class Meta:
        model = User
        fields = ("email", "password", "display_name", "terms_privacy_consent")

    def validate_email(self, value):
        return value.strip().lower()

    def validate_terms_privacy_consent(self, value):
        if not value:
            raise serializers.ValidationError(
                "Accept the current terms and privacy policy to continue."
            )
        return value

    def validate(self, attrs):
        candidate = User(email=attrs.get("email"), display_name=attrs.get("display_name", ""))
        validate_password(attrs["password"], user=candidate)
        return attrs

    def create(self, validated_data):
        validated_data.pop("terms_privacy_consent")
        password = validated_data.pop("password")
        user = User.objects.create_user(password=password, **validated_data)
        Subscription.objects.get_or_create(user=user)
        record_consent(
            user=user,
            kind=ConsentRecord.Kind.TERMS_PRIVACY,
            granted=True,
            source="registration",
        )
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False, write_only=True)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            email=attrs["email"].strip().lower(),
            password=attrs["password"],
        )
        if not user:
            raise serializers.ValidationError("The email or password is incorrect.")
        if not user.is_active:
            raise serializers.ValidationError("This account is not active.")
        attrs["user"] = user
        return attrs


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(min_length=32, max_length=256)


class PasswordResetSerializer(TokenSerializer):
    new_password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class UserPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPreference
        fields = (
            "id",
            "couple",
            "food_preferences",
            "interests",
            "avoided_activities",
            "dietary_restrictions",
            "accessibility_requirements",
            "typical_budget",
            "preferred_date_moods",
            "visibility",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_couple(self, value):
        request = self.context.get("request")
        if value and (not request or not is_active_couple_member(request.user, value.pk)):
            raise serializers.ValidationError("You are not an active member of this couple space.")
        return value
