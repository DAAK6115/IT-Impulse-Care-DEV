from django.test import TestCase

from apps.accounts.models import User

from .factories import client_for, confirmed, make_campaign


class PersonalSpaceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="u@example.com", first_name="Aminata", last_name="K")
        self.other = User.objects.create_user(email="o@example.com")
        self.a, self.b = make_campaign("A", "Sakassou"), make_campaign("B", "Touzoubo")
        self.api = client_for(self.user)

    def test_summary_by_campaign(self):
        for amt in (200, 300, 1000):
            confirmed(self.a, amt, user=self.user)
        confirmed(self.b, 500, user=self.user)
        confirmed(self.a, 9999, user=self.other)
        d = self.api.get("/api/v1/me/summary/").json()
        self.assertEqual(d["total_amount"], 2000)
        totals = {r["campaign"]["slug"]: r["total_amount"] for r in d["by_campaign"]}
        self.assertEqual(totals, {self.a.slug: 1500, self.b.slug: 500})
        self.assertEqual(self.api.get("/api/v1/me/contributions/").json()["count"], 4)

    def test_requires_auth(self):
        self.assertEqual(client_for().get("/api/v1/me/summary/").status_code, 401)

    def test_certificate(self):
        self.assertEqual(self.api.get("/api/v1/me/certificate/pdf/").status_code, 404)
        confirmed(self.a, 200, user=self.user)
        r = self.api.get("/api/v1/me/certificate/pdf/")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))
        ref = self.api.get("/api/v1/me/certificate/").json()["reference"]
        v = client_for().get(f"/api/v1/certificates/verify/{ref}/").json()
        self.assertTrue(v["valid"])
        self.assertNotIn("total_amount", v)
