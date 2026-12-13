import hashlib
import hmac
import json
import time
from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.contributions.models import Contribution
from apps.payments.models import Payment, WebhookEvent
from apps.payments.providers.base import PENDING, SUCCEEDED
from apps.payments.providers.saspay import SasPayProvider
from apps.payments.services import start_payment

from .factories import make_campaign

SECRET = "whsec_test"
CONF = {"ENV": "sandbox", "SECRET_KEY": "sk_test_x", "WEBHOOK_SECRET": SECRET, "FEE_CHARGE_MODE": "",
        "TIMEOUT": 5, "FALLBACK_EMAIL": "dons@ouicare.ci"}


def sign(body: bytes, ts=None):
    ts = str(ts or int(time.time()))
    sig = hmac.new(SECRET.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return ts, sig


class FakeSasPay:
    """Simule les réponses de l'API SasPay."""

    def __init__(self, session_status="PENDING", tx_status="SUCCESS", amount="2500.00", network="orange_ci"):
        self.session_status, self.tx_status, self.amount, self.network = session_status, tx_status, amount, network
        self.calls = []

    def __call__(self, method, path, **kw):
        self.calls.append((method, path, kw.get("json")))
        if method == "POST" and path == "/checkout-sessions/":
            return {"id": "cs_123", "checkout_url": "https://sandbox-checkout.saspay.me/checkout/abc",
                    "status": "PENDING", "transaction": None}
        if path == "/checkout-sessions/cs_123/":
            return {"id": "cs_123", "status": self.session_status, "amount": self.amount,
                    "transaction": "tx_1" if self.session_status == "PAID" else None}
        if path == "/payments/tx_1/verify/":
            return {"id": "tx_1", "status": self.tx_status, "requested_amount": self.amount, "network": self.network,
                    "description": "OC-2026-AAAAAAAA - Don"}
        raise AssertionError(path)


@override_settings(PAYMENT_PROVIDER="saspay", SASPAY=CONF)
class SasPayTests(TestCase):
    def setUp(self):
        self.camp = make_campaign(thresholds=(1000,))
        self.c = Contribution.objects.create(campaign=self.camp, amount=2500, first_name="Ami", email="a@example.com",
                                             phone="+2250700000001")

    def test_signature_verification(self):
        p = SasPayProvider(CONF)
        body = b'{"event":"transaction.success"}'
        ts, sig = sign(body)
        self.assertTrue(p.verify_signature(body, sig, ts))
        self.assertFalse(p.verify_signature(body + b" ", sig, ts))
        self.assertFalse(p.verify_signature(body, "0" * 64, ts))
        old, sig_old = sign(body, int(time.time()) - 600)
        self.assertFalse(p.verify_signature(body, sig_old, old))

    def test_checkout_payload(self):
        fake = FakeSasPay()
        with patch.object(SasPayProvider, "_request", side_effect=fake):
            pay = start_payment(self.c)
        self.assertEqual(pay.provider_session_id, "cs_123")
        self.assertTrue(pay.checkout_url.startswith("https://"))
        body = fake.calls[0][2]
        self.assertEqual(body["amount"], "2500.00")
        self.assertEqual(body["currency"], "XOF")
        self.assertEqual(body["country"], "CI")
        self.assertEqual(body["metadata"]["contribution_reference"], self.c.reference)
        self.assertIn(self.c.reference, body["description"])

    def test_fetch_status_requires_successful_transaction(self):
        p = Payment.objects.create(contribution=self.c, provider="saspay", provider_session_id="cs_123", amount=2500)
        with patch.object(SasPayProvider, "_request", side_effect=FakeSasPay("PAID", "PENDING")):
            self.assertEqual(SasPayProvider(CONF).fetch_status(p).status, PENDING)
        with patch.object(SasPayProvider, "_request", side_effect=FakeSasPay("PAID", "SUCCESS")):
            r = SasPayProvider(CONF).fetch_status(p)
            self.assertEqual((r.status, r.transaction_id, r.amount), (SUCCEEDED, "tx_1", 2500))

    def _webhook(self, payload, ts=None, sig=None):
        body = json.dumps(payload).encode()
        t, s = sign(body)
        return self.client.post("/api/v1/payments/webhooks/saspay/", data=body, content_type="application/json",
                                HTTP_X_WEBHOOK_SIGNATURE=sig or s, HTTP_X_WEBHOOK_TIMESTAMP=ts or t,
                                HTTP_X_WEBHOOK_EVENT=payload.get("event", ""))

    def test_webhook_confirms_after_reverification(self):
        Payment.objects.create(contribution=self.c, provider="saspay", provider_session_id="cs_123", amount=2500)
        payload = {"event": "transaction.success", "data": {"id": "tx_1", "status": "SUCCESS", "amount": "2500.00"}}
        with patch.object(SasPayProvider, "_request", side_effect=FakeSasPay("PAID", "SUCCESS")):
            r = self._webhook(payload)
            self.assertEqual(r.status_code, 200, r.content)
            self.c.refresh_from_db()
            self.assertEqual(self.c.status, "confirmed")
            self.assertEqual(self.c.payment_method, "orange_money")
            # Rejeu du même événement : ignoré
            self.assertEqual(self._webhook(payload).json()["detail"], "déjà traité")
        self.assertEqual(Contribution.objects.filter(status="confirmed").count(), 1)

    def test_webhook_bad_signature_rejected(self):
        r = self._webhook({"event": "transaction.success", "data": {"id": "tx_1"}}, sig="deadbeef")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(WebhookEvent.objects.get().signature_valid)
        self.c.refresh_from_db()
        self.assertEqual(self.c.status, "pending")

    def test_underpaid_amount_not_confirmed(self):
        Payment.objects.create(contribution=self.c, provider="saspay", provider_session_id="cs_123", amount=2500)
        payload = {"event": "transaction.success", "data": {"id": "tx_1"}}
        with patch.object(SasPayProvider, "_request", side_effect=FakeSasPay("PAID", "SUCCESS", amount="100.00")):
            self._webhook(payload)
        self.c.refresh_from_db()
        self.assertEqual(self.c.status, "pending")
        self.assertIn("anomaly", Payment.objects.get().raw)

    def test_failed_payment_marks_contribution_failed(self):
        Payment.objects.create(contribution=self.c, provider="saspay", provider_session_id="cs_123", amount=2500)
        with patch.object(SasPayProvider, "_request", side_effect=FakeSasPay("EXPIRED")):
            from apps.payments.services import sync_payment
            sync_payment(Payment.objects.get())
        self.c.refresh_from_db()
        self.assertEqual(self.c.status, "failed")
