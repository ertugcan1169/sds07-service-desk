from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from quality.models import CorrectiveAction
from sla.models import SLABreach, SLAPolicy
from sla.services import check_sla_breaches
from tickets.models import Category, Ticket


@pytest.fixture
def sla_users(db):
    admin = User.objects.create_user(username="sla_admin", password="Password123!", role=User.Role.ADMIN)
    end_user = User.objects.create_user(username="sla_user", password="Password123!", role=User.Role.END_USER)
    manager = User.objects.create_user(username="sla_mgr", password="Password123!", role=User.Role.MANAGER)
    return {"admin": admin, "end_user": end_user, "manager": manager}


# TC-17 (Report 4, WP-22): default SLA policies are seeded
@pytest.mark.django_db
def test_default_sla_policies_seeded():
    assert SLAPolicy.objects.count() == 4
    crit = SLAPolicy.objects.get(priority=SLAPolicy.Priority.CRITICAL)
    assert crit.response_hours == 1
    assert crit.resolution_hours == 4


# TC-18 (Report 4, WP-22): only the admin can edit SLA policies
@pytest.mark.django_db
def test_non_admin_blocked_from_sla_policies(client, sla_users):
    for role_key in ("end_user", "manager"):
        client.force_login(sla_users[role_key])
        resp = client.get(reverse("sla:policy_list"))
        assert resp.status_code == 403


# TC-19 (Report 4, WP-22): SLA policy change applies only to new tickets
@pytest.mark.django_db
def test_admin_updates_sla_policy_applies_only_to_new_tickets(client, sla_users):
    cat = Category.objects.create(name="ERP")
    existing = Ticket.objects.create(
        title="Existing ticket",
        description="Before SLA update",
        category=cat,
        created_by=sla_users["end_user"],
    )
    old_resolution_due = existing.resolution_due

    client.force_login(sla_users["admin"])
    post_data = {
        "CRITICAL-response_hours": 1,
        "CRITICAL-resolution_hours": 4,
        "HIGH-response_hours": 4,
        "HIGH-resolution_hours": 8,
        "MEDIUM-response_hours": 2,
        "MEDIUM-resolution_hours": 10,
        "LOW-response_hours": 24,
        "LOW-resolution_hours": 72,
    }
    resp = client.post(reverse("sla:policy_list"), post_data)
    assert resp.status_code == 302

    existing.refresh_from_db()
    assert existing.resolution_due == old_resolution_due

    newer = Ticket.objects.create(
        title="New ticket",
        description="After SLA update",
        category=cat,
        created_by=sla_users["end_user"],
    )
    diff_hours = round((newer.resolution_due - newer.created_at).total_seconds() / 3600)
    assert diff_hours == 10


@pytest.fixture
def breach_setup(db):
    end_user = User.objects.create_user(username="br_user", password="Password123!", role=User.Role.END_USER)
    manager = User.objects.create_user(username="br_mgr", password="Password123!", role=User.Role.MANAGER)
    category = Category.objects.create(name="Network")
    return {"end_user": end_user, "manager": manager, "category": category}


def make_ticket(setup, hours_late=0, **fields):
    ticket = Ticket.objects.create(
        title="SLA test", description="SLA breach test", category=setup["category"], created_by=setup["end_user"]
    )
    if hours_late:
        past = timezone.now() - timedelta(hours=hours_late)
        Ticket.objects.filter(pk=ticket.pk).update(response_due=past, resolution_due=past, **fields)
    elif fields:
        Ticket.objects.filter(pk=ticket.pk).update(**fields)
    ticket.refresh_from_db()
    return ticket


# TC-25 (Report 5 follow-up, FR-20, FR-21): a late ticket gets breach records escalated to the manager
@pytest.mark.django_db
def test_breach_recorded_and_escalated(breach_setup):
    ticket = make_ticket(breach_setup, hours_late=2)
    new = check_sla_breaches()
    assert len(new) == 2
    types = set(SLABreach.objects.filter(ticket=ticket).values_list("breach_type", flat=True))
    assert types == {SLABreach.BreachType.RESPONSE, SLABreach.BreachType.RESOLUTION}
    for breach in new:
        assert breach.escalated_to == breach_setup["manager"]
        assert breach.escalated_at is not None


# TC-26 (FR-20): a ticket within its SLA has no breach
@pytest.mark.django_db
def test_no_breach_within_sla(breach_setup):
    make_ticket(breach_setup)
    assert check_sla_breaches() == []
    assert SLABreach.objects.count() == 0


# TC-27 (FR-20): running the check again does not duplicate breaches
@pytest.mark.django_db
def test_breach_not_duplicated(breach_setup):
    make_ticket(breach_setup, hours_late=2)
    check_sla_breaches()
    assert check_sla_breaches() == []
    assert SLABreach.objects.count() == 2


# TC-28 (FR-20): only the target that was missed counts as a breach
@pytest.mark.django_db
def test_only_missed_target_is_breach(breach_setup):
    now = timezone.now()
    make_ticket(
        breach_setup,
        response_due=now - timedelta(hours=3),
        first_response_at=now - timedelta(hours=4),
        resolution_due=now - timedelta(hours=1),
    )
    check_sla_breaches()
    assert list(SLABreach.objects.values_list("breach_type", flat=True)) == [SLABreach.BreachType.RESOLUTION]


# TC-29 (FR-44): 3 breaches in one category in a month open one SLA corrective action owned by the manager
@pytest.mark.django_db
def test_three_breaches_open_one_corrective_action(breach_setup):
    now = timezone.now()
    make_ticket(breach_setup, resolution_due=now - timedelta(hours=1))
    make_ticket(breach_setup, resolution_due=now - timedelta(hours=1))
    check_sla_breaches()
    assert CorrectiveAction.objects.count() == 0

    make_ticket(breach_setup, resolution_due=now - timedelta(hours=1))
    check_sla_breaches()
    make_ticket(breach_setup, resolution_due=now - timedelta(hours=1))
    check_sla_breaches()

    actions = CorrectiveAction.objects.filter(source=CorrectiveAction.Source.SLA_BREACH)
    assert actions.count() == 1
    assert actions.get().owner == breach_setup["manager"]
    assert actions.get().status == CorrectiveAction.Status.OPEN
