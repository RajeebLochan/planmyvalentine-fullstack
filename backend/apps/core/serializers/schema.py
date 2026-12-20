from rest_framework import serializers


class EmptySerializer(serializers.Serializer):
    """Named empty body used for endpoints without a JSON request payload."""


class CsrfTokenSerializer(serializers.Serializer):
    csrf_token = serializers.CharField(read_only=True)
