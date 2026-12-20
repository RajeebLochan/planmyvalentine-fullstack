from __future__ import annotations

import hmac
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import AuditLog, PaymentOrder, PaymentWebhookEvent, Subscription


class PaymentError(RuntimeError):
    def __init__(self, message: str, *, code: str = "payment_failed") -> None:
        super().__init__(message)
        self.code = code


def subscription_plan_catalog() -> list[dict]:
    currency = settings.PAYMENT_CURRENCY
    return [
        {
            "id": Subscription.Plan.FREE,
            "name": "Free",
            "description": "The essentials for planning thoughtful dates together.",
            "price": {"amount_subunits": 0, "currency": currency},
            "billing_period": "free",
            "features": [
                "Three AI plans per month",
                "One active couple space",
                "Matching, basic invitations and milestones",
            ],
            "available": True,
        },
        {
            "id": Subscription.Plan.PREMIUM,
            "name": "Premium",
            "description": "More planning, premium themes and expanded memories.",
            "price": {
                "amount_subunits": settings.PREMIUM_PRICE_SUBUNITS,
                "currency": currency,
            },
            "billing_period": f"{settings.PREMIUM_BILLING_DAYS}_days",
            "features": [
                "Fair-use AI planning",
                "Premium invitation themes",
                "Plan duplication and itinerary regeneration",
            ],
            "available": True,
        },
        {
            "id": Subscription.Plan.FOUNDING_LIFETIME,
            "name": "Founding Lifetime",
            "description": "A one-time founding offer with Premium fair-use access.",
            "price": {
                "amount_subunits": settings.FOUNDING_LIFETIME_PRICE_SUBUNITS,
                "currency": currency,
            },
            "billing_period": "lifetime",
            "features": [
                "Lifetime Premium access",
                "Founding member status",
                "Premium fair-use limits",
            ],
            "available": settings.FOUNDING_LIFETIME_ENABLED,
        },
    ]


def _plan_price(plan: str) -> tuple[int, str]:
    catalog = {item["id"]: item for item in subscription_plan_catalog()}
    item = catalog.get(plan)
    if not item or plan == Subscription.Plan.FREE or not item["available"]:
        raise ValidationError({"plan": "This subscription plan is not available for checkout."})
    return item["price"]["amount_subunits"], item["price"]["currency"]


@transaction.atomic
def get_or_create_payment_order(*, user, plan: str, idempotency_key: str):
    subscription = Subscription.objects.select_for_update().filter(user=user).first()
    if (
        plan == Subscription.Plan.PREMIUM
        and subscription
        and subscription.plan == Subscription.Plan.FOUNDING_LIFETIME
        and subscription.has_premium_access
    ):
        raise ValidationError(
            {"plan": "Premium checkout is unavailable with an active lifetime plan."}
        )
    existing = (
        PaymentOrder.objects.select_for_update()
        .filter(user=user, idempotency_key=idempotency_key)
        .first()
    )
    if existing:
        if existing.plan != plan:
            raise ValidationError(
                {"idempotency_key": "This key was already used for a different plan."}
            )
        return existing, False
    amount, currency = _plan_price(plan)
    order = PaymentOrder(
        user=user,
        plan=plan,
        amount_subunits=amount,
        currency=currency,
        provider=settings.PAYMENT_PROVIDER,
        idempotency_key=idempotency_key,
    )
    order.receipt = f"pmv_{order.id.hex}"[:40]
    try:
        with transaction.atomic():
            order.save()
    except IntegrityError:
        order = PaymentOrder.objects.get(user=user, idempotency_key=idempotency_key)
        if order.plan != plan:
            raise ValidationError(
                {"idempotency_key": "This key was already used for a different plan."}
            ) from None
        return order, False
    return order, True


def razorpay_client():
    import razorpay

    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def create_razorpay_order(order: PaymentOrder) -> PaymentOrder:
    try:
        provider_order = razorpay_client().order.create(
            data={
                "amount": order.amount_subunits,
                "currency": order.currency,
                "receipt": order.receipt,
                "notes": {
                    "payment_order_id": str(order.id),
                    "plan": order.plan,
                },
            }
        )
    except Exception as exc:
        PaymentOrder.objects.filter(pk=order.pk, status=PaymentOrder.Status.INITIALIZED).update(
            status=PaymentOrder.Status.FAILED, failure_code="provider_unavailable"
        )
        raise PaymentError(
            "The payment provider is temporarily unavailable.",
            code="provider_unavailable",
        ) from exc

    valid = (
        isinstance(provider_order, dict)
        and isinstance(provider_order.get("id"), str)
        and provider_order.get("amount") == order.amount_subunits
        and str(provider_order.get("currency", "")).upper() == order.currency
        and provider_order.get("status") == "created"
    )
    if not valid:
        PaymentOrder.objects.filter(pk=order.pk).update(
            status=PaymentOrder.Status.FAILED,
            failure_code="invalid_provider_response",
        )
        raise PaymentError(
            "The payment provider returned an invalid order.",
            code="invalid_provider_response",
        )
    with transaction.atomic():
        locked = PaymentOrder.objects.select_for_update().get(pk=order.pk)
        if locked.provider_order_id:
            return locked
        locked.provider_order_id = provider_order["id"]
        locked.status = PaymentOrder.Status.CREATED
        locked.failure_code = ""
        locked.save(update_fields=("provider_order_id", "status", "failure_code", "updated_at"))
        return locked


@transaction.atomic
def activate_payment_order(
    *,
    order_id,
    provider_payment_id: str,
    observed_amount: int,
    observed_currency: str,
    provider_event_id: str | None = None,
):
    order = PaymentOrder.objects.select_for_update().select_related("user").get(pk=order_id)
    if observed_amount != order.amount_subunits or observed_currency.upper() != order.currency:
        raise PaymentError("Payment amount or currency did not match.", code="payment_mismatch")
    already_paid_statuses = {
        PaymentOrder.Status.PAID,
        PaymentOrder.Status.REFUND_PENDING,
        PaymentOrder.Status.DISPUTED,
        PaymentOrder.Status.REFUNDED,
        PaymentOrder.Status.CHARGEBACK,
    }
    if order.status in already_paid_statuses:
        if order.provider_payment_id != provider_payment_id:
            raise PaymentError("This order was paid by another payment.", code="payment_conflict")
        if provider_event_id and not order.provider_event_id:
            order.provider_event_id = provider_event_id
            order.save(update_fields=("provider_event_id", "updated_at"))
        return Subscription.objects.get(user=order.user), order

    payment_conflict = PaymentOrder.objects.filter(provider_payment_id=provider_payment_id).exclude(
        pk=order.pk
    )
    if payment_conflict.exists():
        raise PaymentError("This payment was already used.", code="payment_conflict")
    if (
        provider_event_id
        and PaymentOrder.objects.filter(provider_event_id=provider_event_id)
        .exclude(pk=order.pk)
        .exists()
    ):
        raise PaymentError("This webhook event was already used.", code="event_conflict")

    subscription, _ = Subscription.objects.select_for_update().get_or_create(user=order.user)
    now = timezone.now()
    preserve_lifetime = (
        order.plan == Subscription.Plan.PREMIUM
        and subscription.plan == Subscription.Plan.FOUNDING_LIFETIME
        and subscription.has_premium_access
    )
    if not preserve_lifetime:
        order.previous_plan = subscription.plan
        order.previous_status = subscription.status
        order.previous_billing_period_start = subscription.billing_period_start
        order.previous_billing_period_end = subscription.billing_period_end
        order.previous_provider = subscription.provider
        order.previous_provider_subscription_ref = subscription.provider_subscription_ref

        subscription.plan = order.plan
        subscription.status = Subscription.Status.ACTIVE
        subscription.provider = order.provider
        subscription.provider_subscription_ref = order.provider_order_id or ""
        subscription.billing_period_start = now
        if order.plan == Subscription.Plan.PREMIUM:
            base = (
                order.previous_billing_period_end
                if order.previous_billing_period_end and order.previous_billing_period_end > now
                else now
            )
            subscription.billing_period_end = base + timedelta(days=settings.PREMIUM_BILLING_DAYS)
        else:
            subscription.billing_period_end = None
        subscription.save()
        order.entitlement_applied_at = now
        order.entitlement_period_end = subscription.billing_period_end

    order.provider_payment_id = provider_payment_id
    order.provider_event_id = provider_event_id or order.provider_event_id
    order.status = PaymentOrder.Status.PAID
    order.failure_code = ""
    order.paid_at = now
    order.save(
        update_fields=(
            "provider_payment_id",
            "provider_event_id",
            "status",
            "failure_code",
            "paid_at",
            "entitlement_applied_at",
            "entitlement_period_end",
            "previous_plan",
            "previous_status",
            "previous_billing_period_start",
            "previous_billing_period_end",
            "previous_provider",
            "previous_provider_subscription_ref",
            "updated_at",
        )
    )
    AuditLog.objects.create(
        actor=order.user,
        action="subscription.payment_activated",
        target_type="PaymentOrder",
        target_id=str(order.id),
        metadata={"plan": order.plan, "provider": order.provider},
    )
    return subscription, order


def activate_mock_order(order: PaymentOrder):
    if order.status in {
        PaymentOrder.Status.PAID,
        PaymentOrder.Status.REFUND_PENDING,
        PaymentOrder.Status.DISPUTED,
        PaymentOrder.Status.REFUNDED,
        PaymentOrder.Status.CHARGEBACK,
    }:
        return Subscription.objects.get(user=order.user), order
    if not order.provider_order_id:
        order.provider_order_id = f"mock_order_{order.id.hex}"
        order.status = PaymentOrder.Status.CREATED
        order.save(update_fields=("provider_order_id", "status", "updated_at"))
    return activate_payment_order(
        order_id=order.id,
        provider_payment_id=f"mock_payment_{order.id.hex}",
        observed_amount=order.amount_subunits,
        observed_currency=order.currency,
    )


def verify_razorpay_checkout(*, order: PaymentOrder, payment_id: str, signature: str):
    if not order.provider_order_id:
        raise PaymentError("The payment order is not ready.", code="order_not_ready")
    client = razorpay_client()
    try:
        client.utility.verify_payment_signature(
            {
                "razorpay_order_id": order.provider_order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature,
            }
        )
        payment = client.payment.fetch(payment_id)
    except Exception as exc:
        raise PaymentError(
            "Payment verification failed.", code="invalid_payment_signature"
        ) from exc
    valid = (
        isinstance(payment, dict)
        and payment.get("id") == payment_id
        and payment.get("order_id") == order.provider_order_id
        and payment.get("status") == "captured"
        and payment.get("amount") == order.amount_subunits
        and str(payment.get("currency", "")).upper() == order.currency
    )
    if not valid:
        raise PaymentError(
            "The payment is not captured or does not match this order.",
            code="payment_not_captured",
        )
    return activate_payment_order(
        order_id=order.id,
        provider_payment_id=payment_id,
        observed_amount=payment["amount"],
        observed_currency=payment["currency"],
    )


REFUND_WEBHOOK_EVENTS = frozenset(
    {
        PaymentWebhookEvent.EventType.REFUND_CREATED,
        PaymentWebhookEvent.EventType.REFUND_PROCESSED,
        PaymentWebhookEvent.EventType.REFUND_FAILED,
    }
)
DISPUTE_WEBHOOK_EVENTS = frozenset(
    {
        PaymentWebhookEvent.EventType.DISPUTE_CREATED,
        PaymentWebhookEvent.EventType.DISPUTE_UNDER_REVIEW,
        PaymentWebhookEvent.EventType.DISPUTE_ACTION_REQUIRED,
        PaymentWebhookEvent.EventType.DISPUTE_WON,
        PaymentWebhookEvent.EventType.DISPUTE_LOST,
        PaymentWebhookEvent.EventType.DISPUTE_CLOSED,
    }
)


def _existing_webhook_event(*, event_id: str, order_id, event_type: str):
    event = PaymentWebhookEvent.objects.filter(provider_event_id=event_id).first()
    if not event:
        return None
    if event.payment_order_id != order_id or event.event_type != event_type:
        raise PaymentError(
            "This webhook event conflicts with a previous event.",
            code="event_conflict",
        )
    return event


def _splice_reversed_order_from_entitlement_chain(order: PaymentOrder) -> int:
    """Prevent a later reversal from restoring an already-reversed order."""
    return (
        PaymentOrder.objects.select_for_update()
        .filter(
            user=order.user,
            previous_provider_subscription_ref=order.provider_order_id,
        )
        .exclude(pk=order.pk)
        .update(
            previous_plan=order.previous_plan,
            previous_status=order.previous_status,
            previous_billing_period_start=order.previous_billing_period_start,
            previous_billing_period_end=order.previous_billing_period_end,
            previous_provider=order.previous_provider,
            previous_provider_subscription_ref=(order.previous_provider_subscription_ref),
            updated_at=timezone.now(),
        )
    )


def _revoke_order_entitlement(order: PaymentOrder) -> str:
    subscription = Subscription.objects.select_for_update().get(user=order.user)
    previous_plan = order.previous_plan or Subscription.Plan.FREE
    previous_status = order.previous_status or Subscription.Status.ACTIVE
    previous_ref = order.previous_provider_subscription_ref
    if (
        order.status in {PaymentOrder.Status.DISPUTED, PaymentOrder.Status.CHARGEBACK}
        and subscription.plan == previous_plan
        and subscription.status == previous_status
        and subscription.provider_subscription_ref == previous_ref
    ):
        return PaymentWebhookEvent.EntitlementAction.NONE
    if (
        subscription.provider_subscription_ref != (order.provider_order_id or "")
        or subscription.plan != order.plan
    ):
        return PaymentWebhookEvent.EntitlementAction.PRESERVED_NEWER

    previous_start = order.previous_billing_period_start
    previous_end = order.previous_billing_period_end
    previous_provider = order.previous_provider or "mock"
    if previous_plan == Subscription.Plan.PREMIUM and (
        not previous_end or previous_end <= timezone.now()
    ):
        previous_plan = Subscription.Plan.FREE
        previous_status = Subscription.Status.ACTIVE
        previous_start = None
        previous_end = None
        previous_provider = "mock"
        previous_ref = ""

    subscription.plan = previous_plan
    subscription.status = previous_status
    subscription.billing_period_start = previous_start
    subscription.billing_period_end = previous_end
    subscription.provider = previous_provider
    subscription.provider_subscription_ref = previous_ref
    subscription.save(
        update_fields=(
            "plan",
            "status",
            "billing_period_start",
            "billing_period_end",
            "provider",
            "provider_subscription_ref",
            "updated_at",
        )
    )
    return PaymentWebhookEvent.EntitlementAction.REVOKED


def _restore_order_entitlement(order: PaymentOrder) -> str:
    subscription = Subscription.objects.select_for_update().get(user=order.user)
    previous_plan = order.previous_plan or Subscription.Plan.FREE
    previous_status = order.previous_status or Subscription.Status.ACTIVE
    previous_ref = order.previous_provider_subscription_ref
    if (
        subscription.plan != previous_plan
        or subscription.status != previous_status
        or subscription.provider_subscription_ref != previous_ref
    ):
        return PaymentWebhookEvent.EntitlementAction.PRESERVED_NEWER
    if order.plan == Subscription.Plan.PREMIUM and (
        not order.entitlement_period_end or order.entitlement_period_end <= timezone.now()
    ):
        return PaymentWebhookEvent.EntitlementAction.NONE

    subscription.plan = order.plan
    subscription.status = Subscription.Status.ACTIVE
    subscription.billing_period_start = order.entitlement_applied_at or order.paid_at
    subscription.billing_period_end = order.entitlement_period_end
    subscription.provider = order.provider
    subscription.provider_subscription_ref = order.provider_order_id or ""
    subscription.save(
        update_fields=(
            "plan",
            "status",
            "billing_period_start",
            "billing_period_end",
            "provider",
            "provider_subscription_ref",
            "updated_at",
        )
    )
    return PaymentWebhookEvent.EntitlementAction.RESTORED


def _validate_reversal_order(
    *,
    order: PaymentOrder,
    event_id: str,
    event_type: str,
    provider_payment_id: str,
    payment_amount: int,
    currency: str,
):
    existing = _existing_webhook_event(
        event_id=event_id,
        order_id=order.id,
        event_type=event_type,
    )
    if existing:
        return existing
    if PaymentOrder.objects.filter(provider_event_id=event_id).exists():
        raise PaymentError(
            "This webhook event conflicts with a payment event.",
            code="event_conflict",
        )
    if (
        order.provider != "razorpay"
        or not order.provider_payment_id
        or order.provider_payment_id != provider_payment_id
        or payment_amount != order.amount_subunits
        or currency.upper() != order.currency
    ):
        raise PaymentError("The reversal did not match this payment.", code="payment_mismatch")
    return None


@transaction.atomic
def process_refund_webhook(
    *,
    order_id,
    event_id: str,
    event_type: str,
    provider_refund_id: str,
    provider_payment_id: str,
    refund_amount: int,
    payment_amount: int,
    payment_amount_refunded: int,
    currency: str,
    refund_status: str,
    payment_refund_status: str | None,
):
    if event_type not in REFUND_WEBHOOK_EVENTS:
        raise PaymentError("Unsupported refund event.", code="unsupported_event")
    order = PaymentOrder.objects.select_for_update().select_related("user").get(pk=order_id)
    existing = _validate_reversal_order(
        order=order,
        event_id=event_id,
        event_type=event_type,
        provider_payment_id=provider_payment_id,
        payment_amount=payment_amount,
        currency=currency,
    )
    if existing:
        return order, existing, False
    if (
        refund_amount < 1
        or refund_amount > order.amount_subunits
        or payment_amount_refunded < refund_amount
        or payment_amount_refunded > order.amount_subunits
    ):
        raise PaymentError("The refund amount is invalid.", code="payment_mismatch")
    entity_conflict = PaymentWebhookEvent.objects.filter(
        provider="razorpay", provider_entity_id=provider_refund_id
    ).exclude(payment_order=order)
    if entity_conflict.exists():
        raise PaymentError("This refund belongs to another order.", code="event_conflict")

    full_reversal = (
        event_type == PaymentWebhookEvent.EventType.REFUND_PROCESSED
        and payment_amount_refunded == order.amount_subunits
        and payment_refund_status == "full"
    )
    entitlement_action = PaymentWebhookEvent.EntitlementAction.NONE
    if full_reversal:
        entitlement_action = _revoke_order_entitlement(order)
        if entitlement_action == PaymentWebhookEvent.EntitlementAction.PRESERVED_NEWER:
            _splice_reversed_order_from_entitlement_chain(order)
        order.status = PaymentOrder.Status.REFUNDED
        order.reversal_kind = PaymentOrder.ReversalKind.REFUND
        order.reversal_amount_subunits = payment_amount_refunded
        order.reversed_at = timezone.now()
    elif (
        event_type == PaymentWebhookEvent.EventType.REFUND_CREATED
        and refund_amount == order.amount_subunits
        and order.status == PaymentOrder.Status.PAID
    ):
        order.status = PaymentOrder.Status.REFUND_PENDING
    elif (
        event_type == PaymentWebhookEvent.EventType.REFUND_FAILED
        and refund_amount == order.amount_subunits
        and order.status == PaymentOrder.Status.REFUND_PENDING
    ):
        order.status = PaymentOrder.Status.PAID
    order.save(
        update_fields=(
            "status",
            "reversal_kind",
            "reversal_amount_subunits",
            "reversed_at",
            "updated_at",
        )
    )
    event = PaymentWebhookEvent.objects.create(
        payment_order=order,
        provider="razorpay",
        provider_event_id=event_id,
        event_type=event_type,
        provider_entity_id=provider_refund_id,
        provider_payment_id=provider_payment_id,
        amount_subunits=refund_amount,
        currency=currency.upper(),
        provider_status=refund_status,
        full_reversal=full_reversal,
        entitlement_action=entitlement_action,
    )
    AuditLog.objects.create(
        actor=order.user,
        action="subscription.refund_webhook_processed",
        target_type="PaymentOrder",
        target_id=str(order.id),
        metadata={
            "event_type": event_type,
            "amount_subunits": refund_amount,
            "currency": currency.upper(),
            "full_reversal": full_reversal,
            "entitlement_action": entitlement_action,
        },
    )
    return order, event, True


@transaction.atomic
def process_dispute_webhook(
    *,
    order_id,
    event_id: str,
    event_type: str,
    provider_dispute_id: str,
    provider_payment_id: str,
    dispute_amount: int,
    payment_amount: int,
    currency: str,
    dispute_status: str,
    reason_code: str = "",
    phase: str = "",
):
    if event_type not in DISPUTE_WEBHOOK_EVENTS:
        raise PaymentError("Unsupported dispute event.", code="unsupported_event")
    order = PaymentOrder.objects.select_for_update().select_related("user").get(pk=order_id)
    existing = _validate_reversal_order(
        order=order,
        event_id=event_id,
        event_type=event_type,
        provider_payment_id=provider_payment_id,
        payment_amount=payment_amount,
        currency=currency,
    )
    if existing:
        return order, existing, False
    if dispute_amount < 1 or dispute_amount > order.amount_subunits:
        raise PaymentError("The dispute amount is invalid.", code="payment_mismatch")
    entity_conflict = PaymentWebhookEvent.objects.filter(
        provider="razorpay", provider_entity_id=provider_dispute_id
    ).exclude(payment_order=order)
    if entity_conflict.exists():
        raise PaymentError("This dispute belongs to another order.", code="event_conflict")

    entitlement_action = PaymentWebhookEvent.EntitlementAction.NONE
    pending_events = {
        PaymentWebhookEvent.EventType.DISPUTE_CREATED,
        PaymentWebhookEvent.EventType.DISPUTE_UNDER_REVIEW,
        PaymentWebhookEvent.EventType.DISPUTE_ACTION_REQUIRED,
    }
    terminal_loss_events = {
        PaymentWebhookEvent.EventType.DISPUTE_LOST,
        PaymentWebhookEvent.EventType.DISPUTE_CLOSED,
    }
    if event_type in pending_events and order.status in {
        PaymentOrder.Status.PAID,
        PaymentOrder.Status.REFUND_PENDING,
    }:
        entitlement_action = _revoke_order_entitlement(order)
        order.status = PaymentOrder.Status.DISPUTED
    elif event_type in terminal_loss_events and order.status != PaymentOrder.Status.REFUNDED:
        entitlement_action = _revoke_order_entitlement(order)
        if entitlement_action == PaymentWebhookEvent.EntitlementAction.PRESERVED_NEWER:
            _splice_reversed_order_from_entitlement_chain(order)
        order.status = PaymentOrder.Status.CHARGEBACK
        order.reversal_kind = PaymentOrder.ReversalKind.CHARGEBACK
        order.reversal_amount_subunits = dispute_amount
        order.reversed_at = timezone.now()
    elif (
        event_type == PaymentWebhookEvent.EventType.DISPUTE_WON
        and order.status != PaymentOrder.Status.REFUNDED
    ):
        if order.status in {
            PaymentOrder.Status.DISPUTED,
            PaymentOrder.Status.CHARGEBACK,
        }:
            entitlement_action = _restore_order_entitlement(order)
        order.status = PaymentOrder.Status.PAID
    order.save(
        update_fields=(
            "status",
            "reversal_kind",
            "reversal_amount_subunits",
            "reversed_at",
            "updated_at",
        )
    )
    event = PaymentWebhookEvent.objects.create(
        payment_order=order,
        provider="razorpay",
        provider_event_id=event_id,
        event_type=event_type,
        provider_entity_id=provider_dispute_id,
        provider_payment_id=provider_payment_id,
        amount_subunits=dispute_amount,
        currency=currency.upper(),
        provider_status=dispute_status,
        reason_code=reason_code,
        phase=phase,
        full_reversal=dispute_amount == order.amount_subunits,
        entitlement_action=entitlement_action,
    )
    AuditLog.objects.create(
        actor=order.user,
        action="subscription.dispute_webhook_processed",
        target_type="PaymentOrder",
        target_id=str(order.id),
        metadata={
            "event_type": event_type,
            "amount_subunits": dispute_amount,
            "currency": currency.upper(),
            "provider_status": dispute_status,
            "entitlement_action": entitlement_action,
        },
    )
    return order, event, True


def valid_webhook_signature(raw_body: bytes, received_signature: str) -> bool:
    expected = hmac.digest(
        settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"), raw_body, "sha256"
    ).hex()
    return bool(received_signature) and hmac.compare_digest(expected, received_signature.strip())
