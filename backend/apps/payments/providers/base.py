"""Interface commune des fournisseurs de paiement.

Changer de prestataire (SasPay, CinetPay, PayDunya…) = écrire une nouvelle classe qui implémente
ces trois méthodes, sans toucher au reste du code.
"""
from dataclasses import dataclass, field
from urllib.parse import urlencode

from django.conf import settings


class ProviderError(Exception):
    pass


def return_url(contribution) -> str:
    """Page du frontend où le donateur revient après le paiement (merci.html par défaut)."""
    query = urlencode({"reference": contribution.reference, "token": contribution.access_token})
    return f"{settings.FRONTEND_URL}{settings.PAYMENT_RETURN_PATH}?{query}"


# Statuts normalisés (= Payment.Status)
PENDING, SUCCEEDED, FAILED, EXPIRED, CANCELLED = "pending", "succeeded", "failed", "expired", "cancelled"


@dataclass
class CheckoutResult:
    session_id: str
    checkout_url: str
    raw: dict = field(default_factory=dict)


@dataclass
class StatusResult:
    status: str  # un des statuts normalisés
    transaction_id: str | None = None
    network: str = ""
    amount: int | None = None
    raw: dict = field(default_factory=dict)


@dataclass
class WebhookResult:
    valid: bool
    event: str = ""
    dedupe_key: str | None = None
    session_id: str | None = None
    transaction_id: str | None = None
    reference_hint: str | None = None
    error: str = ""
    payload: dict = field(default_factory=dict)


class PaymentProvider:
    name = "base"

    def create_checkout(self, payment, contribution) -> CheckoutResult:
        raise NotImplementedError

    def fetch_status(self, payment) -> StatusResult:
        """Interroge le prestataire (source de vérité). Ne jamais confirmer sur simple déclaration."""
        raise NotImplementedError

    def parse_webhook(self, request) -> WebhookResult:
        raise NotImplementedError
