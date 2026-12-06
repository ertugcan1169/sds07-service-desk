"""Corrective action workflow (PLN-10; FR-40 to FR-45, FR-48, UC-18; ISO 9001:2015 clause 10.2)."""
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from quality.models import CorrectiveAction
from quality.services import compute_kpi_report
from tickets.models import AuditLog

PASSWORD = "Password123!"


@pytest.fixture
def people(db):
    def make(username, role):
        return User.objects.create_user(username=username, password=PASSWORD, role=role)

    return {
        "manager": make("ca_mgr", User.Role.MANAGER),
        "owner": make("ca_owner", User.Role.TECHNICIAN),
        "other_tech": make("ca_tech2", User.Role.TECHNICIAN),
        "end_user": make("ca_eu", User.Role.END_USER),
    }


@pytest.fixture
def action(people):
    return CorrectiveAction.objects.create(
        source=CorrectiveAction.Source.SLA_BREACH,
        source_reference="INC-00001",
        problem="Network category had 3 SLA breaches this month",
        owner=people["owner"],
        due_date=timezone.localdate() + timedelta(days=14),
    )


def _set_status(client, action, status, note=""):
    return client.post(
        reverse("quality:corrective_action_status", args=[action.pk]), {"status": status, "note": note}
    )


def test_manager_creates_corrective_action(client, people):
    client.force_login(people["manager"])
    response = client.post(reverse("quality:corrective_action_create"), {
        "source": CorrectiveAction.Source.FAILED_CHANGE,
        "source_reference": "CR-7",
        "problem": "Firewall change was rolled back",
        "owner": people["owner"].pk,
        "due_date": (timezone.localdate() + timedelta(days=10)).isoformat(),
    })

    action = CorrectiveAction.objects.get()
    assert response.status_code == 302
    assert response.url == reverse("quality:corrective_action_detail", args=[action.pk])
    assert action.status == CorrectiveAction.Status.OPEN
    assert AuditLog.objects.filter(object_type="CorrectiveAction", object_id=action.pk, field="created").exists()


@pytest.mark.parametrize("role", ["owner", "other_tech", "end_user"])
def test_only_manager_can_open_create_page(client, people, role):
    client.force_login(people[role])
    assert client.get(reverse("quality:corrective_action_create")).status_code == 403


def test_end_user_cannot_see_corrective_actions(client, people, action):
    client.force_login(people["end_user"])
    assert client.get(reverse("quality:corrective_action_list")).status_code == 403
    assert client.get(reverse("quality:corrective_action_detail", args=[action.pk])).status_code == 403


def test_technician_sees_only_own_actions(client, people, action):
    client.force_login(people["other_tech"])
    assert action.number not in client.get(reverse("quality:corrective_action_list")).content.decode()
    assert client.get(reverse("quality:corrective_action_detail", args=[action.pk])).status_code == 404

    client.force_login(people["owner"])
    assert action.number in client.get(reverse("quality:corrective_action_list")).content.decode()
    assert client.get(reverse("quality:corrective_action_detail", args=[action.pk])).status_code == 200


def test_full_lifecycle_open_to_verified(client, people, action):
    client.force_login(people["owner"])
    _set_status(client, action, CorrectiveAction.Status.IN_PROGRESS)

    # Done needs root cause and planned action first
    _set_status(client, action, CorrectiveAction.Status.DONE)
    action.refresh_from_db()
    assert action.status == CorrectiveAction.Status.IN_PROGRESS

    client.post(reverse("quality:corrective_action_update", args=[action.pk]), {
        "root_cause": "Switch firmware bug", "planned_action": "Upgrade firmware on all floor switches",
    })
    _set_status(client, action, CorrectiveAction.Status.DONE)
    action.refresh_from_db()
    assert action.status == CorrectiveAction.Status.DONE
    assert action.done_at is not None

    # The owner cannot verify their own action
    assert _set_status(client, action, CorrectiveAction.Status.VERIFIED).status_code == 403

    client.force_login(people["manager"])
    _set_status(client, action, CorrectiveAction.Status.VERIFIED)
    action.refresh_from_db()
    assert action.status == CorrectiveAction.Status.VERIFIED
    assert action.verified_by == people["manager"]
    assert action.verified_at is not None

    statuses = list(
        AuditLog.objects.filter(object_type="CorrectiveAction", object_id=action.pk, field="status")
        .order_by("timestamp", "id").values_list("new_value", flat=True)
    )
    assert statuses == ["IN_PROGRESS", "DONE", "VERIFIED"]


def test_status_cannot_skip_steps(client, people, action):
    client.force_login(people["manager"])
    _set_status(client, action, CorrectiveAction.Status.VERIFIED)
    action.refresh_from_db()
    assert action.status == CorrectiveAction.Status.OPEN


def test_manager_reopens_done_action_only_with_note(client, people, action):
    action.root_cause, action.planned_action = "Cause", "Action"
    action.status, action.done_at = CorrectiveAction.Status.DONE, timezone.now()
    action.save()
    client.force_login(people["manager"])

    _set_status(client, action, CorrectiveAction.Status.IN_PROGRESS)
    action.refresh_from_db()
    assert action.status == CorrectiveAction.Status.DONE

    _set_status(client, action, CorrectiveAction.Status.IN_PROGRESS, note="Breaches returned in week 2")
    action.refresh_from_db()
    assert action.status == CorrectiveAction.Status.IN_PROGRESS
    assert action.done_at is None
    assert AuditLog.objects.filter(
        object_type="CorrectiveAction", object_id=action.pk, field="note", new_value="Breaches returned in week 2"
    ).exists()


def test_other_technician_cannot_change_action(client, people, action):
    client.force_login(people["other_tech"])
    assert _set_status(client, action, CorrectiveAction.Status.IN_PROGRESS).status_code == 404
    response = client.post(
        reverse("quality:corrective_action_update", args=[action.pk]), {"root_cause": "x", "planned_action": "y"}
    )
    assert response.status_code == 404


def test_overdue_actions_are_highlighted_and_filterable(client, people, action):
    late = CorrectiveAction.objects.create(
        source=CorrectiveAction.Source.LOW_RATING, problem="Late action",
        owner=people["owner"], due_date=timezone.localdate() - timedelta(days=1),
    )
    assert late.is_overdue and not action.is_overdue

    client.force_login(people["manager"])
    page = client.get(reverse("quality:corrective_action_list"), {"overdue": "on"}).content.decode()
    assert late.number in page and action.number not in page
    assert "Overdue" in page


def test_list_filters_by_status_source_and_owner(client, people, action):
    other = CorrectiveAction.objects.create(
        source=CorrectiveAction.Source.OTHER, problem="Other problem", owner=people["other_tech"],
        due_date=timezone.localdate() + timedelta(days=3), status=CorrectiveAction.Status.IN_PROGRESS,
    )
    client.force_login(people["manager"])
    url = reverse("quality:corrective_action_list")

    by_source = client.get(url, {"source": "OTHER"}).content.decode()
    assert other.number in by_source and action.number not in by_source
    by_owner = client.get(url, {"owner": people["owner"].pk}).content.decode()
    assert action.number in by_owner and other.number not in by_owner
    by_status = client.get(url, {"status": "IN_PROGRESS"}).content.decode()
    assert other.number in by_status and action.number not in by_status


def test_closure_rate_counts_only_actions_done_by_due_date(people):
    today = timezone.localdate()
    base = {"source": CorrectiveAction.Source.OTHER, "problem": "p", "owner": people["owner"]}
    CorrectiveAction.objects.create(**base, due_date=today, status=CorrectiveAction.Status.DONE,
                                    done_at=timezone.now() - timedelta(days=1))
    CorrectiveAction.objects.create(**base, due_date=today - timedelta(days=5), status=CorrectiveAction.Status.DONE,
                                    done_at=timezone.now())
    CorrectiveAction.objects.create(**base, due_date=today, status=CorrectiveAction.Status.OPEN)
    CorrectiveAction.objects.create(**base, due_date=today, status=CorrectiveAction.Status.IN_PROGRESS)

    # 1 of 4 actions was Done on or before its due date
    rows = {row["code"]: row for row in compute_kpi_report()["rows"]}
    assert rows["CA_CLOSURE_RATE"]["actual"] == 25.0
