import pytest
from django.urls import reverse

from accounts.models import User
from sla.models import SLAPolicy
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
