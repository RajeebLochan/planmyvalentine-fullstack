from django.utils import timezone
from rest_framework import serializers

from ..models import Couple, CoupleMembership, PartnerInvitation
from ..permissions import is_active_couple_member
from .auth import UserSummarySerializer


class CoupleMembershipSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)

    class Meta:
        model = CoupleMembership
        fields = ("id", "user", "role", "join_status", "joined_at")
        read_only_fields = fields


class CoupleSerializer(serializers.ModelSerializer):
    memberships = serializers.SerializerMethodField()

    class Meta:
        model = Couple
        fields = (
            "id",
            "name",
            "relationship_start_date",
            "city",
            "status",
            "created_by",
            "memberships",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_by", "memberships", "created_at", "updated_at")

    def get_memberships(self, obj) -> list[dict]:
        active = obj.memberships.filter(join_status=CoupleMembership.JoinStatus.ACTIVE)
        return CoupleMembershipSerializer(active, many=True, context=self.context).data


class PartnerInviteCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    expires_at = serializers.DateTimeField(required=False)

    def validate_email(self, value):
        value = value.strip().lower()
        request = self.context["request"]
        if value == request.user.email.lower():
            raise serializers.ValidationError("Invite your partner's email address.")
        return value

    def validate_expires_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Expiry must be in the future.")
        return value


class PartnerInvitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = PartnerInvitation
        fields = (
            "id",
            "couple",
            "email",
            "expires_at",
            "status",
            "invited_by",
            "accepted_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class AcceptPartnerInvitationSerializer(serializers.Serializer):
    token = serializers.CharField(min_length=32, max_length=256, write_only=True)


class CoupleReferenceValidator:
    requires_context = True

    def __call__(self, value, serializer_field):
        request = serializer_field.context["request"]
        if value and not is_active_couple_member(request.user, value.pk):
            raise serializers.ValidationError("You are not a member of this couple space.")
