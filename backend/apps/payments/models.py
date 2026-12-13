import uuid

from django.db import models

from apps.contributions.models import Contribution


class Payment(models.Model):
    """Tentative de paiement en ligne liée à une contribution (une contribution peut en avoir plusieurs)."""

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        SUCCEEDED = "succeeded", "Réussi"
        FAILED = "failed", "Échoué"
        EXPIRED = "expired", "Expiré"
        CANCELLED = "cancelled", "Annulé"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contribution = models.ForeignKey(Contribution, on_delete=models.PROTECT, related_name="payments")
    provider = models.CharField(max_length=30)
    provider_session_id = models.CharField(max_length=120, blank=True, db_index=True)
    provider_transaction_id = models.CharField(max_length=120, null=True, blank=True, unique=True)
    checkout_url = models.URLField(max_length=500, blank=True)
    amount = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="XOF")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    network = models.CharField(max_length=60, blank=True)
    raw = models.JSONField(default=dict, blank=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["provider", "provider_session_id"], condition=~models.Q(provider_session_id=""),
                                    name="unique_provider_session"),
        ]

    def __str__(self):
        return f"{self.provider}:{self.provider_session_id or self.id} ({self.status})"


class WebhookEvent(models.Model):
    """Trace brute de chaque webhook reçu (audit + anti-rejeu)."""

    provider = models.CharField(max_length=30)
    event = models.CharField(max_length=80, blank=True)
    dedupe_key = models.CharField(max_length=200, unique=True, null=True, blank=True)
    signature_valid = models.BooleanField(default=False)
    headers = models.JSONField(default=dict, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    processed = models.BooleanField(default=False)
    error = models.TextField(blank=True)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]
