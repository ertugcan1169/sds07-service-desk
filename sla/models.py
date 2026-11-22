from datetime import timedelta

from django.db import models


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
