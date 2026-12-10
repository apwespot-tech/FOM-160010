from django.contrib import admin

from .models import Category, Item, Offer


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "category", "status", "created_at")
    list_filter = ("status", "category")
    search_fields = ("title", "description")


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ("from_item", "to_item", "status", "created_at", "resolved_at")
    list_filter = ("status",)
