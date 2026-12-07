from django.conf import settings
from django.db import models


class Report(models.Model):
    class EmergencyType(models.TextChoices):
        MEDICAL = "medical", "Medical Emergency"
        FIRE = "fire", "Fire"
        NATURAL_DISASTER = "natural_disaster", "Natural Disaster"
        SECURITY = "security", "Security Threat"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RESPONDING = "responding", "Responding"
        RESOLVED = "resolved", "Resolved"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    building = models.ForeignKey("campus_safety.Building", on_delete=models.PROTECT)
    emergency_type = models.CharField(max_length=20, choices=EmergencyType.choices)
    floor = models.CharField(max_length=30)
    room = models.CharField("Room number", max_length=30)
    description = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    submission_id = models.UUIDField(editable=False)

    class Meta:
        ordering = ("-created_at", "-pk")
        permissions = [("respond_to_report", "Can respond to emergency reports")]
        constraints = [
            models.UniqueConstraint(fields=["reporter", "submission_id"], name="unique_report_submission"),
        ]
