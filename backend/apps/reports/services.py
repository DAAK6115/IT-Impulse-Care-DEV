from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.campaigns.models import Campaign, Milestone
from apps.campaigns.services import progress_percent
from apps.contributions.models import Contribution

from .models import Expense

LABELS = dict(Contribution.Method.choices)


def _contributor_key(c):
    return c["user_id"] and f"u{c['user_id']}" or (c["email"] or "").lower() or c["phone"] or f"r{c['reference']}"


def build_report(campaign_qs=None, date_from=None, date_to=None):
    campaigns = list(campaign_qs if campaign_qs is not None else Campaign.objects.all())
    ids = [c.id for c in campaigns]
    contribs = Contribution.objects.filter(campaign_id__in=ids)
    expenses = Expense.objects.filter(campaign_id__in=ids)
    if date_from:
        contribs = contribs.filter(created_at__date__gte=date_from)
        expenses = expenses.filter(spent_on__gte=date_from)
    if date_to:
        contribs = contribs.filter(created_at__date__lte=date_to)
        expenses = expenses.filter(spent_on__lte=date_to)

    def section(cqs, eqs, campaign_id, name, goal, mqs):
        confirmed_fin = cqs.filter(status=Contribution.Status.CONFIRMED, kind=Contribution.Kind.FINANCIAL)
        collected = confirmed_fin.aggregate(t=Sum("amount"))["t"] or 0
        spent = eqs.aggregate(t=Sum("amount"))["t"] or 0
        keys = {_contributor_key(c) for c in cqs.filter(status=Contribution.Status.CONFIRMED)
                .values("user_id", "email", "phone", "reference")}
        by_method = [
            {"payment_method": r["payment_method"], "label": LABELS.get(r["payment_method"], r["payment_method"]),
             "amount": r["amount"] or 0, "count": r["count"]}
            for r in confirmed_fin.values("payment_method").annotate(amount=Sum("amount"), count=Count("id")).order_by("-amount")
        ]
        counts = cqs.aggregate(
            confirmed=Count("id", filter=Q(status=Contribution.Status.CONFIRMED)),
            pending=Count("id", filter=Q(status=Contribution.Status.PENDING)),
            failed=Count("id", filter=Q(status__in=[Contribution.Status.FAILED, Contribution.Status.CANCELLED])),
            material=Count("id", filter=Q(kind=Contribution.Kind.MATERIAL, status=Contribution.Status.CONFIRMED)),
        )
        return {
            "campaign_id": campaign_id, "campaign": name, "goal_amount": goal, "collected_amount": collected,
            "progress_percent": progress_percent(collected, goal), "confirmed_count": counts["confirmed"],
            "pending_count": counts["pending"], "failed_count": counts["failed"], "contributors_count": len(keys),
            "material_donations_count": counts["material"], "expenses_amount": spent, "balance": collected - spent,
            "by_method": by_method,
            "milestones_unlocked": mqs.exclude(status=Milestone.Status.LOCKED).count(),
            "milestones_total": mqs.count(),
        }

    per = [section(contribs.filter(campaign=c), expenses.filter(campaign=c), c.id, c.title, c.goal_amount,
                   Milestone.objects.filter(campaign=c)) for c in campaigns]
    totals = section(contribs, expenses, 0, "Toutes campagnes", sum(c.goal_amount for c in campaigns),
                     Milestone.objects.filter(campaign_id__in=ids))
    return {"generated_at": timezone.now(), "totals": totals, "campaigns": per}
