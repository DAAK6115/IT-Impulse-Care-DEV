import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.campaigns.models import Campaign

REF_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_reference(prefix="OC"):
    year = timezone.now().year
    return f"{prefix}-{year}-" + "".join(secrets.choice(REF_ALPHABET) for _ in range(8))


def generate_token():
    return secrets.token_urlsafe(24)


class Contribution(models.Model):
    """Une contribution à UNE campagne. Comptabilisée publiquement seulement si `confirmed`."""

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        CONFIRMED = "confirmed", "Confirmée"
        FAILED = "failed", "Échouée"
        CANCELLED = "cancelled", "Annulée"

    class Kind(models.TextChoices):
        FINANCIAL = "financial", "Don financier"
        MATERIAL = "material", "Don matériel / service"

    class DonorType(models.TextChoices):
        INDIVIDUAL = "individual", "Particulier"
        BUSINESS = "business", "Business"
        ASSOCIATION = "association", "Association"
        ANONYMOUS = "anonymous", "Anonyme"

    class Channel(models.TextChoices):
        ONLINE = "online", "En ligne"
        PHYSICAL = "physical", "Remis à l'équipe"

    class Method(models.TextChoices):
        ONLINE_UNKNOWN = "online", "Paiement en ligne (moyen à préciser)"
        ORANGE_MONEY = "orange_money", "Orange Money"
        MTN_MOMO = "mtn_momo", "MTN Mobile Money"
        MOOV_MONEY = "moov_money", "Moov Money"
        WAVE = "wave", "Wave"
        CARD = "card", "Carte bancaire"
        BANK_TRANSFER = "bank_transfer", "Virement bancaire"
        CASH = "cash", "Espèces"
        IN_KIND = "in_kind", "En nature"
        OTHER = "other", "Autre"

    reference = models.CharField(max_length=24, unique=True, default=generate_reference, editable=False)
    access_token = models.CharField(max_length=64, default=generate_token, editable=False)
    campaign = models.ForeignKey(Campaign, on_delete=models.PROTECT, related_name="contributions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="contributions")

    donor_type = models.CharField(max_length=20, choices=DonorType.choices, default=DonorType.INDIVIDUAL)
    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)
    organization_name = models.CharField("entreprise / association", max_length=200, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    public_name_consent = models.BooleanField("accepte que son nom soit publié", default=False)
    whatsapp_opt_in = models.BooleanField(default=False)
    message = models.CharField("mot du contributeur", max_length=500, blank=True)

    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.FINANCIAL)
    amount = models.PositiveBigIntegerField("montant (FCFA)", default=0,
                                            help_text="Pour un don matériel : valeur estimée (non comptée dans la collecte)")
    material_description = models.TextField(blank=True)

    channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.ONLINE)
    payment_method = models.CharField(max_length=20, choices=Method.choices, default=Method.ONLINE_UNKNOWN)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)

    # Dons physiques / vérification manuelle
    received_at = models.DateField("date de réception", null=True, blank=True)
    proof_reference = models.CharField("référence du justificatif", max_length=120, blank=True)
    proof_file = models.FileField(upload_to="proofs/", null=True, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    verification_note = models.CharField(max_length=500, blank=True)

    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "contribution"
        constraints = [
            models.UniqueConstraint(
                fields=["proof_reference", "payment_method"],
                condition=~models.Q(proof_reference=""),
                name="unique_proof_reference_per_method",
            ),
        ]

    def __str__(self):
        return f"{self.reference} – {self.amount} FCFA – {self.campaign.title}"

    @property
    def is_anonymous(self):
        return self.donor_type == self.DonorType.ANONYMOUS

    @property
    def donor_name(self):
        if self.organization_name and self.donor_type in (self.DonorType.BUSINESS, self.DonorType.ASSOCIATION):
            return self.organization_name
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def short_name(self):
        """« Aminata K. » — format de la carte de remerciement."""
        if self.organization_name and self.donor_type in (self.DonorType.BUSINESS, self.DonorType.ASSOCIATION):
            return self.organization_name
        if not self.first_name:
            return ""
        return f"{self.first_name} {self.last_name[:1] + '.' if self.last_name else ''}".strip()

    @property
    def public_display_name(self):
        if self.is_anonymous or not self.public_name_consent:
            return "Anonyme"
        return self.short_name or "Anonyme"


class Reallocation(models.Model):
    """Changement exceptionnel de campagne : autorisation super admin + information du contributeur."""

    contribution = models.ForeignKey(Contribution, on_delete=models.CASCADE, related_name="reallocations")
    from_campaign = models.ForeignKey(Campaign, on_delete=models.PROTECT, related_name="+")
    to_campaign = models.ForeignKey(Campaign, on_delete=models.PROTECT, related_name="+")
    reason = models.TextField()
    authorized_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    contributor_notified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Nomination(models.Model):
    """« Nominer un proche » : inviter quelqu'un à faire son geste."""

    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL, null=True, blank=True, related_name="nominations")
    contribution = models.ForeignKey(Contribution, on_delete=models.SET_NULL, null=True, blank=True, related_name="nominations")
    nominator_name = models.CharField(max_length=150)
    nominee_name = models.CharField(max_length=150)
    nominee_email = models.EmailField(blank=True)
    nominee_phone = models.CharField(max_length=20, blank=True)
    message = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
