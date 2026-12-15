from django.conf import settings
from django.db import models


class Report(models.Model):
    class EmergencyType(models.TextChoices):
        MEDICAL = "medical", "Medical Emergency"
        FIRE = "fire", "Fire"
        NATURAL_DISASTER = "natural_disaster", "Natural Disaster"
        SECURITY = "security", "Security Threat"
        OTHER = "other", "Other"

    class Priority(models.TextChoices):
        STANDARD = "standard", "Standard"
        SOS = "sos", "Urgent SOS"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RESPONDING = "responding", "Responding"
        RESOLVED = "resolved", "Resolved"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    affected_student = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, related_name="involved_reports", on_delete=models.PROTECT,
    )
    building = models.ForeignKey("campus_safety.Building", on_delete=models.PROTECT, null=True, blank=True)
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.STANDARD)
    received_at = models.DateTimeField(null=True, blank=True, editable=False)
    emergency_type = models.CharField(max_length=20, choices=EmergencyType.choices)
    floor = models.CharField(max_length=30, blank=True)
    room = models.CharField("Room number", max_length=30, blank=True)
    location_details = models.CharField("Additional location details", max_length=250, blank=True)
    description = models.TextField(max_length=2000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    submission_id = models.UUIDField(editable=False)

    @property
    def location_display(self):
        parts = [self.building.name] if self.building_id else []
        if self.floor:
            parts.append(f"Floor {self.floor}")
        if self.room:
            parts.append(f"Room {self.room}" if self.room.isdecimal() else self.room)
        if self.location_details:
            parts.append(self.location_details)
        return " / ".join(parts) or "Location not provided"

    class Meta:
        ordering = ("-created_at", "-pk")
        permissions = [("respond_to_report", "Can respond to emergency reports")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(emergency_type__in=["medical", "fire", "natural_disaster", "security", "other"]),
                name="report_valid_type",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "responding", "resolved"]), name="report_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(priority="sos") | models.Q(priority="standard", building__isnull=False),
                name="report_priority_location",
            ),
            models.UniqueConstraint(fields=["reporter", "submission_id"], name="unique_report_submission"),
        ]


class EmergencyContact(models.Model):
    class Department(models.TextChoices):
        CLINIC = "clinic", "School Clinic"
        NURSE = "nurse", "School Nurse"
        SECURITY = "security", "School Security"
        ADMIN = "admin", "School Administration"
        LOCAL = "local", "Local Emergency Services"
        FIRE = "fire", "Fire Department"

    department = models.CharField(max_length=12, choices=Department.choices)
    name = models.CharField("Contact name", max_length=150)
    phone = models.CharField("Phone number", max_length=30)
    availability = models.CharField(max_length=150)

    @property
    def dial_number(self):
        return "".join(c for c in self.phone if c in "+0123456789")


class Announcement(models.Model):
    message = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class ReportStatusHistory(models.Model):
    report = models.ForeignKey(Report, related_name="history", on_delete=models.CASCADE)
    previous_status = models.CharField(max_length=10, choices=Report.Status.choices)
    new_status = models.CharField(max_length=10, choices=Report.Status.choices)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("updated_at", "pk")
        constraints = [
            models.UniqueConstraint(fields=["report", "new_status"], name="unique_report_stage"),
            models.CheckConstraint(
                condition=(models.Q(previous_status="pending", new_status="responding")
                           | models.Q(previous_status="responding", new_status="resolved")),
                name="valid_report_transition",
            ),
        ]


class Notification(models.Model):
    class Kind(models.TextChoices):
        NEW = "new", "New emergency report"
        STATUS = "status", "Report status changed"
        ACCESS = "access", "Responder access approved"
        NEWS = "news", "School announcement"
        LINK = "link", "Student-guardian relationship"

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="notifications", on_delete=models.CASCADE)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    report = models.ForeignKey(Report, blank=True, null=True, on_delete=models.CASCADE)
    status = models.CharField(max_length=10, choices=Report.Status.choices, blank=True)
    announcement = models.ForeignKey(Announcement, blank=True, null=True, on_delete=models.CASCADE)
    link_event = models.ForeignKey("accounts.GuardianLinkEvent", blank=True, null=True, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = [models.Index(fields=["recipient", "read_at"], name="recipient_unread")]
