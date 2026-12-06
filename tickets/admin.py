from django.contrib import admin

from .models import Attachment, AuditLog, Category, ChangeRequest, Comment, Ticket


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("number", "title", "category", "priority", "status", "created_by", "assigned_to", "created_at")
    list_filter = ("status", "priority", "category")
    search_fields = ("number", "title", "description")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket", "author", "is_internal", "created_at")
    list_filter = ("is_internal",)


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket", "file", "uploaded_by", "uploaded_at")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("id", "object_type", "object_id", "action", "field", "old_value", "new_value", "user", "timestamp")
    list_filter = ("object_type", "action", "field")
    readonly_fields = (
        "object_type", "object_id", "action", "field", "old_value", "new_value", "user", "timestamp",
    )

    # Audit trail is append-only: entries are written by the system, never added, edited or deleted by hand.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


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
