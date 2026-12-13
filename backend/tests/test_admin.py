from django.core import mail
from django.test import TestCase

from apps.accounts.models import Role
from apps.audit.models import AuditLog
from apps.contributions.models import Contribution
from apps.reports.models import Expense

from .factories import client_for, confirmed, make_admin, make_campaign

BASE = "/api/v1/admin/"


class AdminPermissionTests(TestCase):
    def setUp(self):
        self.camp = make_campaign()
        self.superadmin = make_admin(Role.SUPER_ADMIN)
        self.finance = make_admin(Role.FINANCE)
        self.content = make_admin(Role.CONTENT)
        self.viewer = make_admin(Role.VIEWER)

    def test_anonymous_and_contributor_denied(self):
        self.assertEqual(client_for().get(f"{BASE}contributions/").status_code, 401)
        from apps.accounts.models import User
        u = User.objects.create_user(email="c@x.ci")
        self.assertEqual(client_for(u).get(f"{BASE}contributions/").status_code, 403)

    def test_viewer_read_only(self):
        api = client_for(self.viewer)
        self.assertEqual(api.get(f"{BASE}contributions/").status_code, 200)
        self.assertEqual(api.get(f"{BASE}reports/summary/").status_code, 200)
        self.assertEqual(api.post(f"{BASE}campaigns/", {"title": "x", "location": "y"}).status_code, 403)

    def test_content_admin_cannot_touch_money(self):
        api = client_for(self.content)
        self.assertEqual(api.post(f"{BASE}campaigns/", {"title": "Nouvelle", "location": "Bouaké", "goal_amount": 1000}).status_code, 201)
        self.assertEqual(api.post(f"{BASE}expenses/", {}).status_code, 403)

    def test_only_superadmin_manages_users_and_audit(self):
        self.assertEqual(client_for(self.finance).get(f"{BASE}users/").status_code, 403)
        self.assertEqual(client_for(self.superadmin).get(f"{BASE}audit-logs/").status_code, 200)


class PhysicalDonationTests(TestCase):
    def setUp(self):
        self.camp = make_campaign(thresholds=(5000,))
        self.finance = make_admin(Role.FINANCE)
        self.api = client_for(self.finance)

    def _record(self, ref="RECU-1"):
        return self.api.post(f"{BASE}contributions/", {"campaign": self.camp.id, "amount": 5000, "payment_method": "cash",
                                                        "received_at": "2026-12-10", "proof_reference": ref,
                                                        "first_name": "Moussa", "email": "m@example.com"}, format="json")

    def test_physical_donation_pending_until_verified(self):
        r = self._record()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["status"], "pending")
        pub = client_for().get(f"/api/v1/campaigns/{self.camp.slug}/").json()
        self.assertEqual(pub["collected_amount"], 0)
        r = self.api.post(f"{BASE}contributions/{r.json()['id']}/verify/", {"note": "Reçu contrôlé"}, format="json")
        self.assertEqual(r.json()["status"], "confirmed")
        pub = client_for().get(f"/api/v1/campaigns/{self.camp.slug}/").json()
        self.assertEqual(pub["collected_amount"], 5000)
        self.assertEqual(pub["milestones"][0]["status"], "unlocked")
        self.assertTrue(AuditLog.objects.filter(action="contribution.confirm").exists())

    def test_duplicate_proof_rejected(self):
        self._record("RECU-9")
        r = self._record("RECU-9")
        self.assertEqual(r.status_code, 400)
        self.assertIn("proof_reference", r.json())

    def test_proof_required(self):
        r = self.api.post(f"{BASE}contributions/", {"campaign": self.camp.id, "amount": 5000, "payment_method": "cash",
                                                     "received_at": "2026-12-10"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_finance_cannot_force_confirm_online_payment(self):
        c = Contribution.objects.create(campaign=self.camp, amount=1000, first_name="X")
        r = self.api.post(f"{BASE}contributions/{c.id}/verify/", {"note": "Je déclare"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_reject(self):
        rid = self._record().json()["id"]
        r = self.api.post(f"{BASE}contributions/{rid}/reject/", {"note": "Faux reçu"}, format="json")
        self.assertEqual(r.json()["status"], "cancelled")


class ReallocationTests(TestCase):
    def test_superadmin_only_and_contributor_informed(self):
        a, b = make_campaign("A", "X"), make_campaign("B", "Y")
        c = confirmed(a, 1000, email="d@example.com")
        body = {"to_campaign": b.id, "reason": "Campagne A annulée par le comité"}
        self.assertEqual(client_for(make_admin(Role.FINANCE)).post(f"{BASE}contributions/{c.id}/reallocate/", body,
                                                                   format="json").status_code, 403)
        r = client_for(make_admin(Role.SUPER_ADMIN)).post(f"{BASE}contributions/{c.id}/reallocate/", body, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["contributor_notified"])
        c.refresh_from_db()
        self.assertEqual(c.campaign, b)
        self.assertEqual(len(mail.outbox), 1)


class ReportTests(TestCase):
    def test_report_totals_and_balance(self):
        a, b = make_campaign("A", "X"), make_campaign("B", "Y")
        confirmed(a, 10_000, payment_method="wave", email="1@x.ci")
        confirmed(a, 5_000, payment_method="orange_money", email="2@x.ci")
        confirmed(b, 3_000, payment_method="wave", email="1@x.ci")
        Contribution.objects.create(campaign=a, amount=99_999, first_name="pending")
        Expense.objects.create(campaign=a, label="Toboggan", amount=4_000, spent_on="2026-12-10")
        d = client_for(make_admin(Role.VIEWER)).get(f"{BASE}reports/summary/").json()
        self.assertEqual(d["totals"]["collected_amount"], 18_000)
        self.assertEqual(d["totals"]["balance"], 14_000)
        self.assertEqual(d["totals"]["contributors_count"], 2)
        self.assertEqual(d["totals"]["pending_count"], 1)
        ra = next(c for c in d["campaigns"] if c["campaign"] == "A")
        self.assertEqual(ra["balance"], 11_000)  # 15 000 collectés - 4 000 dépensés
        methods = {m["payment_method"]: m["amount"] for m in d["totals"]["by_method"]}
        self.assertEqual(methods, {"wave": 13_000, "orange_money": 5_000})

    def test_csv_export(self):
        a = make_campaign()
        confirmed(a, 1000)
        r = client_for(make_admin(Role.FINANCE)).get(f"{BASE}reports/contributions.csv")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Référence", r.content.decode("utf-8-sig"))


class NewsPostTests(TestCase):
    def test_cannot_publish_minors_without_consent(self):
        camp = make_campaign()
        api = client_for(make_admin(Role.CONTENT))
        body = {"campaign": camp.id, "title": "Distribution", "shows_minors": True, "is_published": True}
        self.assertEqual(api.post(f"{BASE}posts/", body, format="json").status_code, 400)
        body["minors_consent_confirmed"] = True
        r = api.post(f"{BASE}posts/", body, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertIsNotNone(r.json()["published_at"])
