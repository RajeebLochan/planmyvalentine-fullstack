from rest_framework import serializers

from ..models.consent import ConsentRecord


class ConsentUpdateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=(ConsentRecord.Kind.AI_PROCESSING,))
    granted = serializers.BooleanField()
