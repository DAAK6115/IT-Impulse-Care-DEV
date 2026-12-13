from collections import defaultdict
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, mixins, parsers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsFinanceAdmin, IsSuperAdmin
from apps.audit.services import log_action
from apps.campaigns.services import collected_amount, progress_percent, refresh_milestones
from apps.certificates.pdf import thank_you_card_pdf
from apps.certificates.views import pdf_response
from apps.notifications.models import Notification
from apps.notifications.services import notify_thank_you, send_email
from apps.payments.models import Payment
from apps.payments.providers import ProviderError
from apps.payments.services import start_payment, sync_payment

from .models import Contribution, Nomination, Reallocation
from .serializers import (
    AdminContributionSerializer, ContributionCreatedSerializer, ContributionCreateSerializer,
    ContributionStatusSerializer, ContributorRowSerializer, MyContributionSerializer, MySummarySerializer,
    NominationSerializer, PhysicalContributionSerializer, ReallocateSerializer, ReallocationSerializer,
    VerifySerializer,
)
from .services import confirm_contribution, mark_failed

TOKEN_PARAM = OpenApiParameter("token", str, required=True, description="access_token reçu à la création")


def _get_with_token(request, reference):
    c = Contribution.objects.select_related("campaign").filter(reference=reference).first()
    token = request.query_params.get("token", "")
    if not c or not token or not constant_time_compare(token, c.access_token):
        raise NotFound("Contribution introuvable.")
    return c


def _created_payload(c, payment):
    if c.kind == Contribution.Kind.MATERIAL:
        next_step = "Notre équipe vous contactera pour organiser la remise du don."
    else:
        next_step = "Redirigez le contributeur vers payment.checkout_url."
    return {
        "reference": c.reference, "access_token": c.access_token, "status": c.status, "kind": c.kind,
        "amount": c.amount, "campaign": c.campaign,
        "payment": {"provider": payment.provider, "checkout_url": payment.checkout_url, "payment_id": payment.id} if payment else None,
        "next_step": next_step,
    }


def _notify_team_material(c):
    """Un don matériel n'a pas de paiement : l'équipe doit recontacter le donateur."""
    from apps.notifications.services import notify_team

    body = (f"Nouvelle proposition de don matériel / service sur OuiCare.\n\n"
            f"Référence : {c.reference}\nCampagne : {c.campaign.title} ({c.campaign.location})\n"
            f"Donateur : {c.donor_name or 'Anonyme'} ({c.get_donor_type_display()})\n"
            f"E-mail : {c.email or '-'}\nTéléphone : {c.phone or '-'}\n\n"
            f"Description :\n{c.material_description}\n\n"
            "À valider dans l'administration une fois le don reçu.")
    notify_team(f"[OuiCare] Don matériel {c.reference}", body, reply_to=c.email or None, contribution=c)


@extend_schema(tags=["Contributions (public)"])
class ContributionCreateView(APIView):
    """Créer une contribution. Pour un don financier, renvoie le lien de paiement (checkout_url).

    La contribution reste `pending` tant que le prestataire n'a pas confirmé le paiement.
    """

    permission_classes = [AllowAny]

    @extend_schema(request=ContributionCreateSerializer, responses={201: ContributionCreatedSerializer})
    def post(self, request):
        ser = ContributionCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        extra = {"user": user}
        if user:
            extra["email"] = ser.validated_data.get("email") or (user.email or "")
            extra["phone"] = ser.validated_data.get("phone") or (user.phone or "")
        with transaction.atomic():
            c = ser.save(**extra)
        payment = None
        if c.kind == Contribution.Kind.MATERIAL:
            _notify_team_material(c)
        if c.kind == Contribution.Kind.FINANCIAL:
            try:
                payment = start_payment(c)
            except ProviderError as exc:
                mark_failed(c, note=f"Initialisation du paiement impossible : {exc}")
                return Response({"detail": "Le service de paiement est indisponible. Réessayez dans un instant.",
                                 "reference": c.reference}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(ContributionCreatedSerializer(_created_payload(c, payment)).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Contributions (public)"], parameters=[TOKEN_PARAM])
class ContributionStatusView(APIView):
    """Statut d'une contribution (page de retour après paiement). Revérifie auprès du prestataire si en attente."""

    permission_classes = [AllowAny]

    @extend_schema(responses=ContributionStatusSerializer)
    def get(self, request, reference):
        c = _get_with_token(request, reference)
        checkout_url = None
        if c.status == Contribution.Status.PENDING:
            p = c.payments.filter(status=Payment.Status.PENDING).first()
            if p:
                recent = p.last_checked_at and p.last_checked_at > timezone.now() - timedelta(seconds=5)
                if not recent:
                    try:
                        sync_payment(p)
                    except ProviderError:
                        pass
                p.refresh_from_db()
                checkout_url = p.checkout_url if p.status == Payment.Status.PENDING else None
            c.refresh_from_db()
        unlocked = []
        if c.status == Contribution.Status.CONFIRMED and c.confirmed_at:
            unlocked = c.campaign.milestones.filter(unlocked_at__gte=c.confirmed_at - timedelta(seconds=2),
                                                    unlocked_at__lte=c.confirmed_at + timedelta(seconds=30))
        collected = collected_amount(c.campaign)
        data = {
            "reference": c.reference, "status": c.status, "status_label": c.get_status_display(), "kind": c.kind,
            "amount": c.amount, "display_name": "" if c.is_anonymous else c.short_name,
            "confirmed_at": c.confirmed_at, "campaign": c.campaign,
            "campaign_collected_amount": collected,
            "campaign_progress_percent": progress_percent(collected, c.campaign.goal_amount),
            "unlocked_milestones": unlocked, "checkout_url": checkout_url,
        }
        return Response(ContributionStatusSerializer(data).data)


@extend_schema(tags=["Contributions (public)"], parameters=[TOKEN_PARAM])
class ContributionRetryPaymentView(APIView):
    """Relancer un paiement (contribution échouée ou en attente)."""

    permission_classes = [AllowAny]

    @extend_schema(request=None, responses={201: ContributionCreatedSerializer})
    def post(self, request, reference):
        c = _get_with_token(request, reference)
        if c.kind != Contribution.Kind.FINANCIAL or c.status not in (Contribution.Status.PENDING, Contribution.Status.FAILED):
            return Response({"detail": "Paiement non relançable."}, status=status.HTTP_409_CONFLICT)
        if not c.campaign.is_open:
            return Response({"detail": "Campagne fermée."}, status=status.HTTP_409_CONFLICT)
        c.payments.filter(status=Payment.Status.PENDING).update(status=Payment.Status.CANCELLED)
        if c.status == Contribution.Status.FAILED:
            c.status = Contribution.Status.PENDING
            c.save(update_fields=["status", "updated_at"])
        try:
            payment = start_payment(c)
        except ProviderError:
            return Response({"detail": "Service de paiement indisponible."}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(ContributionCreatedSerializer(_created_payload(c, payment)).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Contributions (public)"], parameters=[
    TOKEN_PARAM, OpenApiParameter("show_name", bool, description="false = carte anonyme (défaut true)")])
class ThankYouCardView(APIView):
    """Carte de remerciement PDF (disponible une fois la contribution confirmée)."""

    permission_classes = [AllowAny]

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request, reference):
        c = _get_with_token(request, reference)
        if c.status != Contribution.Status.CONFIRMED:
            return Response({"detail": "Contribution pas encore confirmée."}, status=status.HTTP_409_CONFLICT)
        show = request.query_params.get("show_name", "true").lower() not in ("0", "false", "no")
        return pdf_response(thank_you_card_pdf(c, show_name=show), f"carte-merci-{c.reference}.pdf")


@extend_schema(tags=["Contributions (public)"])
class NominationCreateView(generics.CreateAPIView):
    """« Nominer un proche » : envoie une invitation par e-mail (si fourni)."""

    serializer_class = NominationSerializer
    permission_classes = [AllowAny]

    def perform_create(self, serializer):
        n = serializer.save()
        if n.nominee_email:
            from django.conf import settings
            link = f"{settings.FRONTEND_URL}/" + (f"contribuer.html?campagne={n.campaign.slug}" if n.campaign
                                                  else "initiatives.html")
            body = (f"Bonjour {n.nominee_name},\n\n{n.nominator_name} a fait son geste sur OuiCare et vous invite à faire le vôtre.\n"
                    + (f"\n« {n.message} »\n" if n.message else "")
                    + f"\nDécouvrir les initiatives : {link}\n\nChaque geste compte.\nL'équipe OuiCare")
            send_email(n.nominee_email, f"{n.nominator_name} vous invite à faire votre geste", body,
                       kind=Notification.Kind.NOMINATION)


# ---------------------------------------------------------------- Espace personnel
@extend_schema(tags=["Espace personnel"])
class MyContributionsView(generics.ListAPIView):
    """Historique de mes contributions (date, montant, campagne, statut)."""

    serializer_class = MyContributionSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "campaign"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Contribution.objects.none()
        return Contribution.objects.filter(user=self.request.user).select_related("campaign")


@extend_schema(tags=["Espace personnel"])
class MySummaryView(APIView):
    """Montant total cumulé et cumul par campagne (destinations distinctes)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MySummarySerializer)
    def get(self, request):
        qs = Contribution.objects.filter(user=request.user)
        confirmed = qs.filter(status=Contribution.Status.CONFIRMED)
        fin = confirmed.filter(kind=Contribution.Kind.FINANCIAL)
        rows = fin.values("campaign").annotate(total=Sum("amount"), n=Count("id"))
        from apps.campaigns.models import Campaign
        camps = {c.id: c for c in Campaign.objects.filter(id__in=[r["campaign"] for r in rows])}
        data = {
            "total_amount": fin.aggregate(t=Sum("amount"))["t"] or 0,
            "contributions_count": confirmed.count(),
            "pending_count": qs.filter(status=Contribution.Status.PENDING).count(),
            "by_campaign": [{"campaign": camps[r["campaign"]], "total_amount": r["total"], "contributions_count": r["n"]}
                            for r in rows],
            "certificate_available": confirmed.exists(),
        }
        return Response(MySummarySerializer(data).data)


# ---------------------------------------------------------------- Admin
@extend_schema(tags=["Admin - Contributions"])
class AdminContributionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                               mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Transactions, vérification des paiements, dons physiques, gestion des erreurs.

    `POST /` enregistre un don physique (statut `pending` jusqu'à vérification via `/verify/`).
    """

    permission_classes = [IsFinanceAdmin]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]
    filterset_fields = ["campaign", "status", "kind", "channel", "payment_method", "donor_type", "user"]
    search_fields = ["reference", "first_name", "last_name", "organization_name", "email", "phone", "proof_reference"]
    ordering_fields = ["created_at", "amount", "confirmed_at"]

    def get_queryset(self):
        qs = Contribution.objects.select_related("campaign", "recorded_by", "verified_by").prefetch_related("payments")
        p = self.request.query_params
        if p.get("date_from"):
            qs = qs.filter(created_at__date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(created_at__date__lte=p["date_to"])
        return qs

    def get_serializer_class(self):
        return PhysicalContributionSerializer if self.action == "create" else AdminContributionSerializer

    @extend_schema(request=PhysicalContributionSerializer, responses={201: AdminContributionSerializer})
    def create(self, request, *args, **kwargs):
        ser = PhysicalContributionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        c = ser.save(channel=Contribution.Channel.PHYSICAL, recorded_by=request.user, status=Contribution.Status.PENDING)
        log_action(request.user, "contribution.physical.create", c, {"amount": c.amount}, request=request)
        return Response(AdminContributionSerializer(c, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        if serializer.instance.status == Contribution.Status.CONFIRMED and "amount" in serializer.validated_data \
                and serializer.validated_data["amount"] != serializer.instance.amount:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"amount": "Montant d'une contribution confirmée non modifiable."})
        c = serializer.save()
        log_action(self.request.user, "contribution.update", c, {"fields": list(serializer.validated_data)}, request=self.request)

    @extend_schema(request=VerifySerializer, responses=AdminContributionSerializer)
    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        """Valider après vérification (justificatif, relevé…). Pour les paiements en ligne, préférez `sync`."""
        c = self.get_object()
        ser = VerifySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        if c.status != Contribution.Status.PENDING:
            return Response({"detail": f"Statut actuel : {c.status}."}, status=status.HTTP_409_CONFLICT)
        if c.channel == Contribution.Channel.ONLINE and c.kind == Contribution.Kind.FINANCIAL and not IsSuperAdmin().has_permission(request, self):
            return Response({"detail": "Paiement en ligne : seule la confirmation du prestataire (sync) ou un super admin peut valider."},
                            status=status.HTTP_403_FORBIDDEN)
        c, _ = confirm_contribution(c, actor=request.user, note=ser.validated_data["note"], request=request)
        return Response(AdminContributionSerializer(c, context={"request": request}).data)

    @extend_schema(request=VerifySerializer, responses=AdminContributionSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """Rejeter une contribution en attente (justificatif invalide, doublon…)."""
        c = self.get_object()
        ser = VerifySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        c, changed = mark_failed(c, status=Contribution.Status.CANCELLED, actor=request.user,
                                 note=ser.validated_data["note"], request=request)
        if not changed:
            return Response({"detail": f"Statut actuel : {c.status}."}, status=status.HTTP_409_CONFLICT)
        return Response(AdminContributionSerializer(c, context={"request": request}).data)

    @extend_schema(request=None, responses=AdminContributionSerializer)
    @action(detail=True, methods=["post"])
    def sync(self, request, pk=None):
        """Revérifier le paiement auprès du prestataire."""
        c = self.get_object()
        try:
            for p in c.payments.filter(status=Payment.Status.PENDING):
                sync_payment(p)
        except ProviderError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        c.refresh_from_db()
        log_action(request.user, "contribution.sync", c, {"status": c.status}, request=request)
        return Response(AdminContributionSerializer(c, context={"request": request}).data)

    @extend_schema(request=None, responses={200: None})
    @action(detail=True, methods=["post"], url_path="resend-thanks")
    def resend_thanks(self, request, pk=None):
        c = self.get_object()
        if c.status != Contribution.Status.CONFIRMED:
            return Response({"detail": "Contribution non confirmée."}, status=status.HTTP_409_CONFLICT)
        sent = notify_thank_you(c)
        return Response({"sent": [n.channel + ":" + n.status for n in sent]})

    @extend_schema(request=ReallocateSerializer, responses=ReallocationSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsSuperAdmin])
    def reallocate(self, request, pk=None):
        """Changement exceptionnel de campagne (super admin, motif obligatoire, contributeur informé)."""
        c = self.get_object()
        ser = ReallocateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        to = ser.validated_data["to_campaign"]
        if to.pk == c.campaign_id:
            return Response({"detail": "Même campagne."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            old = c.campaign
            r = Reallocation.objects.create(contribution=c, from_campaign=old, to_campaign=to,
                                            reason=ser.validated_data["reason"], authorized_by=request.user)
            c.campaign = to
            c.save(update_fields=["campaign", "updated_at"])
            refresh_milestones(to)
            log_action(request.user, "contribution.reallocate", c,
                       {"from": old.id, "to": to.id, "reason": r.reason}, request=request)
        if c.email:
            send_email(c.email, "Information sur l'affectation de votre don – OuiCare",
                       f"Bonjour,\n\nVotre contribution {c.reference} ({c.amount} FCFA) initialement destinée à "
                       f"« {old.title} » a été réaffectée à « {to.title} ».\nMotif : {r.reason}\n\n"
                       "Pour toute question, répondez à cet e-mail.\nL'équipe OuiCare",
                       kind=Notification.Kind.REALLOCATION, user=c.user, contribution=c)
            r.contributor_notified = True
            r.save(update_fields=["contributor_notified"])
        return Response(ReallocationSerializer(r).data)


@extend_schema(tags=["Admin - Contributeurs"])
class AdminContributorsView(APIView):
    """Tableau interne des contributeurs (privé) : coordonnées, cumuls, campagnes, attestations, messages."""

    permission_classes = [IsFinanceAdmin]

    @extend_schema(responses=ContributorRowSerializer(many=True),
                   parameters=[OpenApiParameter("search", str), OpenApiParameter("campaign", int)])
    def get(self, request):
        qs = Contribution.objects.select_related("campaign", "user").prefetch_related(
            "user__certificates", "notifications")
        if request.query_params.get("campaign"):
            qs = qs.filter(campaign_id=request.query_params["campaign"])
        s = request.query_params.get("search")
        if s:
            qs = qs.filter(Q(first_name__icontains=s) | Q(last_name__icontains=s) | Q(email__icontains=s)
                           | Q(phone__icontains=s) | Q(organization_name__icontains=s))
        rows = defaultdict(lambda: {"total_confirmed": 0, "contributions_count": 0, "campaigns": set(),
                                    "certificates": set(), "notifications_sent": 0, "last_contribution_at": None})
        for c in qs:
            key = f"user:{c.user_id}" if c.user_id else (c.email.lower() or c.phone or f"anon:{c.reference}")
            r = rows[key]
            r.update(key=key, user_id=c.user_id, name=r.get("name") or c.donor_name or "Anonyme",
                     email=r.get("email") or c.email, phone=r.get("phone") or c.phone)
            r["contributions_count"] += 1
            if c.status == Contribution.Status.CONFIRMED and c.kind == Contribution.Kind.FINANCIAL:
                r["total_confirmed"] += c.amount
            r["campaigns"].add(c.campaign.title)
            if c.user:
                r["certificates"].update(cert.reference for cert in c.user.certificates.all())
            r["notifications_sent"] += sum(1 for n in c.notifications.all() if n.status == Notification.Status.SENT)
            if not r["last_contribution_at"] or c.created_at > r["last_contribution_at"]:
                r["last_contribution_at"] = c.created_at
        data = sorted(({**r, "campaigns": sorted(r["campaigns"]), "certificates": sorted(r["certificates"])}
                       for r in rows.values()), key=lambda r: -r["total_confirmed"])
        return Response(ContributorRowSerializer(data, many=True).data)


@extend_schema(tags=["Admin - Contributions"])
class AdminNominationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Nomination.objects.select_related("campaign")
    serializer_class = NominationSerializer
    permission_classes = [IsFinanceAdmin]
