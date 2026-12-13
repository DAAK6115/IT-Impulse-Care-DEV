"""Calculs de collecte et déblocage des paliers."""
from django.db import transaction
from django.db.models import Count, Q, Sum, Value
from django.db.models.functions import Coalesce

from .models import Campaign, Milestone


def confirmed_filter(prefix="contributions__"):
    from apps.contributions.models import Contribution

    return Q(**{f"{prefix}status": Contribution.Status.CONFIRMED, f"{prefix}kind": Contribution.Kind.FINANCIAL})


def with_stats(qs):
    """Annoter un queryset de campagnes avec montant collecté validé et nombre de contributions."""
    f = confirmed_filter()
    return qs.annotate(
        collected_amount=Coalesce(Sum("contributions__amount", filter=f), Value(0)),
        contributions_count=Count("contributions", filter=f),
    )


def collected_amount(campaign: Campaign) -> int:
    from apps.contributions.models import Contribution

    return (
        Contribution.objects.filter(
            campaign=campaign, status=Contribution.Status.CONFIRMED, kind=Contribution.Kind.FINANCIAL
        ).aggregate(t=Coalesce(Sum("amount"), Value(0)))["t"]
    )


def progress_percent(collected: int, goal: int) -> float:
    if not goal:
        return 0.0
    return round(min(collected * 100 / goal, 100), 1)


def next_milestone(campaign: Campaign, collected: int):
    return campaign.milestones.filter(threshold_amount__gt=collected).order_by("threshold_amount").first()


@transaction.atomic
def refresh_milestones(campaign: Campaign):
    """Débloque les paliers dont le seuil est atteint. Renvoie la liste des paliers nouvellement débloqués.

    Le déblocage financier ne vaut pas réalisation : les statuts « en cours » et « réalisé »
    sont changés manuellement par un administrateur.
    """
    total = collected_amount(campaign)
    newly = []
    for m in campaign.milestones.select_for_update().filter(status=Milestone.Status.LOCKED, threshold_amount__lte=total):
        m.set_status(Milestone.Status.UNLOCKED)
        m.save(update_fields=["status", "unlocked_at"])
        newly.append(m)
    return newly
