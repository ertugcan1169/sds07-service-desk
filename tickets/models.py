from django.conf import settings
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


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
    implemented_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title
