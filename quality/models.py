from django.conf import settings
from django.db import models
from django.utils import timezone


class KPITarget(models.Model):
    """Target value for one KPI from SRS Table 7.2 (ISO 9001:2015 clause 9.1.1)."""

    class Direction(models.TextChoices):
        HIGHER = "HIGHER", "Higher is better"
        LOWER = "LOWER", "Lower is better"

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    target = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    unit = models.CharField(max_length=20)
    direction = models.CharField(max_length=10, choices=Direction.choices, blank=True)

    class Meta:
        ordering = ["code"]
        verbose_name = "KPI target"

    def __str__(self):
        return self.name


class CorrectiveAction(models.Model):
    """Corrective action record (SRS 3.7, PR-05; ISO 9001:2015 clause 10.2)."""

    class Source(models.TextChoices):
        SLA_BREACH = "SLA_BREACH", "SLA breach"
        LOW_RATING = "LOW_RATING", "Low satisfaction rating"
        FAILED_CHANGE = "FAILED_CHANGE", "Failed change"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        DONE = "DONE", "Done"
        VERIFIED = "VERIFIED", "Verified"

    source = models.CharField(max_length=20, choices=Source.choices)
    source_reference = models.CharField(max_length=100, blank=True)
    problem = models.TextField()
    root_cause = models.TextField(blank=True)
    planned_action = models.TextField(blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="corrective_actions",
    )
    due_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="verified_corrective_actions",
        null=True,
        blank=True,
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_date"]

    def __str__(self):
        return f"{self.get_source_display()}: {self.problem[:50]}"


class Procedure(models.Model):
    """Versioned documented procedure page (SRS 3.8, Section 8, FR-49..FR-51; ISO 9001 clause 7.5)."""

    code = models.CharField(max_length=20)
    title = models.CharField(max_length=200)
    version = models.PositiveIntegerField(default=1)
    content = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="authored_procedures",
        null=True,
        blank=True,
    )
    approved_at = models.DateTimeField(default=timezone.now)
    change_note = models.CharField(max_length=255, blank=True)
    is_current = models.BooleanField(default=True)

    class Meta:
        ordering = ["code", "-version"]
        unique_together = ("code", "version")

    def __str__(self):
        return f"{self.code} – {self.title} (v{self.version})"
