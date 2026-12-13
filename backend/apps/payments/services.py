import logging
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.contributions.models import Contribution
from apps.contributions.services import confirm_contribution, mark_failed

from .models import Payment, WebhookEvent
from .providers import ProviderError, get_provider
from .providers.base import CANCELLED, EXPIRED, FAILED, SUCCEEDED
from .providers.saspay import network_to_method

logger = logging.getLogger("apps.payments")


def start_payment(contribution: Contribution, provider_name=None) -> Payment:
    provider = get_provider(provider_name)
    payment = Payment.objects.create(contribution=contribution, provider=provider.name, amount=contribution.amount)
    try:
        result = provider.create_checkout(payment, contribution)
    except ProviderError as exc:
        payment.status = Payment.Status.FAILED
        payment.raw = {"error": str(exc)}
        payment.save(update_fields=["status", "raw", "updated_at"])
        raise
    payment.provider_session_id = result.session_id
    payment.checkout_url = result.checkout_url
    payment.raw = result.raw
    payment.save(update_fields=["provider_session_id", "checkout_url", "raw", "updated_at"])
    return payment


def sync_payment(payment: Payment) -> Payment:
    """Interroge le prestataire et applique le résultat à la contribution (idempotent)."""
    if payment.status != Payment.Status.PENDING:
        return payment
    provider = get_provider(payment.provider)
    result = provider.fetch_status(payment)
    return apply_status(payment, result)


def apply_status(payment: Payment, result) -> Payment:
    contribution = payment.contribution
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status != Payment.Status.PENDING:
            return payment
        payment.last_checked_at = timezone.now()
        if result.transaction_id and not payment.provider_transaction_id:
            payment.provider_transaction_id = result.transaction_id
        if result.network:
            payment.network = result.network
        if payment.provider != "mock":
            payment.raw = {**payment.raw, "last_status": result.raw}

        if result.status == SUCCEEDED:
            if result.amount is not None and result.amount < payment.amount:
                # Montant payé inférieur au montant attendu : on ne confirme pas, contrôle manuel
                payment.raw = {**payment.raw, "anomaly": f"montant reçu {result.amount} < attendu {payment.amount}"}
                payment.save()
                logger.warning("Paiement %s : montant incohérent", payment.pk)
                return payment
            payment.status = Payment.Status.SUCCEEDED
        elif result.status in (FAILED, EXPIRED, CANCELLED):
            payment.status = result.status
        try:
            payment.save()
        except IntegrityError:
            logger.error("Transaction %s déjà associée à un autre paiement", result.transaction_id)
            raise

    if payment.status == Payment.Status.SUCCEEDED:
        method = network_to_method(payment.network) or (
            contribution.payment_method if contribution.payment_method != Contribution.Method.ONLINE_UNKNOWN else None
        )
        confirm_contribution(contribution, note=f"Confirmé par {payment.provider}", method=method)
    elif payment.status in (Payment.Status.FAILED, Payment.Status.EXPIRED, Payment.Status.CANCELLED):
        still_open = contribution.payments.filter(status__in=[Payment.Status.PENDING, Payment.Status.SUCCEEDED]).exists()
        if not still_open:
            mark_failed(contribution, note=f"Paiement {payment.get_status_display().lower()}")
    return payment


def handle_webhook(provider_name, request):
    """Traite un webhook. Renvoie (http_status, message)."""
    provider = get_provider(provider_name)
    result = provider.parse_webhook(request)
    headers = {k: v for k, v in request.headers.items() if k.lower().startswith("x-webhook")}
    if not result.valid:
        WebhookEvent.objects.create(provider=provider_name, signature_valid=False, headers=headers,
                                    payload=result.payload, error=result.error)
        return 400, result.error

    try:
        with transaction.atomic():
            event = WebhookEvent.objects.create(provider=provider_name, event=result.event,
                                                dedupe_key=result.dedupe_key, signature_valid=True,
                                                headers=headers, payload=result.payload)
    except IntegrityError:
        return 200, "déjà traité"

    if not result.event.startswith("transaction."):
        event.processed = True
        event.save(update_fields=["processed"])
        return 200, "ignoré"

    try:
        payments = _find_payments(provider, result)
        for p in payments:
            sync_payment(p)  # on revérifie toujours auprès du prestataire
        event.processed = True
        event.error = "" if payments else "aucun paiement correspondant"
    except ProviderError as exc:
        event.error = str(exc)
        event.dedupe_key = None  # libère la clé pour que la nouvelle tentative de SasPay soit traitée
        event.save(update_fields=["processed", "error", "dedupe_key"])
        return 502, "erreur prestataire"  # SasPay réessaiera
    event.save(update_fields=["processed", "error"])
    return 200, "ok"


def _find_payments(provider, result):
    pending = Payment.objects.filter(provider=provider.name, status=Payment.Status.PENDING)
    if result.transaction_id:
        found = list(pending.filter(provider_transaction_id=result.transaction_id))
        if found:
            return found
        # La transaction n'est pas encore connue : chercher la référence OC-… côté prestataire
        hint = result.reference_hint
        if not hint and hasattr(provider, "verify_transaction"):
            from .providers.saspay import REF_RE
            try:
                tx = provider.verify_transaction(result.transaction_id)
                m = REF_RE.search(f"{tx.get('description', '')} {tx.get('reference', '')} {tx.get('metadata', '')}")
                hint = m.group(0) if m else None
            except ProviderError:
                hint = None
        if hint:
            found = list(pending.filter(contribution__reference=hint))
            if found:
                return found
    # Repli : revérifier les paiements en attente récents (48 h, 50 max)
    return list(pending.filter(created_at__gte=timezone.now() - timedelta(hours=48))[:50])


def expire_stale_payments(hours=24):
    """À lancer périodiquement (commande `sync_payments`)."""
    count = 0
    for p in Payment.objects.filter(status=Payment.Status.PENDING,
                                    created_at__lt=timezone.now() - timedelta(minutes=5))[:200]:
        try:
            before = p.status
            p = sync_payment(p)
            if p.status == Payment.Status.PENDING and p.created_at < timezone.now() - timedelta(hours=hours):
                from .providers.base import StatusResult
                apply_status(p, StatusResult(status=EXPIRED))
            count += before != p.status
        except ProviderError as exc:
            logger.warning("Synchronisation %s impossible : %s", p.pk, exc)
    return count
