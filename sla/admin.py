from django.contrib import admin

from .models import SLAAtRisk, SLABreach, SLAPolicy


@admin.register(SLAPolicy)
class SLAPolicyAdmin(admin.ModelAdmin):
    list_display = ("priority", "response_hours", "resolution_hours", "updated_at")


@admin.register(SLABreach)
class SLABreachAdmin(admin.ModelAdmin):
    list_display = ("ticket", "breach_type", "due_at", "detected_at", "escalated_to", "escalated_at")
    list_filter = ("breach_type",)


@admin.register(SLAAtRisk)
class SLAAtRiskAdmin(admin.ModelAdmin):
    list_display = ("ticket", "flagged_at", "notified_user", "notified_at")
