from django.db import models


class Building(models.Model):
    class Status(models.TextChoices):
        SAFE = "safe", "Safe"
        CAUTION = "caution", "Caution"
        UNSAFE = "unsafe", "Unsafe"
        UNVERIFIED = "unverified", "Unverified"

    name = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.UNVERIFIED)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("pk",)
        permissions = [("update_safety_status", "Can update campus safety status")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["safe", "caution", "unsafe", "unverified"]),
                name="campus_safety_valid_status",
            ),
        ]
