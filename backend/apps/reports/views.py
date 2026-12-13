import csv

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import parsers, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsFinanceAdmin
from apps.audit.services import log_action
from apps.campaigns.models import Campaign
from apps.contributions.models import Contribution

from .models import Expense
from .serializers import ExpenseSerializer, GlobalReportSerializer
from .services import build_report

PARAMS = [OpenApiParameter("campaign", int), OpenApiParameter("date_from", OpenApiTypes.DATE),
          OpenApiParameter("date_to", OpenApiTypes.DATE)]


def _campaigns(request):
    qs = Campaign.objects.all()
    if request.query_params.get("campaign"):
        qs = qs.filter(pk=request.query_params["campaign"])
    return qs


@extend_schema(tags=["Admin - Rapports"])
class ReportView(APIView):
    """Montants par campagne, contributeurs, transactions, moyens de paiement, dépenses et solde."""

    permission_classes = [IsFinanceAdmin]

    @extend_schema(parameters=PARAMS, responses=GlobalReportSerializer)
    def get(self, request):
        p = request.query_params
        data = build_report(_campaigns(request), p.get("date_from"), p.get("date_to"))
        return Response(GlobalReportSerializer(data).data)


@extend_schema(tags=["Admin - Rapports"])
class ContributionsExportView(APIView):
    """Export CSV des contributions (séparateur « ; », compatible Excel FR)."""

    permission_classes = [IsFinanceAdmin]

    @extend_schema(parameters=PARAMS + [OpenApiParameter("status", str)], responses={(200, "text/csv"): OpenApiTypes.BINARY})
    def get(self, request):
        qs = Contribution.objects.filter(campaign__in=_campaigns(request)).select_related("campaign")
        p = request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("date_from"):
            qs = qs.filter(created_at__date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(created_at__date__lte=p["date_to"])
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="contributions.csv"'
        resp.write("﻿")
        w = csv.writer(resp, delimiter=";")
        w.writerow(["Référence", "Date", "Campagne", "Type donateur", "Nom", "E-mail", "Téléphone", "Nature",
                    "Montant FCFA", "Canal", "Moyen", "Statut", "Confirmée le", "Justificatif"])
        for c in qs:
            w.writerow([c.reference, c.created_at.strftime("%Y-%m-%d %H:%M"), c.campaign.title, c.get_donor_type_display(),
                        c.donor_name, c.email, c.phone, c.get_kind_display(), c.amount, c.get_channel_display(),
                        c.get_payment_method_display(), c.get_status_display(),
                        c.confirmed_at.strftime("%Y-%m-%d %H:%M") if c.confirmed_at else "", c.proof_reference])
        log_action(request.user, "report.export", None, {"rows": qs.count()}, request=request)
        return resp


@extend_schema(tags=["Admin - Dépenses"])
class ExpenseViewSet(viewsets.ModelViewSet):
    queryset = Expense.objects.select_related("campaign")
    serializer_class = ExpenseSerializer
    permission_classes = [IsFinanceAdmin]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]
    filterset_fields = ["campaign", "milestone"]

    def perform_create(self, serializer):
        e = serializer.save(recorded_by=self.request.user)
        log_action(self.request.user, "expense.create", e, {"amount": e.amount}, request=self.request)

    def perform_update(self, serializer):
        e = serializer.save()
        log_action(self.request.user, "expense.update", e, {"amount": e.amount}, request=self.request)

    def perform_destroy(self, instance):
        log_action(self.request.user, "expense.delete", instance, {"amount": instance.amount}, request=self.request)
        instance.delete()
