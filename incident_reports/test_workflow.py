from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Group, Permission
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests import make_user, verified_guardian_link
from campus_safety.models import Building

from .models import Notification, Report, ReportStatusHistory
from .services import update_status


class WorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("admin@example.test", Role.ADMIN)
        cls.student = make_user("student@example.test", Role.STUDENT)
        cls.other = make_user("other@example.test", Role.STUDENT)
        cls.nurse = make_user("nurse@example.test", Role.NURSE)
        cls.security = make_user("security@example.test", Role.SECURITY)
        cls.guardian = make_user("parent@example.test", Role.PARENT)
        cls.teacher = make_user("teacher@example.test", Role.TEACHER)
        cls.building = Building.objects.first()

    def setUp(self):
        self.data = {
            "emergency_type": "medical", "building": self.building.pk,
            "floor": "2", "room": "201", "description": "Private test description", "submission_token": uuid4(),
        }

    def submit(self):
        self.client.force_login(self.student)
        response = self.client.post(reverse("report_create"), self.data)
        report = Report.objects.get(submission_id=self.data["submission_token"])
        self.assertRedirects(response, reverse("report_detail", args=[report.pk]))
        return report

    def configure(self, account, **data):
        self.client.force_login(self.admin)
        result = self.client.post(reverse("access_edit", args=[account.pk]), data)
        self.assertRedirects(result, reverse("access"))

    def test_complete_flow_duplicate_and_history(self):
        self.configure(self.nurse, approved="on")
        self.configure(self.security, approved="on")
        self.configure(self.teacher, links=[self.student.pk])
        verified_guardian_link(self.guardian, self.student, self.admin)
        report = self.submit()
        self.assertEqual(report, self.submit())
        self.assertEqual(Report.objects.count(), 1)
        self.assertCountEqual(
            Notification.objects.filter(report=report).values_list("recipient_id", flat=True),
            [self.admin.pk, self.teacher.pk, self.guardian.pk, self.nurse.pk, self.security.pk],
        )
        self.client.force_login(self.nurse)
        response = self.client.get(reverse("notifications"))
        self.assertNotContains(response, report.description)
        self.assertContains(response, "Responder access approved")
        url = reverse("responder_detail", args=[report.pk])
        self.assertContains(response, url)
        for status in ["responding", "resolved"]:
            self.assertRedirects(self.client.post(url, {"status": status}), url)
        self.assertEqual(list(report.history.values_list("previous_status", "new_status", "updated_by_id")), [
            ("pending", "responding", self.nurse.pk), ("responding", "resolved", self.nurse.pk),
        ])
        self.client.force_login(self.student)
        response = self.client.get(reverse("report_detail", args=[report.pk]))
        self.assertContains(response, "Report progress")
        self.assertContains(response, "aria-current=\"step\"")
        self.assertEqual(response.context["unread_count"], 2)
        self.assertEqual([s["time"] for s in response.context["timeline"]],
                         [report.created_at, *report.history.values_list("updated_at", flat=True)])
        self.assertContains(self.client.get(reverse("my_reports")), "Resolved")
        self.assertRedirects(self.client.post(reverse("read_all")), reverse("notifications"))
        self.assertFalse(self.student.notifications.filter(read_at=None).exists())
        self.assertTrue(self.teacher.notifications.filter(read_at=None).exists())

    def test_rollback_and_stale_transition(self):
        report = self.submit()
        stale = Report.objects.get(pk=report.pk)
        with patch("incident_reports.services.notify_report", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                update_status(self.admin, report, "responding")
        report.refresh_from_db()
        self.assertEqual(report.status, "pending")
        self.assertFalse(report.history.exists())
        self.assertFalse(update_status(self.admin, report, "resolved"))
        self.assertTrue(update_status(self.admin, report, "responding"))
        self.assertFalse(update_status(self.admin, stale, "responding"))
        self.assertEqual(report.history.count(), 1)

    def test_unrecorded_history_is_not_invented(self):
        report = self.submit()
        Report.objects.filter(pk=report.pk).update(status="resolved")
        response = self.client.get(reverse("report_detail", args=[report.pk]))
        self.assertContains(response, "Time not recorded", count=2)
        self.assertFalse(ReportStatusHistory.objects.exists())

    def test_notification_read_checks_csrf_recipient_and_revoked_links(self):
        self.guardian_link = verified_guardian_link(self.guardian, self.student, self.admin)
        report = self.submit()
        notice = self.guardian.notifications.get(report=report)
        url = reverse("mark_read", args=[notice.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.guardian)
        self.assertEqual(strict.post(url).status_code, 403)
        self.client.force_login(self.guardian)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url), reverse("notifications"))
        notice.refresh_from_db()
        self.assertIsNotNone(notice.read_at)
        self.guardian_link.status = "revoked"
        self.guardian_link.save(update_fields=["status"])
        self.client.force_login(self.guardian)
        self.assertFalse(self.client.get(reverse("notifications")).context["page"].object_list)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertEqual(self.client.get(reverse("responder_detail", args=[report.pk])).status_code, 404)

    def test_approvals_and_safety_are_independent(self):
        self.client.force_login(self.security)
        self.client.post(reverse("access_edit", args=[self.security.pk]), {"approved": "on", "safety": "on"})
        self.assertContains(self.client.get(reverse("responder_queue")), "Access denied", status_code=403)
        self.configure(self.security, approved="on")
        self.configure(self.security, approved="on")
        self.assertEqual(self.security.notifications.filter(kind="access").count(), 1)
        self.client.force_login(self.security)
        data = {"building": self.building.pk, "status": "caution"}
        self.assertEqual(self.client.post(reverse("safety_information"), data).status_code, 403)
        self.configure(self.security, safety="on")
        self.client.force_login(self.security)
        self.assertEqual(self.client.get(reverse("responder_queue")).status_code, 403)
        self.assertEqual(self.client.get(reverse("notifications")).context["unread_count"], 0)
        self.assertRedirects(self.client.post(reverse("safety_information"), data), reverse("safety_information"))

    def test_existing_group_approval_respected(self):
        group = Group.objects.create(name="Approved responders")
        group.permissions.add(Permission.objects.get(codename="respond_to_report"))
        self.nurse.groups.add(group)
        self.assertTrue(self.nurse.notifications.filter(kind="access").exists())
        report = self.submit()
        self.assertTrue(self.nurse.notifications.filter(report=report).exists())
        self.client.force_login(self.nurse)
        queue = self.client.get(reverse("responder_queue"))
        self.assertContains(queue, f'data-report="{report.pk}"')
        self.assertNotContains(queue, report.description)
        self.assertContains(self.client.get(reverse("responder_detail", args=[report.pk])), report.description)

    def test_announcement_notifies_guardians_only(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("announcements"), {"message": "School update"})
        self.assertEqual(Notification.objects.get().recipient, self.guardian)
        self.client.force_login(self.guardian)
        self.assertContains(self.client.get(reverse("notifications")), "School announcement")

    def test_bad_input_and_constraints(self):
        self.client.force_login(self.student)
        for field, value in (("emergency_type", "invalid"), ("room", " "), ("building", "-1"),
                             ("submission_token", "bad"), ("description", "x" * 2001)):
            response = self.client.post(reverse("report_create"), {**self.data, field: value})
            self.assertContains(response, "Report not submitted")
        self.assertFalse(Report.objects.exists())
        self.assertFalse(Notification.objects.exists())
        report = self.submit()
        for key in ("emergency_type", "status"):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Report.objects.filter(pk=report.pk).update(**{key: "bad"})

    def test_dashboard_counts_and_scoped_filters(self):
        report = self.submit()
        Report.objects.bulk_create([
            Report(reporter=self.other, building=self.building, emergency_type="fire", floor="1",
                   room="Hall", description="Other record", submission_id=uuid4(), status="responding")
            for _ in range(13)
        ])
        student = self.client.get(reverse("student_dashboard"))
        self.assertEqual(student.context["counts"], {"total": 1, "pending": 1, "responding": 0, "resolved": 0})
        self.assertNotContains(self.client.post(reverse("my_reports"), {"q": "Hall"}), "Other record")
        self.client.force_login(self.admin)
        admin = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(admin.context["counts"]["total"], 14)
        self.assertEqual(admin.context["user_count"], 7)
        self.assertContains(admin, "Total reports")
        response = self.client.post(reverse("responder_queue"), {
            "building": self.building.pk, "date": timezone.localdate().isoformat(), "status": "responding",
            "q": "Hall", "emergency_type": "fire", "page": "2",
        })
        self.assertEqual(len(response.context["reports"]), 1)
        self.assertNotContains(response, report.description)
        self.assertContains(response, "Page 2 of 2")
        queue = self.client.get(reverse("responder_queue"), {"q": f"#{report.pk}"})
        self.assertContains(queue, f'data-report="{report.pk}"')
        self.assertNotContains(queue, report.description)
