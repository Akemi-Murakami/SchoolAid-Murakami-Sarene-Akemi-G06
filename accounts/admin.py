from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import BaseUserCreationForm, UserChangeForm

from .forms import StudentIDMixin, ProfilePhotoField, normalize_email
from .models import Role, User


class AdminUserCreationForm(StudentIDMixin, BaseUserCreationForm):
    def clean_email(self):
        return normalize_email(self.cleaned_data["email"])

    class Meta:
        model = User
        fields = ("email", "full_name", "role", "student_id")


class AdminUserChangeForm(StudentIDMixin, UserChangeForm):
    profile_photo = ProfilePhotoField(required=False, widget=forms.FileInput())

    def clean_email(self):
        return normalize_email(self.cleaned_data["email"])

    class Meta:
        model = User
        fields = "__all__"


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    form = AdminUserChangeForm
    add_form = AdminUserCreationForm
    ordering = ("email",)
    list_display = ("email", "full_name", "role", "is_active", "created_at")
    list_select_related = ("role",)
    list_filter = ("role", "is_active")
    search_fields = ("email", "full_name", "student_id")
    readonly_fields = ("created_at", "last_login")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("full_name", "contact_number", "profile_photo")}),
        ("Access", {"fields": ("role", "student_id", "is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "created_at")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "full_name", "role", "student_id", "password1", "password2")}),
    )


admin.site.register(Role)
