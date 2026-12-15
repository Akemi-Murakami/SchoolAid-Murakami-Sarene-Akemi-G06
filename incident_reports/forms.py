from django import forms

from accounts.models import Role, User
from campus_safety.models import Building

from .models import Announcement, EmergencyContact, Report
from .services import NEXT_STATUS


class StudentChoice(forms.ModelChoiceField):
    def label_from_instance(self, student):
        return f"{student.full_name} (#{student.pk})"


class ReportForm(forms.ModelForm):
    affected_student = StudentChoice(queryset=User.objects.none(), required=False)

    def __init__(self, *args, reporter, sos=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.priority = Report.Priority.SOS if sos else Report.Priority.STANDARD
        self.fields["building"].required = self.fields["description"].required = not sos
        if sos:
            self.fields["emergency_type"].required = False
            self.fields["emergency_type"].choices = [("", "Unspecified (Other)"), *Report.EmergencyType.choices]
            self.fields["description"].widget.attrs["rows"] = 2
        self.fields["building"].queryset = Building.objects.filter(is_listed=True).order_by("is_area", "name")
        students = reporter.monitored_reporters.filter(role__role_name=Role.STUDENT, is_active=True)
        if reporter.role.role_name == Role.TEACHER and students.exists():
            field = self.fields["affected_student"]
            field.queryset = students
            field.help_text = "Optional. Verified guardians receive a privacy-limited emergency summary."
        else:
            del self.fields["affected_student"]

    submission_token = forms.UUIDField(widget=forms.HiddenInput)

    def clean_emergency_type(self):
        return self.cleaned_data["emergency_type"] or Report.EmergencyType.OTHER

    def clean(self):
        data = super().clean()
        sos = self.instance.priority == Report.Priority.SOS
        place = data.get("building")
        if not place and (data.get("floor") or data.get("room")):
            self.add_error("building", "Choose the building for this floor or room.")
        if place and place.is_area and (data.get("floor") or data.get("room")):
            self.add_error("building", "Campus areas have no floor or room. Use additional details instead.")
        if not place or place.is_area:
            return data
        floor = data.get("floor", "")
        room = data.get("room", "")
        if sos and not room and not floor:
            data["floor"] = ""
            return data
        if floor == "named" or (not floor and room in place.floors.get("", [])):
            data["floor"] = floor = ""
            if room not in place.floors.get("", []):
                self.add_error("room", "Select a named room from this building.")
            return data
        if not floor or floor not in place.floors:
            self.add_error("floor", "Choose an available floor for this building.")
        elif sos and not room:
            return data
        elif not room:
            self.add_error("room", "Enter or select the room number.")
        elif place.floors.get(floor) and room not in place.floors[floor]:
            self.add_error("room", "Choose a confirmed room on the selected floor.")
        elif not place.floors.get(floor) and any(room in rooms for rooms in place.floors.values()):
            self.add_error("room", "That room is listed on another floor.")
        return data

    class Meta:
        model = Report
        fields = ("emergency_type", "building", "floor", "room", "location_details", "description", "affected_student")
        labels = {"building": "Building or campus area", "location_details": "Additional location details (optional)", "description": "Emergency description"}
        help_texts = {"location_details": "Optional. Add a nearby landmark, entrance or other directions."}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class ReportStatusForm(forms.Form):
    status = forms.ChoiceField(choices=())

    def __init__(self, *args, report, **kwargs):
        super().__init__(*args, **kwargs)
        next_status = NEXT_STATUS.get(report.status)
        if next_status:
            self.fields["status"].choices = [(next_status.value, next_status.label)]


class ContactForm(forms.ModelForm):
    phone = forms.RegexField(
        label="Phone number", max_length=30, regex=r"^\+?(?=(?:[^0-9]*[0-9]){3})[0-9() .-]+$",
        help_text="Enter a verified number, including any required area code.",
    )

    class Meta:
        model = EmergencyContact
        fields = ("department", "name", "phone", "availability")


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ("message",)


class AccessForm(forms.Form):
    def __init__(self, *args, account, **kwargs):
        super().__init__(*args, **kwargs)
        role = account.role.role_name
        if role in (Role.NURSE, Role.SECURITY):
            self.fields["approved"] = forms.BooleanField(
                label="Grant direct responder permission", required=False,
                initial=account.user_permissions.filter(
                    content_type__app_label="incident_reports", codename="respond_to_report"
                ).exists(),
                help_text="Group and superuser permissions still apply.",
            )
            if role == Role.SECURITY:
                self.fields["safety"] = forms.BooleanField(
                    label="Allow campus safety updates", required=False,
                    initial=account.user_permissions.filter(
                        content_type__app_label="campus_safety", codename="update_safety_status"
                    ).exists(),
                )
        elif role == Role.TEACHER:
            roles = [Role.STUDENT, Role.TEACHER]
            self.links = account.monitored_reporters
            self.fields["links"] = forms.ModelMultipleChoiceField(
                label="Students and teachers to monitor",
                queryset=User.objects.filter(role__role_name__in=roles).exclude(pk=account.pk).order_by("full_name"),
                initial=self.links.all(), required=False, widget=forms.CheckboxSelectMultiple,
            )


class ReportFilter(forms.Form):
    q = forms.CharField(label="Search", required=False, max_length=100,
                        widget=forms.TextInput(attrs={"placeholder": "Reference, name or location"}))
    emergency_type = forms.ChoiceField(required=False, choices=[("", "All types")] + Report.EmergencyType.choices)
    priority = forms.ChoiceField(required=False, choices=[("", "All priorities")] + Report.Priority.choices)
    status = forms.ChoiceField(required=False, choices=[("", "All statuses")] + Report.Status.choices)
    building = forms.ModelChoiceField(required=False, queryset=Building.objects.all(), empty_label="All buildings")
    date = forms.DateField(
        label="Submitted on (PHT)", required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
