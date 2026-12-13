from django.contrib import admin

from .models import Campaign, Milestone, NewsImage, NewsPost


class MilestoneInline(admin.TabularInline):
    model = Milestone
    extra = 0


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = ["title", "location", "status", "goal_amount", "event_date"]
    list_filter = ["status", "category"]
    prepopulated_fields = {"slug": ("title", "location")}
    inlines = [MilestoneInline]


class NewsImageInline(admin.TabularInline):
    model = NewsImage
    extra = 0


@admin.register(NewsPost)
class NewsPostAdmin(admin.ModelAdmin):
    list_display = ["title", "campaign", "kind", "is_published", "published_at"]
    list_filter = ["kind", "is_published", "campaign"]
    inlines = [NewsImageInline]
