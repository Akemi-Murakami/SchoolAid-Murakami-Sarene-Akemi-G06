from mimetypes import guess_type

from django.contrib.auth.backends import ModelBackend
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Case, Count, Q, When
from django.http import FileResponse, Http404
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from campus_safety.models import Building
from incident_reports.models import EmergencyContact, Report, ReportStatusHistory
from incident_reports.services import RESPOND, prioritize_sos, responder_reports, submitted_reports, visible_notifications

from .decorators import role_required
from .forms import (
    GuardianLinkFlagForm, GuardianLinkRequestForm, GuardianLinkReviewForm,
    LoginForm, ProfileForm, RegistrationForm, StudentIDForm,
)
from .models import GuardianLinkRequest, Role, User
from .services import flag_guardian_link, review_guardian_link, submit_guardian_link


def _save_account_form(form, save):
    email = form.cleaned_data["email"]
    try:
        with transaction.atomic():
            save()
    except IntegrityError:
        number = form.cleaned_data.get("student_id")
        if number and User.objects.filter(student_id=number).exists():
            form.add_error("student_id", "This Student ID is unavailable. Contact the school.")
            return False
        if not User.objects.exclude(pk=form.instance.pk).filter(email=email).exists():
            raise
        form.add_error("email", "An account with this email already exists.")
        return False
    return True


@require_http_methods(["GET", "HEAD", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if form.is_valid():
            if _save_account_form(form, form.save):
                messages.success(request, "Account created. Log in to continue.")
                return redirect("login")
        messages.error(request, "We couldn't create your account. Fix the highlighted fields and try again.")
    return render(request, "accounts/register.html", {"form": form})


class SchoolAidLoginView(LoginView):
    authentication_form = LoginForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_redirect_url(self):
        url = super().get_redirect_url()
        return "" if url == self.request.path else url

    def form_valid(self, form):
        return super().form_valid(form)


class SchoolAidLogoutView(LogoutView):
    """Ends the session. Django requires POST for logout."""

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.info(request, "You have been logged out.")
        return response


@login_required
def dashboard(request):
    """Send each user to the dashboard for their role."""
    return redirect(request.user.dashboard_url_name)


def safety_overview():
                                                                                  
    return Building.objects.filter(is_listed=True).order_by(
        Case(When(status=Building.Status.UNSAFE, then=0), When(status=Building.Status.CAUTION, then=1),
             When(status=Building.Status.SAFE, then=2), default=3),
        "is_area", "pk",
    )[:3]


def report_overview(reports):
    counts = reports.aggregate(
        total=Count("pk"), **{status: Count("pk", filter=Q(status=status)) for status in Report.Status.values}
    )
    active = reports.exclude(status=Report.Status.RESOLVED).select_related(
        "building", "reporter__role", "affected_student",
    )
    recent = reports.order_by(
        Case(
            When(priority=Report.Priority.SOS, status__in=(Report.Status.PENDING, Report.Status.RESPONDING), then=0),
            When(status__in=(Report.Status.PENDING, Report.Status.RESPONDING), then=1),
            default=2,
        ),
        "-created_at", "-pk",
    ).select_related("building", "reporter__role", "affected_student")[:3]
    return {
        "counts": counts, "recent": recent, "active_reports": prioritize_sos(active)[:3],
        "active_count": active.count(),
    }


@role_required(Role.ADMIN)
def admin_dashboard(request):
    reports = Report.objects.all()
    eligible_responders = User.objects.filter(
        role__role_name__in=(Role.NURSE, Role.SECURITY), is_active=True,
    )
    approved_responders = ModelBackend().with_perm(RESPOND).filter(
        role__role_name__in=(Role.NURSE, Role.SECURITY),
    ).values_list("pk", flat=True)
    active_ids = reports.filter(
        status__in=(Report.Status.PENDING, Report.Status.RESPONDING),
    ).values("pk")
    return render(request, "dashboards/admin.html", {
        **report_overview(reports), "user_count": User.objects.count(),
        "recent_activity": ReportStatusHistory.objects.select_related(
            "report__reporter__role", "updated_by",
        ).exclude(report_id__in=active_ids).order_by("-updated_at", "-pk")[:3],
        "pending_account_reviews": eligible_responders.exclude(pk__in=approved_responders).count(),
        "received": True,
        "pending_guardian_links": GuardianLinkRequest.objects.filter(
            Q(status=GuardianLinkRequest.Status.PENDING) | Q(flagged_at__isnull=False),
        ).distinct().count(),
    })


@role_required(Role.STUDENT)
def student_dashboard(request):
    return render(request, "dashboards/student.html", {
        **report_overview(submitted_reports(request.user)),
        "buildings": safety_overview(), "emergency_contacts": EmergencyContact.objects.order_by("name")[:4],
    })


@role_required(Role.TEACHER)
def teacher_dashboard(request):
    incoming = responder_reports(request.user)
    has_received_access = request.user.monitored_reporters.filter(
        role__role_name__in=(Role.STUDENT, Role.TEACHER),
    ).exclude(pk=request.user.pk).exists()
    return render(request, "dashboards/student.html", {
        **report_overview(submitted_reports(request.user)),
        "teacher": True, "has_received_access": has_received_access,
        "incoming_count": incoming.count(),
        "incoming_pending": incoming.filter(status=Report.Status.PENDING).count(),
        "buildings": safety_overview(), "emergency_contacts": EmergencyContact.objects.order_by("name")[:4],
    })


def _role_home(request, title, intro):
    role = request.user.role.role_name
    context = {
        "page_title": title, "intro": intro, "received": True,
        "buildings": safety_overview(), "guardian": role == Role.PARENT,
        "responder_home": role in (Role.NURSE, Role.SECURITY),
    }
    if role == Role.PARENT or request.user.has_perm(RESPOND):
        reports = responder_reports(request.user)
        context.update(report_overview(reports))
        if context["responder_home"]:
            open_reports = reports.exclude(status=Report.Status.RESOLVED)
            context.update({
                "queue_reports": prioritize_sos(open_reports)[:5],
                "queue_count": open_reports.count(),
            })
    if role == Role.PARENT:
        context["relationships"] = GuardianLinkRequest.objects.filter(
            guardian=request.user, status=GuardianLinkRequest.Status.VERIFIED,
            student__role__role_name=Role.STUDENT,
        ).select_related("student").order_by("student__full_name")
        context["pending_links"] = GuardianLinkRequest.objects.filter(
            guardian=request.user, status=GuardianLinkRequest.Status.PENDING,
        )
        notification_candidates = visible_notifications(request.user).filter(
            Q(report__isnull=True) | Q(report__status=Report.Status.RESOLVED),
        ).select_related(
            "report__reporter__role", "report__affected_student", "report__building",
            "announcement", "link_event__link__student", "link_event__link__guardian",
        )[:12]
        recent_notifications = []
        seen_reports = set()
        for notice in notification_candidates:
            if notice.report_id and notice.report_id in seen_reports:
                continue
            if not notice.report_id:
                recent_notifications.append(notice)
            else:
                seen_reports.add(notice.report_id)
                report = notice.report
                notice.linked_student = (
                    report.reporter if report.reporter.role.role_name == Role.STUDENT else report.affected_student
                )
                recent_notifications.append(notice)
            if len(recent_notifications) == 3:
                break
        context["recent_notifications"] = recent_notifications
        context["emergency_contacts"] = EmergencyContact.objects.order_by("name")[:6]
    return render(request, "dashboards/role_home.html", context)


@role_required(Role.NURSE)
def nurse_dashboard(request):
    return _role_home(request, "School nurse dashboard", "Coordinate emergency care and acknowledge new reports.")


@role_required(Role.SECURITY)
def security_dashboard(request):
    return _role_home(request, "Security dashboard", "Coordinate campus response and acknowledge new reports.")


@role_required(Role.PARENT)
def parent_dashboard(request):
    return _role_home(request, "Parent/Guardian dashboard", "Follow reports involving your linked students.")


@login_required
def profile(request):
    relationships = []
    if request.user.role.role_name == Role.STUDENT:
        relationships = GuardianLinkRequest.objects.filter(
            student=request.user,
        ).select_related("guardian").order_by("-created_at", "-pk")
    return render(request, "accounts/profile.html", {"guardian_relationships": relationships})


@role_required(Role.PARENT)
@require_http_methods(["GET", "HEAD", "POST"])
def link_student(request):
    form = GuardianLinkRequestForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            submit_guardian_link(request.user, form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, "Your linking request was submitted for school verification.")
            return redirect("parent_dashboard")
    return render(request, "accounts/link_student.html", {"form": form})


@role_required(Role.STUDENT)
@require_POST
def flag_guardian_relationship(request, pk):
    link = get_object_or_404(GuardianLinkRequest, pk=pk, student=request.user)
    form = GuardianLinkFlagForm(request.POST)
    if form.is_valid():
        try:
            flag_guardian_link(link, request.user, form.cleaned_data["reason"])
        except ValidationError as error:
            messages.error(request, error.message)
        else:
            messages.success(
                request, "The relationship was flagged for school review. Verified access has been suspended.",
            )
    else:
        messages.error(request, "Enter a reason so the school can review this relationship.")
    return redirect("profile")


@role_required(Role.ADMIN)
def relationship_management(request):
    assignment = StudentIDForm(request.POST if request.method == "POST" else None)
    unassigned = User.objects.filter(role__role_name=Role.STUDENT, student_id__isnull=True)
    if request.method == "POST" and assignment.is_valid():
        student = get_object_or_404(unassigned, pk=request.POST.get("account"))
        number = assignment.cleaned_data["student_number"]
        try:
            with transaction.atomic():
                assigned = unassigned.filter(pk=student.pk).update(student_id=number)
        except IntegrityError:
            assignment.add_error("student_number", "This Student ID is already assigned.")
        else:
            if assigned:
                messages.success(request, "Student ID assigned.")
            return redirect("relationship_management")
    links = GuardianLinkRequest.objects.select_related(
        "guardian", "student", "verified_by",
    ).prefetch_related("events__actor")
    term = request.GET.get("q", "").strip()[:100]
    if term:
        query = (
            Q(guardian__full_name__icontains=term) | Q(guardian__email__icontains=term)
            | Q(student_name__icontains=term) | Q(student__full_name__icontains=term)
        )
        query |= Q(student_number__iexact=term) | Q(student__student_id__iexact=term)
        links = links.filter(query)
    status = request.GET.get("status", "")
    if status in GuardianLinkRequest.Status.values:
        links = links.filter(status=status)
    page = Paginator(links, 20).get_page(request.GET.get("page"))
    return render(request, "accounts/relationship_management.html", {
        "assignment": assignment, "unassigned": unassigned.order_by("full_name"),
        "page": page, "search_term": term, "selected_status": status,
        "statuses": GuardianLinkRequest.Status.choices,
    })


@role_required(Role.ADMIN)
@require_POST
def relationship_review(request, pk):
    link = get_object_or_404(GuardianLinkRequest.objects.select_related("guardian", "student"), pk=pk)
    form = GuardianLinkReviewForm(request.POST)
    if form.is_valid():
        try:
            review_guardian_link(
                link.pk, request.user, form.cleaned_data["decision"], form.cleaned_data["notes"],
                revision=form.cleaned_data["revision"],
            )
        except ValidationError as error:
            messages.error(request, error.message)
        else:
            messages.success(request, "Student–guardian relationship review recorded.")
    else:
        messages.error(request, "Review action was not recorded. Check the required verification confirmation.")
    return redirect("relationship_management")


@login_required
@require_http_methods(["GET", "HEAD"])
@never_cache
def profile_photo(request):
    photo = request.user.profile_photo
    if not photo:
        raise Http404
    content_type, _ = guess_type(photo.name)
    if content_type not in {"image/jpeg", "image/png", "image/webp", "image/gif", "image/bmp", "image/tiff"}:
        raise Http404
    try:
        return FileResponse(photo.open("rb"), content_type=content_type)
    except (FileNotFoundError, PermissionError) as error:
        raise Http404 from error


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def profile_edit(request):
    account = get_object_or_404(User, pk=request.user.pk)
    form = ProfileForm(request.POST if request.method == "POST" else None, request.FILES, instance=account)
    if request.method == "POST":
        if form.is_valid():
            updated_account = form.save(commit=False)
            if _save_account_form(form, lambda: updated_account.save(update_fields=form.changed_data)):
                messages.success(request, "Profile updated.")
                return redirect("profile")
        messages.error(request, "Your changes weren't saved. Fix the highlighted fields and try again.")
    return render(request, "accounts/profile_edit.html", {"form": form})


class SchoolAidPasswordChangeView(SuccessMessageMixin, PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("profile")
    success_message = "Password changed."
