from django.conf import settings
from rest_framework import serializers

from apps.accounts.utils import normalize_phone
from apps.campaigns.models import Campaign, Milestone

from .models import Contribution, Nomination, Reallocation

MIN_AMOUNT = int(getattr(settings, "CONTRIBUTION_MIN_AMOUNT", 100))
MAX_AMOUNT = int(getattr(settings, "CONTRIBUTION_MAX_AMOUNT", 50_000_000))


class CampaignRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Campaign
        fields = ["id", "slug", "title", "location"]


class PaymentInfoSerializer(serializers.Serializer):
    provider = serializers.CharField()
    checkout_url = serializers.URLField()
    payment_id = serializers.UUIDField()


class ContributionCreateSerializer(serializers.ModelSerializer):
    campaign = serializers.SlugRelatedField(slug_field="slug", queryset=Campaign.objects.all(),
                                            help_text="Slug de la campagne choisie")

    class Meta:
        model = Contribution
        fields = [
            "campaign", "donor_type", "first_name", "last_name", "organization_name", "email", "phone",
            "public_name_consent", "whatsapp_opt_in", "message", "kind", "amount", "material_description",
            "payment_method",
        ]
        extra_kwargs = {"payment_method": {"required": False, "help_text": "Préférence indicative (le moyen réel est confirmé par le prestataire)"}}

    def validate_phone(self, v):
        return normalize_phone(v) if v else v

    def validate(self, a):
        campaign = a["campaign"]
        if not campaign.is_open:
            raise serializers.ValidationError({"campaign": "Cette campagne n'accepte pas de contributions."})
        donor_type = a.get("donor_type", Contribution.DonorType.INDIVIDUAL)
        if donor_type in (Contribution.DonorType.BUSINESS, Contribution.DonorType.ASSOCIATION) and not a.get("organization_name"):
            raise serializers.ValidationError({"organization_name": "Nom de l'entreprise / association requis."})
        if donor_type == Contribution.DonorType.INDIVIDUAL and not a.get("first_name"):
            raise serializers.ValidationError({"first_name": "Prénom requis (ou choisissez « Anonyme »)."})
        kind = a.get("kind", Contribution.Kind.FINANCIAL)
        if kind == Contribution.Kind.FINANCIAL:
            amt = a.get("amount") or 0
            if amt < MIN_AMOUNT or amt > MAX_AMOUNT:
                raise serializers.ValidationError({"amount": f"Montant entre {MIN_AMOUNT} et {MAX_AMOUNT} FCFA."})
            pm = a.get("payment_method")
            if pm in (Contribution.Method.CASH, Contribution.Method.IN_KIND):
                raise serializers.ValidationError({"payment_method": "Moyen non disponible en ligne."})
        else:
            if not a.get("material_description"):
                raise serializers.ValidationError({"material_description": "Décrivez le don matériel / service."})
            if not (a.get("email") or a.get("phone")):
                raise serializers.ValidationError({"phone": "Un contact est requis pour organiser la remise du don."})
            a["payment_method"] = Contribution.Method.IN_KIND
        return a


class ContributionCreatedSerializer(serializers.Serializer):
    reference = serializers.CharField()
    access_token = serializers.CharField(help_text="À conserver côté frontend : donne accès au statut et à la carte de remerciement")
    status = serializers.CharField()
    kind = serializers.CharField()
    amount = serializers.IntegerField()
    campaign = CampaignRefSerializer()
    payment = PaymentInfoSerializer(allow_null=True)
    next_step = serializers.CharField()


class UnlockedMilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Milestone
        fields = ["id", "title", "threshold_amount", "unlocked_at"]


class ContributionStatusSerializer(serializers.Serializer):
    reference = serializers.CharField()
    status = serializers.CharField()
    status_label = serializers.CharField()
    kind = serializers.CharField()
    amount = serializers.IntegerField()
    display_name = serializers.CharField(help_text="Nom affichable sur la carte (« Aminata K. ») ou vide")
    confirmed_at = serializers.DateTimeField(allow_null=True)
    campaign = CampaignRefSerializer()
    campaign_collected_amount = serializers.IntegerField()
    campaign_progress_percent = serializers.FloatField()
    unlocked_milestones = UnlockedMilestoneSerializer(many=True, help_text="Paliers débloqués grâce à ce don (pour l'animation)")
    checkout_url = serializers.URLField(allow_null=True, help_text="Lien de paiement si encore en attente")


class MyContributionSerializer(serializers.ModelSerializer):
    campaign = CampaignRefSerializer(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    payment_method_label = serializers.CharField(source="get_payment_method_display", read_only=True)

    class Meta:
        model = Contribution
        fields = ["reference", "created_at", "confirmed_at", "amount", "kind", "material_description", "campaign",
                  "status", "status_label", "payment_method", "payment_method_label", "channel"]


class CampaignTotalSerializer(serializers.Serializer):
    campaign = CampaignRefSerializer()
    total_amount = serializers.IntegerField()
    contributions_count = serializers.IntegerField()


class MySummarySerializer(serializers.Serializer):
    total_amount = serializers.IntegerField(help_text="Cumul des dons financiers confirmés")
    contributions_count = serializers.IntegerField()
    pending_count = serializers.IntegerField()
    by_campaign = CampaignTotalSerializer(many=True)
    certificate_available = serializers.BooleanField()


# ---------------------------------------------------------------- Admin
class AdminContributionSerializer(serializers.ModelSerializer):
    campaign_title = serializers.CharField(source="campaign.title", read_only=True)
    donor_name = serializers.CharField(read_only=True)
    recorded_by_email = serializers.EmailField(source="recorded_by.email", read_only=True, default=None)
    verified_by_email = serializers.EmailField(source="verified_by.email", read_only=True, default=None)
    payments = serializers.SerializerMethodField()

    class Meta:
        model = Contribution
        fields = [
            "id", "reference", "campaign", "campaign_title", "user", "donor_type", "donor_name", "first_name",
            "last_name", "organization_name", "email", "phone", "public_name_consent", "whatsapp_opt_in",
            "message", "kind", "amount", "material_description", "channel", "payment_method", "status",
            "received_at", "proof_reference", "proof_file", "recorded_by", "recorded_by_email", "verified_by",
            "verified_by_email", "verification_note", "confirmed_at", "created_at", "updated_at", "payments",
        ]
        read_only_fields = ["reference", "user", "channel", "status", "recorded_by", "verified_by",
                            "verification_note", "confirmed_at", "created_at", "updated_at", "campaign"]

    def get_payments(self, obj) -> list:
        from apps.payments.serializers import PaymentSerializer
        return PaymentSerializer(obj.payments.all(), many=True).data


class PhysicalContributionSerializer(serializers.ModelSerializer):
    """Enregistrement manuel d'un don remis à un membre de l'équipe."""

    campaign = serializers.PrimaryKeyRelatedField(queryset=Campaign.objects.all())

    class Meta:
        model = Contribution
        fields = ["campaign", "donor_type", "first_name", "last_name", "organization_name", "email", "phone",
                  "public_name_consent", "kind", "amount", "material_description", "payment_method",
                  "received_at", "proof_reference", "proof_file", "message"]
        extra_kwargs = {"received_at": {"required": True}}

    def get_validators(self):
        return []  # contrôle d'unicité du justificatif fait dans validate() avec un message clair

    def validate_phone(self, v):
        return normalize_phone(v) if v else v

    def validate(self, a):
        ref = a.get("proof_reference")
        if ref and Contribution.objects.filter(proof_reference=ref, payment_method=a.get("payment_method", Contribution.Method.ONLINE_UNKNOWN)).exists():
            raise serializers.ValidationError({"proof_reference": "Ce justificatif est déjà enregistré (doublon)."})
        kind = a.get("kind", Contribution.Kind.FINANCIAL)
        if kind == Contribution.Kind.FINANCIAL and not a.get("amount"):
            raise serializers.ValidationError({"amount": "Montant requis."})
        if kind == Contribution.Kind.MATERIAL and not a.get("material_description"):
            raise serializers.ValidationError({"material_description": "Description requise."})
        if not a.get("proof_reference") and not a.get("proof_file"):
            raise serializers.ValidationError({"proof_reference": "Référence ou justificatif requis."})
        if not a.get("first_name") and not a.get("organization_name"):
            a["donor_type"] = Contribution.DonorType.ANONYMOUS
        return a


class VerifySerializer(serializers.Serializer):
    note = serializers.CharField(max_length=500, help_text="Justification de la vérification (obligatoire)")


class ReallocateSerializer(serializers.Serializer):
    to_campaign = serializers.PrimaryKeyRelatedField(queryset=Campaign.objects.all())
    reason = serializers.CharField(min_length=10)


class ReallocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reallocation
        fields = ["id", "contribution", "from_campaign", "to_campaign", "reason", "authorized_by",
                  "contributor_notified", "created_at"]


class NominationSerializer(serializers.ModelSerializer):
    campaign = serializers.SlugRelatedField(slug_field="slug", queryset=Campaign.objects.all(), required=False, allow_null=True)
    contribution_reference = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = Nomination
        fields = ["id", "campaign", "nominator_name", "nominee_name", "nominee_email", "nominee_phone",
                  "message", "contribution_reference", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate(self, a):
        if not a.get("nominee_email") and not a.get("nominee_phone"):
            raise serializers.ValidationError("E-mail ou téléphone du proche requis.")
        ref = a.pop("contribution_reference", "")
        if ref:
            a["contribution"] = Contribution.objects.filter(reference=ref).first()
        return a


class ContributorRowSerializer(serializers.Serializer):
    key = serializers.CharField()
    user_id = serializers.IntegerField(allow_null=True)
    name = serializers.CharField()
    email = serializers.CharField()
    phone = serializers.CharField()
    total_confirmed = serializers.IntegerField()
    contributions_count = serializers.IntegerField()
    campaigns = serializers.ListField(child=serializers.CharField())
    certificates = serializers.ListField(child=serializers.CharField())
    notifications_sent = serializers.IntegerField()
    last_contribution_at = serializers.DateTimeField()
