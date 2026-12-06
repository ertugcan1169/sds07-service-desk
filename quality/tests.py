from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from quality.management.commands.load_kpi_targets import KPI_TARGETS
from quality.models import CorrectiveAction, KPITarget, Procedure
from sla.models import SLAPolicy
from tickets.models import Category, ChangeRequest, Ticket


# TC-20 (Report 5, WP-26): PR-01 to PR-06 and KPI targets are seeded
@pytest.mark.django_db
def test_seed_procedures_and_kpi_targets_present():
    # Migration seeds PR-01..PR-06 and 8 KPI targets from SRS Table 7.2
    assert Procedure.objects.filter(is_current=True).count() == 6
    assert set(Procedure.objects.values_list("code", flat=True)) == {
        "PR-01", "PR-02", "PR-03", "PR-04", "PR-05", "PR-06",
    }
    call_command("load_kpi_targets")
    assert KPITarget.objects.count() == len(KPI_TARGETS)
    assert KPITarget.objects.get(code="SLA_COMPLIANCE_RATE").target == Decimal("90")


# TC-21 (Report 5, WP-26): staff can read procedures, end user gets 403
@pytest.mark.django_db
def test_staff_can_read_procedures_but_end_user_forbidden(client):
    User.objects.create_user(username="eu_proc", password="pass12345", role=User.Role.END_USER)
    User.objects.create_user(username="tech_proc", password="pass12345", role=User.Role.TECHNICIAN)

    client.login(username="eu_proc", password="pass12345")
    res_eu = client.get(reverse("quality:procedure_list"))
    assert res_eu.status_code == 403

    client.login(username="tech_proc", password="pass12345")
    res_list = client.get(reverse("quality:procedure_list"))
    assert res_list.status_code == 200
    assert "PR-01" in res_list.content.decode()

    res_detail = client.get(reverse("quality:procedure_detail", args=["PR-01"]))
    assert res_detail.status_code == 200
    assert "Incident handling" in res_detail.content.decode()


# TC-22 (Report 5, WP-26): admin publishes a new version; history is kept
@pytest.mark.django_db
def test_admin_can_publish_new_procedure_version_and_history_is_kept(client):
    User.objects.create_user(username="tech_v", password="pass12345", role=User.Role.TECHNICIAN)
    admin = User.objects.create_user(username="admin_v", password="pass12345", role=User.Role.ADMIN)

    # Technician cannot publish
    client.login(username="tech_v", password="pass12345")
    res_forbidden = client.get(reverse("quality:procedure_publish", args=["PR-02"]))
    assert res_forbidden.status_code == 403

    # Admin publishes v2 (PR-02 is still at its seeded v1)
    client.login(username="admin_v", password="pass12345")
    res_post = client.post(
        reverse("quality:procedure_publish", args=["PR-02"]),
        data={
            "title": "SLA monitoring and escalation (Updated)",
            "content": "Updated SLA escalation steps.",
            "change_note": "Clarified escalation times",
        },
    )
    assert res_post.status_code == 302

    versions = Procedure.objects.filter(code="PR-02").order_by("-version")
    assert versions.count() == 2
    assert versions[0].version == 2
    assert versions[0].is_current is True
    assert versions[0].author == admin
    assert versions[0].change_note == "Clarified escalation times"
    assert versions[1].version == 1
    assert versions[1].is_current is False

    # Viewing historical v1 works via query param
    res_v1 = client.get(reverse("quality:procedure_detail", args=["PR-02"]) + "?version=1")
    assert res_v1.status_code == 200
    assert "Archived Version" in res_v1.content.decode()


# TC-23 (Report 5, WP-26): procedure links on ticket, change and CA pages
@pytest.mark.django_db
def test_procedure_links_appear_on_ticket_change_and_corrective_action_pages(client):
    manager = User.objects.create_user(username="mgr_link", password="pass12345", role=User.Role.MANAGER)
    cat = Category.objects.create(name="Network", procedure_code="PR-01")
    ticket = Ticket.objects.create(
        title="Router packet loss",
        description="High latency",
        category=cat,
        created_by=manager,
    )
    cr = ChangeRequest.objects.create(
        title="Upgrade switch",
        description="Firmware update",
        reason="Security patch",
        affected_service="Core LAN",
        change_type=ChangeRequest.ChangeType.NORMAL,
        risk=ChangeRequest.Risk.LOW,
        backout_plan="Revert image",
        planned_date=timezone.now() + timedelta(days=1),
        requested_by=manager,
    )
    CorrectiveAction.objects.create(
        source=CorrectiveAction.Source.SLA_BREACH,
        source_reference=ticket.number,
        problem="Repeated network breach",
        owner=manager,
        due_date=date.today() + timedelta(days=7),
    )

    client.login(username="mgr_link", password="pass12345")

    res_ticket = client.get(reverse("tickets:ticket_detail", args=[ticket.pk]))
    assert reverse("quality:procedure_detail", args=["PR-01"]) in res_ticket.content.decode()

    res_change = client.get(reverse("tickets:change_detail", args=[cr.pk]))
    assert reverse("quality:procedure_detail", args=["PR-03"]) in res_change.content.decode()

    res_ca = client.get(reverse("quality:corrective_action_list"))
    assert reverse("quality:procedure_detail", args=["PR-05"]) in res_ca.content.decode()


# TC-24 (Report 5, WP-26): manager KPI report and CSV/PDF export
@pytest.mark.django_db
def test_manager_kpi_report_and_csv_pdf_exports(client):
    manager = User.objects.create_user(username="mgr_kpi", password="pass12345", role=User.Role.MANAGER)
    tech = User.objects.create_user(username="tech_kpi", password="pass12345", role=User.Role.TECHNICIAN)
    SLAPolicy.objects.get_or_create(
        priority=Ticket.Priority.MEDIUM,
        defaults={"response_minutes": 240, "resolution_minutes": 1440},
    )
    cat = Category.objects.create(name="Email", procedure_code="PR-01")
    now = timezone.now()
    Ticket.objects.create(
        title="Mailbox quota",
        description="Increase quota",
        category=cat,
        priority=Ticket.Priority.MEDIUM,
        status=Ticket.Status.RESOLVED,
        created_by=manager,
        assigned_to=tech,
        first_response_at=now + timedelta(minutes=30),
        resolved_at=now + timedelta(hours=2),
    )

    # Technician forbidden from manager KPI export
    client.login(username="tech_kpi", password="pass12345")
    assert client.get(reverse("quality:kpi_report")).status_code == 403

    # Manager views report & downloads CSV and PDF
    client.login(username="mgr_kpi", password="pass12345")
    res_page = client.get(reverse("quality:kpi_report"))
    assert res_page.status_code == 200
    assert "SLA compliance rate" in res_page.content.decode()

    res_csv = client.get(reverse("quality:kpi_export_csv"))
    assert res_csv.status_code == 200
    assert "text/csv" in res_csv["Content-Type"]
    csv_text = res_csv.content.decode("utf-8")
    assert "SLA_COMPLIANCE_RATE" in csv_text
    assert "100.0%" in csv_text

    res_pdf = client.get(reverse("quality:kpi_export_pdf"))
    assert res_pdf.status_code == 200
    assert res_pdf["Content-Type"] == "application/pdf"
    assert res_pdf.content.startswith(b"%PDF-1.4")
