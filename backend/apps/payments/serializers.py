from rest_framework import serializers

from .models import Payment, WebhookEvent


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ["id", "provider", "provider_session_id", "provider_transaction_id", "checkout_url",
                  "amount", "currency", "status", "network", "last_checked_at", "created_at"]


class WebhookEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebhookEvent
        fields = ["id", "provider", "event", "signature_valid", "processed", "error", "payload", "received_at"]
