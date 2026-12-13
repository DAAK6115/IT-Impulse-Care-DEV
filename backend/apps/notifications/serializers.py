from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    contribution_reference = serializers.CharField(source="contribution.reference", read_only=True, default=None)

    class Meta:
        model = Notification
        fields = ["id", "channel", "kind", "recipient", "subject", "body", "status", "error",
                  "user", "contribution", "contribution_reference", "created_at"]
