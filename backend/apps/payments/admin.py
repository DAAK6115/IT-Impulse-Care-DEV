from django.contrib import admin

from .models import Payment, WebhookEvent


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["id", "contribution", "provider", "amount", "status", "network", "created_at"]
    list_filter = ["provider", "status"]
    search_fields = ["provider_session_id", "provider_transaction_id", "contribution__reference"]


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = ["received_at", "provider", "event", "signature_valid", "processed", "error"]
    list_filter = ["provider", "signature_valid", "processed"]
