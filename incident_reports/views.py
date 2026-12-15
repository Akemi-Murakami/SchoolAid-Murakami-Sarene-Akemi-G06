from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Max, Q
from django.db.models.functions import TruncDate
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.decorators import role_required
from accounts.models import GuardianLinkRequest, Role, User
from campus_safety.models import Building

from .forms import AccessForm, AnnouncementForm, ContactForm, ReportFilter, ReportForm, ReportStatusForm
from .models import Announcement, EmergencyContact, Notification, Report
from .services import (
    RESPOND, SAFETY, notify_users, prioritize_sos, responder_reports, set_direct_permission,
    submit_report, submitted_reports, timeline, update_status, visible_notifications,
)


@role_required(Role.STUDENT, Role.TEACHER)
@require_http_methods(["GET", "HEAD", "POST"])
def report_create(request, sos=False):
    initial = {"submission_token": uuid4()}
    if request.method == "GET" and request.GET.get("building"):
        key = request.GET["building"]
        if key.isascii() and key.isdecimal() and len(key) <= 18:
            place = get_object_or_404(Building, pk=key, is_listed=True)
            initial["building"] = place.pk
            floor = request.GET.get("floor")
            room = request.GET.get("room")
            if floor in place.floors:
                initial["floor"] = floor or "named"
                if room in place.floors[floor]:
                    initial["room"] = room
    form = ReportForm(request.POST if request.method == "POST" else None, reporter=request.user, initial=initial, sos=sos)
    if request.method == "POST" and form.is_valid():
        report, created = submit_report(request.user, form)
        if created and not report.received_at:
            messages.warning(request, (
                f"Report #{report.pk} recorded. No verified responder inbox received the alert. "
                "If you are in immediate danger, contact emergency services directly."
            ), extra_tags="submission-success")
        elif created:
            messages.success(
                request, f"Report #{report.pk} submitted to SchoolAid. A response is not guaranteed.",
                extra_tags="submission-success",
            )
        else:
            messages.info(request, "This report was already submitted.")
        return redirect("report_detail", pk=report.pk)
    if request.method == "POST":
        messages.error(request, "Report not submitted. Check the highlighted fields and try again.")
    locations = location_directory(form) if not sos else {}
    return render(request, "incident_reports/create.html", {
        "form": form, "sos": sos, "locations": locations,
    })


def location_directory(form):
    return {
        str(place.pk): {"name": place.name, "area": place.is_area, "floors": place.floors}
        for place in form.fields["building"].queryset
    }


def report_list(request, reports, *, received=False, status=None):
                                                                      
    params = (request.POST if request.method == "POST" else request.GET).copy()
    if status:
        params["status"] = status
    filters = ReportFilter(params)
    if filters.is_valid():
        data = filters.cleaned_data
        filter_keys = ("status", "emergency_type", "priority")
        if request.user.role.role_name != Role.PARENT:
            filter_keys += ("building",)
        for key in filter_keys:
            if data[key]:
                reports = reports.filter(**{key: data[key]})
        if data["date"]:
                                                                                               
            reports = reports.alias(
                submitted_on=TruncDate("created_at", tzinfo=timezone.get_default_timezone()),
            ).filter(submitted_on=data["date"])
        if term := data["q"]:
            narrative = Q(description__icontains=term)
            role = request.user.role.role_name
            if received and role == Role.PARENT:
                narrative = Q(pk__in=[])
            elif received and role in (Role.NURSE, Role.SECURITY):
                narrative &= Q(limited=False)
            query = Q(reporter__full_name__icontains=term) | narrative
            if role == Role.PARENT:
                query |= Q(affected_student__full_name__icontains=term)
            else:
                query |= (
                    Q(building__name__icontains=term) | Q(room__icontains=term)
                    | Q(floor__icontains=term) | Q(location_details__icontains=term)
                )
            number = term.removeprefix("#")
            if number.isdecimal() and len(number) <= 18:
                query |= Q(pk=int(number))
            reports = reports.filter(query)
    else:
        reports = reports.none()
    can_update = received and request.user.role.role_name in (Role.ADMIN, Role.NURSE, Role.SECURITY)
                                                                                
    sos_first = can_update and request.GET.get("order") == "sos"
    if sos_first:
        reports = prioritize_sos(reports)
    page = Paginator(reports, 12).get_page(params.get("page"))
    return render(request, "incident_reports/list.html", {
        "can_update": can_update, "sos_first": sos_first,
        "reports": page, "page": page, "filters": filters, "responder": received,
        "title": "Received Reports" if received else "My reports",
        "can_submit": not received and request.user.role.role_name in {Role.STUDENT, Role.TEACHER},
        "guardian": request.user.role.role_name == Role.PARENT,
    })


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def my_reports(request):
    return report_list(request, submitted_reports(request.user))


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def report_detail(request, pk):
    report = get_object_or_404(submitted_reports(request.user), pk=pk)
    if request.method == "POST" and report.priority != Report.Priority.SOS:
        raise PermissionDenied
    location_form = None
    locations = {}
    if report.priority == Report.Priority.SOS and report.status != Report.Status.RESOLVED:
        location_form = ReportForm(
            request.POST if request.method == "POST" else None,
            reporter=request.user, sos=True, instance=report,
            initial={"submission_token": report.submission_id},
        )
        if request.method == "POST":
            if location_form.is_valid() and location_form.cleaned_data["submission_token"] == report.submission_id:
                for field in ("building", "floor", "room", "location_details"):
                    setattr(report, field, location_form.cleaned_data[field])
                report.save(update_fields=("building", "floor", "room", "location_details"))
                messages.success(request, "Location details saved.")
                return redirect("report_detail", pk=pk)
            if not location_form.errors:
                location_form.add_error("submission_token", "Reload this alert before adding location details.")
            messages.error(request, "Location details not saved. Check the highlighted fields and try again.")
        locations = location_directory(location_form)
    return render(request, "incident_reports/detail.html", {
        "report": report, "timeline": timeline(report), "location_form": location_form,
        "locations": locations,
    })


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def responder_queue(request, status=None):
    return report_list(request, responder_reports(request.user), received=True, status=status)


@login_required
@require_safe
def updates(request):
    """Small, permission-scoped change signal. Fetch actual content from its normal protected view."""
    user = request.user
    role = user.role.role_name
    approved = role not in (Role.NURSE, Role.SECURITY) or user.has_perm(RESPOND)
    inbox = visible_notifications(user)
    state = inbox.aggregate(
        total=Count("pk"), latest=Max("pk"), unread=Count("pk", filter=Q(read_at__isnull=True)),
        urgent=Count("pk", filter=Q(
            read_at__isnull=True, report__priority=Report.Priority.SOS, report__status=Report.Status.PENDING,
        )),
    )
    latest_alert = inbox.filter(
        kind=Notification.Kind.NEW, read_at__isnull=True, report__status=Report.Status.PENDING,
    ).order_by("-pk").values("pk", "report__priority").first()
    state["latest_alert"] = (
        {"id": latest_alert["pk"], "priority": latest_alert["report__priority"]}
        if latest_alert else None
    )
    if role in (Role.PARENT, Role.TEACHER):
        links = (
            GuardianLinkRequest.objects.filter(
                guardian=user, status=GuardianLinkRequest.Status.VERIFIED,
            ).values_list("student_id", flat=True)
            if role == Role.PARENT else user.monitored_reporters
        )
                                                                              
                                                                            
        ids = list(links.order_by("pk").values_list("pk", "role_id")) if role == Role.TEACHER else list(links)
        state["scope"] = salted_hmac("report-links", str(ids)).hexdigest()
    if role in (Role.STUDENT, Role.TEACHER):
        state["submitted"] = Report.objects.filter(reporter=user).aggregate(last=Max("pk"))["last"]
    if approved and role in (Role.ADMIN, Role.NURSE, Role.SECURITY, Role.TEACHER, Role.PARENT):
        state["pending"] = responder_reports(user).filter(status=Report.Status.PENDING).count()
    state["account"] = f"{user.pk}-{user.role_id}"
    state["approved"] = approved
    return JsonResponse(state)


@login_required
@require_safe
def notifications(request):
    inbox = visible_notifications(request.user).select_related(
        "report__reporter__role", "report__affected_student", "report__building",
        "announcement", "link_event__link__guardian", "link_event__link__student",
    )
    page = Paginator(inbox, 15).get_page(request.GET.get("page"))
    if request.user.role.role_name == Role.PARENT:
        for notice in page.object_list:
            if notice.report_id:
                report = notice.report
                notice.linked_student = (
                    report.reporter if report.reporter.role.role_name == Role.STUDENT
                    else report.affected_student
                )
    return render(request, "incident_reports/notifications.html", {"page": page})


@login_required
@require_POST
def mark_read(request, pk=None):
    inbox = visible_notifications(request.user)
    if pk is not None:
        get_object_or_404(inbox, pk=pk)
        inbox = inbox.filter(pk=pk)
    inbox.filter(read_at__isnull=True).update(read_at=timezone.now())
    return redirect("notifications")


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def responder_detail(request, pk):
    report = get_object_or_404(responder_reports(request.user), pk=pk)
    can_update = request.user.role.role_name in (Role.ADMIN, Role.NURSE, Role.SECURITY)
    if request.method == "POST" and not can_update:
        raise PermissionDenied
    form = None
    if can_update:
        form = ReportStatusForm(request.POST if request.method == "POST" else None, report=report)
        if request.method == "POST" and form.is_valid():
            if update_status(request.user, report, form.cleaned_data["status"]):
                messages.success(request, "Report status updated.")
            else:
                messages.error(request, "Status changed. Review the latest report.")
            return redirect("responder_detail", pk=pk)
    guardian_view = request.user.role.role_name == Role.PARENT
    guardian_student = None
    if guardian_view:
        guardian_student = report.reporter if report.reporter.role.role_name == Role.STUDENT else report.affected_student
    return render(request, "incident_reports/detail.html", {
        "report": report, "timeline": timeline(report), "received": True, "form": form,
        "resolved": report.status == Report.Status.RESOLVED,
        "guardian_view": guardian_view, "guardian_student": guardian_student,
    })


@login_required
@require_safe
def contacts(request):
    groups = {key: [] for key, label in EmergencyContact.Department.choices}
    for contact in EmergencyContact.objects.order_by("name"):
        groups[contact.department].append(contact)
    return render(request, "incident_reports/contacts.html", {
        "groups": [(label, groups[key]) for key, label in EmergencyContact.Department.choices],
        "manage": request.user.role.role_name == Role.ADMIN,
    })


@role_required(Role.ADMIN)
@require_http_methods(["GET", "HEAD", "POST"])
def contact_edit(request, pk=None, delete=False):
    contact = get_object_or_404(EmergencyContact, pk=pk) if pk is not None else None
    form = None if delete else ContactForm(request.POST if request.method == "POST" else None, instance=contact)
    if request.method == "POST":
        if delete:
            contact.delete()
            messages.success(request, "Emergency contact removed.")
            return redirect("contacts")
        if form.is_valid():
            form.save()
            messages.success(request, "Emergency contact saved.")
            return redirect("contacts")
    return render(request, "incident_reports/manage.html", {
        "title": "Delete contact" if delete else ("Edit contact" if contact else "Add contact"),
        "subject": contact.name if delete else "", "form": form, "back": "contacts",
    })


@role_required(Role.ADMIN, Role.PARENT)
@require_http_methods(["GET", "HEAD", "POST"])
def announcements(request):
    form = None
    if request.user.role.role_name == Role.ADMIN:
        form = AnnouncementForm(request.POST if request.method == "POST" else None)
        if request.method == "POST" and form.is_valid():
            with transaction.atomic():
                announcement = form.save()
                notify_users(User.objects.filter(role__role_name=Role.PARENT),
                             Notification.Kind.NEWS, announcement=announcement)
            messages.success(request, "Announcement published to guardians.")
            return redirect("announcements")
    elif request.method == "POST":
        raise PermissionDenied
    return render(request, "incident_reports/announcements.html", {
        "form": form, "announcements": Announcement.objects.all(),
    })


@role_required(Role.ADMIN)
@require_http_methods(["GET", "HEAD", "POST"])
def access(request, pk=None):
    accounts = User.objects.select_related("role").filter(
        role__role_name__in=[Role.TEACHER, Role.NURSE, Role.SECURITY]
    ).order_by("full_name")
    if pk is None:
        return render(request, "incident_reports/access.html", {"accounts": accounts})
    account = get_object_or_404(accounts, pk=pk)
    form = AccessForm(request.POST if request.method == "POST" else None, account=account)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            if "links" in form.cleaned_data:
                form.links.set(form.cleaned_data["links"])
            else:
                set_direct_permission(account, RESPOND, form.cleaned_data["approved"])
                if "safety" in form.cleaned_data:
                    set_direct_permission(account, SAFETY, form.cleaned_data["safety"])
        messages.success(request, "Report access saved.")
        return redirect("access")
    return render(request, "incident_reports/manage.html", {
        "title": "Save access", "subject": account, "form": form, "back": "access",
    })
