"""NFR-14: every KPI equals the value calculated by hand from the same data, to one decimal place.

Fixed set of 5 tickets (times in hours after creation):

| Ticket | Status      | First response | Resolved | Resolution due | Survey (speed, quality, comm.) |
|--------|-------------|----------------|----------|----------------|--------------------------------|
| T1     | Closed      | 1              | 10       | 24             | 5, 5, 5 -> overall 5           |
| T2     | Closed      | 2              | 30       | 24 (missed)    | 4, 3, 3 -> overall 3           |
| T3     | Resolved    | 0.5            | 5        | 8              | -                              |
| T4     | In Progress | 3              | -        | 24             | -                              |
| T5     | Open        | -              | -        | 24             | -                              |

Hand calculation (formulas from SRS Table 7.2):
- SLA compliance rate     = resolved on time / resolved = 2 / 3 * 100      = 66.7 %
- Average resolution time = (10 + 30 + 5) / 3                              = 15.0 h
- First response time     = (1 + 2 + 0.5 + 3) / 4                          = 1.6 h
- Satisfaction score      = (5 + 3) / 2                                    = 4.0
- Survey response rate    = answered surveys / closed tickets = 2 / 2      = 100.0 %
- Open tickets            = tickets not Closed (T3, T4, T5)                = 3
"""
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from quality.models import Survey
from quality.services import TREND_CODES, compute_kpi_report, compute_monthly_trend
from tickets.models import Category, Ticket

S = Ticket.Status

TICKETS = [
    # name, status, first response h, resolved h, closed h, resolution due h, survey
    ("T1", S.CLOSED, 1, 10, 20, 24, (5, 5, 5)),
    ("T2", S.CLOSED, 2, 30, 40, 24, (4, 3, 3)),
    ("T3", S.RESOLVED, 0.5, 5, None, 8, None),
    ("T4", S.IN_PROGRESS, 3, None, None, 24, None),
    ("T5", S.OPEN, None, None, None, 24, None),
]


@pytest.fixture
def five_tickets(db):
    user = User.objects.create_user(username="nfr14", password="Password123!")
    category = Category.objects.create(name="NFR-14")
    base = timezone.now() - timedelta(days=10)

    def at(hours):
        return base + timedelta(hours=hours) if hours is not None else None

    for name, status, response_h, resolved_h, closed_h, due_h, survey in TICKETS:
        ticket = Ticket.objects.create(
            title=name, description=name, category=category, created_by=user, status=status,
            first_response_at=at(response_h), resolved_at=at(resolved_h), closed_at=at(closed_h),
            response_due=at(8), resolution_due=at(due_h),
        )
        Ticket.objects.filter(pk=ticket.pk).update(created_at=base)
        if survey:
            Survey.objects.create(ticket=ticket, speed=survey[0], quality=survey[1], communication=survey[2])


def test_kpis_match_hand_calculation(five_tickets):
    report = compute_kpi_report()
    actual = {row["code"]: row["actual"] for row in report["rows"]}

    assert round(actual["SLA_COMPLIANCE_RATE"], 1) == 66.7
    assert round(actual["AVG_RESOLUTION_TIME"], 1) == 15.0
    assert round(actual["FIRST_RESPONSE_TIME"], 1) == 1.6
    assert round(actual["CUSTOMER_SATISFACTION_SCORE"], 1) == 4.0
    assert round(actual["SURVEY_RESPONSE_RATE"], 1) == 100.0
    assert report["open_by_priority"]["TOTAL"] == 3


def test_kpi_colours_follow_targets(five_tickets):
    """FR-47: green when met, amber within 10% of target, red when missed."""
    badges = {row["code"]: row["badge"] for row in compute_kpi_report()["rows"]}

    assert badges["SLA_COMPLIANCE_RATE"] == "danger"  # 66.7 < 81 (90 - 10%)
    assert badges["AVG_RESOLUTION_TIME"] == "success"  # 15.0 <= 24
    assert badges["FIRST_RESPONSE_TIME"] == "success"  # 1.6 <= 4
    assert badges["CUSTOMER_SATISFACTION_SCORE"] == "success"  # 4.0 >= 4.0
    assert badges["SURVEY_RESPONSE_RATE"] == "success"  # 100 >= 80


def test_monthly_trend_covers_last_six_months(five_tickets):
    """FR-38, FR-46: one row per month, oldest first; each month counts the tickets created in it."""
    today = timezone.localdate()
    trend = compute_monthly_trend()

    assert len(trend) == 6
    assert trend[-1]["month"] == today.strftime("%Y-%m")
    assert [m["month"] for m in trend] == sorted(m["month"] for m in trend)
    assert all(len(month["values"]) == len(TREND_CODES) for month in trend)

    ticket_month = (timezone.localtime(timezone.now()) - timedelta(days=10)).strftime("%Y-%m")
    by_month = {m["month"]: {cell["code"]: cell["actual"] for cell in m["values"]} for m in trend}
    assert round(by_month[ticket_month]["AVG_RESOLUTION_TIME"], 1) == 15.0
    empty_months = [m for m in by_month if m != ticket_month]
    assert all(by_month[m]["AVG_RESOLUTION_TIME"] is None for m in empty_months)


def test_kpi_page_shows_all_table_7_2_kpis_and_trend(five_tickets, client):
    manager = User.objects.create_user(username="nfr14_mgr", password="Password123!", role=User.Role.MANAGER)
    client.force_login(manager)
    page = client.get(reverse("quality:kpi_report")).content.decode()
    head, body = page.split("</head>", 1)

    # Defect D-11: the trend card was once rendered inside <title>, so the check must look at the body only
    assert "Monthly trend" not in head
    for name in ("SLA compliance rate", "Average resolution time", "First response time",
                 "Customer satisfaction score", "Survey response rate", "Change success rate",
                 "Corrective action closure rate", "Open tickets by priority", "Monthly trend"):
        assert name in body
    ticket_month = (timezone.localtime(timezone.now()) - timedelta(days=10)).strftime("%Y-%m")
    assert f'<td class="fw-semibold">{ticket_month}</td>' in body  # the trend table itself is rendered
