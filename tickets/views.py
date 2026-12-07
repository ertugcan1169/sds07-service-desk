from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from quality.services import open_corrective_action_for_failed_change

from .forms import (
    AttachmentForm,
    CategoryForm,
    ChangeRequestApprovalForm,
    ChangeRequestCreateForm,
    ChangeRequestImplementForm,
    ChangeRequestReviewForm,
    CommentForm,
    TicketCreateForm,
    TicketManageForm,
)
from .models import Attachment, AuditLog, Category, ChangeRequest, Ticket


def log_ticket_change(ticket, field, old_value, new_value, user):
    if str(old_value) != str(new_value):
        AuditLog.objects.create(
            object_type="Ticket",
            object_id=ticket.pk,
            field=field,
            old_value=str(old_value),
            new_value=str(new_value),
            user=user,
        )


def _user_can_view_ticket(user, ticket):
    if user.is_superuser or user.role in (User.Role.MANAGER, User.Role.ADMIN):
        return True
    if user.role == User.Role.TECHNICIAN:
        return ticket.assigned_to_id == user.id or ticket.created_by_id == user.id
    return ticket.created_by_id == user.id


@login_required
def ticket_list(request):
    user = request.user
    if user.is_superuser or user.role in (User.Role.MANAGER, User.Role.ADMIN):
        tickets = Ticket.objects.select_related("category", "created_by", "assigned_to", "sla_at_risk").all()
    elif user.role == User.Role.TECHNICIAN:
        tickets = Ticket.objects.select_related("category", "created_by", "assigned_to", "sla_at_risk").filter(
            assigned_to=user
        )
    else:
        tickets = Ticket.objects.select_related("category", "created_by", "assigned_to", "sla_at_risk").filter(
            created_by=user
        )

    query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "").strip()
    priority_filter = request.GET.get("priority", "").strip()
    category_filter = request.GET.get("category", "").strip()
    technician_filter = request.GET.get("technician", "").strip()

    if query:
        tickets = tickets.filter(
            Q(number__icontains=query) | Q(title__icontains=query) | Q(description__icontains=query)
        )
    if status_filter:
        tickets = tickets.filter(status=status_filter)
    if priority_filter:
        tickets = tickets.filter(priority=priority_filter)
    if category_filter:
        tickets = tickets.filter(category_id=category_filter)
    if technician_filter:
        tickets = tickets.filter(assigned_to_id=technician_filter)

    if user.role == User.Role.TECHNICIAN and not user.is_superuser:
        tickets = tickets.order_by(F("resolution_due").asc(nulls_last=True), "-created_at")
    else:
        tickets = tickets.order_by("-created_at")

    return render(
        request,
        "tickets/ticket_list.html",
        {
            "tickets": tickets,
            "query": query,
            "status_filter": status_filter,
            "priority_filter": priority_filter,
            "category_filter": category_filter,
            "technician_filter": technician_filter,
            "statuses": Ticket.Status.choices,
            "priorities": Ticket.Priority.choices,
            "categories": Category.objects.filter(is_active=True),
            "technicians": User.objects.filter(role=User.Role.TECHNICIAN, is_active=True),
        },
    )


@login_required
def ticket_create(request):
    if request.method == "POST":
        form = TicketCreateForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                ticket = form.save(commit=False)
                ticket.created_by = request.user
                ticket.status = Ticket.Status.OPEN
                ticket.priority = Ticket.Priority.MEDIUM
                ticket.save()

                log_ticket_change(ticket, "created", "", f"Created ({ticket.number})", request.user)

                uploaded_file = form.cleaned_data.get("attachment")
                if uploaded_file:
                    att = Attachment.objects.create(
                        ticket=ticket,
                        file=uploaded_file,
                        uploaded_by=request.user,
                    )
                    log_ticket_change(ticket, "attachment", "", att.filename(), request.user)

            messages.success(request, f"Ticket {ticket.number} created.")
            return redirect("tickets:ticket_detail", pk=ticket.pk)
    else:
        form = TicketCreateForm()

    return render(request, "tickets/ticket_form.html", {"form": form})


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(
        Ticket.objects.select_related("category", "created_by", "assigned_to"),
        pk=pk,
    )
    if not _user_can_view_ticket(request.user, ticket):
        raise PermissionDenied

    is_staff = request.user.is_superuser or request.user.role in (
        User.Role.TECHNICIAN,
        User.Role.MANAGER,
        User.Role.ADMIN,
    )
    comments = ticket.comments.select_related("author").all()
    if not is_staff:
        comments = comments.filter(is_internal=False)

    audit_logs = AuditLog.objects.filter(object_type="Ticket", object_id=ticket.pk).select_related("user")

    comment_form = CommentForm(user=request.user)
    attachment_form = AttachmentForm()
    manage_form = TicketManageForm(instance=ticket, user=request.user) if is_staff else None

    return render(
        request,
        "tickets/ticket_detail.html",
        {
            "ticket": ticket,
            "comments": comments,
            "attachments": ticket.attachments.select_related("uploaded_by").all(),
            "audit_logs": audit_logs,
            "comment_form": comment_form,
            "attachment_form": attachment_form,
            "manage_form": manage_form,
            "is_staff": is_staff,
            "can_reopen": ticket.created_by_id == request.user.id and ticket.can_reopen(),
            "can_confirm_close": (
                ticket.created_by_id == request.user.id and ticket.status == Ticket.Status.RESOLVED
            ),
        },
    )


@login_required
@require_POST
def ticket_add_comment(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if not _user_can_view_ticket(request.user, ticket):
        raise PermissionDenied

    form = CommentForm(request.POST, user=request.user)
    if form.is_valid():
        with transaction.atomic():
            comment = form.save(commit=False)
            comment.ticket = ticket
            comment.author = request.user
            if request.user.role == User.Role.END_USER and not request.user.is_superuser:
                comment.is_internal = False
            comment.save()

            if (
                request.user.role == User.Role.TECHNICIAN
                and ticket.assigned_to_id == request.user.id
                and not ticket.first_response_at
            ):
                ticket.first_response_at = timezone.now()
                ticket.save(update_fields=["first_response_at"])

            label = "Internal note added" if comment.is_internal else "Comment added"
            log_ticket_change(ticket, "comment", "", label, request.user)
        messages.success(request, f"{label}.")
    else:
        messages.error(request, "Comment could not be added.")
    return redirect("tickets:ticket_detail", pk=ticket.pk)


@login_required
@require_POST
def ticket_add_attachment(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if not _user_can_view_ticket(request.user, ticket):
        raise PermissionDenied

    form = AttachmentForm(request.POST, request.FILES)
    if form.is_valid():
        with transaction.atomic():
            att = form.save(commit=False)
            att.ticket = ticket
            att.uploaded_by = request.user
            att.save()
            log_ticket_change(ticket, "attachment", "", att.filename(), request.user)
        messages.success(request, f"Attachment '{att.filename()}' uploaded.")
    else:
        for err in form.errors.get("file", ["Invalid attachment."]):
            messages.error(request, err)
    return redirect("tickets:ticket_detail", pk=ticket.pk)


@login_required
@require_POST
def ticket_update(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    is_staff = request.user.is_superuser or request.user.role in (
        User.Role.TECHNICIAN,
        User.Role.MANAGER,
        User.Role.ADMIN,
    )
    if not is_staff or not _user_can_view_ticket(request.user, ticket):
        raise PermissionDenied

    old_category = str(ticket.category)
    old_priority = ticket.priority
    old_assigned = str(ticket.assigned_to) if ticket.assigned_to else "Unassigned"
    old_status = ticket.status

    form = TicketManageForm(request.POST, instance=ticket, user=request.user)
    if form.is_valid():
        new_status = form.cleaned_data["status"]
        allowed = Ticket.ALLOWED_TRANSITIONS.get(old_status, set())
        if new_status != old_status and new_status not in allowed:
            messages.error(request, f"Transition from {old_status} to {new_status} is not allowed.")
            return redirect("tickets:ticket_detail", pk=ticket.pk)

        with transaction.atomic():
            updated = form.save(commit=False)
            now = timezone.now()

            if updated.priority != old_priority:
                updated.apply_sla_deadlines(updated.created_at)

            if new_status != old_status:
                if (
                    new_status == Ticket.Status.IN_PROGRESS
                    and not updated.first_response_at
                    and request.user.role in (User.Role.TECHNICIAN, User.Role.MANAGER)
                ):
                    updated.first_response_at = now
                if new_status == Ticket.Status.RESOLVED:
                    updated.resolved_at = now
                elif new_status == Ticket.Status.CLOSED:
                    updated.closed_at = now

            updated.save()

            log_ticket_change(updated, "category", old_category, str(updated.category), request.user)
            log_ticket_change(updated, "priority", old_priority, updated.priority, request.user)
            new_assigned = str(updated.assigned_to) if updated.assigned_to else "Unassigned"
            log_ticket_change(updated, "assigned_to", old_assigned, new_assigned, request.user)
            log_ticket_change(updated, "status", old_status, updated.status, request.user)

        messages.success(request, f"Ticket {ticket.number} updated.")
    else:
        messages.error(request, "Could not update ticket.")
    return redirect("tickets:ticket_detail", pk=ticket.pk)


@login_required
@require_POST
def ticket_reopen(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if ticket.created_by_id != request.user.id:
        raise PermissionDenied

    if not ticket.can_reopen():
        messages.error(request, "Ticket can only be reopened within 7 days of resolution.")
        return redirect("tickets:ticket_detail", pk=ticket.pk)

    with transaction.atomic():
        old_status = ticket.status
        ticket.status = Ticket.Status.IN_PROGRESS
        ticket.resolved_at = None
        ticket.save(update_fields=["status", "resolved_at"])
        log_ticket_change(ticket, "status", old_status, ticket.status, request.user)

    messages.success(request, f"Ticket {ticket.number} reopened.")
    return redirect("tickets:ticket_detail", pk=ticket.pk)


@login_required
@require_POST
def ticket_confirm_close(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if ticket.created_by_id != request.user.id:
        raise PermissionDenied

    if ticket.status != Ticket.Status.RESOLVED:
        messages.error(request, "Only resolved tickets can be closed.")
        return redirect("tickets:ticket_detail", pk=ticket.pk)

    with transaction.atomic():
        old_status = ticket.status
        ticket.status = Ticket.Status.CLOSED
        ticket.closed_at = timezone.now()
        ticket.save(update_fields=["status", "closed_at"])
        log_ticket_change(ticket, "status", old_status, ticket.status, request.user)

    messages.success(request, f"Ticket {ticket.number} confirmed and closed.")
    return redirect("tickets:ticket_detail", pk=ticket.pk)


@role_required(User.Role.ADMIN)
def category_list(request):
    categories = Category.objects.all().order_by("name")
    return render(request, "tickets/category_list.html", {"categories": categories})


@role_required(User.Role.ADMIN)
def category_create(request):
    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            cat = form.save()
            messages.success(request, f"Category '{cat.name}' created.")
            return redirect("tickets:category_list")
    else:
        form = CategoryForm()
    return render(request, "tickets/category_form.html", {"form": form, "title": "Create category"})


@role_required(User.Role.ADMIN)
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == "POST":
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            messages.success(request, f"Category '{category.name}' updated.")
            return redirect("tickets:category_list")
    else:
        form = CategoryForm(instance=category)
    return render(
        request,
        "tickets/category_form.html",
        {"form": form, "title": f"Edit category: {category.name}"},
    )


def log_change_request(change_req, field, old_value, new_value, user):
    if str(old_value) != str(new_value):
        AuditLog.objects.create(
            object_type="ChangeRequest",
            object_id=change_req.pk,
            field=field,
            old_value=str(old_value),
            new_value=str(new_value),
            user=user,
        )


def _user_can_access_changes(user):
    return user.is_authenticated and (
        user.is_superuser
        or user.role in (User.Role.TECHNICIAN, User.Role.MANAGER, User.Role.ADMIN)
    )


@login_required
def change_list(request):
    if not _user_can_access_changes(request.user):
        raise PermissionDenied

    changes = ChangeRequest.objects.select_related("requested_by", "approver").all()
    status_filter = request.GET.get("status", "").strip()
    type_filter = request.GET.get("change_type", "").strip()
    risk_filter = request.GET.get("risk", "").strip()
    query = request.GET.get("q", "").strip()

    if query:
        changes = changes.filter(
            Q(title__icontains=query) | Q(affected_service__icontains=query) | Q(description__icontains=query)
        )
    if status_filter:
        changes = changes.filter(status=status_filter)
    if type_filter:
        changes = changes.filter(change_type=type_filter)
    if risk_filter:
        changes = changes.filter(risk=risk_filter)

    return render(
        request,
        "tickets/change_list.html",
        {
            "changes": changes,
            "query": query,
            "status_filter": status_filter,
            "type_filter": type_filter,
            "risk_filter": risk_filter,
            "statuses": ChangeRequest.Status.choices,
            "change_types": ChangeRequest.ChangeType.choices,
            "risks": ChangeRequest.Risk.choices,
        },
    )


@login_required
def change_create(request):
    if not _user_can_access_changes(request.user):
        raise PermissionDenied

    if request.method == "POST":
        form = ChangeRequestCreateForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                cr = form.save(commit=False)
                cr.requested_by = request.user
                cr.status = ChangeRequest.Status.SUBMITTED
                cr.save()
                log_change_request(cr, "created", "", f"Submitted ({cr.number})", request.user)
            messages.success(request, f"Change request {cr.number} submitted for approval.")
            return redirect("tickets:change_detail", pk=cr.pk)
    else:
        form = ChangeRequestCreateForm()
    return render(request, "tickets/change_form.html", {"form": form})


@login_required
def change_detail(request, pk):
    if not _user_can_access_changes(request.user):
        raise PermissionDenied

    cr = get_object_or_404(
        ChangeRequest.objects.select_related("requested_by", "approver"),
        pk=pk,
    )
    audit_logs = AuditLog.objects.filter(object_type="ChangeRequest", object_id=cr.pk).select_related("user")

    is_manager = request.user.is_superuser or request.user.role in (User.Role.MANAGER, User.Role.ADMIN)
    is_tech_or_mgr = is_manager or request.user.role == User.Role.TECHNICIAN

    approval_form = (
        ChangeRequestApprovalForm()
        if is_manager and cr.status == ChangeRequest.Status.SUBMITTED
        else None
    )
    implement_form = (
        ChangeRequestImplementForm()
        if is_tech_or_mgr and cr.status == ChangeRequest.Status.APPROVED
        else None
    )
    review_form = (
        ChangeRequestReviewForm()
        if is_manager and cr.status == ChangeRequest.Status.IMPLEMENTED
        else None
    )

    return render(
        request,
        "tickets/change_detail.html",
        {
            "cr": cr,
            "audit_logs": audit_logs,
            "approval_form": approval_form,
            "implement_form": implement_form,
            "review_form": review_form,
        },
    )


@login_required
@require_POST
def change_decide(request, pk):
    is_manager = request.user.is_superuser or request.user.role in (User.Role.MANAGER, User.Role.ADMIN)
    if not is_manager:
        raise PermissionDenied

    cr = get_object_or_404(ChangeRequest, pk=pk)
    if cr.status != ChangeRequest.Status.SUBMITTED:
        messages.error(request, "Only submitted change requests can be approved or rejected.")
        return redirect("tickets:change_detail", pk=cr.pk)

    form = ChangeRequestApprovalForm(request.POST)
    if form.is_valid():
        decision = form.cleaned_data["decision"]
        comment = form.cleaned_data["approval_comment"].strip()
        with transaction.atomic():
            old_status = cr.status
            cr.status = decision
            cr.approver = request.user
            cr.approval_comment = comment
            cr.save(update_fields=["status", "approver", "approval_comment"])
            log_change_request(cr, "status", old_status, cr.status, request.user)
            if comment:
                log_change_request(cr, "approval_comment", "", comment, request.user)
        messages.success(request, f"Change request {cr.number} marked as {cr.get_status_display()}.")
    else:
        for err in form.non_field_errors():
            messages.error(request, err)
    return redirect("tickets:change_detail", pk=cr.pk)


@login_required
@require_POST
def change_implement(request, pk):
    if not _user_can_access_changes(request.user):
        raise PermissionDenied

    cr = get_object_or_404(ChangeRequest, pk=pk)
    if cr.status != ChangeRequest.Status.APPROVED:
        messages.error(request, "Only approved change requests can be implemented.")
        return redirect("tickets:change_detail", pk=cr.pk)

    form = ChangeRequestImplementForm(request.POST)
    if form.is_valid():
        result = form.cleaned_data["result"]
        note = form.cleaned_data["note"].strip()
        with transaction.atomic():
            old_status = cr.status
            cr.status = ChangeRequest.Status.IMPLEMENTED
            cr.result = result
            cr.implemented_at = timezone.now()
            cr.save(update_fields=["status", "result", "implemented_at"])
            log_change_request(cr, "status", old_status, cr.status, request.user)
            log_change_request(cr, "result", "", cr.result, request.user)
            if note:
                log_change_request(cr, "implementation_note", "", note, request.user)
            # FR-44: a failed or rolled-back change opens a corrective action (PR-03 step 4)
            action = open_corrective_action_for_failed_change(cr, request.user)
        messages.success(request, f"Change request {cr.number} recorded as implemented ({cr.get_result_display()}).")
        if action:
            messages.warning(request, f"Corrective action {action.number} was opened for this change (PR-05).")
    else:
        messages.error(request, "Could not record implementation.")
    return redirect("tickets:change_detail", pk=cr.pk)


@login_required
@require_POST
def change_review(request, pk):
    is_manager = request.user.is_superuser or request.user.role in (User.Role.MANAGER, User.Role.ADMIN)
    if not is_manager:
        raise PermissionDenied

    cr = get_object_or_404(ChangeRequest, pk=pk)
    if cr.status != ChangeRequest.Status.IMPLEMENTED:
        messages.error(request, "Only implemented change requests can be reviewed.")
        return redirect("tickets:change_detail", pk=cr.pk)

    form = ChangeRequestReviewForm(request.POST)
    if form.is_valid():
        notes = form.cleaned_data["review_notes"].strip()
        with transaction.atomic():
            old_status = cr.status
            cr.status = ChangeRequest.Status.REVIEWED
            cr.save(update_fields=["status"])
            log_change_request(cr, "status", old_status, cr.status, request.user)
            log_change_request(cr, "post_implementation_review", "", notes, request.user)
        messages.success(request, f"Post-implementation review completed for {cr.number}.")
    else:
        messages.error(request, "Please enter post-implementation review notes.")
    return redirect("tickets:change_detail", pk=cr.pk)
