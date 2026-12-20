from rest_framework.response import Response
from rest_framework.views import APIView

from ..consents import consent_status, record_consent
from ..serializers.consent import ConsentUpdateSerializer
from ..services import audit


class ConsentView(APIView):
    serializer_class = ConsentUpdateSerializer

    def get(self, request):
        return Response({"consents": consent_status(request.user)})

    def post(self, request):
        serializer = ConsentUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = record_consent(
            user=request.user,
            kind=serializer.validated_data["kind"],
            granted=serializer.validated_data["granted"],
            source="settings",
        )
        audit(
            request,
            "consent.updated",
            request.user,
            kind=record.kind,
            version=record.version,
            granted=record.granted,
        )
        return Response({"consents": consent_status(request.user)})
