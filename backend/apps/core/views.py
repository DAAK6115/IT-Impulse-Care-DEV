from django.conf import settings
from django.db.models import Sum
from django.templatetags.static import static
from drf_spectacular.utils import extend_schema
from rest_framework import generics, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsContentAdmin
from apps.campaigns.models import Campaign, Category, Milestone
from apps.campaigns.services import progress_percent
from apps.contributions.models import Contribution, Nomination
from apps.contributions.serializers import MIN_AMOUNT
from apps.reports.services import _contributor_key

from .models import ContactMessage, Partner, TeamMember, TimelineEvent
from .serializers import (
    ContactMessageSerializer, PartnerSerializer, PublicStatsSerializer, SiteInfoSerializer,
    TeamMemberSerializer, TimelineEventSerializer,
)

PUBLIC = [Campaign.Status.PUBLISHED, Campaign.Status.CLOSED]


@extend_schema(tags=["Site (public)"])
class HealthView(APIView):
    authentication_classes = []

    @extend_schema(responses={200: None})
    def get(self, request):
        return Response({"status": "ok"})


@extend_schema(tags=["Site (public)"])
class SiteInfoView(APIView):
    """Configuration utile au frontend : identité, couleurs, montants suggérés, listes de choix."""

    @extend_schema(responses=SiteInfoSerializer)
    def get(self, request):
        o = settings.ORGANISATION
        return Response({
            **{k: o[k] for k in ("name", "platform", "initiative", "slogan", "colors")},
            "email": settings.CONTACT_EMAIL,
            "logo_url": request.build_absolute_uri(static("branding/logo-ouicare.png")),
            "currency": "XOF", "min_amount": MIN_AMOUNT, "suggested_amounts": [500, 1000, 2500],
            "donor_types": [{"value": v, "label": l} for v, l in Contribution.DonorType.choices],
            "categories": [{"value": v, "label": l} for v, l in Category.choices],
            "payment_provider": settings.PAYMENT_PROVIDER,
        })


@extend_schema(tags=["Site (public)"])
class PublicStatsView(APIView):
    """Compteurs globaux (page d'accueil) : uniquement les montants validés."""

    @extend_schema(responses=PublicStatsSerializer)
    def get(self, request):
        camps = Campaign.objects.filter(status__in=PUBLIC)
        confirmed = Contribution.objects.filter(campaign__in=camps, status=Contribution.Status.CONFIRMED)
        total = confirmed.filter(kind=Contribution.Kind.FINANCIAL).aggregate(t=Sum("amount"))["t"] or 0
        goal = camps.aggregate(t=Sum("goal_amount"))["t"] or 0
        keys = {_contributor_key(c) for c in confirmed.values("user_id", "email", "phone", "reference")}
        return Response({
            "total_collected": total, "total_goal": goal, "progress_percent": progress_percent(total, goal),
            "contributors_count": len(keys), "contributions_count": confirmed.count(),
            "nominations_count": Nomination.objects.count(), "campaigns_count": camps.count(),
            "milestones_unlocked": Milestone.objects.filter(campaign__in=camps).exclude(status=Milestone.Status.LOCKED).count(),
        })


@extend_schema(tags=["Site (public)"])
class TeamListView(generics.ListAPIView):
    serializer_class = TeamMemberSerializer
    queryset = TeamMember.objects.filter(is_visible=True)
    pagination_class = None


@extend_schema(tags=["Site (public)"])
class PartnerListView(generics.ListAPIView):
    serializer_class = PartnerSerializer
    queryset = Partner.objects.filter(is_visible=True)
    pagination_class = None


@extend_schema(tags=["Site (public)"])
class TimelineListView(generics.ListAPIView):
    serializer_class = TimelineEventSerializer
    queryset = TimelineEvent.objects.all()
    pagination_class = None


@extend_schema(tags=["Site (public)"])
class ContactCreateView(generics.CreateAPIView):
    """Formulaire de contact : enregistré en base et transmis par e-mail à l'équipe (CONTACT_EMAIL)."""

    serializer_class = ContactMessageSerializer
    permission_classes = [AllowAny]

    def perform_create(self, serializer):
        from apps.notifications.services import notify_team

        m = serializer.save()
        body = (f"Nouveau message reçu via le formulaire de contact OuiCare.\n\n"
                f"Nom : {m.name}\nE-mail : {m.email or '-'}\nTéléphone : {m.phone or '-'}\n"
                + (f"Objet : {m.subject}\n" if m.subject else "")
                + f"\n{m.message}\n")
        notify_team(f"[OuiCare] Message de {m.name}"[:255], body, reply_to=m.email or None)


@extend_schema(tags=["Admin - Contenu du site"])
class AdminTeamViewSet(viewsets.ModelViewSet):
    queryset = TeamMember.objects.all()
    serializer_class = TeamMemberSerializer
    permission_classes = [IsContentAdmin]


@extend_schema(tags=["Admin - Contenu du site"])
class AdminPartnerViewSet(viewsets.ModelViewSet):
    queryset = Partner.objects.all()
    serializer_class = PartnerSerializer
    permission_classes = [IsContentAdmin]


@extend_schema(tags=["Admin - Contenu du site"])
class AdminTimelineViewSet(viewsets.ModelViewSet):
    queryset = TimelineEvent.objects.all()
    serializer_class = TimelineEventSerializer
    permission_classes = [IsContentAdmin]


@extend_schema(tags=["Admin - Contenu du site"])
class AdminContactViewSet(viewsets.ModelViewSet):
    queryset = ContactMessage.objects.all()
    serializer_class = ContactMessageSerializer
    permission_classes = [IsContentAdmin]
    filterset_fields = ["handled"]
    http_method_names = ["get", "patch", "delete"]

    def get_serializer(self, *args, **kwargs):
        ser = super().get_serializer(*args, **kwargs)
        if self.action == "partial_update":
            ser.fields["handled"].read_only = False
        return ser
