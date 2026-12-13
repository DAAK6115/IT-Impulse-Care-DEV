from django.test import TestCase

from apps.campaigns.models import Campaign, Milestone
from apps.campaigns.services import refresh_milestones
from apps.contributions.models import Contribution

from .factories import client_for, confirmed, make_campaign


class PublicCampaignTests(TestCase):
    def setUp(self):
        self.a = make_campaign("Noël", "Sakassou")
        self.b = make_campaign("École", "Touzoubo", goal=200_000)
        self.draft = make_campaign("Brouillon", "X", status=Campaign.Status.DRAFT)
        self.api = client_for()

    def test_only_public_campaigns_listed(self):
        slugs = [c["slug"] for c in self.api.get("/api/v1/campaigns/").json()["results"]]
        self.assertIn(self.a.slug, slugs)
        self.assertNotIn(self.draft.slug, slugs)
        self.assertEqual(self.api.get(f"/api/v1/campaigns/{self.draft.slug}/").status_code, 404)

    def test_counter_counts_only_confirmed_financial(self):
        confirmed(self.a, 35_000)
        Contribution.objects.create(campaign=self.a, amount=50_000, first_name="P")  # pending
        Contribution.objects.create(campaign=self.a, amount=90_000, kind="material", material_description="x",
                                    status=Contribution.Status.CONFIRMED)
        d = self.api.get(f"/api/v1/campaigns/{self.a.slug}/").json()
        self.assertEqual(d["collected_amount"], 35_000)
        self.assertEqual(d["contributions_count"], 1)
        self.assertEqual(d["progress_percent"], 35.0)  # exemple du cahier des charges

    def test_campaigns_are_financially_separated(self):
        confirmed(self.a, 40_000)
        d = self.api.get(f"/api/v1/campaigns/{self.b.slug}/").json()
        self.assertEqual(d["collected_amount"], 0)

    def test_milestones_unlock_by_threshold_only(self):
        confirmed(self.a, 59_999)
        refresh_milestones(self.a)
        statuses = list(self.a.milestones.values_list("status", flat=True))
        self.assertEqual(statuses, ["unlocked", "locked", "locked"])
        d = self.api.get(f"/api/v1/campaigns/{self.a.slug}/").json()
        self.assertEqual(d["next_milestone"]["remaining_amount"], 1)

    def test_public_detail_exposes_no_donor_data(self):
        confirmed(self.a, 1000, email="secret@example.com", last_name="Secret")
        body = self.api.get(f"/api/v1/campaigns/{self.a.slug}/").content.decode()
        self.assertNotIn("secret@example.com", body)
        self.assertNotIn("Secret", body)

    def test_public_stats(self):
        confirmed(self.a, 1000, email="x@x.ci")
        confirmed(self.b, 2000, email="x@x.ci")
        d = self.api.get("/api/v1/stats/").json()
        self.assertEqual(d["total_collected"], 3000)
        self.assertEqual(d["contributors_count"], 1)


class MilestoneStatusTests(TestCase):
    def test_financial_unlock_distinct_from_realisation(self):
        c = make_campaign()
        confirmed(c, 100_000)
        refresh_milestones(c)
        self.assertFalse(c.milestones.filter(status=Milestone.Status.DONE).exists())
