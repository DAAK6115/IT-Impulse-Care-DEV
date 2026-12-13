from django.test import TestCase, override_settings

from apps.accounts.models import OTPCode, Role, User
from apps.contributions.models import Contribution

from .factories import client_for, confirmed, make_admin, make_campaign


@override_settings(OTP_DEBUG_ECHO=True)
class OTPTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # remet à zéro la limitation de débit
        self.api = client_for()

    def _login(self, identifier):
        code = self.api.post("/api/v1/auth/otp/request/", {"identifier": identifier}, format="json").json()["debug_code"]
        return self.api.post("/api/v1/auth/otp/verify/", {"identifier": identifier, "code": code, "first_name": "Ami"}, format="json")

    def test_otp_login_creates_account_and_attaches_contributions(self):
        camp = make_campaign()
        confirmed(camp, 200, email="ami@example.com")
        confirmed(camp, 300, email="AMI@example.com")
        r = self._login("ami@example.com")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["created"])
        user = User.objects.get(email="ami@example.com")
        self.assertEqual(Contribution.objects.filter(user=user).count(), 2)
        api = client_for()
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {r.json()['access']}")
        self.assertEqual(api.get("/api/v1/me/summary/").json()["total_amount"], 500)

    def test_phone_login_normalized(self):
        r = self._login("07 00 00 00 09")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["user"]["phone"], "+2250700000009")

    def test_wrong_code_and_attempt_limit(self):
        self.api.post("/api/v1/auth/otp/request/", {"identifier": "x@example.com"}, format="json")
        for _ in range(5):
            r = self.api.post("/api/v1/auth/otp/verify/", {"identifier": "x@example.com", "code": "000000"}, format="json")
            self.assertEqual(r.status_code, 400)
        otp = OTPCode.objects.get(identifier="x@example.com")
        self.assertEqual(otp.attempts, 5)

    def test_code_single_use(self):
        code = self.api.post("/api/v1/auth/otp/request/", {"identifier": "y@example.com"}, format="json").json()["debug_code"]
        body = {"identifier": "y@example.com", "code": code}
        self.assertEqual(self.api.post("/api/v1/auth/otp/verify/", body, format="json").status_code, 200)
        self.assertEqual(self.api.post("/api/v1/auth/otp/verify/", body, format="json").status_code, 400)


class AdminLoginTests(TestCase):
    def test_admin_login(self):
        make_admin(Role.FINANCE, "fin@test.ci")
        r = client_for().post("/api/v1/auth/admin/login/", {"email": "fin@test.ci", "password": "Passw0rd!x"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["user"]["is_admin"])

    def test_contributor_cannot_use_admin_login(self):
        User.objects.create_user(email="c@test.ci", password="Passw0rd!x")
        r = client_for().post("/api/v1/auth/admin/login/", {"email": "c@test.ci", "password": "Passw0rd!x"}, format="json")
        self.assertEqual(r.status_code, 400)
