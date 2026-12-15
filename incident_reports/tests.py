from uuid import uuid4

from django.contrib.auth.models import Permission
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import Role
from accounts.tests import make_user, verified_guardian_link
from campus_safety.models import Building

from .models import Announcement, EmergencyContact, Report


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
        reports = self.client.get(reverse("my_reports"))
        detail_url = reverse("report_detail", args=[report.pk])
        self.assertContains(reports, f'href="{detail_url}"')
        self.assertNotContains(reports, self.data["description"])
        self.assertContains(self.client.get(detail_url), self.data["description"])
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

    def test_approved_nurse_sees_both_types_and_only_medical_narratives(self):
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
        self.assertContains(queue, f'data-report="{medical.pk}"')
        self.assertNotContains(queue, medical.description)
        self.assertNotContains(queue, fire.description)
        self.assertContains(self.client.get(reverse("responder_detail", args=[medical.pk])), medical.description)
        self.assertNotContains(self.client.get(reverse("responder_detail", args=[fire.pk])), fire.description)
        medical_url = reverse("responder_detail", args=[medical.pk])
        self.assertRedirects(self.client.post(medical_url, {"status": "responding"}), medical_url)
        medical.refresh_from_db()
        self.assertEqual(medical.status, Report.Status.RESPONDING)

    def test_submission_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        self.assertEqual(client.post(self.create_url, self.data).status_code, 403)


class RoutingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("admin@school.test", Role.ADMIN)
        cls.student = make_user("child@school.test", Role.STUDENT)
        cls.teacher = make_user("teacher@school.test", Role.TEACHER)
        cls.parent = make_user("parent@school.test", Role.PARENT)
        cls.security = make_user("security@school.test", Role.SECURITY)

    def submit(self, reporter, **extra):
        self.client.force_login(reporter)
        data = dict(emergency_type="fire", building=Building.objects.first().pk,
                    description="Smoke", floor="2", room="201", submission_token=uuid4())
        data.update(extra)
        self.assertEqual(self.client.post(reverse("report_create"), data).status_code, 302)
        return Report.objects.get(submission_id=data["submission_token"])

    def grant(self, account, **data):
        self.client.force_login(self.admin)
        url = reverse("access_edit", args=[account.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertRedirects(self.client.post(url, data), reverse("access"))

    def test_linked_reports_and_unrelated_detail(self):
        verified_guardian_link(self.parent, self.student, self.admin)
        self.grant(self.teacher, links=[self.student.pk])
        colleague = make_user("other@school.test", Role.TEACHER)
        self.grant(colleague, links=[self.teacher.pk])
        student_report = self.submit(self.student)
        teacher_report = self.submit(self.teacher, affected_student=self.student.pk)
        private = self.submit(colleague, description="Unrelated", affected_student=self.student.pk)
        self.assertIsNone(private.affected_student)
        for user, expected in [(self.parent, [teacher_report, student_report]),
                               (self.teacher, [student_report]), (colleague, [teacher_report])]:
            self.client.force_login(user)
            page = self.client.get(reverse("responder_queue"))
            self.assertEqual(list(page.context["reports"]), expected)
            self.assertContains(page, f"Received Reports ({len(expected)})")
            self.assertEqual(self.client.get(reverse("responder_detail", args=[private.pk])).status_code, 404)
            url = reverse("responder_detail", args=[expected[0].pk])
            self.assertEqual(self.client.get(url).status_code, 200)
            self.assertEqual(self.client.post(url, {"status": "responding"}).status_code, 403)
        self.assertEqual(Report.objects.count(), 3)

    def test_security_and_status_transitions(self):
        report = self.submit(self.teacher)
        medical = self.submit(self.student, emergency_type="medical")
        self.grant(self.security, approved="on")
        self.client.force_login(self.security)
        self.assertNotContains(self.client.get(reverse("responder_detail", args=[medical.pk])), medical.description)
        url = reverse("responder_detail", args=[report.pk])
        for status, expected in [("resolved", "pending"), ("responding", "responding"),
                                 ("pending", "responding"), ("resolved", "resolved"), ("pending", "resolved")]:
            self.client.post(url, {"status": status})
            report.refresh_from_db()
            self.assertEqual(report.status, expected)
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(reverse("my_reports")), "Resolved")

    def test_contacts_and_announcements(self):
        self.client.force_login(self.admin)
        data = dict(name="Test contact", department="clinic", phone="invalid", availability="Weekdays")
        self.client.post(reverse("contact_add"), data)
        self.assertFalse(EmergencyContact.objects.exists())
        data["phone"] = "0" * 10
        self.assertRedirects(self.client.post(reverse("contact_add"), data), reverse("contacts"))
        contact = EmergencyContact.objects.get()
        data["name"] = "Updated"
        self.client.post(reverse("contact_edit", args=[contact.pk]), data)
        self.client.post(reverse("announcements"), {"message": "Campus update"})
        delete = reverse("contact_delete", args=[contact.pk])
        self.client.force_login(self.parent)
        dashboard = self.client.get(reverse("parent_dashboard"))
        self.assertContains(dashboard, f'href="{reverse("announcements")}">Announcements')
        self.assertContains(self.client.get(reverse("announcements")), "Campus update")
        self.assertContains(self.client.get(reverse("contacts")), "Updated")
        self.client.post(delete)
        self.assertTrue(EmergencyContact.objects.exists())
        self.assertEqual(self.client.post(reverse("announcements"), {"message": "Denied"}).status_code, 403)
        self.assertEqual(Announcement.objects.count(), 1)
        self.client.force_login(self.admin)
        self.client.post(delete)
        self.assertFalse(EmergencyContact.objects.exists())
