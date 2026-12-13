"""Branchement frontend <-> backend : site servi par Django, retour après paiement, e-mails à l'équipe."""
from django.core import mail
from django.test import TestCase, override_settings

from apps.payments.providers.base import return_url

from .factories import client_for, make_campaign

TEAM = "ouicare007@gmail.com"


class FrontendServingTests(TestCase):
    def test_site_pages_are_served(self):
        for url in ("/", "/contribuer.html", "/merci.html", "/assets/js/main.js"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            r.close()

    def test_api_is_not_shadowed(self):
        self.assertEqual(self.client.get("/api/v1/health/").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/api/v1/route-inexistante/").status_code, 404)

    def test_no_path_traversal(self):
        for url in ("/../backend/.env", "/%2e%2e/backend/.env", "/..%2fbackend%2f.env", "/../backend/config/settings.py"):
            self.assertIn(self.client.get(url).status_code, (400, 404), url)


@override_settings(PAYMENT_PROVIDER="mock", DEBUG=True, FRONTEND_URL="http://localhost:8000",
                   PAYMENT_RETURN_PATH="/merci.html", CONTACT_EMAIL=TEAM)
class PaymentReturnTests(TestCase):
    def setUp(self):
        self.camp = make_campaign()
        self.api = client_for()

    def _create(self, **kw):
        body = {"campaign": self.camp.slug, "donor_type": "individual", "first_name": "Aminata",
                "email": "aminata@example.com", "amount": 1000, **kw}
        r = self.api.post("/api/v1/contributions/", body, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def test_mock_payment_redirects_to_thank_you_page(self):
        data = self._create()
        url = data["payment"]["checkout_url"].replace("http://localhost:8000", "")
        r = self.client.post(url, {"result": "success", "network": "wave_ci"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r["Location"].startswith("http://localhost:8000/merci.html?reference="))
        self.assertIn(f"token={data['access_token']}", r["Location"])

    def test_return_url_helper(self):
        from apps.contributions.models import Contribution
        c = Contribution.objects.get(reference=self._create()["reference"])
        self.assertEqual(return_url(c), f"http://localhost:8000/merci.html?reference={c.reference}&token={c.access_token}")

    def test_material_donation_alerts_team(self):
        self._create(kind="material", amount=0, material_description="20 kits scolaires", phone="0707000001")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [TEAM])
        self.assertIn("20 kits scolaires", mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].reply_to, ["aminata@example.com"])


@override_settings(CONTACT_EMAIL=TEAM)
class ContactTests(TestCase):
    def test_contact_message_is_emailed_to_team(self):
        r = client_for().post("/api/v1/contact/", {"name": "Paul", "email": "paul@example.com",
                                                   "message": "Je veux aider."}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [TEAM])
        self.assertEqual(mail.outbox[0].reply_to, ["paul@example.com"])
        self.assertIn("Je veux aider.", mail.outbox[0].body)

    def test_site_info_exposes_contact_email(self):
        self.assertEqual(client_for().get("/api/v1/site/").json()["email"], TEAM)
