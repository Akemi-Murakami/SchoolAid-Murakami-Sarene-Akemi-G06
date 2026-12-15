from io import BytesIO
from uuid import uuid4

from PIL import Image, ImageOps
from django import forms
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError

from .models import GuardianLinkRequest, Role, User

MAX_PHOTO_BYTES = 2 * 1024 * 1024


def normalize_email(email):
    return email.strip().lower()


class LoginForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )
    error_messages = {
        "invalid_login": "Incorrect email or password, or the account is deactivated. Check your details and try again.",
        "inactive": "This account is deactivated. Contact a school administrator.",
    }

    def clean_username(self):
        return normalize_email(self.cleaned_data["username"])


class StudentIDMixin:
    def clean_student_id(self):
        value = self.cleaned_data.get("student_id")
        role = self.cleaned_data.get("role")
        if not role or role.role_name != Role.STUDENT:
            return None
        if not value and self.instance._state.adding:
            raise ValidationError("Student ID is required for student registration.")
        if self.instance.student_id and value != self.instance.student_id:
            raise ValidationError("An assigned Student ID cannot be changed here.")
        return value.upper() if value else None


class RegistrationForm(StudentIDMixin, forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=password_validation.password_validators_help_text_html(),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ("full_name", "email", "contact_number", "role", "student_id")
        labels = {"role": "I am registering as", "contact_number": "Contact number (optional)"}
        widgets = {
            "full_name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "contact_number": forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
                                                                                  
        self.fields["role"].queryset = Role.objects.exclude(role_name=Role.ADMIN).order_by("role_id")
        self.fields["role"].empty_label = "Select your role"
        self.fields["role"].help_text = "Administrator accounts are created by the school."

        self.fields["student_id"].help_text = "Required for students only. Enter your school-issued ID."

    def clean_email(self):
        return normalize_email(self.cleaned_data["email"])

    def clean_password2(self):
        p1 = self.cleaned_data.get("password1")
        p2 = self.cleaned_data.get("password2")
        if p1 and p2 and p1 != p2:
            raise ValidationError("The two passwords don't match.")
        return p2

    def _post_clean(self):
        super()._post_clean()
        password = self.cleaned_data.get("password2")
        if password:
            try:
                password_validation.validate_password(password, self.instance)
            except ValidationError as error:
                self.add_error("password2", error)

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])          
        if commit:
            user.save()
        return user


class ProfilePhotoField(forms.FileField):
    def to_python(self, data):
        upload = super().to_python(data)
        if not isinstance(upload, UploadedFile):
            return upload
        if upload.size > MAX_PHOTO_BYTES:
            raise ValidationError("Choose a photo no larger than 2 MB.")
        try:
            with Image.open(upload, formats=("JPEG", "PNG", "WEBP")) as source:
                if source.width * source.height > 12_000_000 or getattr(source, "is_animated", False):
                    raise ValidationError("Choose a still image up to 12 megapixels.")
                photo = ImageOps.exif_transpose(source).convert("RGB")
                photo.thumbnail((800, 800))
                photo.info.clear()
                output = BytesIO()
                photo.save(output, "JPEG", quality=88)
        except (Image.DecompressionBombError, OSError, ValueError, SyntaxError) as exc:
            raise ValidationError("Choose a readable JPEG, PNG or WebP photo.") from exc
        return ContentFile(output.getvalue(), name=f"{uuid4().hex}.jpg")


class ProfileForm(forms.ModelForm):
    profile_photo = ProfilePhotoField(
        required=False, widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        help_text="JPEG, PNG or WebP. Maximum 2 MB and 12 megapixels.",
    )

    class Meta:
        model = User
        fields = ("full_name", "email", "contact_number", "profile_photo")
        labels = {"contact_number": "Contact number", "profile_photo": "Profile photo"}
        widgets = {
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "contact_number": forms.TextInput(attrs={"inputmode": "tel"}),
        }

    def clean_email(self):
        return normalize_email(self.cleaned_data["email"])


class StudentIDForm(forms.Form):
    student_number = forms.CharField(
        label="Student ID", max_length=32, validators=User._meta.get_field("student_id").validators,
    )

    def clean_student_number(self):
        return self.cleaned_data["student_number"].upper()


class GuardianLinkRequestForm(StudentIDForm):
    student_name = forms.CharField(label="Student full name", max_length=150)
    relationship_type = forms.ChoiceField(
        label="Relationship", choices=GuardianLinkRequest.Relationship.choices,
    )


class GuardianLinkReviewForm(forms.Form):
    revision = forms.IntegerField(min_value=1, required=False, widget=forms.HiddenInput)
    decision = forms.ChoiceField(choices=(
        ("approve", "Approve and verify"),
        ("reject", "Reject request"),
        ("revoke", "Revoke verified relationship"),
    ))
    notes = forms.CharField(
        label="Administrative notes", required=False, max_length=500,
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    records_checked = forms.BooleanField(
        label="I verified this relationship against approved school records.",
        required=False,
    )

    def clean(self):
        data = super().clean()
        if data.get("decision") == "approve" and not data.get("records_checked"):
            self.add_error("records_checked", "Confirm the school-record verification before approving.")
        return data


class GuardianLinkFlagForm(forms.Form):
    reason = forms.CharField(
        label="Why are you flagging this relationship?", max_length=500,
        widget=forms.Textarea(attrs={"rows": 2}),
    )
