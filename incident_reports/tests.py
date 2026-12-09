from uuid import uuid4

from django.contrib.auth.models import Permission
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import Role
from accounts.tests import make_user
from campus_safety.models import Building

from .models import Report


class ReportTests(TestCase):
    def setUp(self):
        self.student = make_user(email="student@school.test", role=Role.STUDENT)
        self.create_url = reverse("report_create")
        self.data = {
            "emergency_type": "medical", "building": Building.objects.get(name="RTL Building").pk,
            "floor": "2", "room": "205", "description": "A student needs first aid.",
            "submission_token": uuid4(),
        }

    def submit(self):
        self.client.force_login(self.student)
        return self.client.post(self.create_url, self.data)

    def test_dashboard_links_to_form_and_history(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("student_dashboard"))
        self.assertContains(response, f'href="{self.create_url}"')
        self.assertContains(response, f'href="{reverse("my_reports")}"')

    def test_submission_creates_one_pending_report_and_appears_in_history(self):
        response = self.submit()
        report = Report.objects.get()
        self.assertRedirects(response, reverse("report_detail", args=[report.pk]))
        self.assertEqual(report.reporter, self.student)
        self.assertEqual(report.status, Report.Status.PENDING)
        self.assertContains(self.client.get(reverse("my_reports")), self.data["description"])
        self.assertRedirects(self.submit(), reverse("report_detail", args=[report.pk]))
        self.assertEqual(Report.objects.count(), 1)

    def test_invalid_submission_preserves_form_and_writes_nothing(self):
        self.data["description"] = " "
        self.assertContains(self.submit(), "This field is required")
        self.assertFalse(Report.objects.exists())

    def test_login_required(self):
        for url in (self.create_url, reverse("my_reports"), reverse("responder_queue")):
            self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    @override_settings(DEBUG=False)
    def test_reporter_cannot_read_or_update_another_students_report(self):
        self.submit()
        report = Report.objects.get()
        self.client.force_login(make_user(email="other@school.test", role=Role.STUDENT))
        response = self.client.get(reverse("report_detail", args=[report.pk]))
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Page not found", status_code=404)
        self.assertNotContains(response, report.description, status_code=404)
        self.assertNotContains(self.client.get(reverse("my_reports")), report.description)
        self.assertEqual(self.client.post(reverse("responder_detail", args=[report.pk]),
                                         {"status": "resolved"}).status_code, 403)
        report.refresh_from_db()
        self.assertEqual(report.status, Report.Status.PENDING)

    @override_settings(DEBUG=False)
    def test_unknown_url_uses_custom_404_page(self):
        response = self.client.get("/missing-page/")
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Page not found", status_code=404)
        self.assertContains(response, f'href="{reverse("home")}"', status_code=404)

    def test_approved_nurse_sees_only_medical_reports_and_can_update(self):
        self.submit()
        medical = Report.objects.get()
        self.data.update(emergency_type="fire", description="Smoke in hallway", submission_token=uuid4())
        self.submit()
        fire = Report.objects.get(emergency_type="fire")
        nurse = make_user(email="nurse@school.test", role=Role.NURSE)
        self.client.force_login(nurse)
        self.assertEqual(self.client.get(reverse("responder_queue")).status_code, 403)
        nurse.user_permissions.add(Permission.objects.get(
            content_type__app_label="incident_reports", codename="respond_to_report",
        ))
        queue = self.client.get(reverse("responder_queue"))
        self.assertContains(queue, medical.description)
        self.assertNotContains(queue, fire.description)
        self.assertEqual(self.client.get(reverse("responder_detail", args=[fire.pk])).status_code, 404)
        medical_url = reverse("responder_detail", args=[medical.pk])
        self.assertRedirects(self.client.post(medical_url, {"status": "responding"}), medical_url)
        medical.refresh_from_db()
        self.assertEqual(medical.status, Report.Status.RESPONDING)

    def test_submission_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        self.assertEqual(client.post(self.create_url, self.data).status_code, 403)
