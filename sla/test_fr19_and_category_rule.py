"""FR-19 at-risk warning and the per-category FR-44 breach rule (SRS 3.3, 3.7; ISO 9001:2015 clauses 8.5.1, 10.2)."""
from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from quality.models import CorrectiveAction
from sla.models import SLAAtRisk, SLABreach
from sla.services import check_sla_breaches, flag_at_risk_tickets
from tickets.models import Category, Ticket


@pytest.fixture
def setup(db):
    return {
        "end_user": User.objects.create_user(username="r_user", password="Password123!", role=User.Role.END_USER),
        "tech": User.objects.create_user(
            username="r_tech", password="Password123!", role=User.Role.TECHNICIAN, email="tech@example.com"
        ),
        "manager": User.objects.create_user(username="r_mgr", password="Password123!", role=User.Role.MANAGER),
        "network": Category.objects.create(name="Network"),
        "email": Category.objects.create(name="Email"),
    }


def ticket_with_time_used(setup, used, total_hours=10, category="network", **fields):
    """A ticket whose resolution window is `total_hours` long and of which `used` (0..1+) has passed."""
    now = timezone.now()
    created = now - timedelta(hours=total_hours * used)
    ticket = Ticket.objects.create(
        title="At risk test", description="d", category=setup[category], created_by=setup["end_user"],
        assigned_to=setup["tech"], status=Ticket.Status.IN_PROGRESS,
    )
    Ticket.objects.filter(pk=ticket.pk).update(
        created_at=created,
        response_due=created + timedelta(hours=total_hours * 2),  # keep the response target out of the way
        resolution_due=created + timedelta(hours=total_hours),
        **fields,
    )
    ticket.refresh_from_db()
    return ticket


# TC-30 (FR-19): at 80 % of the resolution time the ticket is marked at risk and the technician notified once
def test_ticket_at_80_percent_is_flagged_and_technician_notified(setup):
    ticket = ticket_with_time_used(setup, used=0.85)

    flag_at_risk_tickets()

    flag = SLAAtRisk.objects.get(ticket=ticket)
    assert flag.notified_user == setup["tech"]
    assert flag.notified_at is not None
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["tech@example.com"]
    assert ticket.number in mail.outbox[0].subject

    flag_at_risk_tickets()  # second run: no new flag, no second e-mail
    assert SLAAtRisk.objects.count() == 1
    assert len(mail.outbox) == 1


# TC-31 (FR-19): below 80 % nothing happens, and resolved tickets are never flagged
def test_ticket_below_80_percent_or_resolved_is_not_flagged(setup):
    ticket_with_time_used(setup, used=0.5)
    ticket_with_time_used(setup, used=0.95, status=Ticket.Status.RESOLVED, resolved_at=timezone.now())

    flag_at_risk_tickets()
    assert not SLAAtRisk.objects.exists()
    assert mail.outbox == []


# TC-32 (FR-19): an unassigned ticket is still marked, without a notification
def test_unassigned_ticket_is_flagged_without_notification(setup):
    ticket = ticket_with_time_used(setup, used=0.9, assigned_to=None)

    flag_at_risk_tickets()
    flag = SLAAtRisk.objects.get(ticket=ticket)
    assert flag.notified_user is None
    assert mail.outbox == []


# TC-33 (FR-19): the scheduled SLA check also flags at-risk tickets, and the ticket pages show it
def test_sla_check_flags_and_pages_show_at_risk(setup, client):
    ticket = ticket_with_time_used(setup, used=0.9)
    assert check_sla_breaches() == []  # at risk, not yet breached
    assert SLAAtRisk.objects.filter(ticket=ticket).exists()

    client.force_login(setup["tech"])
    assert "SLA at risk" in client.get(reverse("tickets:ticket_detail", args=[ticket.pk])).content.decode()
    assert "At risk" in client.get(reverse("tickets:ticket_list")).content.decode()


# TC-34 (FR-44, variance V-01 closed): breaches are counted per category, not across categories
def test_breach_rule_counts_per_category(setup):
    now = timezone.now()

    def late(category):
        return ticket_with_time_used(setup, used=1.2, category=category)

    late("network"), late("network"), late("email"), late("email")
    check_sla_breaches(now)
    assert SLABreach.objects.count() == 4
    assert not CorrectiveAction.objects.filter(source=CorrectiveAction.Source.SLA_BREACH).exists()

    late("network")
    check_sla_breaches(now)
    actions = CorrectiveAction.objects.filter(source=CorrectiveAction.Source.SLA_BREACH)
    assert actions.count() == 1
    action = actions.get()
    assert action.source_reference.endswith(f"-CAT{setup['network'].pk}")
    assert "Network" in action.problem
    assert action.owner == setup["manager"]
