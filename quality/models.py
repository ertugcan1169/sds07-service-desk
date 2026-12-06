from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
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
    # When the owner set Done; used by the closure rate KPI ("done by their due date", Table 7.2).
    done_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # FR-42 / UC-18: Open -> In Progress -> Done -> Verified; the manager may send Done back to In Progress.
    ALLOWED_TRANSITIONS = {
        Status.OPEN: {Status.IN_PROGRESS},
        Status.IN_PROGRESS: {Status.DONE},
        Status.DONE: {Status.VERIFIED, Status.IN_PROGRESS},
        Status.VERIFIED: set(),
    }

    class Meta:
        ordering = ["due_date"]

    def __str__(self):
        return f"{self.get_source_display()}: {self.problem[:50]}"

    @property
    def number(self):
        return f"CA-{self.pk}"

    @property
    def is_overdue(self):
        """FR-43: past the due date and not yet Done or Verified."""
        return self.status in (self.Status.OPEN, self.Status.IN_PROGRESS) and self.due_date < timezone.localdate()

    @staticmethod
    def _is_manager(user):
        return user.is_superuser or user.role == user.Role.MANAGER

    def can_edit_analysis(self, user):
        """Owner or manager records root cause and planned action until the action is Done."""
        if self.status not in (self.Status.OPEN, self.Status.IN_PROGRESS):
            return False
        return self._is_manager(user) or user.pk == self.owner_id

    def check_transition(self, user, new_status, note=""):
        """Raise PermissionDenied (wrong role) or ValidationError (rule broken) if the change is not allowed."""
        is_manager = self._is_manager(user)
        if self.status == self.Status.DONE:
            # Verifying and reopening are the manager's check of effectiveness (FR-42, UC-18 4a).
            if not is_manager:
                raise PermissionDenied("Only the service desk manager can verify or reopen a Done action.")
        elif not (is_manager or user.pk == self.owner_id):
            raise PermissionDenied("Only the owner or the manager can change this action.")

        if new_status not in self.ALLOWED_TRANSITIONS.get(self.status, set()):
            raise ValidationError(f"Status cannot change from {self.get_status_display()} to {new_status}.")
        if self.status == self.Status.DONE and new_status == self.Status.IN_PROGRESS and not note.strip():
            raise ValidationError("A note is required when sending an action back to In Progress.")
        if new_status == self.Status.DONE and not (self.root_cause.strip() and self.planned_action.strip()):
            raise ValidationError("Record the root cause and planned action before setting Done.")

    def apply_transition(self, user, new_status):
        """Set the new status and its timestamps; call check_transition first."""
        now = timezone.now()
        if new_status == self.Status.DONE:
            self.done_at = now
        elif new_status == self.Status.VERIFIED:
            self.verified_by = user
            self.verified_at = now
        elif new_status == self.Status.IN_PROGRESS and self.status == self.Status.DONE:
            self.done_at = None
        self.status = new_status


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
