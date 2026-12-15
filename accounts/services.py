"""Transactional operations for student-guardian relationship requests."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from incident_reports.models import Notification

from .models import GuardianLinkEvent, GuardianLinkRequest, Role, User


def _notify_link_event(event, users):
    recipient_ids = {user.pk for user in users if user and user.is_active}
    Notification.objects.bulk_create([
        Notification(recipient_id=pk, kind=Notification.Kind.LINK, link_event=event)
        for pk in recipient_ids
    ])


@transaction.atomic
def submit_guardian_link(guardian, data):
    student = User.objects.filter(
        pk=data["student_number"], role__role_name=Role.STUDENT,
    ).first()
    link, created = GuardianLinkRequest.objects.get_or_create(
        guardian=guardian,
        student_number=data["student_number"],
        defaults={
            "student": student,
            "student_name": data["student_name"].strip(),
            "relationship_type": data["relationship_type"],
        },
    )
    if not created:
        link = GuardianLinkRequest.objects.select_for_update().get(pk=link.pk)
    if not created and link.status == GuardianLinkRequest.Status.VERIFIED:
        raise ValidationError("This relationship is already verified.")
    if not created and link.status == GuardianLinkRequest.Status.PENDING:
        if (link.student_name.casefold() == data["student_name"].strip().casefold()
                and link.relationship_type == data["relationship_type"]):
            return link, False
        link.student = student
        link.student_name = data["student_name"].strip()
        link.relationship_type = data["relationship_type"]
        link.revision += 1
        link.save(update_fields=("student", "student_name", "relationship_type", "revision"))
    elif not created:
        link.student = student
        link.student_name = data["student_name"].strip()
        link.relationship_type = data["relationship_type"]
        link.status = GuardianLinkRequest.Status.PENDING
        link.verified_at = None
        link.verified_by = None
        link.revision += 1
        link.save(update_fields=(
            "student", "student_name", "relationship_type", "status", "verified_at",
            "verified_by", "revision",
        ))
    elif not created:
        raise ValidationError("This relationship request could not be updated.")
    event = GuardianLinkEvent.objects.create(
        link=link, actor=guardian, action=GuardianLinkEvent.Action.REQUEST,
        relationship_type=link.relationship_type,
    )
    _notify_link_event(event, (guardian, student))
    return link, True


@transaction.atomic
def review_guardian_link(link_id, administrator, decision, notes=""):
    link = GuardianLinkRequest.objects.select_for_update().select_related(
        "guardian__role", "student__role",
    ).get(pk=link_id)
    now = timezone.now()
    if decision == "approve":
        if link.guardian.role.role_name != Role.PARENT or not link.guardian.is_active:
            raise ValidationError("The guardian account is not eligible for verification.")
        student = User.objects.filter(
            pk=link.student_number, role__role_name=Role.STUDENT, is_active=True,
        ).first()
        if not student or not link.relationship_type:
            raise ValidationError("The submitted student account could not be verified.")
        if link.status == GuardianLinkRequest.Status.VERIFIED:
            raise ValidationError("This relationship is already verified.")
        link.student = student
        link.status = GuardianLinkRequest.Status.VERIFIED
        link.verified_at = now
        link.verified_by = administrator
        link.flagged_at = None
        action = GuardianLinkEvent.Action.APPROVE
    elif decision == "reject":
        if link.status == GuardianLinkRequest.Status.VERIFIED:
            raise ValidationError("Revoke a verified relationship instead of rejecting it.")
        link.status = GuardianLinkRequest.Status.REJECTED
        link.verified_at = None
        link.verified_by = None
        link.flagged_at = None
        action = GuardianLinkEvent.Action.REJECT
    elif decision == "revoke":
        if link.status != GuardianLinkRequest.Status.VERIFIED:
            raise ValidationError("Only verified relationships can be revoked.")
        link.status = GuardianLinkRequest.Status.REVOKED
        link.flagged_at = None
        action = GuardianLinkEvent.Action.REVOKE
    else:
        raise ValidationError("Choose a valid administrative action.")
    link.save(update_fields=("student", "status", "verified_at", "verified_by", "flagged_at"))
    event = GuardianLinkEvent.objects.create(
        link=link, actor=administrator, action=action,
        relationship_type=link.relationship_type, notes=notes.strip(),
    )
    _notify_link_event(event, (link.guardian, link.student))
    return link


@transaction.atomic
def flag_guardian_link(link, student, reason):
    link = GuardianLinkRequest.objects.select_for_update().get(pk=link.pk, student=student)
    if link.flagged_at or link.status in (
        GuardianLinkRequest.Status.REJECTED, GuardianLinkRequest.Status.REVOKED,
    ):
        raise ValidationError("This request is already inactive.")
    link.flagged_at = timezone.now()
    if link.status == GuardianLinkRequest.Status.VERIFIED:
        link.status = GuardianLinkRequest.Status.REVOKED
    link.save(update_fields=("status", "flagged_at"))
    event = GuardianLinkEvent.objects.create(
        link=link, actor=student, action=GuardianLinkEvent.Action.FLAG,
        relationship_type=link.relationship_type, notes=reason.strip(),
    )
    administrators = User.objects.filter(role__role_name=Role.ADMIN, is_active=True)
    recipient_ids = set(administrators.values_list("pk", flat=True))
    recipient_ids.update((student.pk, link.guardian_id))
    Notification.objects.bulk_create([
        Notification(recipient_id=pk, kind=Notification.Kind.LINK, link_event=event)
        for pk in recipient_ids
    ])
    return link
