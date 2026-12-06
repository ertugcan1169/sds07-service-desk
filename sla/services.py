"""SLA breach detection, escalation and automatic corrective action (SRS 3.3, FR-19..FR-21, FR-44)."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from accounts.models import User
from quality.models import CorrectiveAction
from tickets.models import Ticket

from .models import SLABreach

MONTHLY_BREACH_THRESHOLD = 3  # FR-44: 3 breaches in a month open a corrective action
CORRECTIVE_ACTION_DAYS = 30


def get_escalation_manager():
    """FR-21: breaches are escalated to the service desk manager."""
    return User.objects.filter(role=User.Role.MANAGER, is_active=True).order_by("id").first()


def _is_late(due, done_at, now):
    if due is None:
        return False
    return (done_at or now) > due


def _breaches_for(ticket, now):
    """FR-19: a target is breached if it was met after its due time, or is still unmet after it."""
    found = []
    if _is_late(ticket.response_due, ticket.first_response_at, now):
        found.append((SLABreach.BreachType.RESPONSE, ticket.response_due))
    if _is_late(ticket.resolution_due, ticket.resolved_at, now):
        found.append((SLABreach.BreachType.RESOLUTION, ticket.resolution_due))
    return found


def month_start(now):
    local = timezone.localtime(now)
    return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def open_corrective_action_if_needed(now, manager):
    """FR-44: open one SLA corrective action per month once the breach count reaches the threshold."""
    start = month_start(now)
    count = SLABreach.objects.filter(detected_at__gte=start).count()
    if count < MONTHLY_BREACH_THRESHOLD or manager is None:
        return None
    reference = f"SLA-{start:%Y-%m}"
    action, _ = CorrectiveAction.objects.get_or_create(
        source=CorrectiveAction.Source.SLA_BREACH,
        source_reference=reference,
        defaults={
            "problem": f"{count} SLA breaches in {start:%Y-%m} (threshold: {MONTHLY_BREACH_THRESHOLD}).",
            "owner": manager,
            "due_date": timezone.localdate(now) + timedelta(days=CORRECTIVE_ACTION_DAYS),
        },
    )
    return action


@transaction.atomic
def check_sla_breaches(now=None):
    """Record new breaches (FR-20), escalate them (FR-21) and apply the FR-44 rule. Returns the new breaches."""
    now = now or timezone.now()
    manager = get_escalation_manager()
    new_breaches = []
    for ticket in Ticket.objects.filter(resolution_due__isnull=False):
        for breach_type, due in _breaches_for(ticket, now):
            breach, created = SLABreach.objects.get_or_create(
                ticket=ticket,
                breach_type=breach_type,
                defaults={
                    "due_at": due,
                    "detected_at": now,
                    "escalated_to": manager,
                    "escalated_at": now if manager else None,
                },
            )
            if created:
                new_breaches.append(breach)
    if new_breaches:
        open_corrective_action_if_needed(now, manager)
    return new_breaches
