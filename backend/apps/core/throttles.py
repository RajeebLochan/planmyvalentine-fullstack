import hashlib
from collections.abc import Mapping

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class AuthRateThrottle(AnonRateThrottle):
    scope = "auth"


class AuthEmailRateThrottle(AnonRateThrottle):
    scope = "auth"

    def get_cache_key(self, request, view):
        data = request.data if isinstance(request.data, Mapping) else {}
        identity = (data.get("email") or "").strip().lower()
        if identity:
            digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
            return self.cache_format % {
                "scope": self.scope,
                "ident": f"email:{digest}",
            }
        return None


class AIRateThrottle(UserRateThrottle):
    scope = "ai"


class PublicInvitationThrottle(AnonRateThrottle):
    scope = "public_invitation"


class DataExportThrottle(UserRateThrottle):
    scope = "data_export"


class VerificationResendThrottle(UserRateThrottle):
    rate = "3/hour"


class PaymentCheckoutThrottle(UserRateThrottle):
    scope = "payment_checkout"
    rate = "10/hour"


class PaymentVerifyThrottle(UserRateThrottle):
    scope = "payment_verify"
    rate = "20/hour"


class PaymentWebhookThrottle(AnonRateThrottle):
    scope = "payment_webhook"
    rate = "300/minute"


class ContactRateThrottle(AnonRateThrottle):
    scope = "contact"
    rate = "5/hour"


class PartnerInviteUserThrottle(UserRateThrottle):
    rate = "5/day"


class PartnerInviteRecipientThrottle(AnonRateThrottle):
    rate = "3/day"

    def get_cache_key(self, request, view):
        data = request.data if isinstance(request.data, Mapping) else {}
        email = (data.get("email") or "").strip().lower()
        if not email:
            return None
        digest = hashlib.sha256(email.encode("utf-8")).hexdigest()
        return self.cache_format % {
            "scope": "partner_invite_recipient",
            "ident": digest,
        }
