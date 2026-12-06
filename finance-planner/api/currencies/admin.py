from django.contrib import admin
from django.db.models import Model
from django.http import HttpRequest

from currencies.models import ExchangeRate


@admin.register(ExchangeRate)
class ExchangeRateAdmin(admin.ModelAdmin):
    # Строки курсов только добавляет загрузчик, а операции ссылаются на них: правка задним числом изменила бы старые суммы в рублях
    list_display = ("date", "currency", "nominal", "value")
    list_filter = ("currency",)
    search_fields = ("currency",)
    date_hierarchy = "date"

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        return False
