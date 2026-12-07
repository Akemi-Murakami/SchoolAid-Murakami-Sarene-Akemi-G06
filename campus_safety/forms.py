from django import forms

from .models import Building


class StatusForm(forms.Form):
    status = forms.ChoiceField(label="Safety status", choices=Building.Status.choices)
