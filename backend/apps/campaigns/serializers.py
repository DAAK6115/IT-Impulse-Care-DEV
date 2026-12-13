from rest_framework import serializers

from .models import Campaign, Milestone, NewsImage, NewsPost
from .services import collected_amount, next_milestone, progress_percent


class MilestoneSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Milestone
        fields = [
            "id", "title", "description", "threshold_amount", "image", "status", "status_label",
            "unlocked_at", "started_at", "completed_at",
        ]


class NewsImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = NewsImage
        fields = ["id", "image", "caption", "order"]


class NewsPostSerializer(serializers.ModelSerializer):
    images = NewsImageSerializer(many=True, read_only=True)
    campaign_slug = serializers.CharField(source="campaign.slug", read_only=True, default=None)
    campaign_title = serializers.CharField(source="campaign.title", read_only=True, default=None)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = NewsPost
        fields = [
            "id", "campaign", "campaign_slug", "campaign_title", "milestone", "kind", "kind_label",
            "title", "body", "cover_image", "images", "published_at",
        ]


class CampaignStatsMixin(serializers.Serializer):
    collected_amount = serializers.SerializerMethodField()
    contributions_count = serializers.SerializerMethodField()
    progress_percent = serializers.SerializerMethodField()

    def _collected(self, obj):
        val = getattr(obj, "collected_amount", None)
        return val if val is not None else collected_amount(obj)

    def get_collected_amount(self, obj) -> int:
        return self._collected(obj)

    def get_contributions_count(self, obj) -> int:
        val = getattr(obj, "contributions_count", None)
        if val is None:
            from apps.contributions.models import Contribution
            val = obj.contributions.filter(status=Contribution.Status.CONFIRMED, kind=Contribution.Kind.FINANCIAL).count()
        return val

    def get_progress_percent(self, obj) -> float:
        return progress_percent(self._collected(obj), obj.goal_amount)


class CampaignListSerializer(CampaignStatsMixin, serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    is_open = serializers.BooleanField(read_only=True)

    class Meta:
        model = Campaign
        fields = [
            "id", "slug", "title", "location", "category", "category_label", "summary", "cover_image",
            "event_date", "goal_amount", "collected_amount", "contributions_count", "progress_percent",
            "beneficiaries_count", "is_open", "is_featured", "status",
        ]


class NextMilestoneSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    threshold_amount = serializers.IntegerField()
    remaining_amount = serializers.IntegerField()
    progress_percent = serializers.FloatField(help_text="Progression depuis le palier précédent")


class CampaignDetailSerializer(CampaignListSerializer):
    milestones = MilestoneSerializer(many=True, read_only=True)
    next_milestone = serializers.SerializerMethodField()
    latest_posts = serializers.SerializerMethodField()

    class Meta(CampaignListSerializer.Meta):
        fields = CampaignListSerializer.Meta.fields + [
            "description", "needs", "milestones", "next_milestone", "latest_posts",
        ]

    def get_next_milestone(self, obj) -> NextMilestoneSerializer:
        collected = self._collected(obj)
        nxt = next_milestone(obj, collected)
        if not nxt:
            return None
        prev = obj.milestones.filter(threshold_amount__lte=collected).order_by("-threshold_amount").first()
        base = prev.threshold_amount if prev else 0
        span = nxt.threshold_amount - base
        return {
            "id": nxt.id,
            "title": nxt.title,
            "threshold_amount": nxt.threshold_amount,
            "remaining_amount": nxt.threshold_amount - collected,
            "progress_percent": round((collected - base) * 100 / span, 1) if span else 0.0,
        }

    def get_latest_posts(self, obj) -> NewsPostSerializer(many=True):
        posts = obj.posts.filter(is_published=True).prefetch_related("images")[:3]
        return NewsPostSerializer(posts, many=True, context=self.context).data


# ---------------------------------------------------------------- Admin
class AdminCampaignSerializer(CampaignStatsMixin, serializers.ModelSerializer):
    class Meta:
        model = Campaign
        fields = [
            "id", "slug", "title", "location", "category", "summary", "description", "needs",
            "beneficiaries_count", "goal_amount", "event_date", "cover_image", "status",
            "accepts_contributions", "is_featured", "display_order", "created_at", "updated_at",
            "collected_amount", "contributions_count", "progress_percent",
        ]
        read_only_fields = ["created_at", "updated_at"]
        extra_kwargs = {"slug": {"required": False}}


class AdminMilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Milestone
        fields = [
            "id", "campaign", "title", "description", "threshold_amount", "image", "status",
            "unlocked_at", "started_at", "completed_at", "created_at",
        ]
        read_only_fields = ["unlocked_at", "started_at", "completed_at", "created_at"]


class MilestoneStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Milestone.Status.choices)


class AdminNewsPostSerializer(serializers.ModelSerializer):
    images = NewsImageSerializer(many=True, read_only=True)

    class Meta:
        model = NewsPost
        fields = [
            "id", "campaign", "milestone", "kind", "title", "body", "cover_image", "shows_minors",
            "minors_consent_confirmed", "is_published", "published_at", "images", "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        get = lambda k: attrs.get(k, getattr(self.instance, k, None))  # noqa: E731
        if get("is_published") and get("shows_minors") and not get("minors_consent_confirmed"):
            raise serializers.ValidationError(
                "Publication impossible : images d'enfants sans autorisations confirmées."
            )
        milestone, campaign = get("milestone"), get("campaign")
        if milestone and campaign and milestone.campaign_id != campaign.id:
            raise serializers.ValidationError("Le palier n'appartient pas à cette campagne.")
        return attrs
