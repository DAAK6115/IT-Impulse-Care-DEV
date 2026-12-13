from django.contrib import admin

from .models import Certificate


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ["reference", "holder_name", "total_amount", "issued_at", "revoked"]
    search_fields = ["reference", "holder_name"]
