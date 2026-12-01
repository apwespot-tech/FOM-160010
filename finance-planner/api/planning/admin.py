from django.contrib import admin

from ledger.admin import ReadOnlyAdmin
from planning.models import Budget, Goal


@admin.register(Budget)
class BudgetAdmin(ReadOnlyAdmin):
    list_display = ("month", "user", "category", "limit_amount")
    list_filter = ("month",)
    list_select_related = ("user", "category")
    search_fields = ("user__username", "category__name")


@admin.register(Goal)
class GoalAdmin(ReadOnlyAdmin):
    list_display = ("name", "user", "target_amount", "deadline", "account", "saved_amount")
    list_select_related = ("user", "account")
    search_fields = ("name", "user__username")
