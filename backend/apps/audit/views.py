from drf_spectacular.utils import extend_schema
from rest_framework import viewsets

from apps.accounts.permissions import IsSuperAdmin

from .models import AuditLog
from .serializers import AuditLogSerializer


@extend_schema(tags=["Admin - Journal"])
class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("actor")
    serializer_class = AuditLogSerializer
    permission_classes = [IsSuperAdmin]
    filterset_fields = ["action", "target_type", "actor"]
    search_fields = ["action", "target_repr"]
