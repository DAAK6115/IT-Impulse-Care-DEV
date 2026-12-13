from django.db.models import Sum

from apps.contributions.models import Contribution

from .models import Certificate


def confirmed_contributions(user):
    return Contribution.objects.filter(user=user, status=Contribution.Status.CONFIRMED)


def get_or_issue_certificate(user):
    """Renvoie l'attestation du contributeur (créée ou mise à jour). None si aucune contribution validée."""
    qs = confirmed_contributions(user)
    if not qs.exists():
        return None
    total = qs.filter(kind=Contribution.Kind.FINANCIAL).aggregate(t=Sum("amount"))["t"] or 0
    campaigns = sorted(set(qs.values_list("campaign__title", flat=True)))
    holder = user.full_name or qs.exclude(first_name="").values_list("first_name", flat=True).first() or (user.email or user.phone)
    cert = Certificate.objects.filter(user=user, revoked=False).first()
    if cert is None:
        cert = Certificate.objects.create(user=user, holder_name=holder, total_amount=total, campaigns=campaigns)
    elif (cert.total_amount, cert.campaigns, cert.holder_name) != (total, campaigns, holder):
        cert.total_amount, cert.campaigns, cert.holder_name = total, campaigns, holder
        cert.save(update_fields=["total_amount", "campaigns", "holder_name"])
    return cert
