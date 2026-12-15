from django.contrib.auth.models import Permission
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests import make_user

from .models import Building


class SafetyTests(TestCase):
    def setUp(self):
        self.url = reverse("safety_information")
        self.building = Building.objects.get(name="RTL Building")

    def test_requires_login(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('login')}?next={self.url}")

    def test_student_sees_both_unverified_buildings_and_active_sidebar(self):
        self.client.force_login(make_user(role=Role.STUDENT))
        response = self.client.get(self.url)
        for name in ["RTL Building", "GLE Building", "Status legend"]:
            self.assertContains(response, name)
        self.assertContains(response, f'href="{self.url}" aria-current="page"')
        self.assertNotContains(response, "Update status")
        self.assertEqual(Building.objects.filter(
            name__in=["RTL Building", "GLE Building"], status="unverified", updated_at__isnull=True
        ).count(), 2)

    def test_student_and_unapproved_security_cannot_update(self):
        for role in [Role.STUDENT, Role.SECURITY]:
            with self.subTest(role=role):
                self.client.force_login(make_user(email=f"{Role.ALL.index(role)}@school.test", role=role))
                response = self.client.post(self.url, {"building": self.building.pk, "status": "safe"})
                self.assertEqual(response.status_code, 403)
        self.building.refresh_from_db()
        self.assertEqual(self.building.status, Building.Status.UNVERIFIED)

    def test_admin_can_update(self):
        self.client.force_login(make_user(role=Role.ADMIN))
        response = self.client.post(self.url, {"building": self.building.pk, "status": "unsafe"})
        self.assertRedirects(response, self.url, fetch_redirect_response=False)
        self.building.refresh_from_db()
        self.assertEqual(self.building.status, Building.Status.UNSAFE)
        self.assertIsNotNone(self.building.updated_at)
        self.assertContains(self.client.get(self.url), "Safety status updated for RTL Building.")

    def test_approved_security_can_update(self):
        user = make_user(role=Role.SECURITY)
        user.user_permissions.add(Permission.objects.get(
            content_type__app_label="campus_safety", codename="update_safety_status",
        ))
        self.client.force_login(user)
        self.assertRedirects(self.client.post(self.url, {"building": self.building.pk, "status": "safe"}), self.url)

    def test_invalid_status_does_not_save(self):
        self.client.force_login(make_user(role=Role.ADMIN))
        response = self.client.post(self.url, {"building": self.building.pk, "status": "unknown"})
        self.assertContains(response, "Select a valid choice")
        self.building.refresh_from_db()
        self.assertIsNone(self.building.updated_at)

    def test_invalid_building_id_returns_404(self):
        self.client.force_login(make_user(role=Role.ADMIN))
        self.assertEqual(self.client.post(self.url, {"building": "abc", "status": "safe"}).status_code, 404)

    def test_status_update_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(make_user(role=Role.ADMIN))
        self.assertEqual(client.post(self.url, {"building": self.building.pk, "status": "safe"}).status_code, 403)
