import uuid

from django.conf import settings
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.utils.html import escape
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsFinanceAdmin

from .models import Payment, WebhookEvent
from .providers.base import FAILED, SUCCEEDED, return_url
from .serializers import WebhookEventSerializer
from .services import handle_webhook, sync_payment


@method_decorator(csrf_exempt, name="dispatch")
class SasPayWebhookView(APIView):
    """Reçoit les webhooks SasPay. À déclarer dans le tableau de bord SasPay :
    `{BACKEND_URL}/api/v1/payments/webhooks/saspay/`"""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    @extend_schema(tags=["Paiements"], request=None, responses={200: None, 400: None})
    def post(self, request):
        code, msg = handle_webhook("saspay", request._request)
        return Response({"detail": msg}, status=code)


@method_decorator(csrf_exempt, name="dispatch")
class MockCheckoutView(View):
    """Page de paiement SIMULÉE (dev uniquement) : remplace la page SasPay."""

    def _payment(self, session_id):
        if not settings.DEBUG:
            raise Http404
        return get_object_or_404(Payment, provider="mock", provider_session_id=session_id)

    def get(self, request, session_id):
        p = self._payment(session_id)
        c = p.contribution
        amount = f"{c.amount:,}".replace(",", " ")
        html = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Paiement simulé</title>
<style>body{{font-family:system-ui;background:#F5F1E8;color:#26342E;display:flex;justify-content:center;padding:40px}}
.card{{background:#fff;border-radius:16px;padding:28px;max-width:420px;width:100%;box-shadow:0 4px 20px #0001}}
h1{{color:#176B50;font-size:22px}} button{{width:100%;padding:14px;border:0;border-radius:10px;font-size:16px;margin-top:10px;cursor:pointer;color:#fff}}
.ok{{background:#176B50}} .ko{{background:#7561A8}} select{{width:100%;padding:10px;margin-top:6px}}</style></head>
<body><div class="card"><h1>Paiement simulé (développement)</h1>
<p>Contribution <b>{escape(c.reference)}</b><br>Campagne : {escape(c.campaign.title)}<br>
Montant : <b>{amount} FCFA</b></p><p>Statut actuel : <b>{escape(p.status)}</b></p>
<form method="post"><label>Réseau simulé</label><select name="network">
<option value="orange_ci">Orange Money</option><option value="mtn_ci">MTN MoMo</option>
<option value="moov_ci">Moov Money</option><option value="wave_ci">Wave</option></select>
<button class="ok" name="result" value="success">Simuler un paiement réussi</button>
<button class="ko" name="result" value="failed">Simuler un échec</button></form></div></body></html>"""
        return HttpResponse(html)

    def post(self, request, session_id):
        p = self._payment(session_id)
        result = request.POST.get("result")
        if p.status == Payment.Status.PENDING and result in ("success", "failed"):
            p.raw = {**p.raw, "mock_status": SUCCEEDED if result == "success" else FAILED,
                     "mock_transaction_id": f"mocktx_{uuid.uuid4().hex[:12]}",
                     "mock_network": request.POST.get("network", "orange_ci")}
            p.save(update_fields=["raw"])
            sync_payment(p)
        # Comme SasPay : retour automatique sur la page de remerciement du site
        return HttpResponseRedirect(return_url(p.contribution))


@extend_schema(tags=["Admin - Paiements"])
class AdminWebhookEventViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = WebhookEvent.objects.all()
    serializer_class = WebhookEventSerializer
    permission_classes = [IsFinanceAdmin]
    filterset_fields = ["provider", "event", "signature_valid", "processed"]
