"""SLA at-risk warning, breach detection, escalation and automatic corrective action (SRS 3.3, FR-19..FR-21, FR-44)."""

from datetime import timedelta

from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from accounts.models import User
from quality.models import CorrectiveAction
from tickets.models import Ticket

from .models import SLAAtRisk, SLABreach

MONTHLY_BREACH_THRESHOLD = 3  # FR-44: 3 breaches in one category in a month open a corrective action
AT_RISK_FRACTION = 0.8  # FR-19: warn when 80 % of the resolution time has passed
CORRECTIVE_ACTION_DAYS = 30


def get_escalation_manager():
    """FR-21: breaches are escalated to the service desk manager."""
    return User.objects.filter(role=User.Role.MANAGER, is_active=True).order_by("id").first()


def _is_late(due, done_at, now):
    if due is None:
        return False
    return (done_at or now) > due


def _breaches_for(ticket, now):
    """FR-20: a target is breached if it was met after its due time, or is still unmet after it."""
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
    """FR-44: open one SLA corrective action per category and month once that category reaches the threshold.

    Returns the corrective actions for the categories that are at or over the threshold this month.
    """
    if manager is None:
        return []
    start = month_start(now)
    per_category = (
        SLABreach.objects.filter(detected_at__gte=start)
        .values("ticket__category", "ticket__category__name")
        .annotate(breaches=Count("id"))
        .filter(breaches__gte=MONTHLY_BREACH_THRESHOLD)
    )
    actions = []
    for row in per_category:
        action, _ = CorrectiveAction.objects.get_or_create(
            source=CorrectiveAction.Source.SLA_BREACH,
            source_reference=f"SLA-{start:%Y-%m}-CAT{row['ticket__category']}",
            defaults={
                "problem": (
                    f"{row['breaches']} SLA breaches in category {row['ticket__category__name']} in "
                    f"{start:%Y-%m} (threshold: {MONTHLY_BREACH_THRESHOLD})."
                ),
                "owner": manager,
                "due_date": timezone.localdate(now) + timedelta(days=CORRECTIVE_ACTION_DAYS),
            },
        )
        actions.append(action)
    return actions


def at_risk_from(ticket):
    """FR-19: the moment at which 80 % of the ticket's resolution time has passed."""
    return ticket.created_at + (ticket.resolution_due - ticket.created_at) * AT_RISK_FRACTION


def flag_at_risk_tickets(now=None):
    """FR-19: mark unresolved tickets that used 80 % of their resolution time and notify the technician once."""
    now = now or timezone.now()
    candidates = (
        Ticket.objects.filter(resolution_due__isnull=False, resolved_at__isnull=True, sla_at_risk__isnull=True)
        .exclude(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED])
        .select_related("assigned_to")
    )
    flagged = []
    for ticket in candidates:
        if now < at_risk_from(ticket):
            continue
        technician = ticket.assigned_to
        notified = bool(technician and technician.email)
        if notified:
            send_mail(
                subject=f"[SDS-07] {ticket.number} is at risk of missing its SLA",
                message=(
                    f"Ticket {ticket.number} \"{ticket.title}\" has used 80 % of its resolution time.\n"
                    f"Resolution due: {timezone.localtime(ticket.resolution_due):%Y-%m-%d %H:%M}."
                ),
                from_email=None,
                recipient_list=[technician.email],
                fail_silently=True,
            )
        flagged.append(SLAAtRisk.objects.create(
            ticket=ticket,
            flagged_at=now,
            notified_user=technician if notified else None,
            notified_at=now if notified else None,
        ))
    return flagged


@transaction.atomic
def check_sla_breaches(now=None):
    """Flag at-risk tickets (FR-19), record new breaches (FR-20), escalate them (FR-21) and apply the FR-44 rule.

    Returns the new breaches.
    """
    now = now or timezone.now()
    flag_at_risk_tickets(now)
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
