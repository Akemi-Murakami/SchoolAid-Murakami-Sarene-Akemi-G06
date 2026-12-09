from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from accounts.decorators import role_required
from accounts.models import Role

from .forms import ReportForm, ReportStatusForm
from .models import Report


@role_required(Role.STUDENT, Role.TEACHER)
@require_http_methods(["GET", "HEAD", "POST"])
def report_create(request):
    form = ReportForm(request.POST if request.method == "POST" else None,
                      initial={"submission_token": uuid4()})
    if request.method == "POST" and form.is_valid():
        report, created = Report.objects.get_or_create(
            reporter=request.user,
            submission_id=form.cleaned_data["submission_token"],
            defaults={name: form.cleaned_data[name] for name in ReportForm.Meta.fields},
        )
        if created:
            messages.success(request, "Emergency report submitted to the SchoolAid responder queue.")
        else:
            messages.info(request, "This report was already submitted.")
        return redirect("report_detail", pk=report.pk)
    return render(request, "incident_reports/create.html", {"form": form})


@login_required
@require_safe
def my_reports(request):
    reports = Report.objects.filter(reporter=request.user).select_related("building")
    return render(request, "incident_reports/list.html", {
        "reports": reports, "title": "My reports",
        "can_submit": request.user.role.role_name in {Role.STUDENT, Role.TEACHER},
    })


@login_required
@require_safe
def report_detail(request, pk):
    report = get_object_or_404(Report.objects.select_related("building"), pk=pk, reporter=request.user)
    return render(request, "incident_reports/detail.html", {"report": report})


def responder_reports(user):
    reports = Report.objects.select_related("building", "reporter")
    role = user.role.role_name
    if role == Role.ADMIN:
        return reports
    if user.has_perm("incident_reports.respond_to_report"):
        if role == Role.NURSE:
            return reports.filter(emergency_type=Report.EmergencyType.MEDICAL)
        if role == Role.SECURITY:
            return reports.exclude(emergency_type=Report.EmergencyType.MEDICAL)
    raise PermissionDenied


@login_required
@require_safe
def responder_queue(request):
    reports = responder_reports(request.user).order_by("created_at", "pk")
    return render(request, "incident_reports/list.html", {
        "reports": reports, "title": "Responder queue", "responder": True,
    })


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def responder_detail(request, pk):
    report = get_object_or_404(responder_reports(request.user), pk=pk)
    form = ReportStatusForm(request.POST if request.method == "POST" else None, instance=report)
    if request.method == "POST" and form.is_valid():
        report.save(update_fields=["status"])
        messages.success(request, "Report status updated.")
        return redirect("responder_detail", pk=report.pk)
    return render(request, "incident_reports/detail.html", {"report": report, "form": form})
