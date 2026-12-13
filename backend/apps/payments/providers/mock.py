"""Fournisseur simulé pour le développement local et les tests manuels.

Le `checkout_url` pointe vers une petite page HTML du backend qui permet de simuler
un paiement réussi ou échoué. Désactivé automatiquement si DEBUG=False.
"""
import uuid

from django.conf import settings

from .base import PENDING, CheckoutResult, PaymentProvider, ProviderError, StatusResult, WebhookResult


class MockProvider(PaymentProvider):
    name = "mock"

    def _guard(self):
        if not settings.DEBUG:
            raise ProviderError("Le fournisseur de paiement simulé est interdit hors DEBUG.")

    def create_checkout(self, payment, contribution):
        self._guard()
        session_id = f"mock_{uuid.uuid4().hex[:16]}"
        url = f"{settings.BACKEND_URL}/api/v1/payments/mock/{session_id}/"
        return CheckoutResult(session_id=session_id, checkout_url=url, raw={"mock_status": PENDING})

    def fetch_status(self, payment):
        self._guard()
        st = payment.raw.get("mock_status", PENDING)
        return StatusResult(
            status=st,
            transaction_id=payment.raw.get("mock_transaction_id"),
            network=payment.raw.get("mock_network", ""),
            amount=payment.amount,
            raw=payment.raw,
        )

    def parse_webhook(self, request):
        return WebhookResult(valid=False, error="Pas de webhook pour le fournisseur simulé.")
