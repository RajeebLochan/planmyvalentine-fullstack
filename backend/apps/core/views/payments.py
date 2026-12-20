import json
from contextlib import suppress

from django.conf import settings
from django.db import IntegrityError
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import PaymentOrder, PaymentWebhookEvent, Subscription
from ..payments import (
    DISPUTE_WEBHOOK_EVENTS,
    REFUND_WEBHOOK_EVENTS,
    PaymentError,
    activate_mock_order,
    activate_payment_order,
    create_razorpay_order,
    get_or_create_payment_order,
    process_dispute_webhook,
    process_refund_webhook,
    subscription_plan_catalog,
    valid_webhook_signature,
    verify_razorpay_checkout,
)
from ..serializers import (
    ContactSerializer,
    PaymentOrderSerializer,
    RazorpayVerifySerializer,
    SubscriptionCheckoutSerializer,
    SubscriptionSerializer,
)
from ..tasks import enqueue_transactional_email
from ..throttles import (
    ContactRateThrottle,
    PaymentCheckoutThrottle,
    PaymentVerifyThrottle,
    PaymentWebhookThrottle,
)


def _invalid_webhook_response():
    return Response({"detail": "Invalid webhook."}, status=status.HTTP_400_BAD_REQUEST)


def _valid_provider_ref(value):
    return isinstance(value, str) and 0 < len(value) <= 180


def _valid_reversal_payment(payment):
    if not isinstance(payment, dict):
        return False
    amount = payment.get("amount")
    currency = payment.get("currency")
    return (
        payment.get("entity") == "payment"
        and _valid_provider_ref(payment.get("id"))
        and _valid_provider_ref(payment.get("order_id"))
        and isinstance(amount, int)
        and not isinstance(amount, bool)
        and isinstance(currency, str)
        and len(currency) == 3
        and currency == currency.upper()
        and payment.get("status") in {"captured", "refunded"}
    )


def _payment_response(order, subscription, *, checkout=None, response_status=status.HTTP_200_OK):
    return Response(
        {
            "payment_order": PaymentOrderSerializer(order).data,
            "checkout": checkout,
            "subscription": SubscriptionSerializer(subscription).data,
        },
        status=response_status,
    )


class SubscriptionPlansView(APIView):
    serializer_class = SubscriptionSerializer
    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes = ()

    def get(self, request):
        return Response(subscription_plan_catalog())


class SubscriptionCheckoutView(APIView):
    serializer_class = SubscriptionCheckoutSerializer
    throttle_classes = (PaymentCheckoutThrottle,)

    def post(self, request):
        if not request.user.email_verified:
            return Response(
                {"detail": "Verify your email before starting checkout."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = SubscriptionCheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order, created = get_or_create_payment_order(
            user=request.user,
            plan=serializer.validated_data["plan"],
            idempotency_key=serializer.validated_data["idempotency_key"],
        )
        if order.status == PaymentOrder.Status.FAILED:
            return Response(
                {
                    "detail": "This checkout could not be completed. Start a new checkout.",
                    "code": order.failure_code or "payment_failed",
                },
                status=status.HTTP_409_CONFLICT,
            )
        try:
            if order.provider == "mock":
                subscription, order = activate_mock_order(order)
                return _payment_response(
                    order,
                    subscription,
                    response_status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
                )
            if order.provider != "razorpay":
                raise PaymentError("The configured payment provider is unavailable.")
            if order.status == PaymentOrder.Status.INITIALIZED:
                order = create_razorpay_order(order)
            subscription, _ = Subscription.objects.get_or_create(user=request.user)
            checkout = None
            if order.status in {
                PaymentOrder.Status.INITIALIZED,
                PaymentOrder.Status.CREATED,
            }:
                checkout = {
                    "provider": "razorpay",
                    "key_id": settings.RAZORPAY_KEY_ID,
                    "order_id": order.provider_order_id,
                    "amount_subunits": order.amount_subunits,
                    "currency": order.currency,
                    "name": "PlanMyValentine",
                    "description": dict(Subscription.Plan.choices)[order.plan],
                    "prefill": {
                        "name": request.user.display_name,
                        "email": request.user.email,
                    },
                }
            return _payment_response(
                order,
                subscription,
                checkout=checkout,
                response_status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
            )
        except PaymentError as exc:
            return Response(
                {"detail": str(exc), "code": exc.code},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class SubscriptionVerifyView(APIView):
    serializer_class = RazorpayVerifySerializer
    throttle_classes = (PaymentVerifyThrottle,)

    def post(self, request):
        if settings.PAYMENT_PROVIDER != "razorpay":
            return Response(
                {"detail": "Provider verification is unavailable."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = RazorpayVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = PaymentOrder.objects.filter(
            user=request.user,
            provider="razorpay",
            provider_order_id=serializer.validated_data["razorpay_order_id"],
        ).first()
        if not order:
            return Response(
                {"detail": "Payment order not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            subscription, order = verify_razorpay_checkout(
                order=order,
                payment_id=serializer.validated_data["razorpay_payment_id"],
                signature=serializer.validated_data["razorpay_signature"],
            )
        except PaymentError as exc:
            return Response(
                {"detail": str(exc), "code": exc.code},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return _payment_response(order, subscription)


class RazorpayWebhookView(APIView):
    serializer_class = PaymentOrderSerializer
    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes = (PaymentWebhookThrottle,)

    def post(self, request):
        raw_body = request.body
        if not raw_body or len(raw_body) > settings.PAYMENT_WEBHOOK_MAX_BYTES:
            return Response({"detail": "Invalid webhook."}, status=status.HTTP_400_BAD_REQUEST)
        signature = request.headers.get("X-Razorpay-Signature", "")
        if not valid_webhook_signature(raw_body, signature):
            return Response({"detail": "Invalid signature."}, status=status.HTTP_403_FORBIDDEN)
        event_id = request.headers.get("X-Razorpay-Event-Id", "").strip()
        if not event_id or len(event_id) > 180:
            return Response({"detail": "Invalid webhook."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            envelope = json.loads(raw_body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return Response({"detail": "Invalid webhook."}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(envelope, dict):
            return Response({"detail": "Invalid webhook."}, status=status.HTTP_400_BAD_REQUEST)
        event_type = envelope.get("event")
        if event_type == "payment.captured":
            return self._handle_payment_captured(envelope, event_id)
        if event_type in REFUND_WEBHOOK_EVENTS:
            return self._handle_refund(envelope, event_id, event_type)
        if event_type in DISPUTE_WEBHOOK_EVENTS:
            return self._handle_dispute(envelope, event_id, event_type)
        return Response({"detail": "Ignored."})

    def _handle_payment_captured(self, envelope, event_id):
        if PaymentOrder.objects.filter(provider_event_id=event_id).exists():
            return Response({"detail": "Accepted."})
        payload = envelope.get("payload")
        if not isinstance(payload, dict):
            return _invalid_webhook_response()
        payment_wrapper = payload.get("payment")
        payment = payment_wrapper.get("entity") if isinstance(payment_wrapper, dict) else None
        if not isinstance(payment, dict):
            return Response({"detail": "Invalid webhook."}, status=status.HTTP_400_BAD_REQUEST)
        payment_id = payment.get("id")
        provider_order_id = payment.get("order_id")
        amount = payment.get("amount")
        currency = payment.get("currency")
        valid_fields = (
            _valid_provider_ref(payment_id)
            and _valid_provider_ref(provider_order_id)
            and isinstance(amount, int)
            and not isinstance(amount, bool)
            and isinstance(currency, str)
            and len(currency) == 3
            and payment.get("status") == "captured"
        )
        if not valid_fields:
            return Response({"detail": "Invalid webhook."}, status=status.HTTP_400_BAD_REQUEST)
        order = PaymentOrder.objects.filter(
            provider="razorpay", provider_order_id=provider_order_id
        ).first()
        if not order:
            return Response({"detail": "Accepted."})
        try:
            activate_payment_order(
                order_id=order.id,
                provider_payment_id=payment_id,
                provider_event_id=event_id,
                observed_amount=amount,
                observed_currency=currency,
            )
        except (PaymentError, IntegrityError):
            return Response({"detail": "Invalid webhook."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Accepted."})

    def _handle_refund(self, envelope, event_id, event_type):
        payload = envelope.get("payload")
        if not isinstance(payload, dict):
            return _invalid_webhook_response()
        refund_wrapper = payload.get("refund")
        payment_wrapper = payload.get("payment")
        refund = refund_wrapper.get("entity") if isinstance(refund_wrapper, dict) else None
        payment = payment_wrapper.get("entity") if isinstance(payment_wrapper, dict) else None
        expected_status = {
            PaymentWebhookEvent.EventType.REFUND_CREATED: "pending",
            PaymentWebhookEvent.EventType.REFUND_PROCESSED: "processed",
            PaymentWebhookEvent.EventType.REFUND_FAILED: "failed",
        }[event_type]
        if not _valid_reversal_payment(payment) or not isinstance(refund, dict):
            return _invalid_webhook_response()
        refund_amount = refund.get("amount")
        amount_refunded = payment.get("amount_refunded")
        payment_refund_status = payment.get("refund_status")
        valid_fields = (
            refund.get("entity") == "refund"
            and _valid_provider_ref(refund.get("id"))
            and refund.get("payment_id") == payment.get("id")
            and isinstance(refund_amount, int)
            and not isinstance(refund_amount, bool)
            and isinstance(amount_refunded, int)
            and not isinstance(amount_refunded, bool)
            and refund.get("currency") == payment.get("currency")
            and refund.get("status") == expected_status
            and payment_refund_status in {None, "partial", "full"}
        )
        if not valid_fields:
            return _invalid_webhook_response()
        order = PaymentOrder.objects.filter(
            provider="razorpay", provider_order_id=payment["order_id"]
        ).first()
        if not order:
            return _invalid_webhook_response()
        try:
            process_refund_webhook(
                order_id=order.id,
                event_id=event_id,
                event_type=event_type,
                provider_refund_id=refund["id"],
                provider_payment_id=payment["id"],
                refund_amount=refund_amount,
                payment_amount=payment["amount"],
                payment_amount_refunded=amount_refunded,
                currency=payment["currency"],
                refund_status=refund["status"],
                payment_refund_status=payment_refund_status,
            )
        except (PaymentError, IntegrityError, Subscription.DoesNotExist):
            return _invalid_webhook_response()
        return Response({"detail": "Accepted."})

    def _handle_dispute(self, envelope, event_id, event_type):
        payload = envelope.get("payload")
        if not isinstance(payload, dict):
            return _invalid_webhook_response()
        dispute_wrapper = payload.get("dispute")
        payment_wrapper = payload.get("payment")
        dispute = dispute_wrapper.get("entity") if isinstance(dispute_wrapper, dict) else None
        payment = payment_wrapper.get("entity") if isinstance(payment_wrapper, dict) else None
        expected_statuses = {
            PaymentWebhookEvent.EventType.DISPUTE_CREATED: {"open"},
            PaymentWebhookEvent.EventType.DISPUTE_UNDER_REVIEW: {"under_review"},
            PaymentWebhookEvent.EventType.DISPUTE_ACTION_REQUIRED: {"open"},
            PaymentWebhookEvent.EventType.DISPUTE_WON: {"won"},
            PaymentWebhookEvent.EventType.DISPUTE_LOST: {"lost"},
            PaymentWebhookEvent.EventType.DISPUTE_CLOSED: {"closed"},
        }
        if not _valid_reversal_payment(payment) or not isinstance(dispute, dict):
            return _invalid_webhook_response()
        dispute_amount = dispute.get("amount")
        reason_code = dispute.get("reason_code") or ""
        phase = dispute.get("phase") or ""
        amount_deducted = dispute.get("amount_deducted")
        valid_fields = (
            dispute.get("entity") == "dispute"
            and _valid_provider_ref(dispute.get("id"))
            and dispute.get("payment_id") == payment.get("id")
            and isinstance(dispute_amount, int)
            and not isinstance(dispute_amount, bool)
            and dispute.get("currency") == payment.get("currency")
            and dispute.get("status") in expected_statuses[event_type]
            and isinstance(reason_code, str)
            and len(reason_code) <= 80
            and isinstance(phase, str)
            and len(phase) <= 32
            and (
                amount_deducted is None
                or (isinstance(amount_deducted, int) and not isinstance(amount_deducted, bool))
            )
        )
        if not valid_fields:
            return _invalid_webhook_response()
        order = PaymentOrder.objects.filter(
            provider="razorpay", provider_order_id=payment["order_id"]
        ).first()
        if not order:
            return _invalid_webhook_response()
        try:
            process_dispute_webhook(
                order_id=order.id,
                event_id=event_id,
                event_type=event_type,
                provider_dispute_id=dispute["id"],
                provider_payment_id=payment["id"],
                dispute_amount=dispute_amount,
                payment_amount=payment["amount"],
                currency=payment["currency"],
                dispute_status=dispute["status"],
                reason_code=reason_code,
                phase=phase,
            )
        except (PaymentError, IntegrityError, Subscription.DoesNotExist):
            return _invalid_webhook_response()
        return Response({"detail": "Accepted."})


class ContactView(APIView):
    serializer_class = ContactSerializer
    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes = (ContactRateThrottle,)

    def post(self, request):
        serializer = ContactSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not data.get("website"):
            subject = data.get("subject") or "Website contact"
            body = (
                f"Contact name: {data['name']}\nReply email: {data['email']}\n\n{data['message']}"
            )
            with suppress(Exception):
                enqueue_transactional_email(
                    f"PlanMyValentine contact: {subject}",
                    body,
                    settings.CONTACT_EMAIL,
                )
        return Response(
            {"detail": "Thanks. Your message has been received."},
            status=status.HTTP_202_ACCEPTED,
        )
