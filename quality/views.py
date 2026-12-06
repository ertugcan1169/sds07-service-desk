from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from quality.forms import (
    CorrectiveActionAnalysisForm,
    CorrectiveActionCreateForm,
    CorrectiveActionFilterForm,
    CorrectiveActionStatusForm,
    ProcedurePublishForm,
    SurveyFilterForm,
    SurveyForm,
)
from quality.models import CorrectiveAction, Procedure, Survey
from quality.services import (
    compute_kpi_report,
    compute_monthly_trend,
    render_kpi_csv,
    render_kpi_pdf,
    satisfaction_breakdown,
)
from tickets.models import AuditLog, Category, Ticket


STAFF_ROLES = (User.Role.TECHNICIAN, User.Role.MANAGER, User.Role.ADMIN)


def _parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(val)
    except ValueError:
        return None


@role_required(*STAFF_ROLES)
def procedure_list(request):
    """List current versions of all documented procedures (FR-49)."""
    procedures = Procedure.objects.filter(is_current=True).order_by("code")
    return render(request, "quality/procedure_list.html", {"procedures": procedures})


@role_required(*STAFF_ROLES)
def procedure_detail(request, code):
    """Display current (or requested historical) procedure version + full version history (FR-49, FR-50)."""
    versions = Procedure.objects.filter(code=code.upper()).select_related("author").order_by("-version")
    if not versions.exists():
        get_object_or_404(Procedure, code=code.upper(), is_current=True)

    ver_param = request.GET.get("version")
    selected = None
    if ver_param and ver_param.isdigit():
        selected = versions.filter(version=int(ver_param)).first()
    if selected is None:
        selected = versions.filter(is_current=True).first() or versions.first()

    can_publish = request.user.is_superuser or request.user.role == User.Role.ADMIN
    return render(
        request,
        "quality/procedure_detail.html",
        {
            "procedure": selected,
            "versions": versions,
            "can_publish": can_publish,
        },
    )


@role_required(User.Role.ADMIN)
@transaction.atomic
def procedure_publish(request, code):
    """Publish a new version of a procedure while retaining all prior versions (FR-50, UC-22)."""
    code_upper = code.upper()
    current = get_object_or_404(Procedure, code=code_upper, is_current=True)

    if request.method == "POST":
        form = ProcedurePublishForm(request.POST)
        if form.is_valid():
            next_version = (
                Procedure.objects.filter(code=code_upper).order_by("-version").first().version + 1
            )
            Procedure.objects.filter(code=code_upper, is_current=True).update(is_current=False)
            Procedure.objects.create(
                code=code_upper,
                title=form.cleaned_data["title"],
                version=next_version,
                content=form.cleaned_data["content"],
                author=request.user,
                approved_at=timezone.now(),
                change_note=form.cleaned_data["change_note"],
                is_current=True,
            )
            messages.success(request, f"{code_upper} v{next_version} published.")
            return redirect("quality:procedure_detail", code=code_upper)
    else:
        form = ProcedurePublishForm(
            initial={"title": current.title, "content": current.content}
        )

    return render(
        request,
        "quality/procedure_publish.html",
        {"form": form, "current": current},
    )


@role_required(User.Role.MANAGER)
def kpi_report_view(request):
    """KPI summary and export page for Manager / Monthly KPI review (FR-30, FR-31, FR-32, PR-06)."""
    date_from = _parse_date(request.GET.get("date_from"))
    date_to = _parse_date(request.GET.get("date_to"))
    category_id = request.GET.get("category") or None
    technician_id = request.GET.get("technician") or None

    report = compute_kpi_report(
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        technician_id=technician_id,
    )

    categories = Category.objects.order_by("name")
    technicians = User.objects.filter(
        role__in=[User.Role.TECHNICIAN, User.Role.MANAGER], is_active=True
    ).order_by("username")

    return render(
        request,
        "quality/kpi_report.html",
        {
            "report": report,
            "trend": compute_monthly_trend(category_id=category_id, technician_id=technician_id),
            "categories": categories,
            "technicians": technicians,
            "selected_date_from": request.GET.get("date_from", ""),
            "selected_date_to": request.GET.get("date_to", ""),
            "selected_category": str(category_id or ""),
            "selected_technician": str(technician_id or ""),
        },
    )


@role_required(User.Role.MANAGER)
def kpi_export_csv(request):
    """Download filtered KPI report as CSV (FR-32, UC-14)."""
    date_from = _parse_date(request.GET.get("date_from"))
    date_to = _parse_date(request.GET.get("date_to"))
    category_id = request.GET.get("category") or None
    technician_id = request.GET.get("technician") or None

    report = compute_kpi_report(
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        technician_id=technician_id,
    )
    csv_body = render_kpi_csv(report)
    response = HttpResponse(csv_body, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="sds07_kpi_report.csv"'
    return response


@role_required(User.Role.MANAGER)
def kpi_export_pdf(request):
    """Download filtered KPI report as PDF (FR-32, UC-14)."""
    date_from = _parse_date(request.GET.get("date_from"))
    date_to = _parse_date(request.GET.get("date_to"))
    category_id = request.GET.get("category") or None
    technician_id = request.GET.get("technician") or None

    report = compute_kpi_report(
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        technician_id=technician_id,
    )
    parts = []
    if date_from:
        parts.append(f"From {date_from}")
    if date_to:
        parts.append(f"To {date_to}")
    if category_id:
        parts.append(f"Category #{category_id}")
    if technician_id:
        parts.append(f"Technician #{technician_id}")
    filter_summary = ", ".join(parts) if parts else "All records"

    pdf_bytes = render_kpi_pdf(report, filter_summary=filter_summary)
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="sds07_kpi_report.pdf"'
    return response


def _can_see_all_actions(user):
    return user.is_superuser or user.role in (User.Role.MANAGER, User.Role.ADMIN)


def _visible_actions(user):
    """Managers and admins see every action; other staff see the actions they own."""
    qs = CorrectiveAction.objects.select_related("owner", "verified_by")
    return qs if _can_see_all_actions(user) else qs.filter(owner=user)


def _log_action_change(action, field, old_value, new_value, user):
    if str(old_value) != str(new_value):
        AuditLog.objects.create(
            object_type="CorrectiveAction",
            object_id=action.pk,
            field=field,
            old_value=str(old_value),
            new_value=str(new_value),
            user=user,
        )


@role_required(*STAFF_ROLES)
def corrective_action_list(request):
    """FR-43, FR-45: list with filters, overdue actions highlighted; link to PR-05 (FR-51)."""
    actions = _visible_actions(request.user)
    filter_form = CorrectiveActionFilterForm(request.GET or None)
    if filter_form.is_valid():
        data = filter_form.cleaned_data
        if data["status"]:
            actions = actions.filter(status=data["status"])
        if data["source"]:
            actions = actions.filter(source=data["source"])
        if data["owner"]:
            actions = actions.filter(owner=data["owner"])
        if data["due_from"]:
            actions = actions.filter(due_date__gte=data["due_from"])
        if data["due_to"]:
            actions = actions.filter(due_date__lte=data["due_to"])
        if data["overdue"]:
            actions = actions.filter(
                status__in=[CorrectiveAction.Status.OPEN, CorrectiveAction.Status.IN_PROGRESS],
                due_date__lt=timezone.localdate(),
            )
    return render(
        request,
        "quality/corrective_action_list.html",
        {
            "actions": actions,
            "filter_form": filter_form,
            "can_create": CorrectiveAction._is_manager(request.user),
        },
    )


@role_required(User.Role.MANAGER)
def corrective_action_create(request):
    """FR-40, FR-41: the manager opens a corrective action from a breach, rating, change or on its own."""
    initial = {key: request.GET[key] for key in ("source", "source_reference") if key in request.GET}
    form = CorrectiveActionCreateForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            action = form.save()
            _log_action_change(action, "created", "", f"Created ({action.number})", request.user)
        messages.success(request, f"Corrective action {action.number} created.")
        return redirect("quality:corrective_action_detail", pk=action.pk)
    return render(request, "quality/corrective_action_form.html", {"form": form})


@role_required(*STAFF_ROLES)
def corrective_action_detail(request, pk):
    action = get_object_or_404(_visible_actions(request.user), pk=pk)
    is_manager = CorrectiveAction._is_manager(request.user)
    next_statuses = [
        (value, label)
        for value, label in CorrectiveAction.Status.choices
        if value in CorrectiveAction.ALLOWED_TRANSITIONS[action.status]
        and (is_manager or action.status != CorrectiveAction.Status.DONE)
    ]
    audit_logs = AuditLog.objects.filter(object_type="CorrectiveAction", object_id=action.pk).select_related("user")
    return render(
        request,
        "quality/corrective_action_detail.html",
        {
            "action": action,
            "analysis_form": CorrectiveActionAnalysisForm(instance=action),
            "can_edit_analysis": action.can_edit_analysis(request.user),
            "status_form": CorrectiveActionStatusForm(),
            "next_statuses": next_statuses,
            "audit_logs": audit_logs,
        },
    )


@role_required(*STAFF_ROLES)
@require_POST
def corrective_action_update(request, pk):
    """UC-18 step 3: owner or manager records root cause and planned action."""
    action = get_object_or_404(_visible_actions(request.user), pk=pk)
    if not action.can_edit_analysis(request.user):
        raise PermissionDenied
    old = {"root_cause": action.root_cause, "planned_action": action.planned_action}
    form = CorrectiveActionAnalysisForm(request.POST, instance=action)
    if form.is_valid():
        with transaction.atomic():
            form.save()
            for field, old_value in old.items():
                _log_action_change(action, field, old_value, getattr(action, field), request.user)
        messages.success(request, f"{action.number} updated.")
    else:
        messages.error(request, "Could not save the analysis.")
    return redirect("quality:corrective_action_detail", pk=action.pk)


@role_required(*STAFF_ROLES)
@require_POST
def corrective_action_status(request, pk):
    """FR-42: Open -> In Progress -> Done -> Verified; only the manager verifies or reopens."""
    action = get_object_or_404(_visible_actions(request.user), pk=pk)
    form = CorrectiveActionStatusForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid status.")
        return redirect("quality:corrective_action_detail", pk=action.pk)

    new_status, note = form.cleaned_data["status"], form.cleaned_data["note"]
    try:
        action.check_transition(request.user, new_status, note)  # PermissionDenied -> HTTP 403
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return redirect("quality:corrective_action_detail", pk=action.pk)

    old_status = action.status
    with transaction.atomic():
        action.apply_transition(request.user, new_status)
        action.save()
        _log_action_change(action, "status", old_status, action.status, request.user)
        if note.strip():
            _log_action_change(action, "note", "", note.strip(), request.user)
    messages.success(request, f"{action.number} is now {action.get_status_display()}.")
    return redirect("quality:corrective_action_detail", pk=action.pk)


@login_required
def survey_answer(request, ticket_pk):
    """FR-27, FR-28, UC-05: the end user rates a closed ticket once."""
    ticket = get_object_or_404(Ticket, pk=ticket_pk)
    if ticket.created_by_id != request.user.id:
        raise PermissionDenied
    if ticket.status != Ticket.Status.CLOSED:
        messages.error(request, "The survey is available after the ticket is closed.")
        return redirect("tickets:ticket_detail", pk=ticket.pk)
    if Survey.objects.filter(ticket=ticket).exists():
        messages.info(request, "You have already answered the survey for this ticket.")
        return redirect("tickets:ticket_detail", pk=ticket.pk)

    form = SurveyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        survey = form.save(commit=False)
        survey.ticket = ticket
        try:
            with transaction.atomic():
                survey.save()
        except IntegrityError:  # answered in another tab at the same time (FR-28)
            messages.info(request, "You have already answered the survey for this ticket.")
            return redirect("tickets:ticket_detail", pk=ticket.pk)
        messages.success(request, "Thank you for your feedback.")
        return redirect("tickets:ticket_detail", pk=ticket.pk)
    return render(request, "quality/survey_form.html", {"ticket": ticket, "form": form})


@role_required(User.Role.MANAGER)
def satisfaction_results(request):
    """FR-29, FR-37, FR-39, PR-04: averages per question, technician and category; filterable comments."""
    surveys = Survey.objects.select_related("ticket", "ticket__assigned_to", "ticket__category")
    filter_form = SurveyFilterForm(request.GET or None)
    if filter_form.is_valid():
        data = filter_form.cleaned_data
        if data["rating"] == "low":
            surveys = surveys.filter(overall__lte=2)
        elif data["rating"]:
            surveys = surveys.filter(overall=int(data["rating"]))
        if data["technician"]:
            surveys = surveys.filter(ticket__assigned_to=data["technician"])
        if data["category"]:
            surveys = surveys.filter(ticket__category=data["category"])
        if data["date_from"]:
            surveys = surveys.filter(answered_at__date__gte=data["date_from"])
        if data["date_to"]:
            surveys = surveys.filter(answered_at__date__lte=data["date_to"])

    return render(
        request,
        "quality/satisfaction_results.html",
        {
            "filter_form": filter_form,
            "breakdown": satisfaction_breakdown(surveys),
            "surveys": surveys,
            "low_ratings": Survey.objects.filter(overall__lte=2).select_related("ticket"),
        },
    )
