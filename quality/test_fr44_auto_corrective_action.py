"""FR-44 (first part): a failed or rolled-back change opens a corrective action automatically.

SRS 3.7 FR-44, procedure PR-03 step 4, ISO 9001:2015 clause 10.2. The second part of FR-44
(3 or more SLA breaches in one category per month) needs the SLA breach records of FR-20.
"""
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from quality.models import CorrectiveAction
from quality.services import AUTO_CA_DUE_DAYS, open_corrective_action_for_failed_change
from tickets.models import AuditLog, ChangeRequest

PASSWORD = "Password123!"


@pytest.fixture
def people(db):
    return {
        "tech": User.objects.create_user(username="fr44_tech", password=PASSWORD, role=User.Role.TECHNICIAN),
        "manager": User.objects.create_user(username="fr44_mgr", password=PASSWORD, role=User.Role.MANAGER),
    }


@pytest.fixture
def approved_change(people):
    return ChangeRequest.objects.create(
        title="Firewall rule update",
        description="Open port for the new HR system",
        reason="HR system go-live",
        affected_service="Corporate firewall",
        change_type=ChangeRequest.ChangeType.NORMAL,
        risk=ChangeRequest.Risk.MEDIUM,
        backout_plan="Restore previous rule set",
        planned_date=timezone.now() + timedelta(days=1),
        requested_by=people["tech"],
        approver=people["manager"],
        status=ChangeRequest.Status.APPROVED,
    )


def _implement(client, change, result):
    return client.post(
        reverse("tickets:change_implement", args=[change.pk]), {"result": result, "note": "done"}
    )


@pytest.mark.parametrize("result", [ChangeRequest.Result.FAILED, ChangeRequest.Result.ROLLED_BACK])
def test_failed_or_rolled_back_change_opens_corrective_action(client, people, approved_change, result):
    client.force_login(people["tech"])
    _implement(client, approved_change, result)

    action = CorrectiveAction.objects.get()
    assert action.source == CorrectiveAction.Source.FAILED_CHANGE
    assert action.source_reference == approved_change.number
    assert action.status == CorrectiveAction.Status.OPEN
    assert action.owner == people["manager"]  # the approver owns the follow-up
    assert action.due_date == timezone.localdate() + timedelta(days=AUTO_CA_DUE_DAYS)
    assert approved_change.number in action.problem
    assert AuditLog.objects.filter(
        object_type="CorrectiveAction", object_id=action.pk, field="created", user=people["tech"]
    ).exists()


def test_successful_change_opens_no_corrective_action(client, people, approved_change):
    client.force_login(people["tech"])
    _implement(client, approved_change, ChangeRequest.Result.SUCCESSFUL)
    assert not CorrectiveAction.objects.exists()


def test_only_one_corrective_action_per_change(people, approved_change):
    approved_change.result = ChangeRequest.Result.FAILED
    approved_change.save()

    first = open_corrective_action_for_failed_change(approved_change, people["tech"])
    second = open_corrective_action_for_failed_change(approved_change, people["tech"])
    assert first == second
    assert CorrectiveAction.objects.count() == 1


def test_requester_owns_action_when_change_has_no_approver(people, approved_change):
    approved_change.approver = None
    approved_change.result = ChangeRequest.Result.ROLLED_BACK
    approved_change.save()

    action = open_corrective_action_for_failed_change(approved_change, people["tech"])
    assert action.owner == people["tech"]


def test_auto_action_counts_in_failed_change_list_for_manager(client, people, approved_change):
    client.force_login(people["tech"])
    _implement(client, approved_change, ChangeRequest.Result.FAILED)

    client.force_login(people["manager"])
    page = client.get(reverse("quality:corrective_action_list"), {"source": "FAILED_CHANGE"}).content.decode()
    assert approved_change.number in page
