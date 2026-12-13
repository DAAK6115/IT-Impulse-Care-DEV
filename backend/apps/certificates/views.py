from django.db.models import F
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsFinanceAdmin
from apps.audit.services import log_action

from .models import Certificate
from .pdf import certificate_pdf
from .serializers import CertificateSerializer, CertificateVerifySerializer
from .services import get_or_issue_certificate


def pdf_response(content, filename):
    resp = HttpResponse(content, content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


@extend_schema(tags=["Espace personnel"])
class MyCertificateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=CertificateSerializer)
    def get(self, request):
        """Métadonnées de mon attestation (404 tant qu'aucune contribution n'est validée)."""
        cert = get_or_issue_certificate(request.user)
        if not cert:
            return Response({"detail": "Aucune contribution validée pour le moment."}, status=status.HTTP_404_NOT_FOUND)
        return Response(CertificateSerializer(cert).data)


@extend_schema(tags=["Espace personnel"])
class MyCertificatePDFView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY, 404: OpenApiResponse(description="Aucune contribution validée")})
    def get(self, request):
        """Télécharger mon attestation en PDF."""
        cert = get_or_issue_certificate(request.user)
        if not cert:
            return Response({"detail": "Aucune contribution validée pour le moment."}, status=status.HTTP_404_NOT_FOUND)
        Certificate.objects.filter(pk=cert.pk).update(download_count=F("download_count") + 1)
        return pdf_response(certificate_pdf(cert), f"attestation-{cert.reference}.pdf")


@extend_schema(tags=["Attestations (public)"])
class CertificateVerifyView(APIView):
    """Vérifier l'authenticité d'une attestation via sa référence (n'expose aucun montant)."""

    authentication_classes = []

    @extend_schema(responses=CertificateVerifySerializer)
    def get(self, request, reference):
        cert = Certificate.objects.filter(reference=reference).first()
        if not cert:
            return Response({"detail": "Référence inconnue."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"reference": cert.reference, "holder_name": cert.holder_name,
                         "issued_at": cert.issued_at, "valid": not cert.revoked})


@extend_schema(tags=["Admin - Attestations"])
class AdminCertificateViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Certificate.objects.select_related("user")
    serializer_class = CertificateSerializer
    permission_classes = [IsFinanceAdmin]
    filterset_fields = ["user", "revoked"]
    search_fields = ["reference", "holder_name", "user__email"]

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    @action(detail=True)
    def pdf(self, request, pk=None):
        cert = self.get_object()
        return pdf_response(certificate_pdf(cert), f"attestation-{cert.reference}.pdf")

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        cert = self.get_object()
        cert.revoked = True
        cert.save(update_fields=["revoked"])
        log_action(request.user, "certificate.revoke", cert, request=request)
        return Response(CertificateSerializer(cert).data)
