from rest_framework import serializers

from .models import ContactMessage, Partner, TeamMember, TimelineEvent


class TeamMemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeamMember
        fields = ["id", "name", "role", "photo", "bio", "display_order", "is_visible"]


class PartnerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Partner
        fields = ["id", "name", "description", "logo", "website", "location", "display_order", "is_visible"]


class TimelineEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = TimelineEvent
        fields = ["id", "date", "title", "description"]


class ContactMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ["id", "name", "email", "phone", "subject", "message", "handled", "created_at"]
        read_only_fields = ["id", "handled", "created_at"]

    def validate(self, a):
        if not a.get("email") and not a.get("phone"):
            raise serializers.ValidationError("E-mail ou téléphone requis pour vous répondre.")
        return a


class PublicStatsSerializer(serializers.Serializer):
    total_collected = serializers.IntegerField()
    total_goal = serializers.IntegerField()
    progress_percent = serializers.FloatField()
    contributors_count = serializers.IntegerField()
    contributions_count = serializers.IntegerField()
    nominations_count = serializers.IntegerField()
    campaigns_count = serializers.IntegerField()
    milestones_unlocked = serializers.IntegerField()


class SiteInfoSerializer(serializers.Serializer):
    name = serializers.CharField()
    platform = serializers.CharField()
    initiative = serializers.CharField()
    slogan = serializers.CharField()
    email = serializers.EmailField(help_text="Adresse de contact de l'équipe OuiCare")
    colors = serializers.DictField(child=serializers.CharField())
    logo_url = serializers.CharField()
    currency = serializers.CharField()
    min_amount = serializers.IntegerField()
    suggested_amounts = serializers.ListField(child=serializers.IntegerField())
    donor_types = serializers.ListField(child=serializers.DictField())
    categories = serializers.ListField(child=serializers.DictField())
    payment_provider = serializers.CharField()
