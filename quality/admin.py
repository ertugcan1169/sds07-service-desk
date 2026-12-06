from django.contrib import admin

from .models import CorrectiveAction, KPITarget, Procedure


@admin.register(KPITarget)
class KPITargetAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "target", "unit", "direction")


@admin.register(CorrectiveAction)
class CorrectiveActionAdmin(admin.ModelAdmin):
    list_display = ("id", "source", "owner", "due_date", "status", "verified_by")
    list_filter = ("status", "source", "owner", "due_date")
    search_fields = ("problem", "source_reference")


@admin.register(Procedure)
class ProcedureAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "version", "is_current", "author", "approved_at")
    list_filter = ("code", "is_current")
    search_fields = ("code", "title", "content")
