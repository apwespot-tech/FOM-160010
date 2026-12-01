from django.contrib import admin

from ledger.admin import ReadOnlyAdmin
from planning.models import Budget


@admin.register(Budget)
class BudgetAdmin(ReadOnlyAdmin):
    list_display = ("month", "user", "category", "limit_amount")
    list_filter = ("month",)
    list_select_related = ("user", "category")
    search_fields = ("user__username", "category__name")
