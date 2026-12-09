from django import forms

from .models import Report


class ReportForm(forms.ModelForm):
    submission_token = forms.UUIDField(widget=forms.HiddenInput)

    class Meta:
        model = Report
        fields = ("emergency_type", "building", "floor", "room", "description")
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class ReportStatusForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ("status",)
