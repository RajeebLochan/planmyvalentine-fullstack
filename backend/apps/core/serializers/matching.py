from rest_framework import serializers

from ..models import MatchOption, MatchResponse, MatchSession, MatchSubmission
from ..permissions import is_active_couple_member


class MatchOptionSerializer(serializers.ModelSerializer):
    my_response = serializers.SerializerMethodField()

    class Meta:
        model = MatchOption
        fields = (
            "id",
            "category",
            "label",
            "value",
            "order",
            "my_response",
        )

    def get_my_response(self, obj) -> str | None:
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        response = next(
            (item for item in obj.responses.all() if item.user_id == request.user.id),
            None,
        )
        return response.choice if response else None


class MatchSessionSerializer(serializers.ModelSerializer):
    my_response_count = serializers.SerializerMethodField()
    demo = serializers.BooleanField(source="is_demo", required=False)
    my_submitted = serializers.SerializerMethodField()

    class Meta:
        model = MatchSession
        fields = (
            "id",
            "couple",
            "created_by",
            "status",
            "expires_at",
            "demo",
            "my_response_count",
            "my_submitted",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_by",
            "status",
            "my_response_count",
            "my_submitted",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        couple = attrs.get("couple")
        is_demo = attrs.get("is_demo", False)
        if not is_demo and couple is None:
            raise serializers.ValidationError(
                {"couple": "Choose a couple space or enable demo mode."}
            )
        if couple and not is_active_couple_member(self.context["request"].user, couple.pk):
            raise serializers.ValidationError(
                {"couple": "You are not a member of this couple space."}
            )
        return attrs

    def get_my_response_count(self, obj) -> int:
        return MatchResponse.objects.filter(
            option__session=obj, user=self.context["request"].user
        ).count()

    def get_my_submitted(self, obj) -> bool:
        return MatchSubmission.objects.filter(
            session=obj, user=self.context["request"].user
        ).exists()


class MatchResponseInputSerializer(serializers.Serializer):
    option_id = serializers.PrimaryKeyRelatedField(
        source="option", queryset=MatchOption.objects.all()
    )
    choice = serializers.ChoiceField(choices=MatchResponse.Choice.choices)
