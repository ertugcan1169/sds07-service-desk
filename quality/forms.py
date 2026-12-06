from django import forms

from accounts.models import User
from quality.models import CorrectiveAction


class ProcedurePublishForm(forms.Form):
    title = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    content = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 10}),
    )
    change_note = forms.CharField(
        max_length=255,
        required=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Describe what changed in this procedure revision (required for ISO 9001 audit)",
            }
        ),
    )


STAFF_ROLES = ("TECHNICIAN", "MANAGER", "ADMIN")


class CorrectiveActionCreateForm(forms.ModelForm):
    """FR-40, FR-41: the manager opens an action and names its owner and due date."""

    class Meta:
        model = CorrectiveAction
        fields = ["source", "source_reference", "problem", "owner", "due_date", "root_cause", "planned_action"]
        widgets = {
            "source": forms.Select(attrs={"class": "form-select"}),
            "source_reference": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. INC-00012 or change request number"}
            ),
            "problem": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "owner": forms.Select(attrs={"class": "form-select"}),
            "due_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "root_cause": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "planned_action": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["owner"].queryset = User.objects.filter(role__in=STAFF_ROLES, is_active=True).order_by("username")


class CorrectiveActionAnalysisForm(forms.ModelForm):
    """UC-18 step 3: the owner records the root cause and the planned action."""

    class Meta:
        model = CorrectiveAction
        fields = ["root_cause", "planned_action"]
        widgets = {
            "root_cause": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "planned_action": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }


class CorrectiveActionStatusForm(forms.Form):
    status = forms.ChoiceField(choices=CorrectiveAction.Status.choices)
    note = forms.CharField(
        required=False,
        max_length=500,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Note (required when reopening)"}),
    )


class CorrectiveActionFilterForm(forms.Form):
    """FR-45: filters by status, source, owner and due date."""

    status = forms.ChoiceField(
        required=False, choices=[("", "All statuses")] + CorrectiveAction.Status.choices,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
    source = forms.ChoiceField(
        required=False, choices=[("", "All sources")] + CorrectiveAction.Source.choices,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
    owner = forms.ModelChoiceField(
        required=False, queryset=User.objects.none(), empty_label="All owners",
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
    due_from = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"class": "form-control form-control-sm", "type": "date"}),
    )
    due_to = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"class": "form-control form-control-sm", "type": "date"}),
    )
    overdue = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={"class": "form-check-input"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["owner"].queryset = User.objects.filter(role__in=STAFF_ROLES).order_by("username")
