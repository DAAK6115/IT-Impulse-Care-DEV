from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.campaigns.models import Campaign, Milestone
from apps.contributions.models import Contribution


def make_campaign(title="Noël", location="Sakassou", goal=100_000, thresholds=(30_000, 60_000, 100_000), **kw):
    c = Campaign.objects.create(title=title, location=location, goal_amount=goal,
                                status=kw.pop("status", Campaign.Status.PUBLISHED), **kw)
    for i, t in enumerate(thresholds):
        Milestone.objects.create(campaign=c, threshold_amount=t, title=f"Palier {i + 1}")
    return c


def make_admin(role=Role.SUPER_ADMIN, email=None):
    email = email or f"{role}@test.ci"
    u = User.objects.create_user(email=email, password="Passw0rd!x", role=role, is_staff=True)
    return u


def client_for(user=None):
    c = APIClient()
    if user:
        c.force_authenticate(user)
    return c


def confirmed(campaign, amount, **kw):
    kw.setdefault("first_name", "Test")
    return Contribution.objects.create(campaign=campaign, amount=amount, status=Contribution.Status.CONFIRMED, **kw)
