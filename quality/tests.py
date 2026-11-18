from datetime import date
from decimal import Decimal

import pytest
from django.core.management import call_command

from accounts.models import User
from quality.management.commands.load_kpi_targets import KPI_TARGETS
from quality.models import CorrectiveAction, KPITarget


@pytest.mark.django_db
def test_load_kpi_targets_matches_table_7_2():
    call_command("load_kpi_targets")
    assert KPITarget.objects.count() == 8
    assert KPITarget.objects.get(code="SLA_COMPLIANCE_RATE").target == Decimal("90")
    assert KPITarget.objects.get(code="FIRST_RESPONSE_TIME").direction == KPITarget.Direction.LOWER
    assert KPITarget.objects.get(code="OPEN_TICKETS_BY_PRIORITY").target is None


@pytest.mark.django_db
def test_load_kpi_targets_can_run_twice():
    call_command("load_kpi_targets")
    KPITarget.objects.filter(code="CHANGE_SUCCESS_RATE").update(target=Decimal("50"))
    call_command("load_kpi_targets")
    assert KPITarget.objects.count() == len(KPI_TARGETS)
    assert KPITarget.objects.get(code="CHANGE_SUCCESS_RATE").target == Decimal("90")


@pytest.mark.django_db
def test_corrective_action_defaults_to_open():
    owner = User.objects.create_user(username="tech1", password="pass12345", role=User.Role.TECHNICIAN)
    action = CorrectiveAction.objects.create(
        source=CorrectiveAction.Source.FAILED_CHANGE,
        source_reference="CR-1",
        problem="Change rolled back",
        owner=owner,
        due_date=date(2026, 12, 1),
    )
    assert action.status == CorrectiveAction.Status.OPEN
    assert action.verified_by is None
    assert action.created_at is not None
