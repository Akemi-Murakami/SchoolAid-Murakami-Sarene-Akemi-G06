"""Shared access rules and transactional report operations."""
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Case, Q, When

from accounts.models import GuardianLinkRequest, Role, User

from .models import Notification, Report, ReportStatusHistory

RESPOND = "incident_reports.respond_to_report"
SAFETY = "campus_safety.update_safety_status"
NEXT_STATUS = {
    Report.Status.PENDING: Report.Status.RESPONDING,
    Report.Status.RESPONDING: Report.Status.RESOLVED,
}


def submitted_reports(user):
    if user.role.role_name not in (Role.STUDENT, Role.TEACHER):
        return Report.objects.none()
    return Report.objects.filter(reporter=user).select_related("building")


def prioritize_sos(reports):
    return reports.order_by(
        Case(
            When(priority=Report.Priority.SOS, status=Report.Status.PENDING, then=0),
            When(priority=Report.Priority.SOS, status=Report.Status.RESPONDING, then=1),
            default=2,
        ),
        "-created_at", "-pk",
    )


def responder_reports(user):
    if not user.is_active:
        raise PermissionDenied
    reports = Report.objects.select_related("building", "reporter__role")
    role = user.role.role_name
    if role == Role.ADMIN:
        return reports
    if role == Role.PARENT:
        students = User.objects.filter(
            guardian_requests__guardian=user,
            guardian_requests__status=GuardianLinkRequest.Status.VERIFIED,
            role__role_name=Role.STUDENT,
        )
        return reports.filter(Q(reporter__in=students) | Q(affected_student__in=students))
    if role == Role.TEACHER:
        assigned = user.monitored_reporters.filter(role__role_name__in=[Role.STUDENT, Role.TEACHER])
        return reports.filter(
            Q(reporter__in=assigned) | Q(affected_student__in=assigned.filter(role__role_name=Role.STUDENT))
        ).exclude(reporter=user)
    if role in (Role.NURSE, Role.SECURITY) and user.has_perm(RESPOND):
                                                                         
                                                                           
        medical = Q(emergency_type=Report.EmergencyType.MEDICAL)
        return reports.annotate(limited=medical if role == Role.SECURITY else ~medical)
    raise PermissionDenied


def visible_notifications(user):
                                                                               
    role = user.role.role_name
    scope = Q(report__reporter=user) if role in (Role.STUDENT, Role.TEACHER) else Q(pk__in=[])
    if role in (Role.ADMIN, Role.PARENT, Role.TEACHER) or (
        role in (Role.NURSE, Role.SECURITY) and user.has_perm(RESPOND)
    ):
        scope |= Q(report__in=responder_reports(user))
    if role == Role.PARENT:
        scope |= Q(kind=Notification.Kind.NEWS)
        scope |= Q(kind=Notification.Kind.LINK, link_event__link__guardian=user)
    if role == Role.STUDENT:
        scope |= Q(kind=Notification.Kind.LINK, link_event__link__student=user)
    if role == Role.ADMIN:
        scope |= Q(kind=Notification.Kind.LINK)
    if role in (Role.NURSE, Role.SECURITY) and user.has_perm(RESPOND):
        scope |= Q(kind=Notification.Kind.ACCESS)
    return user.notifications.filter(scope)


def notify_users(users, kind, **fields):
    ids = users.filter(is_active=True).order_by().values_list("pk", flat=True).distinct()
    return Notification.objects.bulk_create(
        [Notification(recipient_id=pk, kind=kind, **fields) for pk in ids], batch_size=500
    )


def notify_report(report, kind):
                                                                             
    responders = set(ModelBackend().with_perm(RESPOND).filter(
        role__role_name__in=(Role.NURSE, Role.SECURITY), is_active=True,
    ).values_list("pk", flat=True))
    involved = User.objects.filter(
        pk__in=[report.reporter_id, report.affected_student_id], role__role_name__in=[Role.STUDENT, Role.TEACHER],
    )
    students = involved.filter(role__role_name=Role.STUDENT)
    targets = (
        Q(role__role_name=Role.ADMIN) | Q(pk__in=responders)
        | Q(
            role__role_name=Role.PARENT,
            student_requests__student__in=students,
            student_requests__status=GuardianLinkRequest.Status.VERIFIED,
        )
        | Q(role__role_name=Role.TEACHER, monitored_reporters__in=involved)
    )
    owner = Q(pk=report.reporter_id, role__role_name__in=(Role.STUDENT, Role.TEACHER))
    recipients = User.objects.filter(targets | owner).distinct()
    if kind == Notification.Kind.NEW:
        recipients = recipients.exclude(pk=report.reporter_id)
    notices = notify_users(recipients, kind, report=report, status=report.status)
                                                                          
                                                                               
    if kind == Notification.Kind.NEW:
        delivery = next((n for n in notices if n.recipient_id in responders), None)
        if delivery:
            report.received_at = delivery.created_at
            report.save(update_fields=["received_at"])


@transaction.atomic
def submit_report(reporter, form):
    report, created = Report.objects.get_or_create(
        reporter=reporter, submission_id=form.cleaned_data["submission_token"],
        defaults={
            "priority": form.instance.priority,
            **{name: form.cleaned_data[name] for name in form.Meta.fields if name in form.cleaned_data},
        },
    )
    if created:
        notify_report(report, Notification.Kind.NEW)
    return report, created


@transaction.atomic
def update_status(user, report, status):
    if user.role.role_name not in (Role.ADMIN, Role.NURSE, Role.SECURITY):
        raise PermissionDenied
    if report.status not in NEXT_STATUS or status != NEXT_STATUS[report.status]:
        return False
                                                                                                  
    changed = responder_reports(user).filter(pk=report.pk, status=report.status).update(status=status)
    if not changed:
        return False
    ReportStatusHistory.objects.create(
        report=report, previous_status=report.status, new_status=status, updated_by=user,
    )
    report.status = status
    notify_report(report, Notification.Kind.STATUS)
    return True


def timeline(report):
    history = {item.new_status: item for item in report.history.select_related("updated_by")}
    recorded = {status: item.updated_at for status, item in history.items()}
    recorded[Report.Status.PENDING] = report.created_at
    current = Report.Status.values.index(report.status)
    return [
        {"value": value, "label": label, "time": recorded.get(value),
         "actor": history[value].updated_by.full_name if value in history else None,
         "current": i == current, "reached": i <= current}
        for i, (value, label) in enumerate(Report.Status.choices)
    ]


def set_direct_permission(account, name, enabled):
    app, code = name.split(".")
    permission = Permission.objects.get(content_type__app_label=app, codename=code)
    if enabled:
        account.user_permissions.add(permission)
    else:
        account.user_permissions.remove(permission)
