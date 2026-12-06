from django import forms

from accounts.models import User

from .models import Attachment, Category, ChangeRequest, Comment, Ticket, validate_attachment_size


class TicketCreateForm(forms.ModelForm):
    attachment = forms.FileField(
        required=False,
        validators=[validate_attachment_size],
        help_text="Optional attachment (max 10 MB).",
        widget=forms.ClearableFileInput(attrs={"class": "form-control"}),
    )

    class Meta:
        model = Ticket
        fields = ["title", "description", "category"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control", "placeholder": "Short summary of the issue"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "category": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(is_active=True)


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["text", "is_internal"]
        widgets = {
            "text": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Write a comment..."}),
            "is_internal": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
        labels = {
            "text": "Comment",
            "is_internal": "Internal note (visible only to Technicians and Managers)",
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        can_internal = user and (
            user.is_superuser or user.role in (User.Role.TECHNICIAN, User.Role.MANAGER, User.Role.ADMIN)
        )
        if not can_internal:
            self.fields.pop("is_internal")


class AttachmentForm(forms.ModelForm):
    class Meta:
        model = Attachment
        fields = ["file"]
        widgets = {
            "file": forms.ClearableFileInput(attrs={"class": "form-control"}),
        }


class TicketManageForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["category", "priority", "assigned_to", "status"]
        widgets = {
            "category": forms.Select(attrs={"class": "form-select form-select-sm"}),
            "priority": forms.Select(attrs={"class": "form-select form-select-sm"}),
            "assigned_to": forms.Select(attrs={"class": "form-select form-select-sm"}),
            "status": forms.Select(attrs={"class": "form-select form-select-sm"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = User.objects.filter(
            role=User.Role.TECHNICIAN, is_active=True
        ).order_by("username")
        self.fields["assigned_to"].required = False

        if self.instance and self.instance.pk:
            allowed = Ticket.ALLOWED_TRANSITIONS.get(self.instance.status, set())
            valid_choices = [
                (val, label)
                for val, label in Ticket.Status.choices
                if val == self.instance.status or val in allowed
            ]
            self.fields["status"].choices = valid_choices

        if user and user.role == User.Role.TECHNICIAN and not user.is_superuser:
            self.fields.pop("assigned_to")
            self.fields.pop("category")
            self.fields.pop("priority")


class CategoryForm(forms.ModelForm):
    PROCEDURE_CHOICES = [
        ("PR-01", "PR-01 – Incident handling"),
        ("PR-02", "PR-02 – SLA monitoring and escalation"),
        ("PR-03", "PR-03 – Change management"),
        ("PR-04", "PR-04 – Customer satisfaction review"),
        ("PR-05", "PR-05 – Corrective action"),
        ("PR-06", "PR-06 – Monthly KPI review"),
    ]
    procedure_code = forms.ChoiceField(
        choices=PROCEDURE_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Linked Procedure (FR-51)",
    )

    class Meta:
        model = Category
        fields = ["name", "description", "procedure_code", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class ChangeRequestCreateForm(forms.ModelForm):
    planned_date = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"}),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
    )

    class Meta:
        model = ChangeRequest
        fields = [
            "title",
            "description",
            "reason",
            "affected_service",
            "change_type",
            "risk",
            "backout_plan",
            "planned_date",
        ]
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Upgrade core firewall firmware"}
            ),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "reason": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "affected_service": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., VPN Gateway / ERP"}
            ),
            "change_type": forms.Select(attrs={"class": "form-select"}),
            "risk": forms.Select(attrs={"class": "form-select"}),
            "backout_plan": forms.Textarea(
                attrs={"class": "form-control", "rows": 3, "placeholder": "Steps to restore service if change fails"}
            ),
        }


class ChangeRequestApprovalForm(forms.Form):
    DECISION_CHOICES = [
        (ChangeRequest.Status.APPROVED, "Approve Change Request"),
        (ChangeRequest.Status.REJECTED, "Reject Change Request"),
    ]
    decision = forms.ChoiceField(
        choices=DECISION_CHOICES,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
    approval_comment = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={"class": "form-control form-control-sm", "rows": 2, "placeholder": "Decision rationale / notes"}
        ),
    )

    def clean(self):
        cleaned = super().clean()
        decision = cleaned.get("decision")
        comment = (cleaned.get("approval_comment") or "").strip()
        if decision == ChangeRequest.Status.REJECTED and not comment:
            raise forms.ValidationError("Please provide a reason when rejecting a change request.")
        return cleaned


class ChangeRequestImplementForm(forms.Form):
    result = forms.ChoiceField(
        choices=ChangeRequest.Result.choices,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
        label="Implementation Outcome",
    )
    note = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={"class": "form-control form-control-sm", "rows": 2, "placeholder": "Implementation notes"}
        ),
        label="Implementation Notes",
    )


class ChangeRequestReviewForm(forms.Form):
    review_notes = forms.CharField(
        required=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control form-control-sm",
                "rows": 2,
                "placeholder": "Post-implementation review findings",
            }
        ),
        label="Post-Implementation Review Notes",
    )
