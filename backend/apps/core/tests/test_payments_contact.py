import hashlib
import hmac
import json

import pytest

from apps.core.models import PaymentOrder, PaymentWebhookEvent, Subscription
from apps.core.payments import activate_payment_order


def _send_webhook(api_client, settings, event_id, envelope):
    raw = json.dumps(envelope, separators=(",", ":"))
    signature = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode(), raw.encode(), hashlib.sha256
    ).hexdigest()
    return api_client.post(
        "/api/v1/public/payments/razorpay/webhook/",
        data=raw,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=signature,
        HTTP_X_RAZORPAY_EVENT_ID=event_id,
    )


def _paid_razorpay_order(user, suffix, *, plan=Subscription.Plan.PREMIUM):
    amount = 29900 if plan == Subscription.Plan.PREMIUM else 499900
    order = PaymentOrder.objects.create(
        user=user,
        plan=plan,
        amount_subunits=amount,
        currency="INR",
        provider="razorpay",
        status=PaymentOrder.Status.CREATED,
        idempotency_key=f"paid-order-key-{suffix}",
        receipt=f"pmv_paid_{suffix}",
        provider_order_id=f"order_paid_{suffix}",
    )
    subscription, order = activate_payment_order(
        order_id=order.id,
        provider_payment_id=f"pay_paid_{suffix}",
        observed_amount=amount,
        observed_currency="INR",
    )
    return order, subscription


def _refund_envelope(order, refund_id):
    return {
        "event": PaymentWebhookEvent.EventType.REFUND_PROCESSED,
        "payload": {
            "payment": {
                "entity": {
                    "entity": "payment",
                    "id": order.provider_payment_id,
                    "order_id": order.provider_order_id,
                    "status": "refunded",
                    "amount": order.amount_subunits,
                    "amount_refunded": order.amount_subunits,
                    "currency": order.currency,
                    "refund_status": "full",
                }
            },
            "refund": {
                "entity": {
                    "entity": "refund",
                    "id": refund_id,
                    "payment_id": order.provider_payment_id,
                    "amount": order.amount_subunits,
                    "currency": order.currency,
                    "status": "processed",
                }
            },
        },
    }


def _dispute_envelope(order, dispute_id, event_type, dispute_status):
    return {
        "event": event_type,
        "payload": {
            "payment": {
                "entity": {
                    "entity": "payment",
                    "id": order.provider_payment_id,
                    "order_id": order.provider_order_id,
                    "status": "captured",
                    "amount": order.amount_subunits,
                    "amount_refunded": 0,
                    "currency": order.currency,
                    "refund_status": None,
                }
            },
            "dispute": {
                "entity": {
                    "entity": "dispute",
                    "id": dispute_id,
                    "payment_id": order.provider_payment_id,
                    "amount": order.amount_subunits,
                    "amount_deducted": 0,
                    "currency": order.currency,
                    "status": dispute_status,
                    "reason_code": "not_recognized",
                    "phase": "chargeback",
                }
            },
        },
    }


@pytest.mark.django_db
def test_public_plans_and_mock_checkout_are_idempotent(api_client, user, settings):
    settings.PAYMENT_PROVIDER = "mock"
    settings.PREMIUM_PRICE_SUBUNITS = 32100

    plans = api_client.get("/api/v1/subscriptions/plans/")
    assert plans.status_code == 200
    premium = next(plan for plan in plans.data if plan["id"] == "premium")
    assert premium["price"]["amount_subunits"] == 32100

    api_client.force_authenticate(user)
    payload = {"plan": "premium", "idempotencyKey": "checkout-test-key-001"}
    first = api_client.post("/api/v1/subscriptions/checkout/", payload, format="json")
    assert first.status_code == 201, first.data
    assert first.data["checkout"] is None
    assert first.data["payment_order"]["status"] == PaymentOrder.Status.PAID
    subscription = Subscription.objects.get(user=user)
    first_end = subscription.billing_period_end

    replay = api_client.post("/api/v1/subscriptions/checkout/", payload, format="json")
    assert replay.status_code == 200
    subscription.refresh_from_db()
    assert subscription.billing_period_end == first_end
    assert PaymentOrder.objects.filter(user=user).count() == 1

    conflict = api_client.post(
        "/api/v1/subscriptions/checkout/",
        {"plan": "founding_lifetime", "idempotencyKey": "checkout-test-key-001"},
        format="json",
    )
    assert conflict.status_code == 400


@pytest.mark.django_db
def test_checkout_requires_verified_email(api_client, user):
    user.email_verified = False
    user.save(update_fields=("email_verified", "updated_at"))
    api_client.force_authenticate(user)
    response = api_client.post(
        "/api/v1/subscriptions/checkout/",
        {"plan": "premium", "idempotencyKey": "checkout-test-key-002"},
        format="json",
    )
    assert response.status_code == 403
    assert not PaymentOrder.objects.filter(user=user).exists()


@pytest.mark.django_db
def test_active_lifetime_rejects_premium_checkout_and_survives_late_capture(
    api_client, user, settings
):
    settings.PAYMENT_PROVIDER = "mock"
    subscription = Subscription.objects.create(
        user=user,
        plan=Subscription.Plan.FOUNDING_LIFETIME,
        status=Subscription.Status.ACTIVE,
        provider="razorpay",
        provider_subscription_ref="order_lifetime_existing",
    )
    api_client.force_authenticate(user)
    rejected = api_client.post(
        "/api/v1/subscriptions/checkout/",
        {"plan": "premium", "idempotencyKey": "lifetime-premium-key-001"},
        format="json",
    )
    assert rejected.status_code == 400
    assert not PaymentOrder.objects.filter(user=user).exists()

    late_order = PaymentOrder.objects.create(
        user=user,
        plan=Subscription.Plan.PREMIUM,
        amount_subunits=29900,
        currency="INR",
        provider="razorpay",
        status=PaymentOrder.Status.CREATED,
        idempotency_key="late-premium-key-001",
        receipt="pmv_late_premium_001",
        provider_order_id="order_late_premium_001",
    )
    _, late_order = activate_payment_order(
        order_id=late_order.id,
        provider_payment_id="pay_late_premium_001",
        observed_amount=29900,
        observed_currency="INR",
    )
    subscription.refresh_from_db()
    assert subscription.plan == Subscription.Plan.FOUNDING_LIFETIME
    assert subscription.provider_subscription_ref == "order_lifetime_existing"
    assert late_order.status == PaymentOrder.Status.PAID
    assert late_order.entitlement_applied_at is None


class _FakeRazorpayClient:
    def __init__(self, order):
        self.order_data = order
        self.order = self
        self.payment = self
        self.utility = self
        self.signature_payload = None

    def create(self, *, data):
        return {
            "id": "order_provider_001",
            "amount": data["amount"],
            "currency": data["currency"],
            "status": "created",
        }

    def verify_payment_signature(self, payload):
        self.signature_payload = payload

    def fetch(self, payment_id):
        return {
            "id": payment_id,
            "order_id": "order_provider_001",
            "status": "captured",
            "amount": self.order_data["amount_subunits"],
            "currency": self.order_data["currency"],
        }


@pytest.mark.django_db
def test_razorpay_checkout_and_server_verification(api_client, user, settings, monkeypatch):
    settings.PAYMENT_PROVIDER = "razorpay"
    settings.RAZORPAY_KEY_ID = "rzp_test_public"
    settings.RAZORPAY_KEY_SECRET = "secret"
    fake = _FakeRazorpayClient(
        {
            "amount_subunits": settings.PREMIUM_PRICE_SUBUNITS,
            "currency": settings.PAYMENT_CURRENCY,
        }
    )
    monkeypatch.setattr("apps.core.payments.razorpay_client", lambda: fake)
    api_client.force_authenticate(user)
    checkout = api_client.post(
        "/api/v1/subscriptions/checkout/",
        {"plan": "premium", "idempotencyKey": "razorpay-test-key-001"},
        format="json",
    )
    assert checkout.status_code == 201, checkout.data
    assert checkout.data["checkout"]["order_id"] == "order_provider_001"
    assert checkout.data["payment_order"]["status"] == PaymentOrder.Status.CREATED

    verified = api_client.post(
        "/api/v1/subscriptions/verify/",
        {
            "razorpayOrderId": "order_provider_001",
            "razorpayPaymentId": "pay_provider_001",
            "razorpaySignature": "signed",
        },
        format="json",
    )
    assert verified.status_code == 200, verified.data
    assert verified.data["payment_order"]["status"] == PaymentOrder.Status.PAID
    assert fake.signature_payload["razorpay_order_id"] == "order_provider_001"


@pytest.mark.django_db
def test_razorpay_webhook_validates_signature_amount_and_is_idempotent(api_client, user, settings):
    settings.RAZORPAY_WEBHOOK_SECRET = "webhook-secret"
    order = PaymentOrder.objects.create(
        user=user,
        plan=Subscription.Plan.PREMIUM,
        amount_subunits=29900,
        currency="INR",
        provider="razorpay",
        status=PaymentOrder.Status.CREATED,
        idempotency_key="webhook-test-key-001",
        receipt="pmv_webhook_001",
        provider_order_id="order_webhook_001",
    )

    def send(event_id, *, amount=29900, signature_secret="webhook-secret"):
        raw = json.dumps(
            {
                "event": "payment.captured",
                "payload": {
                    "payment": {
                        "entity": {
                            "id": "pay_webhook_001",
                            "order_id": "order_webhook_001",
                            "status": "captured",
                            "amount": amount,
                            "currency": "INR",
                        }
                    }
                },
            },
            separators=(",", ":"),
        )
        signature = hmac.new(signature_secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
        return api_client.post(
            "/api/v1/public/payments/razorpay/webhook/",
            data=raw,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=signature,
            HTTP_X_RAZORPAY_EVENT_ID=event_id,
        )

    invalid = send("evt_invalid", signature_secret="wrong")
    assert invalid.status_code == 403
    mismatch = send("evt_mismatch", amount=29901)
    assert mismatch.status_code == 400
    order.refresh_from_db()
    assert order.status == PaymentOrder.Status.CREATED

    accepted = send("evt_paid")
    assert accepted.status_code == 200
    subscription = Subscription.objects.get(user=user)
    first_end = subscription.billing_period_end
    replay = send("evt_paid")
    assert replay.status_code == 200
    subscription.refresh_from_db()
    assert subscription.billing_period_end == first_end
    order.refresh_from_db()
    assert order.provider_event_id == "evt_paid"


@pytest.mark.django_db
def test_full_refunds_splice_chained_entitlements(api_client, user, settings):
    settings.RAZORPAY_WEBHOOK_SECRET = "webhook-secret"
    first, _ = _paid_razorpay_order(user, "chain_001")
    second, subscription = _paid_razorpay_order(user, "chain_002")
    assert subscription.provider_subscription_ref == second.provider_order_id
    assert second.previous_provider_subscription_ref == first.provider_order_id

    refunded_first = _send_webhook(
        api_client,
        settings,
        "evt_refund_chain_001",
        _refund_envelope(first, "rfnd_chain_001"),
    )
    assert refunded_first.status_code == 200, refunded_first.data
    first.refresh_from_db()
    second.refresh_from_db()
    subscription.refresh_from_db()
    assert first.status == PaymentOrder.Status.REFUNDED
    assert subscription.plan == Subscription.Plan.PREMIUM
    assert subscription.provider_subscription_ref == second.provider_order_id
    assert second.previous_plan == Subscription.Plan.FREE
    assert second.previous_provider_subscription_ref == ""
    first_event = PaymentWebhookEvent.objects.get(provider_event_id="evt_refund_chain_001")
    assert first_event.entitlement_action == PaymentWebhookEvent.EntitlementAction.PRESERVED_NEWER

    refunded_second = _send_webhook(
        api_client,
        settings,
        "evt_refund_chain_002",
        _refund_envelope(second, "rfnd_chain_002"),
    )
    assert refunded_second.status_code == 200, refunded_second.data
    replay = _send_webhook(
        api_client,
        settings,
        "evt_refund_chain_002",
        _refund_envelope(second, "rfnd_chain_002"),
    )
    assert replay.status_code == 200
    second.refresh_from_db()
    subscription.refresh_from_db()
    assert second.status == PaymentOrder.Status.REFUNDED
    assert subscription.plan == Subscription.Plan.FREE
    assert subscription.status == Subscription.Status.ACTIVE
    assert subscription.provider_subscription_ref == ""
    assert PaymentWebhookEvent.objects.filter(payment_order__user=user).count() == 2


@pytest.mark.django_db
def test_dispute_revokes_and_won_event_restores_entitlement(api_client, user, settings):
    settings.RAZORPAY_WEBHOOK_SECRET = "webhook-secret"
    order, subscription = _paid_razorpay_order(user, "dispute_001")

    created = _send_webhook(
        api_client,
        settings,
        "evt_dispute_created_001",
        _dispute_envelope(
            order,
            "disp_001",
            PaymentWebhookEvent.EventType.DISPUTE_CREATED,
            "open",
        ),
    )
    assert created.status_code == 200, created.data
    replay = _send_webhook(
        api_client,
        settings,
        "evt_dispute_created_001",
        _dispute_envelope(
            order,
            "disp_001",
            PaymentWebhookEvent.EventType.DISPUTE_CREATED,
            "open",
        ),
    )
    assert replay.status_code == 200
    order.refresh_from_db()
    subscription.refresh_from_db()
    assert order.status == PaymentOrder.Status.DISPUTED
    assert subscription.plan == Subscription.Plan.FREE
    created_event = PaymentWebhookEvent.objects.get(provider_event_id="evt_dispute_created_001")
    assert created_event.entitlement_action == PaymentWebhookEvent.EntitlementAction.REVOKED

    won = _send_webhook(
        api_client,
        settings,
        "evt_dispute_won_001",
        _dispute_envelope(
            order,
            "disp_001",
            PaymentWebhookEvent.EventType.DISPUTE_WON,
            "won",
        ),
    )
    assert won.status_code == 200, won.data
    order.refresh_from_db()
    subscription.refresh_from_db()
    assert order.status == PaymentOrder.Status.PAID
    assert subscription.plan == Subscription.Plan.PREMIUM
    assert subscription.status == Subscription.Status.ACTIVE
    assert subscription.provider_subscription_ref == order.provider_order_id
    won_event = PaymentWebhookEvent.objects.get(provider_event_id="evt_dispute_won_001")
    assert won_event.entitlement_action == PaymentWebhookEvent.EntitlementAction.RESTORED
    assert PaymentWebhookEvent.objects.filter(payment_order=order).count() == 2


@pytest.mark.django_db
def test_lost_dispute_splices_a_newer_entitlement_chain(api_client, user, settings):
    settings.RAZORPAY_WEBHOOK_SECRET = "webhook-secret"
    disputed_order, _ = _paid_razorpay_order(user, "lost_chain_001")
    newer_order, subscription = _paid_razorpay_order(user, "lost_chain_002")

    created = _send_webhook(
        api_client,
        settings,
        "evt_lost_chain_created_001",
        _dispute_envelope(
            disputed_order,
            "disp_lost_chain_001",
            PaymentWebhookEvent.EventType.DISPUTE_CREATED,
            "open",
        ),
    )
    assert created.status_code == 200, created.data
    subscription.refresh_from_db()
    assert subscription.provider_subscription_ref == newer_order.provider_order_id

    lost = _send_webhook(
        api_client,
        settings,
        "evt_lost_chain_lost_001",
        _dispute_envelope(
            disputed_order,
            "disp_lost_chain_001",
            PaymentWebhookEvent.EventType.DISPUTE_LOST,
            "lost",
        ),
    )
    assert lost.status_code == 200, lost.data
    disputed_order.refresh_from_db()
    newer_order.refresh_from_db()
    subscription.refresh_from_db()
    assert disputed_order.status == PaymentOrder.Status.CHARGEBACK
    assert subscription.provider_subscription_ref == newer_order.provider_order_id
    assert newer_order.previous_plan == Subscription.Plan.FREE
    assert newer_order.previous_provider_subscription_ref == ""

    refunded_newer = _send_webhook(
        api_client,
        settings,
        "evt_lost_chain_refund_002",
        _refund_envelope(newer_order, "rfnd_lost_chain_002"),
    )
    assert refunded_newer.status_code == 200, refunded_newer.data
    subscription.refresh_from_db()
    assert subscription.plan == Subscription.Plan.FREE
    assert subscription.provider_subscription_ref == ""


@pytest.mark.django_db
def test_contact_is_generic_and_honeypot_skips_queue(api_client, settings, monkeypatch):
    settings.CONTACT_EMAIL = "contact@example.com"
    queued = []
    monkeypatch.setattr(
        "apps.core.views.payments.enqueue_transactional_email",
        lambda *args: queued.append(args),
    )
    payload = {
        "name": "Visitor",
        "email": "visitor@example.com",
        "subject": "Help",
        "message": "Could you help me plan a date?",
    }
    sent = api_client.post("/api/v1/public/contact/", payload, format="json")
    assert sent.status_code == 202
    assert sent.data == {"detail": "Thanks. Your message has been received."}
    assert queued[0][2] == "contact@example.com"

    payload["website"] = "https://spam.example"
    trapped = api_client.post("/api/v1/public/contact/", payload, format="json")
    assert trapped.status_code == 202
    assert trapped.data == sent.data
    assert len(queued) == 1
