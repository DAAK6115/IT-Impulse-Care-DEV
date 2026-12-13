from django.conf import settings
from django.db import models

from apps.contributions.models import generate_reference


def cert_reference():
    return generate_reference("ATT")


class Certificate(models.Model):
    """Attestation de reconnaissance pour contribution solidaire (une par contributeur, régénérable)."""

    reference = models.CharField(max_length=24, unique=True, default=cert_reference, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="certificates")
    holder_name = models.CharField(max_length=200)
    total_amount = models.PositiveBigIntegerField(default=0)
    campaigns = models.JSONField(default=list, blank=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    download_count = models.PositiveIntegerField(default=0)
    revoked = models.BooleanField(default=False)

    class Meta:
        ordering = ["-issued_at"]
        verbose_name = "attestation"

    def __str__(self):
        return f"{self.reference} – {self.holder_name}"
