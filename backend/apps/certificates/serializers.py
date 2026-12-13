from rest_framework import serializers

from .models import Certificate


class CertificateSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True, default=None)

    class Meta:
        model = Certificate
        fields = ["id", "reference", "user", "user_email", "holder_name", "total_amount", "campaigns",
                  "issued_at", "download_count", "revoked"]
        read_only_fields = fields


class CertificateVerifySerializer(serializers.Serializer):
    reference = serializers.CharField()
    holder_name = serializers.CharField()
    issued_at = serializers.DateTimeField()
    valid = serializers.BooleanField()
