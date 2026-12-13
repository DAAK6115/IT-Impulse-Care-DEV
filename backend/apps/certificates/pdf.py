"""Génération PDF (ReportLab, gratuit). Utilise le logo officiel sans modification (mise à l'échelle uniquement)."""
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

LOGO = Path(settings.BASE_DIR) / "static" / "branding" / "logo-ouicare.png"
C = settings.ORGANISATION["colors"]
GREEN, VIOLET, CREAM, APRICOT, TEXT = (HexColor(C[k]) for k in ("primary", "secondary", "background", "accent", "text"))
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def fr_date(d):
    d = timezone.localtime(d) if hasattr(d, "tzinfo") and d.tzinfo else d
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def fcfa(n):
    return f"{n:,}".replace(",", " ") + " FCFA"


_LOGO_CACHE = {}


def _logo_reader():
    """Logo officiel, réduit en mémoire (mêmes proportions, aucun changement graphique) pour alléger les PDF."""
    if "img" not in _LOGO_CACHE:
        from PIL import Image

        im = Image.open(LOGO)
        im.thumbnail((900, 900))
        out = BytesIO()
        im.save(out, format="PNG", optimize=True)
        out.seek(0)
        _LOGO_CACHE["img"] = ImageReader(out)
    return _LOGO_CACHE["img"]


def _logo(c, x, y, width):
    if LOGO.exists():
        img = _logo_reader()
        iw, ih = img.getSize()
        c.drawImage(img, x, y, width=width, height=width * ih / iw, mask="auto")


def _wrap(c, text, x, y, max_width, font, size, leading, center=False):
    words, line = text.split(), ""
    lines = []
    for w in words:
        test = f"{line} {w}".strip()
        if c.stringWidth(test, font, size) <= max_width:
            line = test
        else:
            lines.append(line)
            line = w
    if line:
        lines.append(line)
    c.setFont(font, size)
    for ln in lines:
        (c.drawCentredString if center else c.drawString)(x, y, ln)
        y -= leading
    return y


def certificate_pdf(cert) -> bytes:
    buf = BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setTitle(f"Attestation {cert.reference}")
    c.setFillColor(CREAM)
    c.rect(0, 0, w, h, stroke=0, fill=1)
    c.setStrokeColor(GREEN)
    c.setLineWidth(4)
    c.roundRect(20, 20, w - 40, h - 40, 18, stroke=1, fill=0)
    c.setStrokeColor(VIOLET)
    c.setLineWidth(1)
    c.roundRect(30, 30, w - 60, h - 60, 14, stroke=1, fill=0)

    c.setFillColor(white)
    c.roundRect(w / 2 - 120, h - 140, 240, 90, 10, stroke=0, fill=1)
    _logo(c, w / 2 - 110, h - 132, 220)

    c.setFillColor(GREEN)
    c.setFont("Helvetica-Bold", 24)
    c.drawCentredString(w / 2, h - 180, "ATTESTATION DE RECONNAISSANCE")
    c.setFillColor(VIOLET)
    c.setFont("Helvetica", 15)
    c.drawCentredString(w / 2, h - 202, "pour contribution solidaire")

    c.setFillColor(TEXT)
    c.setFont("Helvetica", 13)
    c.drawCentredString(w / 2, h - 245, "Impulxe et l'équipe OuiCare remercient chaleureusement")
    c.setFillColor(GREEN)
    c.setFont("Helvetica-Bold", 26)
    c.drawCentredString(w / 2, h - 285, cert.holder_name)

    c.setFillColor(TEXT)
    names = ", ".join(cert.campaigns) if cert.campaigns else settings.ORGANISATION["initiative"]
    text = (f"pour sa participation à l'initiative {settings.ORGANISATION['initiative']} ({names}). "
            "Votre geste contribue concrètement à offrir des moments de joie et de meilleures conditions "
            "aux enfants et aux communautés bénéficiaires. Merci pour votre générosité.")
    _wrap(c, text, w / 2, h - 320, w - 200, "Helvetica", 13, 19, center=True)

    c.setFillColor(APRICOT)
    c.setFont("Helvetica-Oblique", 14)
    c.drawCentredString(w / 2, 120, settings.ORGANISATION["slogan"])

    c.setFillColor(TEXT)
    c.setFont("Helvetica", 10)
    c.drawString(60, 75, f"Date d'émission : {fr_date(cert.issued_at)}")
    c.drawString(60, 60, f"Référence : {cert.reference}")
    c.drawRightString(w - 60, 90, "Pour Impulxe,")
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(w - 60, 75, "Le comité d'organisation Impulxe Care")
    c.setFont("Helvetica", 9)
    c.drawRightString(w - 60, 60, "Document validé électroniquement – vérifiable via sa référence")
    c.showPage()
    c.save()
    return buf.getvalue()


def thank_you_card_pdf(contribution, show_name=True) -> bytes:
    """Carte de remerciement (maquette « Don reçu ») au format carré."""
    buf = BytesIO()
    size = 540
    c = canvas.Canvas(buf, pagesize=(size, size))
    c.setTitle(f"Merci – {contribution.reference}")
    c.setFillColor(CREAM)
    c.rect(0, 0, size, size, stroke=0, fill=1)
    c.setFillColor(white)
    c.roundRect(150, size - 115, 240, 85, 10, stroke=0, fill=1)
    _logo(c, 160, size - 108, 220)

    c.setFillColor(GREEN)
    c.setFont("Helvetica-Bold", 44)
    c.drawCentredString(size / 2, size - 190, "Merci")
    name = contribution.short_name if show_name and not contribution.is_anonymous else ""
    name = name or "Un donateur anonyme"
    c.setFillColor(VIOLET)
    c.setFont("Helvetica-Bold", 24)
    c.drawCentredString(size / 2, size - 240, name)
    c.setFillColor(TEXT)
    if contribution.kind == contribution.Kind.FINANCIAL:
        text = f"a offert {fcfa(contribution.amount)} pour soutenir les initiatives solidaires en Côte d'Ivoire."
    else:
        text = "a offert un don matériel pour soutenir les initiatives solidaires en Côte d'Ivoire."
    y = _wrap(c, text, size / 2, size - 285, size - 120, "Helvetica", 15, 21, center=True)
    c.setFont("Helvetica", 12)
    c.drawCentredString(size / 2, y - 10, f"Campagne : {contribution.campaign.title}")
    c.setFillColor(APRICOT)
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(size / 2, 90, settings.ORGANISATION["slogan"])
    c.setFillColor(TEXT)
    c.setFont("Helvetica", 11)
    c.drawCentredString(size / 2, 55, fr_date(contribution.confirmed_at or contribution.created_at))
    c.setFont("Helvetica", 8)
    c.drawCentredString(size / 2, 30, f"Réf. {contribution.reference}")
    c.showPage()
    c.save()
    return buf.getvalue()
