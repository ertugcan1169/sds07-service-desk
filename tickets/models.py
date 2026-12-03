from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


def validate_attachment_size(file_obj):
    max_bytes = 10 * 1024 * 1024  # 10 MB (SRS 3.9)
    if file_obj.size > max_bytes:
        raise ValidationError("Attachment file size cannot exceed 10 MB.")


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    procedure_code = models.CharField(
        max_length=20,
        default="PR-01",
        help_text="Linked documented procedure code (e.g., PR-01)",
    )

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Ticket(models.Model):
    class Priority(models.TextChoices):
        CRITICAL = "CRITICAL", "Critical"
        HIGH = "HIGH", "High"
        MEDIUM = "MEDIUM", "Medium"
        LOW = "LOW", "Low"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        RESOLVED = "RESOLVED", "Resolved"
        CLOSED = "CLOSED", "Closed"

    ALLOWED_TRANSITIONS = {
        Status.OPEN: {Status.IN_PROGRESS},
        Status.IN_PROGRESS: {Status.RESOLVED},
        Status.RESOLVED: {Status.IN_PROGRESS, Status.CLOSED},
        Status.CLOSED: set(),
    }

    number = models.CharField(max_length=20, unique=True, editable=False)
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="tickets",
    )
    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_tickets",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_tickets",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    response_due = models.DateTimeField(null=True, blank=True)
    resolution_due = models.DateTimeField(null=True, blank=True)
    first_response_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def apply_sla_deadlines(self, base_time=None):
        from sla.models import SLAPolicy

        ref_time = base_time or self.created_at or timezone.now()
        self.response_due, self.resolution_due = SLAPolicy.get_deadlines(self.priority, ref_time)

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        if is_new and (self.response_due is None or self.resolution_due is None):
            self.apply_sla_deadlines(timezone.now())
        super().save(*args, **kwargs)
        if is_new and not self.number:
            self.number = f"INC-{self.pk:05d}"
            super().save(update_fields=["number"])

    def can_transition_to(self, new_status):
        return new_status in self.ALLOWED_TRANSITIONS.get(self.status, set())

    def can_reopen(self):
        if self.status != self.Status.RESOLVED or not self.resolved_at:
            return False
        return timezone.now() <= self.resolved_at + timedelta(days=7)

    def __str__(self):
        return f"{self.number} - {self.title}"


class Comment(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ticket_comments",
    )
    text = models.TextField()
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        kind = "Internal note" if self.is_internal else "Comment"
        return f"{kind} on {self.ticket.number} by {self.author}"


class Attachment(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    file = models.FileField(
        upload_to="ticket_attachments/%Y/%m/",
        validators=[validate_attachment_size],
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ticket_attachments",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def filename(self):
        return self.file.name.split("/")[-1]

    def __str__(self):
        return f"{self.filename()} ({self.ticket.number})"


class ImmutableRecordError(Exception):
    """Raised when code tries to change or delete an audit log entry."""


class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ImmutableRecordError("Audit log entries cannot be updated (ISO 9001 clause 7.5.3).")

    def delete(self):
        raise ImmutableRecordError("Audit log entries cannot be deleted (ISO 9001 clause 7.5.3).")


class AuditLog(models.Model):
    """Append-only change history (SRS 3.9: kept at least 3 years, never edited)."""

    class Action(models.TextChoices):
        CREATE = "CREATE", "Created"
        STATUS_CHANGE = "STATUS_CHANGE", "Status change"
        ASSIGNMENT = "ASSIGNMENT", "Assignment"
        COMMENT = "COMMENT", "Comment / note"
        ATTACHMENT = "ATTACHMENT", "Attachment"
        UPDATE = "UPDATE", "Field update"

    # Action type derived from the logged field when the caller does not set it.
    FIELD_ACTIONS = {
        "created": Action.CREATE,
        "status": Action.STATUS_CHANGE,
        "assigned_to": Action.ASSIGNMENT,
        "comment": Action.COMMENT,
        "note": Action.COMMENT,
        "attachment": Action.ATTACHMENT,
    }

    objects = AuditLogQuerySet.as_manager()

    object_type = models.CharField(max_length=50)
    object_id = models.PositiveIntegerField()
    field = models.CharField(max_length=100)
    action = models.CharField(max_length=20, choices=Action.choices, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="audit_logs",
    )
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ImmutableRecordError("Audit log entries cannot be updated (ISO 9001 clause 7.5.3).")
        if not self.action:
            self.action = self.action_for_field(self.field)
        super().save(*args, **kwargs)

    @classmethod
    def action_for_field(cls, field):
        return cls.FIELD_ACTIONS.get(field, cls.Action.UPDATE)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError("Audit log entries cannot be deleted (ISO 9001 clause 7.5.3).")

    def __str__(self):
        return f"{self.object_type}#{self.object_id} {self.field}: {self.old_value} -> {self.new_value}"


class ChangeRequest(models.Model):
    class ChangeType(models.TextChoices):
        STANDARD = "STANDARD", "Standard"
        NORMAL = "NORMAL", "Normal"
        EMERGENCY = "EMERGENCY", "Emergency"

    class Risk(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        IMPLEMENTED = "IMPLEMENTED", "Implemented"
        REVIEWED = "REVIEWED", "Reviewed"

    class Result(models.TextChoices):
        SUCCESSFUL = "SUCCESSFUL", "Successful"
        FAILED = "FAILED", "Failed"
        ROLLED_BACK = "ROLLED_BACK", "Rolled back"

    title = models.CharField(max_length=200)
    description = models.TextField()
    reason = models.TextField()
    affected_service = models.CharField(max_length=200)
    change_type = models.CharField(
        max_length=20,
        choices=ChangeType.choices,
    )
    risk = models.CharField(max_length=10, choices=Risk.choices)
    backout_plan = models.TextField()
    planned_date = models.DateTimeField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_changes",
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approved_changes",
        null=True,
        blank=True,
    )
    approval_comment = models.TextField(blank=True)
    result = models.CharField(
        max_length=20,
        choices=Result.choices,
        blank=True,
    )
    ALLOWED_TRANSITIONS = {
        Status.SUBMITTED: {Status.APPROVED, Status.REJECTED},
        Status.APPROVED: {Status.IMPLEMENTED},
        Status.REJECTED: set(),
        Status.IMPLEMENTED: {Status.REVIEWED},
        Status.REVIEWED: set(),
    }

    implemented_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def number(self):
        return f"CHG-{self.pk:05d}" if self.pk else "CHG-NEW"

    def can_transition_to(self, new_status):
        return new_status in self.ALLOWED_TRANSITIONS.get(self.status, set())

    def __str__(self):
        return f"{self.number} - {self.title}"
