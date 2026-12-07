import csv
import io
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Avg, Count, F
from django.utils import timezone

from quality.models import CorrectiveAction, KPITarget, Survey
from tickets.models import AuditLog, ChangeRequest, Ticket


def _ensure_targets():
    defaults = [
        ("SLA_COMPLIANCE_RATE", "SLA compliance rate", Decimal("90.00"), "%", KPITarget.Direction.HIGHER),
        ("AVG_RESOLUTION_TIME", "Average resolution time", Decimal("24.00"), "hours", KPITarget.Direction.LOWER),
        ("FIRST_RESPONSE_TIME", "First response time", Decimal("4.00"), "hours", KPITarget.Direction.LOWER),
        (
            "CUSTOMER_SATISFACTION_SCORE",
            "Customer satisfaction score",
            Decimal("4.00"),
            "score (1-5)",
            KPITarget.Direction.HIGHER,
        ),
        ("SURVEY_RESPONSE_RATE", "Survey response rate", Decimal("80.00"), "%", KPITarget.Direction.HIGHER),
        ("CHANGE_SUCCESS_RATE", "Change success rate", Decimal("90.00"), "%", KPITarget.Direction.HIGHER),
        ("CA_CLOSURE_RATE", "Corrective action closure rate", Decimal("80.00"), "%", KPITarget.Direction.HIGHER),
        ("OPEN_TICKETS_BY_PRIORITY", "Open tickets by priority", None, "tickets", ""),
    ]
    for code, name, target, unit, direction in defaults:
        KPITarget.objects.get_or_create(
            code=code,
            defaults={"name": name, "target": target, "unit": unit, "direction": direction},
        )
    return {t.code: t for t in KPITarget.objects.all()}


def evaluate_status(actual, target_obj):
    """Return ('success'|'warning'|'danger'|'secondary', label) per SRS FR-47 (10% tolerance band)."""
    if actual is None or target_obj is None or target_obj.target is None:
        return "secondary", "Info"
    val = float(actual)
    tgt = float(target_obj.target)
    if target_obj.direction == KPITarget.Direction.HIGHER:
        if val >= tgt:
            return "success", "Met"
        if val >= tgt * 0.90:
            return "warning", "Near target"
        return "danger", "Missed"
    if target_obj.direction == KPITarget.Direction.LOWER:
        if val <= tgt:
            return "success", "Met"
        if val <= tgt * 1.10:
            return "warning", "Near target"
        return "danger", "Missed"
    return "secondary", "Info"


def compute_kpi_report(date_from=None, date_to=None, category_id=None, technician_id=None):
    """Compute all SRS Section 7.2 KPIs with optional dashboard filters (FR-30..FR-32, FR-47, FR-48)."""
    targets = _ensure_targets()

    tickets = Ticket.objects.select_related("category", "assigned_to").all()
    if date_from:
        start_dt = timezone.make_aware(datetime.combine(date_from, time.min))
        tickets = tickets.filter(created_at__gte=start_dt)
    if date_to:
        end_dt = timezone.make_aware(datetime.combine(date_to, time.max))
        tickets = tickets.filter(created_at__lte=end_dt)
    if category_id:
        tickets = tickets.filter(category_id=category_id)
    if technician_id:
        tickets = tickets.filter(assigned_to_id=technician_id)

    resolved_qs = tickets.filter(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED])
    resolved_count = resolved_qs.count()

    # 1. SLA compliance rate: tickets resolved within resolution_due / resolved_count * 100
    sla_compliance = None
    if resolved_count > 0:
        on_time = 0
        for t in resolved_qs:
            done_ts = t.resolved_at or t.closed_at
            if t.resolution_due is None or (done_ts and done_ts <= t.resolution_due):
                on_time += 1
        sla_compliance = round((on_time / resolved_count) * 100.0, 2)

    # 2. Average resolution time (hours)
    avg_resolution_hours = None
    res_durations = []
    for t in resolved_qs:
        done_ts = t.resolved_at or t.closed_at
        if done_ts and t.created_at:
            res_durations.append((done_ts - t.created_at).total_seconds() / 3600.0)
    if res_durations:
        avg_resolution_hours = round(sum(res_durations) / len(res_durations), 2)

    # 3. First response time (hours)
    first_resp_hours = None
    resp_durations = []
    for t in tickets.filter(first_response_at__isnull=False):
        resp_durations.append((t.first_response_at - t.created_at).total_seconds() / 3600.0)
    if resp_durations:
        first_resp_hours = round(sum(resp_durations) / len(resp_durations), 2)

    # 3b. Customer satisfaction score: sum of overall ratings / answered surveys (1-5)
    surveys = Survey.objects.filter(ticket__in=tickets)
    survey_count = surveys.count()
    csat_score = None
    if survey_count > 0:
        csat_score = round(float(surveys.aggregate(avg=Avg("overall"))["avg"]), 2)

    # 3c. Survey response rate: answered surveys / closed tickets * 100
    closed_qs = tickets.filter(status=Ticket.Status.CLOSED)
    closed_count = closed_qs.count()
    survey_response_rate = None
    if closed_count > 0:
        answered = surveys.filter(ticket__status=Ticket.Status.CLOSED).count()
        survey_response_rate = round((answered / closed_count) * 100.0, 2)

    # 4. Change success rate: Successful / implemented changes * 100
    changes = ChangeRequest.objects.all()
    if date_from:
        changes = changes.filter(created_at__gte=timezone.make_aware(datetime.combine(date_from, time.min)))
    if date_to:
        changes = changes.filter(created_at__lte=timezone.make_aware(datetime.combine(date_to, time.max)))
    implemented_changes = changes.exclude(result="")
    impl_count = implemented_changes.count()
    change_success_rate = None
    if impl_count > 0:
        succ_count = implemented_changes.filter(result=ChangeRequest.Result.SUCCESSFUL).count()
        change_success_rate = round((succ_count / impl_count) * 100.0, 2)

    # 5. Corrective action closure rate (FR-48, Table 7.2):
    #    actions Done (or Verified) on or before their due date / actions due in period * 100
    cas = CorrectiveAction.objects.all()
    if date_from:
        cas = cas.filter(due_date__gte=date_from)
    if date_to:
        cas = cas.filter(due_date__lte=date_to)
    if technician_id:
        cas = cas.filter(owner_id=technician_id)
    ca_due_count = cas.count()
    ca_closure_rate = None
    if ca_due_count > 0:
        closed_on_time = cas.filter(
            status__in=[CorrectiveAction.Status.DONE, CorrectiveAction.Status.VERIFIED],
            done_at__date__lte=F("due_date"),
        ).count()
        ca_closure_rate = round((closed_on_time / ca_due_count) * 100.0, 2)

    # 6. Open tickets by priority
    open_qs = tickets.exclude(status=Ticket.Status.CLOSED)
    open_counts_raw = dict(open_qs.values_list("priority").annotate(c=Count("id")))
    open_by_priority = {
        "CRITICAL": open_counts_raw.get(Ticket.Priority.CRITICAL, 0),
        "HIGH": open_counts_raw.get(Ticket.Priority.HIGH, 0),
        "MEDIUM": open_counts_raw.get(Ticket.Priority.MEDIUM, 0),
        "LOW": open_counts_raw.get(Ticket.Priority.LOW, 0),
        "TOTAL": open_qs.count(),
    }

    rows = []

    def _add_row(code, actual_val, display_val):
        t_obj = targets.get(code)
        badge, label = evaluate_status(actual_val, t_obj)
        target_str = (
            f"{t_obj.target} {t_obj.unit}".strip()
            if (t_obj and t_obj.target is not None)
            else "Shown, no target"
        )
        rows.append({
            "code": code,
            "name": t_obj.name if t_obj else code,
            "actual": actual_val,
            "display_value": display_val,
            "target": target_str,
            "badge": badge,
            "status_label": label,
        })

    _add_row("SLA_COMPLIANCE_RATE", sla_compliance, f"{sla_compliance}%" if sla_compliance is not None else "N/A")
    _add_row(
        "AVG_RESOLUTION_TIME",
        avg_resolution_hours,
        f"{avg_resolution_hours} h" if avg_resolution_hours is not None else "N/A",
    )
    _add_row(
        "FIRST_RESPONSE_TIME",
        first_resp_hours,
        f"{first_resp_hours} h" if first_resp_hours is not None else "N/A",
    )
    _add_row(
        "CUSTOMER_SATISFACTION_SCORE",
        csat_score,
        f"{csat_score} / 5" if csat_score is not None else "N/A",
    )
    _add_row(
        "SURVEY_RESPONSE_RATE",
        survey_response_rate,
        f"{survey_response_rate}%" if survey_response_rate is not None else "N/A",
    )
    _add_row(
        "CHANGE_SUCCESS_RATE",
        change_success_rate,
        f"{change_success_rate}%" if change_success_rate is not None else "N/A",
    )
    _add_row("CA_CLOSURE_RATE", ca_closure_rate, f"{ca_closure_rate}%" if ca_closure_rate is not None else "N/A")
    open_summary = (
        f"Total {open_by_priority['TOTAL']} "
        f"(C:{open_by_priority['CRITICAL']}, H:{open_by_priority['HIGH']}, "
        f"M:{open_by_priority['MEDIUM']}, L:{open_by_priority['LOW']})"
    )
    _add_row("OPEN_TICKETS_BY_PRIORITY", None, open_summary)

    return {
        "rows": rows,
        "open_by_priority": open_by_priority,
        "total_tickets": tickets.count(),
        "resolved_tickets": resolved_count,
        # FR-30: open corrective actions = not yet Done or Verified
        "open_ca_count": CorrectiveAction.objects.filter(
            status__in=[CorrectiveAction.Status.OPEN, CorrectiveAction.Status.IN_PROGRESS]
        ).count(),
        "generated_at": timezone.now(),
    }


TREND_CODES = [
    "SLA_COMPLIANCE_RATE",  # FR-46
    "AVG_RESOLUTION_TIME",  # FR-46
    "CUSTOMER_SATISFACTION_SCORE",  # FR-46, FR-38
    "SURVEY_RESPONSE_RATE",  # FR-38
]


def _month_starts(today, months):
    year, month = today.year, today.month
    starts = []
    for _ in range(months):
        starts.append(date(year, month, 1))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return list(reversed(starts))


def compute_monthly_trend(months=6, category_id=None, technician_id=None, today=None):
    """FR-38, FR-46: monthly values of the trend KPIs for the last `months` calendar months (oldest first)."""
    today = today or timezone.localdate()
    trend = []
    for start in _month_starts(today, months):
        end = date(start.year + (start.month == 12), start.month % 12 + 1, 1) - timedelta(days=1)
        report = compute_kpi_report(
            date_from=start, date_to=end, category_id=category_id, technician_id=technician_id,
        )
        rows = {row["code"]: row for row in report["rows"]}
        trend.append({
            "month": start.strftime("%Y-%m"),
            "values": [rows[code] for code in TREND_CODES],
        })
    return trend


def satisfaction_breakdown(surveys):
    """FR-37: average scores per question, per technician and per category."""
    def _round(value):
        return round(float(value), 2) if value is not None else None

    totals = surveys.aggregate(
        speed=Avg("speed"), quality=Avg("quality"), communication=Avg("communication"), overall=Avg("overall"),
        count=Count("id"),
    )
    per_question = [
        ("Speed", _round(totals["speed"])),
        ("Quality of solution", _round(totals["quality"])),
        ("Communication", _round(totals["communication"])),
        ("Overall", _round(totals["overall"])),
    ]
    per_technician = [
        {"name": row["ticket__assigned_to__username"] or "Unassigned", "avg": _round(row["avg"]), "count": row["n"]}
        for row in surveys.values("ticket__assigned_to__username")
        .annotate(avg=Avg("overall"), n=Count("id")).order_by("ticket__assigned_to__username")
    ]
    per_category = [
        {"name": row["ticket__category__name"], "avg": _round(row["avg"]), "count": row["n"]}
        for row in surveys.values("ticket__category__name")
        .annotate(avg=Avg("overall"), n=Count("id")).order_by("ticket__category__name")
    ]
    return {
        "count": totals["count"],
        "per_question": per_question,
        "per_technician": per_technician,
        "per_category": per_category,
    }


def render_kpi_csv(report):
    """Serialize KPI report dictionary to UTF-8 CSV string (FR-32)."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["KPI Code", "KPI Name", "Actual Value", "Target", "Status"])
    for row in report["rows"]:
        writer.writerow([
            row["code"],
            row["name"],
            row["display_value"],
            row["target"],
            row["status_label"],
        ])
    return output.getvalue()


def _pdf_escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def render_kpi_pdf(report, filter_summary="All records"):
    """Build a valid, self-contained single-page PDF document without external dependencies (FR-32)."""
    lines = [
        "SDS-07 IT Service Desk - ISO 9001 KPI Report (PR-06)",
        f"Generated at: {report['generated_at'].strftime('%Y-%m-%d %H:%M UTC')}",
        f"Scope / Filters: {filter_summary}",
        (
            f"Tickets in scope: {report['total_tickets']} total | "
            f"{report['resolved_tickets']} resolved | {report['open_ca_count']} open CAs"
        ),
        "-" * 78,
    ]
    for row in report["rows"]:
        lines.append(f"{row['name']}: {row['display_value']}  [Target: {row['target']} | {row['status_label']}]")

    text_ops = ["BT", "/F1 11 Tf", "50 750 Td", "16 TL"]
    for idx, line in enumerate(lines):
        safe = _pdf_escape(line)
        if idx == 0:
            text_ops.append(f"({safe}) Tj")
        else:
            text_ops.append(f"T* ({safe}) Tj")
    text_ops.append("ET")
    stream_bytes = "\n".join(text_ops).encode("latin-1", errors="replace")

    page_dict = (
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
    )
    stream_obj = (
        f"4 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
        + stream_bytes
        + b"\nendstream\nendobj\n"
    )
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        page_dict,
        stream_obj,
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


# FR-44 / PR-03 step 4: a failed or rolled-back change opens a corrective action automatically.
AUTO_CA_DUE_DAYS = 14
FAILED_CHANGE_RESULTS = (ChangeRequest.Result.FAILED, ChangeRequest.Result.ROLLED_BACK)


def open_corrective_action_for_failed_change(change, user):
    """Create one corrective action for a failed or rolled-back change; return it, or None if not needed.

    The owner is the manager who approved the change (or the requester when there is no approver),
    so the action has a responsible person from the start (FR-41). Calling it again for the same
    change returns the existing action instead of creating a second one.
    """
    if change.result not in FAILED_CHANGE_RESULTS:
        return None
    existing = CorrectiveAction.objects.filter(
        source=CorrectiveAction.Source.FAILED_CHANGE, source_reference=change.number
    ).first()
    if existing:
        return existing

    action = CorrectiveAction.objects.create(
        source=CorrectiveAction.Source.FAILED_CHANGE,
        source_reference=change.number,
        problem=(
            f"Change {change.number} \"{change.title}\" ({change.affected_service}) was recorded as "
            f"{change.get_result_display()}. Opened automatically (FR-44, PR-03)."
        ),
        owner=change.approver or change.requested_by,
        due_date=timezone.localdate() + timedelta(days=AUTO_CA_DUE_DAYS),
    )
    AuditLog.objects.create(
        object_type="CorrectiveAction",
        object_id=action.pk,
        field="created",
        old_value="",
        new_value=f"Created automatically from {change.number} ({change.get_result_display()})",
        user=user,
    )
    return action
