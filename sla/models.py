from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class SLAPolicy(models.Model):
    class Priority(models.TextChoices):
        CRITICAL = "CRITICAL", "Critical"
        HIGH = "HIGH", "High"
        MEDIUM = "MEDIUM", "Medium"
        LOW = "LOW", "Low"

    DEFAULT_TARGETS = {
        Priority.CRITICAL: (1, 4),
        Priority.HIGH: (4, 8),
        Priority.MEDIUM: (8, 24),
        Priority.LOW: (24, 72),
    }

    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        unique=True,
    )
    response_hours = models.PositiveIntegerField(help_text="Target first response time in hours")
    resolution_hours = models.PositiveIntegerField(help_text="Target resolution time in hours")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "SLA Policy"
        verbose_name_plural = "SLA Policies"
        ordering = ["id"]

    def __str__(self):
        return f"{self.get_priority_display()} ({self.response_hours}h / {self.resolution_hours}h)"

    @classmethod
    def get_deadlines(cls, priority, base_time):
        policy = cls.objects.filter(priority=priority).first()
        if policy:
            resp_h, res_h = policy.response_hours, policy.resolution_hours
        else:
            resp_h, res_h = cls.DEFAULT_TARGETS.get(priority, (8, 24))
        return (
            base_time + timedelta(hours=resp_h),
            base_time + timedelta(hours=res_h),
        )


class SLABreach(models.Model):
    """SLA breach record (SRS 3.3, FR-19..FR-21). One record per ticket and breach type."""

    class BreachType(models.TextChoices):
        RESPONSE = "RESPONSE", "First response"
        RESOLUTION = "RESOLUTION", "Resolution"

    ticket = models.ForeignKey("tickets.Ticket", on_delete=models.CASCADE, related_name="sla_breaches")
    breach_type = models.CharField(max_length=20, choices=BreachType.choices)
    due_at = models.DateTimeField()
    detected_at = models.DateTimeField(default=timezone.now)
    escalated_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sla_escalations",
        null=True,
        blank=True,
    )
    escalated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "SLA Breach"
        verbose_name_plural = "SLA Breaches"
        ordering = ["-detected_at"]
        constraints = [
            models.UniqueConstraint(fields=["ticket", "breach_type"], name="unique_sla_breach_per_ticket_type"),
        ]

    def __str__(self):
        return f"{self.ticket.number} - {self.get_breach_type_display()} SLA breach"


class SLAAtRisk(models.Model):
    """FR-19: a ticket that has used 80 % of its resolution time without being resolved.

    One record per ticket: the ticket is marked once and the assigned technician is notified once.
    """

    ticket = models.OneToOneField("tickets.Ticket", on_delete=models.CASCADE, related_name="sla_at_risk")
    flagged_at = models.DateTimeField(default=timezone.now)
    notified_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sla_at_risk_notifications",
        null=True,
        blank=True,
    )
    notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "SLA at-risk ticket"
        verbose_name_plural = "SLA at-risk tickets"
        ordering = ["-flagged_at"]

    def __str__(self):
        return f"{self.ticket.number} - SLA at risk"
