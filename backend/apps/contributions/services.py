import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit.services import log_action
from apps.campaigns.services import refresh_milestones

from .models import Contribution

logger = logging.getLogger("apps.contributions")


def confirm_contribution(contribution, actor=None, note="", request=None, method=None):
    """Confirme une contribution (idempotent). Met à jour les paliers et envoie le remerciement.

    Renvoie (contribution, changed: bool).
    """
    with transaction.atomic():
        c = Contribution.objects.select_for_update().get(pk=contribution.pk)
        if c.status == Contribution.Status.CONFIRMED:
            return c, False
        c.status = Contribution.Status.CONFIRMED
        c.confirmed_at = timezone.now()
        if method:
            c.payment_method = method
        if actor is not None and getattr(actor, "is_authenticated", False):
            c.verified_by = actor
        if note:
            c.verification_note = note
        c.save()
        unlocked = refresh_milestones(c.campaign) if c.kind == Contribution.Kind.FINANCIAL else []
        log_action(actor, "contribution.confirm", c, {"amount": c.amount, "note": note,
                                                      "unlocked_milestones": [m.id for m in unlocked]}, request=request)

    # Hors transaction : les notifications ne doivent pas annuler la confirmation
    from apps.notifications.services import notify_thank_you
    try:
        notify_thank_you(c)
    except Exception:  # pragma: no cover
        logger.exception("Échec de l'envoi du remerciement pour %s", c.reference)
    return c, True


def mark_failed(contribution, status=Contribution.Status.FAILED, actor=None, note="", request=None):
    with transaction.atomic():
        c = Contribution.objects.select_for_update().get(pk=contribution.pk)
        if c.status != Contribution.Status.PENDING:
            return c, False
        c.status = status
        if note:
            c.verification_note = note
        c.save(update_fields=["status", "verification_note", "updated_at"])
        log_action(actor, f"contribution.{status}", c, {"note": note}, request=request)
    return c, True


def attach_contributions_to_user(user):
    """Rattache au compte les contributions faites avant connexion avec le même e-mail / téléphone."""
    q = Q()
    if user.email:
        q |= Q(email__iexact=user.email)
    if user.phone:
        q |= Q(phone=user.phone)
    if not q:
        return 0
    return Contribution.objects.filter(q, user__isnull=True).update(user=user)
