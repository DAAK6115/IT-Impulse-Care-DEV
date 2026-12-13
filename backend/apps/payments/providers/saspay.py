"""Intégration SasPay (https://docs.saspay.me) — paiement par page hébergée (checkout session).

Vérifié dans la documentation publique (décembre 2026) :
  - Base URL live    : https://api.saspay.me/api/v1
  - Base URL sandbox : https://sandbox-api.saspay.me/api/v1 (compte sandbox séparé)
  - Auth : `Authorization: Bearer sk_test_…` / `sk_live_…` (clé de portée PAYIN ou BOTH)
  - POST /checkout-sessions/ : amount (chaîne décimale), currency, customer_email, customer_name
    (+ country, customer_phone, description, return_url, metadata, fee_charge_mode, expires_at)
    -> data.id, data.checkout_url, data.status (PENDING|PAID|EXPIRED|CANCELLED), data.transaction
  - GET /checkout-sessions/{id}/ : statut de la session
  - GET /payments/{id}/verify/ : statut de la transaction (PENDING|SUCCESS|FAILED|CANCELLED)
  - Enveloppe : {"success": true, "data": {...}} / {"success": false, "error": {...}}
  - Webhook : en-têtes X-Webhook-Signature (HMAC-SHA256 hex) et X-Webhook-Timestamp ;
    signature calculée sur f"{timestamp}.{corps brut}" avec le signing_secret ; tolérance 300 s.
    Événements transaction.success / transaction.failed / transaction.cancelled.

NON VÉRIFIÉ (à confirmer avec un compte SasPay) — voir README § Paiement :
  - Le champ `transaction` d'une session : on accepte un id (chaîne) ou un objet {"id": …}.
  - Le payload webhook ne documente pas `metadata` : on retrouve la contribution via l'id de
    transaction, puis via la référence OC-… dans la description renvoyée par /verify/, puis en
    réinterrogeant les sessions en attente récentes.
  - La liste exacte des réseaux disponibles en Côte d'Ivoire (Orange, MTN, Moov, Wave) et les frais.
"""
import hashlib
import hmac
import json
import logging
import re
import time

import requests
from django.conf import settings

from .base import (
    CANCELLED, EXPIRED, FAILED, PENDING, SUCCEEDED,
    CheckoutResult, PaymentProvider, ProviderError, StatusResult, WebhookResult, return_url,
)

logger = logging.getLogger("apps.payments")

BASE_URLS = {
    "live": "https://api.saspay.me/api/v1",
    "sandbox": "https://sandbox-api.saspay.me/api/v1",
}
SESSION_STATUS = {"PENDING": PENDING, "PAID": SUCCEEDED, "EXPIRED": EXPIRED, "CANCELLED": CANCELLED}
TX_STATUS = {"PENDING": PENDING, "SUCCESS": SUCCEEDED, "FAILED": FAILED, "CANCELLED": CANCELLED}
REF_RE = re.compile(r"OC-\d{4}-[A-Z0-9]{8}")
TOLERANCE_SECONDS = 300


class SasPayProvider(PaymentProvider):
    name = "saspay"

    def __init__(self, conf=None, session=None):
        self.conf = conf or settings.SASPAY
        env = self.conf.get("ENV", "sandbox")
        if env not in BASE_URLS:
            raise ProviderError(f"SASPAY_ENV invalide : {env}")
        self.base_url = BASE_URLS[env]
        self.http = session or requests.Session()

    # ------------------------------------------------------------ HTTP
    def _request(self, method, path, **kwargs):
        key = self.conf.get("SECRET_KEY")
        if not key:
            raise ProviderError("SASPAY_SECRET_KEY manquant.")
        headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}
        try:
            resp = self.http.request(method, f"{self.base_url}{path}", headers=headers,
                                     timeout=self.conf.get("TIMEOUT", 15), **kwargs)
        except requests.RequestException as exc:
            raise ProviderError(f"SasPay injoignable : {exc}") from exc
        try:
            body = resp.json()
        except ValueError:
            body = {"raw": resp.text[:500]}
        if resp.status_code >= 400 or (isinstance(body, dict) and body.get("success") is False):
            err = body.get("error", body) if isinstance(body, dict) else body
            raise ProviderError(f"SasPay {resp.status_code} : {err}")
        return body.get("data", body) if isinstance(body, dict) else body

    # ------------------------------------------------------------ Checkout
    def create_checkout(self, payment, contribution):
        name = contribution.donor_name or "Donateur OuiCare"
        email = contribution.email or self.conf.get("FALLBACK_EMAIL") or settings.DEFAULT_FROM_EMAIL.split("<")[-1].strip(">")
        payload = {
            "amount": f"{contribution.amount}.00",
            "currency": "XOF",
            "country": "CI",
            "customer_email": email,
            "customer_name": name[:150],
            "description": f"{contribution.reference} - Don {contribution.campaign.title}"[:255],
            "return_url": return_url(contribution),
            "metadata": {
                "contribution_reference": contribution.reference,
                "payment_id": str(payment.id),
                "campaign": contribution.campaign.slug,
            },
        }
        if contribution.phone:
            payload["customer_phone"] = contribution.phone
        if self.conf.get("FEE_CHARGE_MODE") in ("ADD_ON", "DEDUCTED"):
            payload["fee_charge_mode"] = self.conf["FEE_CHARGE_MODE"]

        data = self._request("POST", "/checkout-sessions/", json=payload)
        if not data.get("id") or not data.get("checkout_url"):
            raise ProviderError(f"Réponse SasPay inattendue : {data}")
        return CheckoutResult(session_id=str(data["id"]), checkout_url=data["checkout_url"], raw=data)

    # ------------------------------------------------------------ Statut
    @staticmethod
    def _transaction_id(session_data):
        tx = session_data.get("transaction")
        if isinstance(tx, dict):
            tx = tx.get("id")
        return str(tx) if tx else None

    def verify_transaction(self, transaction_id):
        return self._request("GET", f"/payments/{transaction_id}/verify/")

    def fetch_status(self, payment):
        session = self._request("GET", f"/checkout-sessions/{payment.provider_session_id}/")
        status = SESSION_STATUS.get(str(session.get("status", "")).upper(), PENDING)
        tx_id = self._transaction_id(session) or payment.provider_transaction_id
        network, amount, raw = "", None, {"session": session}

        # Double vérification côté transaction quand elle existe
        if tx_id:
            try:
                tx = self.verify_transaction(tx_id)
                raw["transaction"] = tx
                tx_status = TX_STATUS.get(str(tx.get("status", "")).upper(), PENDING)
                network = str(tx.get("network") or "")
                amount = _to_int(tx.get("requested_amount") or tx.get("amount"))
                if status == SUCCEEDED and tx_status != SUCCEEDED:
                    status = PENDING  # la session dit payé mais la transaction pas encore : on attend
                elif tx_status in (FAILED, CANCELLED) and status == PENDING:
                    status = tx_status
            except ProviderError as exc:
                logger.warning("Vérification transaction SasPay %s impossible : %s", tx_id, exc)
                if status == SUCCEEDED:
                    status = PENDING

        session_amount = _to_int(session.get("amount"))
        return StatusResult(status=status, transaction_id=tx_id, network=network,
                            amount=amount if amount is not None else session_amount, raw=raw)

    # ------------------------------------------------------------ Webhook
    def verify_signature(self, raw_body: bytes, signature: str, timestamp: str, now=None) -> bool:
        secret = self.conf.get("WEBHOOK_SECRET")
        if not secret or not signature or not timestamp:
            return False
        try:
            ts = int(timestamp)
        except ValueError:
            return False
        if abs((now or time.time()) - ts) > TOLERANCE_SECONDS:
            return False
        signed = f"{timestamp}.".encode() + raw_body
        expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature.strip().lower())

    def parse_webhook(self, request):
        raw = request.body
        try:
            payload = json.loads(raw.decode() or "{}")
        except ValueError:
            return WebhookResult(valid=False, error="JSON invalide")
        sig = request.headers.get("X-Webhook-Signature", "")
        ts = request.headers.get("X-Webhook-Timestamp", "")
        if not self.verify_signature(raw, sig, ts):
            return WebhookResult(valid=False, error="Signature invalide ou expirée", payload=payload)
        event = payload.get("event") or request.headers.get("X-Webhook-Event", "")
        data = payload.get("data") or {}
        tx_id = str(data.get("id")) if data.get("id") else None
        hint = None
        for v in (data.get("reference"), data.get("description")):
            m = REF_RE.search(str(v or ""))
            if m:
                hint = m.group(0)
                break
        return WebhookResult(
            valid=True,
            event=event,
            dedupe_key=f"saspay:{event}:{tx_id}:{data.get('status', '')}" if tx_id else None,
            transaction_id=tx_id,
            reference_hint=hint,
            payload=payload,
        )


def _to_int(value):
    if value in (None, ""):
        return None
    try:
        return int(float(str(value)))
    except ValueError:
        return None


def network_to_method(network: str) -> str | None:
    """Associe un code réseau SasPay (ex. 'orange_ci', 'mtn_ci') à notre moyen de paiement."""
    n = (network or "").lower()
    for key, method in (("orange", "orange_money"), ("mtn", "mtn_momo"), ("moov", "moov_money"),
                        ("wave", "wave"), ("card", "card"), ("visa", "card"), ("master", "card")):
        if key in n:
            return method
    return None
