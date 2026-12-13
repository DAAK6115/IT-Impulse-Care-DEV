from django.core import mail
from django.test import TestCase, override_settings

from apps.campaigns.models import Campaign
from apps.contributions.models import Contribution
from apps.payments.models import Payment

from .factories import client_for, make_campaign

URL = "/api/v1/contributions/"


def payload(campaign, **kw):
    d = {"campaign": campaign.slug, "donor_type": "individual", "first_name": "Aminata", "last_name": "Kouamé",
         "email": "aminata@example.com", "amount": 2500}
    d.update(kw)
    return d


@override_settings(PAYMENT_PROVIDER="mock", DEBUG=True)
class ContributionFlowTests(TestCase):
    def setUp(self):
        self.camp = make_campaign(thresholds=(2000, 5000))
        self.api = client_for()

    def _create(self, **kw):
        r = self.api.post(URL, payload(self.camp, **kw), format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def _simulate(self, data, result="success"):
        url = data["payment"]["checkout_url"].replace("http://localhost:8000", "")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {"result": result, "network": "orange_ci"})

    def _status(self, data):
        return self.api.get(f"{URL}{data['reference']}/status/?token={data['access_token']}").json()

    def test_payment_success_confirms_and_updates_counter(self):
        data = self._create()
        self.assertEqual(data["status"], "pending")
        self.assertEqual(self._status(data)["campaign_collected_amount"], 0)
        self._simulate(data)
        st = self._status(data)
        self.assertEqual(st["status"], "confirmed")
        self.assertEqual(st["campaign_collected_amount"], 2500)
        self.assertEqual([m["threshold_amount"] for m in st["unlocked_milestones"]], [2000])
        c = Contribution.objects.get(reference=data["reference"])
        self.assertEqual(c.payment_method, "orange_money")
        self.assertEqual(len(mail.outbox), 1)  # remerciement
        self.assertTrue(mail.outbox[0].attachments)

    def test_payment_failure(self):
        data = self._create()
        self._simulate(data, "failed")
        self.assertEqual(self._status(data)["status"], "failed")
        r = self.api.post(f"{URL}{data['reference']}/pay/?token={data['access_token']}")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Contribution.objects.get(reference=data["reference"]).status, "pending")

    def test_confirmation_is_idempotent(self):
        data = self._create()
        self._simulate(data)
        self._simulate(data)
        p = Payment.objects.get(contribution__reference=data["reference"])
        from apps.payments.services import sync_payment
        sync_payment(p)
        self.assertEqual(self._status(data)["campaign_collected_amount"], 2500)
        self.assertEqual(len(mail.outbox), 1)

    def test_successive_contributions_accumulate(self):
        for amount in (200, 300, 1000):
            self._simulate(self._create(amount=amount))
        self.assertEqual(self.api.get(f"/api/v1/campaigns/{self.camp.slug}/").json()["collected_amount"], 1500)

    def test_token_required(self):
        data = self._create()
        self.assertEqual(self.api.get(f"{URL}{data['reference']}/status/").status_code, 404)
        self.assertEqual(self.api.get(f"{URL}{data['reference']}/status/?token=bad").status_code, 404)

    def test_card_only_when_confirmed(self):
        data = self._create()
        card = f"{URL}{data['reference']}/card/?token={data['access_token']}"
        self.assertEqual(self.api.get(card).status_code, 409)
        self._simulate(data)
        r = self.api.get(card)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")

    def test_validation_rules(self):
        self.assertEqual(self.api.post(URL, payload(self.camp, amount=50), format="json").status_code, 400)
        self.assertEqual(self.api.post(URL, payload(self.camp, first_name=""), format="json").status_code, 400)
        r = self.api.post(URL, payload(self.camp, donor_type="anonymous", first_name="", email=""), format="json")
        self.assertEqual(r.status_code, 201)
        r = self.api.post(URL, payload(self.camp, donor_type="business"), format="json")
        self.assertEqual(r.status_code, 400)
        self.camp.status = Campaign.Status.CLOSED
        self.camp.save()
        self.assertEqual(self.api.post(URL, payload(self.camp), format="json").status_code, 400)

    def test_material_donation_has_no_payment(self):
        r = self.api.post(URL, payload(self.camp, kind="material", amount=0, material_description="Ballons"), format="json")
        self.assertEqual(r.status_code, 201)
        self.assertIsNone(r.json()["payment"])

    def test_client_cannot_self_confirm(self):
        r = self.api.post(URL, payload(self.camp, status="confirmed"), format="json")
        self.assertEqual(Contribution.objects.get(reference=r.json()["reference"]).status, "pending")

    def test_nomination(self):
        r = self.api.post("/api/v1/nominations/", {"nominator_name": "Aminata K.", "nominee_name": "Paul",
                                                   "nominee_email": "paul@example.com", "campaign": self.camp.slug},
                          format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(mail.outbox), 1)
