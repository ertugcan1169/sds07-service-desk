from django.contrib import admin
from .models import Category, ChangeRequest


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(ChangeRequest)
class ChangeRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "change_type",
        "risk",
        "status",
        "requested_by",
        "planned_date",
    )
    list_filter = ("change_type", "risk", "status")
    search_fields = ("title", "description", "reason")