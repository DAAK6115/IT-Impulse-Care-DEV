from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts import views as acc
from apps.audit.views import AuditLogViewSet
from apps.campaigns import views as camp
from apps.certificates import views as cert
from apps.contributions import views as contrib
from apps.core import views as core
from apps.notifications.views import AdminNotificationViewSet
from apps.payments import views as pay
from apps.reports import views as rep

public = DefaultRouter()
public.register("campaigns", camp.CampaignViewSet, basename="campaign")
public.register("posts", camp.NewsPostViewSet, basename="post")

admin_router = DefaultRouter()
admin_router.register("campaigns", camp.AdminCampaignViewSet, basename="admin-campaign")
admin_router.register("milestones", camp.AdminMilestoneViewSet, basename="admin-milestone")
admin_router.register("posts", camp.AdminNewsPostViewSet, basename="admin-post")
admin_router.register("contributions", contrib.AdminContributionViewSet, basename="admin-contribution")
admin_router.register("nominations", contrib.AdminNominationViewSet, basename="admin-nomination")
admin_router.register("certificates", cert.AdminCertificateViewSet, basename="admin-certificate")
admin_router.register("notifications", AdminNotificationViewSet, basename="admin-notification")
admin_router.register("expenses", rep.ExpenseViewSet, basename="admin-expense")
admin_router.register("webhook-events", pay.AdminWebhookEventViewSet, basename="admin-webhook")
admin_router.register("users", acc.AdminUserViewSet, basename="admin-user")
admin_router.register("audit-logs", AuditLogViewSet, basename="admin-audit")
admin_router.register("team", core.AdminTeamViewSet, basename="admin-team")
admin_router.register("partners", core.AdminPartnerViewSet, basename="admin-partner")
admin_router.register("timeline", core.AdminTimelineViewSet, basename="admin-timeline")
admin_router.register("contact-messages", core.AdminContactViewSet, basename="admin-contact")

api_v1 = [
    # Site
    path("health/", core.HealthView.as_view(), name="health"),
    path("site/", core.SiteInfoView.as_view(), name="site-info"),
    path("stats/", core.PublicStatsView.as_view(), name="public-stats"),
    path("team/", core.TeamListView.as_view(), name="team"),
    path("partners/", core.PartnerListView.as_view(), name="partners"),
    path("timeline/", core.TimelineListView.as_view(), name="timeline"),
    path("contact/", core.ContactCreateView.as_view(), name="contact"),
    # Authentification
    path("auth/otp/request/", acc.OTPRequestView.as_view(), name="otp-request"),
    path("auth/otp/verify/", acc.OTPVerifyView.as_view(), name="otp-verify"),
    path("auth/admin/login/", acc.AdminLoginView.as_view(), name="admin-login"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    # Contributions (public)
    path("contributions/", contrib.ContributionCreateView.as_view(), name="contribution-create"),
    path("contributions/<str:reference>/status/", contrib.ContributionStatusView.as_view(), name="contribution-status"),
    path("contributions/<str:reference>/pay/", contrib.ContributionRetryPaymentView.as_view(), name="contribution-pay"),
    path("contributions/<str:reference>/card/", contrib.ThankYouCardView.as_view(), name="contribution-card"),
    path("nominations/", contrib.NominationCreateView.as_view(), name="nomination-create"),
    path("certificates/verify/<str:reference>/", cert.CertificateVerifyView.as_view(), name="certificate-verify"),
    # Espace personnel
    path("me/", acc.MeView.as_view(), name="me"),
    path("me/contributions/", contrib.MyContributionsView.as_view(), name="me-contributions"),
    path("me/summary/", contrib.MySummaryView.as_view(), name="me-summary"),
    path("me/certificate/", cert.MyCertificateView.as_view(), name="me-certificate"),
    path("me/certificate/pdf/", cert.MyCertificatePDFView.as_view(), name="me-certificate-pdf"),
    # Paiements
    path("payments/webhooks/saspay/", pay.SasPayWebhookView.as_view(), name="webhook-saspay"),
    path("payments/mock/<str:session_id>/", pay.MockCheckoutView.as_view(), name="mock-checkout"),
    # Administration
    path("admin/contributors/", contrib.AdminContributorsView.as_view(), name="admin-contributors"),
    path("admin/reports/summary/", rep.ReportView.as_view(), name="admin-report"),
    path("admin/reports/contributions.csv", rep.ContributionsExportView.as_view(), name="admin-export"),
    path("admin/", include(admin_router.urls)),
    path("", include(public.urls)),
]

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


def frontend(request, path=""):
    """Sert le site (dossier Frontend/) : / -> index.html, /contribuer.html, /assets/…"""
    if path == "" or path.endswith("/"):
        path += "index.html"
    return serve(request, path, document_root=settings.FRONTEND_DIR)


if settings.SERVE_FRONTEND and settings.FRONTEND_DIR.is_dir():
    # En dernier : n'intercepte jamais l'API, l'admin, /static/ ni /media/
    urlpatterns += [
        re_path(r"^(?!api/|django-admin/|static/|media/)(?P<path>.*)$", frontend, name="frontend"),
    ]
