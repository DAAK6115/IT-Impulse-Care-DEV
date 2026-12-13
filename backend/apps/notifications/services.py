"""Envoi des notifications. E-mail via Django (SMTP configurable).

WhatsApp et SMS : aucun prestataire payant n'est branché sans validation. Les messages sont
journalisés avec le statut `skipped` ; brancher un fournisseur dans `_send_whatsapp` / `_send_sms`.
"""
import logging

from django.conf import settings
from django.core.mail import EmailMessage

from .models import Notification

logger = logging.getLogger("apps.notifications")


def _record(**kw):
    if kw.get("kind") == Notification.Kind.OTP:
        kw["body"] = "(code masqué)"
    return Notification.objects.create(**kw)


def send_email(to, subject, body, *, kind=Notification.Kind.OTHER, user=None, contribution=None, attachments=None,
               reply_to=None):
    try:
        msg = EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [to], reply_to=reply_to or None)
        for name, content, mime in attachments or []:
            msg.attach(name, content, mime)
        msg.send(fail_silently=False)
        status, error = Notification.Status.SENT, ""
    except Exception as exc:  # pragma: no cover - dépend du SMTP
        logger.exception("E-mail non envoyé à %s", to)
        status, error = Notification.Status.FAILED, str(exc)
    return _record(channel=Notification.Channel.EMAIL, kind=kind, recipient=to, subject=subject, body=body,
                   status=status, error=error, user=user, contribution=contribution)


def _send_whatsapp(to, body):
    if not settings.WHATSAPP_ENABLED:
        return Notification.Status.SKIPPED, "WhatsApp non configuré (WHATSAPP_ENABLED=False)"
    # Brancher ici le fournisseur retenu (ex. WhatsApp Cloud API) après validation.
    return Notification.Status.SKIPPED, "Fournisseur WhatsApp non implémenté"


def send_whatsapp(to, body, *, kind=Notification.Kind.OTHER, user=None, contribution=None):
    status, error = _send_whatsapp(to, body)
    return _record(channel=Notification.Channel.WHATSAPP, kind=kind, recipient=to, body=body,
                   status=status, error=error, user=user, contribution=contribution)


def send_otp(identifier, kind, code):
    text = (f"Votre code de vérification OuiCare : {code}\n"
            f"Il expire dans {settings.OTP_TTL_MINUTES} minutes. Ne le partagez avec personne.")
    if kind == "email":
        return send_email(identifier, "Votre code de connexion OuiCare", text, kind=Notification.Kind.OTP)
    # SMS : aucun fournisseur gratuit fiable -> affiché dans les logs en développement
    if settings.DEBUG:
        logger.info("[OTP SMS simulé] %s -> %s", identifier, code)
        print(f"[OTP SMS simulé] {identifier} -> {code}")
    return _record(channel=Notification.Channel.SMS, kind=Notification.Kind.OTP, recipient=identifier,
                   status=Notification.Status.SKIPPED, error="Fournisseur SMS non configuré")


def notify_team(subject, body, *, reply_to=None, contribution=None):
    """Alerte l'équipe OuiCare (CONTACT_EMAIL) : message de contact, proposition de don matériel…"""
    if not settings.CONTACT_EMAIL:
        return None
    return send_email(settings.CONTACT_EMAIL, subject, body, contribution=contribution,
                      reply_to=[reply_to] if reply_to else None)


def notify_thank_you(contribution):
    """Remerciement après chaque contribution confirmée (e-mail + WhatsApp si consentement)."""
    from apps.certificates.pdf import thank_you_card_pdf
    from apps.payments.providers.base import return_url

    c = contribution
    amount = f"{c.amount:,}".replace(",", " ")
    name = c.first_name or c.organization_name or ""
    if c.kind == c.Kind.FINANCIAL:
        what = f"Votre don de {amount} FCFA pour « {c.campaign.title} » a bien été reçu."
    else:
        what = f"Votre don matériel pour « {c.campaign.title} » a bien été reçu."
    body = (
        f"Bonjour {name},\n\n{what}\n"
        f"Référence : {c.reference}\n\n"
        "Merci pour votre geste ! Votre carte de remerciement est jointe à cet e-mail. "
        f"Vous pouvez aussi la retrouver ici : {return_url(c)}\n\n"
        f"Une question ? Écrivez-nous : {settings.CONTACT_EMAIL}\n\n"
        "Chaque geste compte.\nL'équipe Impulxe – OuiCare"
    ).replace("Bonjour ,", "Bonjour,")
    sent = []
    if c.email:
        pdf = thank_you_card_pdf(c, show_name=not c.is_anonymous)
        sent.append(send_email(c.email, "Merci pour votre geste – OuiCare", body, kind=Notification.Kind.THANK_YOU,
                               user=c.user, contribution=c,
                               attachments=[(f"carte-merci-{c.reference}.pdf", pdf, "application/pdf")]))
    if c.phone and c.whatsapp_opt_in:
        sent.append(send_whatsapp(c.phone, body, kind=Notification.Kind.THANK_YOU, user=c.user, contribution=c))
    return sent
