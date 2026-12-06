"""Audit trail verification (WP-17, WP-18; ISO 9001:2015 clause 7.5.3, SRS 3.9 AuditLog)."""
import pytest
from django.contrib.admin.sites import site
from django.test import RequestFactory
from django.urls import reverse

from accounts.models import User
from tickets.models import AuditLog, Category, ImmutableRecordError, Ticket


@pytest.fixture
def setup(db):
    end_user = User.objects.create_user(username="eu_audit", password="Password123!", role=User.Role.END_USER)
    tech = User.objects.create_user(username="tech_audit", password="Password123!", role=User.Role.TECHNICIAN)
    manager = User.objects.create_user(username="mgr_audit", password="Password123!", role=User.Role.MANAGER)
    category = Category.objects.create(name="Hardware")
    ticket = Ticket.objects.create(title="Laptop slow", description="Very slow", category=category, created_by=end_user)
    return {"end_user": end_user, "tech": tech, "manager": manager, "category": category, "ticket": ticket}


def _update(client, data, ticket, **changes):
    payload = {
        "category": data["category"].id,
        "priority": ticket.priority,
        "assigned_to": ticket.assigned_to_id or "",
        "status": ticket.status,
    }
    payload.update(changes)
    return client.post(reverse("tickets:ticket_update", args=[ticket.pk]), payload)


def test_assignment_and_status_changes_write_audit_entries(client, setup):
    ticket = setup["ticket"]
    client.force_login(setup["manager"])

    _update(client, setup, ticket, assigned_to=setup["tech"].id)
    ticket.refresh_from_db()
    _update(client, setup, ticket, status=Ticket.Status.IN_PROGRESS)

    logs = AuditLog.objects.filter(object_type="Ticket", object_id=ticket.pk)
    assignment = logs.get(field="assigned_to")
    assert assignment.old_value == "Unassigned"
    assert assignment.new_value == str(setup["tech"])
    assert assignment.user == setup["manager"]
    assert assignment.timestamp is not None

    status = logs.get(field="status")
    assert (status.old_value, status.new_value) == (Ticket.Status.OPEN, Ticket.Status.IN_PROGRESS)


def test_unchanged_fields_are_not_logged(client, setup):
    ticket = setup["ticket"]
    client.force_login(setup["manager"])
    _update(client, setup, ticket, assigned_to=setup["tech"].id)

    fields = set(AuditLog.objects.filter(object_id=ticket.pk).values_list("field", flat=True))
    assert fields == {"assigned_to"}


def test_audit_entry_cannot_be_updated_or_deleted(setup):
    entry = AuditLog.objects.create(
        object_type="Ticket", object_id=setup["ticket"].pk, field="status",
        old_value="OPEN", new_value="IN_PROGRESS", user=setup["manager"],
    )

    entry.new_value = "CLOSED"
    with pytest.raises(ImmutableRecordError):
        entry.save()
    with pytest.raises(ImmutableRecordError):
        entry.delete()
    with pytest.raises(ImmutableRecordError):
        AuditLog.objects.filter(pk=entry.pk).update(new_value="CLOSED")
    with pytest.raises(ImmutableRecordError):
        AuditLog.objects.all().delete()

    entry.refresh_from_db()
    assert entry.new_value == "IN_PROGRESS"


def test_admin_has_no_add_change_or_delete_for_audit_log(setup):
    superuser = User.objects.create_superuser(username="root_audit", password="Password123!")
    request = RequestFactory().get("/admin/")
    request.user = superuser
    model_admin = site._registry[AuditLog]

    assert model_admin.has_view_permission(request)
    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request)
    assert not model_admin.has_delete_permission(request)


def test_action_type_is_recorded_for_each_entry(client, setup):
    """Report 3, WP-17: each entry stores the action type besides actor, time and old/new values."""
    ticket = setup["ticket"]
    client.force_login(setup["manager"])
    _update(client, setup, ticket, assigned_to=setup["tech"].id)
    ticket.refresh_from_db()
    _update(client, setup, ticket, status=Ticket.Status.IN_PROGRESS, priority=Ticket.Priority.HIGH)

    actions = dict(AuditLog.objects.filter(object_id=ticket.pk).values_list("field", "action"))
    assert actions == {
        "assigned_to": AuditLog.Action.ASSIGNMENT,
        "status": AuditLog.Action.STATUS_CHANGE,
        "priority": AuditLog.Action.UPDATE,
    }
