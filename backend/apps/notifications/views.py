from drf_spectacular.utils import extend_schema
from rest_framework import viewsets

from apps.accounts.permissions import IsFinanceAdmin

from .models import Notification
from .serializers import NotificationSerializer


@extend_schema(tags=["Admin - Notifications"])
class AdminNotificationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Notification.objects.select_related("contribution")
    serializer_class = NotificationSerializer
    permission_classes = [IsFinanceAdmin]
    filterset_fields = ["channel", "kind", "status", "user", "contribution"]
    search_fields = ["recipient", "subject"]
