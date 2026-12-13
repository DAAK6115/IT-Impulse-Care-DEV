from django.contrib import admin

from .models import ContactMessage, Partner, TeamMember, TimelineEvent

admin.site.site_header = "OuiCare – Administration"
admin.site.site_title = "OuiCare"
admin.site.index_title = "Impulxe Care"

admin.site.register(TeamMember)
admin.site.register(Partner)
admin.site.register(TimelineEvent)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ["created_at", "name", "email", "subject", "handled"]
    list_filter = ["handled"]
