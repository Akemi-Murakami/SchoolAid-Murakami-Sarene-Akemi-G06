from django.db import models


class Building(models.Model):
    class Status(models.TextChoices):
        SAFE = "safe", "Safe"
        CAUTION = "caution", "Caution"
        UNSAFE = "unsafe", "Unsafe"
        UNVERIFIED = "unverified", "Unverified"

    name = models.CharField(max_length=100, unique=True)
    is_area = models.BooleanField("Campus area or standalone location", default=False)
    is_listed = models.BooleanField("Available in the locator", default=True)
                                                                                                 
    floors = models.JSONField(default=dict, blank=True)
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

    @property
    def floor_groups(self):
        return sorted(self.floors.items(), key=lambda pair: int(pair[0]) if pair[0] else 0)

    def __str__(self):
        return self.name
