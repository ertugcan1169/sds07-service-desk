from datetime import date

from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import role_required
from accounts.models import User
from quality.forms import ProcedurePublishForm
from quality.models import CorrectiveAction, Procedure
from quality.services import compute_kpi_report, render_kpi_csv, render_kpi_pdf
from tickets.models import Category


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


@role_required(User.Role.MANAGER)
def corrective_action_list(request):
    """List corrective actions with direct link to PR-05 (FR-51)."""
    actions = CorrectiveAction.objects.select_related("owner", "verified_by").all()
    return render(
        request,
        "quality/corrective_action_list.html",
        {"actions": actions},
    )
