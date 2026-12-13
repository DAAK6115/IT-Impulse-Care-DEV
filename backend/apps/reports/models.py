from django.conf import settings
from django.db import models

from apps.campaigns.models import Campaign, Milestone


class Expense(models.Model):
    """Dépense effectuée sur une campagne (traçabilité des ressources utilisées)."""

    campaign = models.ForeignKey(Campaign, on_delete=models.PROTECT, related_name="expenses")
    milestone = models.ForeignKey(Milestone, on_delete=models.SET_NULL, null=True, blank=True, related_name="expenses")
    label = models.CharField("libellé", max_length=200)
    amount = models.PositiveBigIntegerField("montant (FCFA)")
    spent_on = models.DateField("date")
    supplier = models.CharField("fournisseur", max_length=200, blank=True)
    proof_reference = models.CharField(max_length=120, blank=True)
    proof_file = models.FileField(upload_to="expenses/", null=True, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-spent_on", "-created_at"]
        verbose_name = "dépense"

    def __str__(self):
        return f"{self.label} – {self.amount} FCFA"
