from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


class Role(models.Model):
    """ROLES table from the SDD: one role can be assigned to many users."""

    ADMIN = "Administrator"
    STUDENT = "Student"
    TEACHER = "Teacher"
    NURSE = "School Nurse"
    SECURITY = "Security Personnel"
    PARENT = "Parent/Guardian"
    ALL = [ADMIN, STUDENT, TEACHER, NURSE, SECURITY, PARENT]

    role_id = models.AutoField(primary_key=True)
    role_name = models.CharField(max_length=50, unique=True, choices=[(name, name) for name in ALL])

    def __str__(self):
        return self.role_name


ROLE_DASHBOARDS = {
    Role.ADMIN: "admin_dashboard",
    Role.STUDENT: "student_dashboard",
    Role.TEACHER: "teacher_dashboard",
    Role.NURSE: "nurse_dashboard",
    Role.SECURITY: "security_dashboard",
    Role.PARENT: "parent_dashboard",
}


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)  
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        if "role" not in extra_fields:
            extra_fields["role"], _ = Role.objects.get_or_create(role_name=Role.PARENT)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if "role" not in extra_fields:
            extra_fields["role"], _ = Role.objects.get_or_create(role_name=Role.ADMIN)
        return self._create_user(email, password, **extra_fields)


phone_validator = RegexValidator(
    regex=r"^\+?[0-9\s\-]{7,20}$",
    message="Enter a valid contact number, such as 0917 123 4567.",
)


class User(AbstractBaseUser, PermissionsMixin):
    """USERS table from the SDD. Email is the login name."""

    user_id = models.AutoField(primary_key=True)
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="users")
    full_name = models.CharField(max_length=150)
    email = models.EmailField(
        max_length=150,
        unique=True,
        error_messages={"unique": "An account with this email already exists."},
    )
    student_id = models.CharField(
        "Student ID", max_length=32, unique=True, null=True, blank=True,
        validators=[RegexValidator(r"^[A-Za-z0-9][A-Za-z0-9-]*\Z", "Use letters, digits and hyphens.")],
        error_messages={"unique": "This Student ID is unavailable. Contact the school."},
    )
    contact_number = models.CharField(max_length=20, blank=True, validators=[phone_validator])
    profile_photo = models.ImageField(upload_to="profile_photos/", blank=True, null=True)
    is_active = models.BooleanField(default=True)  
    is_staff = models.BooleanField(default=False)  
    created_at = models.DateTimeField(auto_now_add=True)

    linked_students = models.ManyToManyField("self", symmetrical=False, blank=True, related_name="guardians")
    monitored_reporters = models.ManyToManyField("self", symmetrical=False, blank=True, related_name="monitoring_teachers")

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.email})"

    def save(self, *args, **kwargs):
        self.student_id = (self.student_id or "").strip().upper() or None
        self.email = self.email.lower()
        super().save(*args, **kwargs)

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.full_name.split(" ")[0]

    @property
    def dashboard_url_name(self):
        return ROLE_DASHBOARDS.get(self.role.role_name, "profile")


class LoginWindow(models.Model):
    """Shared fixed-window counters across WSGI workers. No plaintext identifiers."""

    digest = models.CharField(max_length=64, primary_key=True)
    attempts = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)


class GuardianLinkRequest(models.Model):
    """A submitted claim whose verified state is the guardian relationship."""

    class Relationship(models.TextChoices):
        MOTHER = "mother", "Mother"
        FATHER = "father", "Father"
        GUARDIAN = "guardian", "Legal Guardian"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending Verification"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"
        REVOKED = "revoked", "Revoked"

    guardian = models.ForeignKey(User, on_delete=models.PROTECT, related_name="student_requests")
                                                                                           
    student_number = models.CharField(max_length=32)
    student_name = models.CharField(max_length=150)
    student = models.ForeignKey(User, null=True, on_delete=models.PROTECT, related_name="guardian_requests")
    relationship_type = models.CharField(max_length=10, choices=Relationship.choices, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(default=timezone.now, null=True, editable=False)
    verified_at = models.DateTimeField(null=True, editable=False)
    verified_by = models.ForeignKey(User, null=True, on_delete=models.PROTECT, related_name="verified_links")
    flagged_at = models.DateTimeField(null=True, editable=False)
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [
            models.UniqueConstraint(fields=["guardian", "student_number"], name="unique_guardian_student_claim"),
            models.CheckConstraint(
                condition=(models.Q(status__in=["pending", "rejected"])
                           | models.Q(status__in=["verified", "revoked"], student__isnull=False)),
                name="guardian_requires_matched_student",
            ),
        ]

    @property
    def relationship_label(self):
        return self.get_relationship_type_display() or "Relationship not recorded"


class GuardianLinkEvent(models.Model):
    """Append a history entry for each request and school decision, including repeat reviews."""

    class Action(models.TextChoices):
        REQUEST = "request", "Link requested"
        APPROVE = "approve", "Link approved"
        REJECT = "reject", "Request rejected"
        REVOKE = "revoke", "Link revoked"
        FLAG = "flag", "Flagged for review"
        REVIEW = "review", "Review completed"

    link = models.ForeignKey(GuardianLinkRequest, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(User, on_delete=models.PROTECT, related_name="link_actions")
    action = models.CharField(max_length=10, choices=Action.choices)
    relationship_type = models.CharField(max_length=10, choices=GuardianLinkRequest.Relationship.choices, blank=True)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
