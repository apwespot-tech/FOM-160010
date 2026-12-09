from django.contrib import admin

from .models import Capsule


@admin.register(Capsule)
class CapsuleAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "open_at", "created_at")
    list_filter = ("open_at", "created_at")
    search_fields = ("title", "owner__username")
