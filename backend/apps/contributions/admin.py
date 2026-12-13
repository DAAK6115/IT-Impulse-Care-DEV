from django.contrib import admin

from .models import Contribution, Nomination, Reallocation


@admin.register(Contribution)
class ContributionAdmin(admin.ModelAdmin):
    list_display = ["reference", "campaign", "donor_type", "first_name", "last_name", "amount", "kind",
                    "channel", "payment_method", "status", "created_at"]
    list_filter = ["status", "campaign", "kind", "channel", "payment_method", "donor_type"]
    search_fields = ["reference", "first_name", "last_name", "email", "phone", "organization_name"]
    readonly_fields = ["reference", "access_token", "status", "confirmed_at", "verified_by", "recorded_by"]


admin.site.register(Reallocation)
admin.site.register(Nomination)
