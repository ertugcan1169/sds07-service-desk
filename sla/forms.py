from django import forms

from .models import SLAPolicy


class SLAPolicyForm(forms.ModelForm):
    class Meta:
        model = SLAPolicy
        fields = ["response_hours", "resolution_hours"]
        widgets = {
            "response_hours": forms.NumberInput(attrs={"class": "form-control form-control-sm", "min": 1}),
            "resolution_hours": forms.NumberInput(attrs={"class": "form-control form-control-sm", "min": 1}),
        }

    def clean(self):
        cleaned = super().clean()
        resp = cleaned.get("response_hours")
        res = cleaned.get("resolution_hours")
        if resp is not None and res is not None and res < resp:
            raise forms.ValidationError("Resolution hours must be greater than or equal to response hours.")
        return cleaned
