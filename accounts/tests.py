from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import GuardianLinkRequest, Role, User

PASSWORD = "Str0ng!pass99"


def make_user(email="teacher@school.test", role=Role.TEACHER, **extra):
    full_name = extra.pop("full_name", "Test User")
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        full_name=full_name,
        role=Role.objects.get(role_name=role),
        **extra,
    )


def verified_guardian_link(guardian, student, verified_by=None):
    return GuardianLinkRequest.objects.create(
        guardian=guardian,
        student=student,
        student_number=student.student_id or f"account:{student.pk}",
        student_name=student.full_name,
        relationship_type=GuardianLinkRequest.Relationship.GUARDIAN,
        status=GuardianLinkRequest.Status.VERIFIED,
        verified_at=timezone.now(),
        verified_by=verified_by,
    )


class StudentIDAdminTests(TestCase):
    def test_admin_assign_edit_search_and_link(self):
        admin = User.objects.create_superuser("admin@school.test", PASSWORD, full_name="Admin")
        student = make_user("student@school.test", Role.STUDENT)
        guardian = make_user("parent@school.test", Role.PARENT)
        make_user("other@school.test", Role.STUDENT, student_id="S-003")
        self.client.force_login(admin)
        url = reverse("admin:accounts_user_change", args=[student.pk])
        self.assertContains(self.client.get(url), 'name="student_id"')
        data = {
            "full_name": student.full_name, "email": student.email,
            "role": student.role_id, "is_active": "on", "_save": "Save",
        }
        for value in ("s-001", "s-002"):
            response = self.client.post(url, {**data, "student_id": value})
            self.assertEqual(response.status_code, 302)
            student.refresh_from_db()
            self.assertEqual(student.student_id, value.upper())
        duplicate = self.client.post(url, {**data, "student_id": "s-003"})
        self.assertContains(duplicate, "Student ID is unavailable")
        results = self.client.get(reverse("admin:accounts_user_changelist"), {"q": "s-002"})
        self.assertContains(results, student.email)
        self.assertContains(results, "S-002")
        self.client.force_login(student)
        self.assertContains(self.client.get(reverse("profile")), "S-002")
        self.client.force_login(guardian)
        self.client.post(reverse("link_student"), {
            "student_number": "s-002", "student_name": student.full_name,
            "relationship_type": "mother",
        })
        link = GuardianLinkRequest.objects.get(guardian=guardian)
        self.assertEqual(link.student, student)
        self.assertEqual(link.status, GuardianLinkRequest.Status.PENDING)


class RegistrationTests(TestCase):
    def data(self, **overrides):
        data = {
            "full_name": "Ana Reyes",
            "email": "ana@school.test",
            "contact_number": "09171234567",
            "role": Role.objects.get(role_name=Role.TEACHER).pk,
            "password1": PASSWORD,
            "password2": PASSWORD,
        }
        data.update(overrides)
        return data

    def test_register_creates_user_with_hashed_password(self):
        response = self.client.post(reverse("register"), self.data())
        self.assertRedirects(response, reverse("login"))
        user = User.objects.get(email="ana@school.test")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_duplicate_email_is_rejected(self):
        make_user(email="ana@school.test")
        response = self.client.post(reverse("register"), self.data())
        self.assertContains(response, "already exists")
        self.assertEqual(User.objects.count(), 1)

    def test_mismatched_passwords_are_rejected(self):
        response = self.client.post(reverse("register"), self.data(password2="Different!pass99"))
        self.assertContains(response, "don&#x27;t match")
        self.assertFalse(User.objects.filter(email="ana@school.test").exists())

    def test_invalid_email_is_rejected(self):
        response = self.client.post(reverse("register"), self.data(email="not-an-email"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_student_can_register(self):
        student_role = Role.objects.get(role_name=Role.STUDENT)
        response = self.client.post(reverse("register"), self.data(role=student_role.pk, student_id="s-001"))
        self.assertRedirects(response, reverse("login"))
        student = User.objects.get(email="ana@school.test")
        self.assertEqual(student.role.role_name, Role.STUDENT)
        self.assertTrue(student.check_password(PASSWORD))

        self.assertEqual(student.student_id, "S-001")
        self.client.force_login(student)
        self.assertContains(self.client.get(reverse("profile")), "S-001")

    def test_student_id_required_and_unique(self):
        role = Role.objects.get(role_name=Role.STUDENT)
        make_user("existing@school.test", Role.STUDENT, student_id="S-001")
        for value in ("", "s-001", "account:1"):
            response = self.client.post(reverse("register"), self.data(role=role.pk, student_id=value))
            self.assertIn("student_id", response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_existing_student_id_assignment(self):
        student = make_user("old@school.test", Role.STUDENT)
        admin = make_user("admin@school.test", Role.ADMIN)
        parent = make_user("parent@school.test", Role.PARENT)
        url = reverse("relationship_management")
        data = {"account": student.pk, "student_number": "ab-003"}
        self.client.force_login(parent)
        self.client.post(url, data)
        student.refresh_from_db()
        self.assertIsNone(student.student_id)
        self.client.force_login(admin)
        self.assertRedirects(self.client.post(url, data), url)
        student.refresh_from_db()
        self.assertEqual(student.student_id, "AB-003")

    def test_cannot_self_register_as_administrator(self):
        admin_role = Role.objects.get(role_name=Role.ADMIN)
        response = self.client.post(reverse("register"), self.data(role=admin_role.pk))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())


class LoginLogoutTests(TestCase):
    def test_valid_login_goes_to_role_dashboard(self):
        make_user()
        response = self.client.post(reverse("login"), {"username": "teacher@school.test", "password": PASSWORD})
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        dashboard = self.client.get(reverse("teacher_dashboard"))
        self.assertContains(dashboard, "Welcome, Test")
        self.assertNotContains(dashboard, "Welcome back")

    def test_invalid_login_shows_error(self):
        make_user()
        response = self.client.post(reverse("login"), {"username": "teacher@school.test", "password": "wrong"})
        self.assertContains(response, "Incorrect email or password")

    def test_logout_ends_session(self):
        self.client.force_login(make_user())
        self.client.post(reverse("logout"))
        self.assertRedirects(self.client.get(reverse("dashboard")), f"{reverse('login')}?next={reverse('dashboard')}")

    def test_authenticated_login_ignores_redirect_back_to_login(self):
        self.client.force_login(make_user())
        self.assertRedirects(
            self.client.get(reverse("login"), {"next": reverse("login")}),
            reverse("dashboard"),
            fetch_redirect_response=False,
        )


class DashboardAccessTests(TestCase):
    def test_logged_out_user_is_sent_to_login(self):
        for name in ["dashboard", "admin_dashboard", "teacher_dashboard", "profile", "profile_edit"]:
            url = reverse(name)
            self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_each_role_lands_on_its_own_dashboard(self):
        expected = {
            Role.ADMIN: "admin_dashboard",
            Role.STUDENT: "student_dashboard",
            Role.TEACHER: "teacher_dashboard",
            Role.NURSE: "nurse_dashboard",
            Role.SECURITY: "security_dashboard",
            Role.PARENT: "parent_dashboard",
        }
        for role, url_name in expected.items():
            self.client.force_login(make_user(email=f"{url_name}@school.test", role=role))
            response = self.client.get(reverse("dashboard"))
            self.assertRedirects(response, reverse(url_name))

    def test_student_cannot_open_teacher_dashboard(self):
        self.client.force_login(make_user(email="student@school.test", role=Role.STUDENT))
        response = self.client.get(reverse("teacher_dashboard"))
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

    def test_student_dashboard_links_to_available_account_pages(self):
        self.client.force_login(make_user(role=Role.STUDENT))
        response = self.client.get(reverse("student_dashboard"))
        self.assertContains(response, f'href="{reverse("dashboard")}" aria-current="page">Dashboard')
        self.assertContains(response, f'href="{reverse("profile")}">My Profile')
        self.assertNotContains(response, "Coming in later phases")

        response = self.client.get(reverse("profile_edit"))
        self.assertContains(response, f'href="{reverse("profile")}" aria-current="page">My Profile')

    def test_user_cannot_open_another_roles_dashboard(self):
        self.client.force_login(make_user(role=Role.TEACHER))
        response = self.client.get(reverse("admin_dashboard"))
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("nurse_dashboard")).status_code, 302)


class ProfileTests(TestCase):
    def test_profile_shows_own_details_only(self):
        make_user(email="other@school.test")
        self.client.force_login(make_user())
        response = self.client.get(reverse("profile"))
        self.assertContains(response, "teacher@school.test")
        self.assertNotContains(response, "other@school.test")

    def test_update_profile(self):
        user = make_user()
        self.client.force_login(user)
        response = self.client.post(
            reverse("profile_edit"),
            {"full_name": "New Name", "email": "new@school.test", "contact_number": "09981234567"},
        )
        self.assertRedirects(response, reverse("profile"))
        user.refresh_from_db()
        self.assertEqual((user.full_name, user.email), ("New Name", "new@school.test"))

    def test_cannot_take_another_users_email(self):
        make_user(email="other@school.test")
        user = make_user()
        self.client.force_login(user)
        response = self.client.post(
            reverse("profile_edit"),
            {"full_name": "Test User", "email": "other@school.test", "contact_number": ""},
        )
        self.assertContains(response, "already exists")
        user.refresh_from_db()
        self.assertEqual(user.email, "teacher@school.test")

    def test_profile_update_ignores_another_accounts_id_in_payload(self):
        user = make_user()
        other = make_user(email="other@school.test")
        self.client.force_login(user)
        response = self.client.post(reverse("profile_edit"), {
            "user_id": other.pk, "full_name": "Updated Name", "email": user.email,
        })
        self.assertRedirects(response, reverse("profile"))
        user.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(user.full_name, "Updated Name")
        self.assertEqual(other.full_name, "Test User")

    def test_another_accounts_id_in_profile_url_returns_404(self):
        user = make_user()
        other = make_user(email="other@school.test")
        self.client.force_login(user)
        response = self.client.get(f"{reverse('profile')}{other.pk}/")
        self.assertContains(response, "Page not found", status_code=404)

    def test_get_does_not_update_profile(self):
        user = make_user()
        self.client.force_login(user)
        self.client.get(reverse("profile_edit"), {"full_name": "Changed"})
        user.refresh_from_db()
        self.assertEqual(user.full_name, "Test User")

    def test_empty_profile_post_shows_validation_errors(self):
        self.client.force_login(make_user())
        response = self.client.post(reverse("profile_edit"), {})
        self.assertContains(response, "This field is required.")

    def test_profile_edit_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(make_user())
        self.assertEqual(client.post(reverse("profile_edit")).status_code, 403)

    def test_profile_photo_requires_login(self):
        url = reverse("profile_photo")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_missing_profile_photo_returns_404(self):
        self.client.force_login(make_user())
        self.assertContains(self.client.get(reverse("profile_photo")), "Page not found", status_code=404)

    @override_settings(DEBUG=False)
    def test_server_error_uses_custom_page(self):
        client = Client(raise_request_exception=False)
        client.force_login(make_user())
        with patch("accounts.views.render", side_effect=RuntimeError("internal detail")):
            response = client.get(reverse("profile"))
        self.assertContains(response, "Something went wrong", status_code=500)
        self.assertNotContains(response, "internal detail", status_code=500)
