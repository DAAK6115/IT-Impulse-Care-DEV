from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["created_at", "channel", "kind", "recipient", "status"]
    list_filter = ["channel", "kind", "status"]
    search_fields = ["recipient", "subject"]
