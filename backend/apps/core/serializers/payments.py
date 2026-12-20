import re

from rest_framework import serializers

from ..models import PaymentOrder, Subscription


class PaymentOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentOrder
        fields = (
            "id",
            "plan",
            "amount_subunits",
            "currency",
            "provider",
            "status",
            "reversal_kind",
            "reversal_amount_subunits",
            "reversed_at",
            "paid_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class SubscriptionCheckoutSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(
        choices=(Subscription.Plan.PREMIUM, Subscription.Plan.FOUNDING_LIFETIME)
    )
    idempotency_key = serializers.CharField(min_length=16, max_length=100)

    def validate_idempotency_key(self, value):
        value = value.strip()
        if not re.fullmatch(r"[A-Za-z0-9._:-]+", value):
            raise serializers.ValidationError(
                "Use letters, numbers, dots, underscores, colons or hyphens."
            )
        return value


class RazorpayVerifySerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField(max_length=180)
    razorpay_payment_id = serializers.CharField(max_length=180)
    razorpay_signature = serializers.CharField(max_length=256)


class ContactSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    email = serializers.EmailField(max_length=254)
    subject = serializers.CharField(max_length=160, required=False, allow_blank=True)
    message = serializers.CharField(min_length=10, max_length=5000)
    website = serializers.CharField(
        max_length=300, required=False, allow_blank=True, write_only=True
    )

    def validate_name(self, value):
        if "\r" in value or "\n" in value:
            raise serializers.ValidationError("Name cannot contain line breaks.")
        return value.strip()

    def validate_subject(self, value):
        if "\r" in value or "\n" in value:
            raise serializers.ValidationError("Subject cannot contain line breaks.")
        return value.strip()
