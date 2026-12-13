from django.contrib import admin

from .models import Expense


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ["label", "campaign", "amount", "spent_on"]
    list_filter = ["campaign"]
