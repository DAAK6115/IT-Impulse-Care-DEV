from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, parsers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsContentAdmin
from apps.audit.services import log_action

from .models import Campaign, Milestone, NewsImage, NewsPost
from .serializers import (
    AdminCampaignSerializer, AdminMilestoneSerializer, AdminNewsPostSerializer,
    CampaignDetailSerializer, CampaignListSerializer, MilestoneSerializer,
    MilestoneStatusSerializer, NewsImageSerializer, NewsPostSerializer,
)
from .services import refresh_milestones, with_stats

PUBLIC_STATUSES = [Campaign.Status.PUBLISHED, Campaign.Status.CLOSED]


@extend_schema(tags=["Campagnes (public)"])
class CampaignViewSet(viewsets.ReadOnlyModelViewSet):
    """Campagnes publiques. Les montants n'incluent que les contributions validées."""

    lookup_field = "slug"
    filterset_fields = ["category", "location", "status", "is_featured"]
    search_fields = ["title", "location", "summary"]

    def get_queryset(self):
        return with_stats(Campaign.objects.filter(status__in=PUBLIC_STATUSES)).prefetch_related("milestones")

    def get_serializer_class(self):
        return CampaignDetailSerializer if self.action == "retrieve" else CampaignListSerializer

    @action(detail=True)
    def milestones(self, request, slug=None):
        campaign = self.get_object()
        return Response(MilestoneSerializer(campaign.milestones.all(), many=True, context={"request": request}).data)


@extend_schema(tags=["Journal des réalisations (public)"])
class NewsPostViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NewsPostSerializer
    filterset_fields = ["campaign", "kind", "milestone"]
    search_fields = ["title", "body"]

    def get_queryset(self):
        qs = NewsPost.objects.filter(is_published=True).select_related("campaign").prefetch_related("images")
        slug = self.request.query_params.get("campaign_slug")
        if slug:
            qs = qs.filter(campaign__slug=slug)
        return qs


# ---------------------------------------------------------------- Admin
@extend_schema(tags=["Admin - Campagnes"])
class AdminCampaignViewSet(viewsets.ModelViewSet):
    serializer_class = AdminCampaignSerializer
    permission_classes = [IsContentAdmin]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]
    filterset_fields = ["status", "category"]
    search_fields = ["title", "location"]

    def get_queryset(self):
        return with_stats(Campaign.objects.all())

    def perform_create(self, serializer):
        obj = serializer.save()
        log_action(self.request.user, "campaign.create", obj, request=self.request)

    def perform_update(self, serializer):
        obj = serializer.save()
        refresh_milestones(obj)
        log_action(self.request.user, "campaign.update", obj, {"fields": list(serializer.validated_data)}, request=self.request)

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.contributions.exists():
            return Response(
                {"detail": "Cette campagne a des contributions : clôturez-la au lieu de la supprimer."},
                status=status.HTTP_409_CONFLICT,
            )
        log_action(request.user, "campaign.delete", obj, request=request)
        return super().destroy(request, *args, **kwargs)


@extend_schema(tags=["Admin - Paliers"])
class AdminMilestoneViewSet(viewsets.ModelViewSet):
    serializer_class = AdminMilestoneSerializer
    permission_classes = [IsContentAdmin]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]
    filterset_fields = ["campaign", "status"]
    queryset = Milestone.objects.select_related("campaign")

    def perform_create(self, serializer):
        obj = serializer.save()
        refresh_milestones(obj.campaign)
        log_action(self.request.user, "milestone.create", obj, request=self.request)

    def perform_update(self, serializer):
        obj = serializer.save()
        refresh_milestones(obj.campaign)
        log_action(self.request.user, "milestone.update", obj, request=self.request)

    def perform_destroy(self, instance):
        log_action(self.request.user, "milestone.delete", instance, request=self.request)
        instance.delete()

    @extend_schema(request=MilestoneStatusSerializer, responses=AdminMilestoneSerializer)
    @action(detail=True, methods=["post"], url_path="set-status")
    def set_status(self, request, pk=None):
        """Changer le statut (ex. débloqué → en cours de réalisation → réalisé)."""
        m = self.get_object()
        ser = MilestoneStatusSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        old = m.status
        m.set_status(ser.validated_data["status"])
        m.save()
        log_action(request.user, "milestone.status", m, {"from": old, "to": m.status}, request=request)
        return Response(AdminMilestoneSerializer(m, context={"request": request}).data)


@extend_schema(tags=["Admin - Journal des réalisations"])
class AdminNewsPostViewSet(viewsets.ModelViewSet):
    serializer_class = AdminNewsPostSerializer
    permission_classes = [IsContentAdmin]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]
    filterset_fields = ["campaign", "kind", "is_published"]
    queryset = NewsPost.objects.prefetch_related("images")

    def _save(self, serializer, action_name):
        obj = serializer.save()
        if obj.is_published and not obj.published_at:
            obj.published_at = timezone.now()
            obj.save(update_fields=["published_at"])
        log_action(self.request.user, action_name, obj, request=self.request)

    def perform_create(self, serializer):
        self._save(serializer, "post.create")

    def perform_update(self, serializer):
        self._save(serializer, "post.update")

    @extend_schema(
        request={"multipart/form-data": {"type": "object", "properties": {
            "image": {"type": "string", "format": "binary"}, "caption": {"type": "string"}}}},
        responses=NewsImageSerializer,
    )
    @action(detail=True, methods=["post"], url_path="images", parser_classes=[parsers.MultiPartParser])
    def add_image(self, request, pk=None):
        post = self.get_object()
        ser = NewsImageSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save(post=post)
        return Response(ser.data, status=status.HTTP_201_CREATED)
