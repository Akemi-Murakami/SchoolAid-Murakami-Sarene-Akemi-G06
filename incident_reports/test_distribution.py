"""Distribution, confidentiality and stage integrity across the six roles."""
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests import make_user, verified_guardian_link
from campus_safety.models import Building

from .models import Notification, Report
from .services import RESPOND, set_direct_permission, update_status


class DistributionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = make_user("student@example.test", Role.STUDENT)
        cls.teacher = make_user("teacher@example.test", Role.TEACHER)
        cls.nurse = make_user("nurse@example.test", Role.NURSE)
        cls.guard = make_user("guard@example.test", Role.SECURITY)
        cls.admin = make_user("admin@example.test", Role.ADMIN)
        cls.parent = make_user("parent@example.test", Role.PARENT)
        cls.guardian_link = verified_guardian_link(cls.parent, cls.student, cls.admin)
        cls.unapproved = make_user("unapproved@example.test", Role.NURSE)
        cls.inactive = make_user("inactive@example.test", Role.SECURITY, is_active=False)
        cls.outsider = make_user("outsider@example.test", Role.PARENT)
        cls.building = Building.objects.get(name="RTL Building")
        for user in (cls.nurse, cls.guard, cls.inactive):
            set_direct_permission(user, RESPOND, True)

    def submit(self, owner, sos, **kwargs):
        self.client.force_login(owner)
        route = reverse("sos_create" if sos else "report_create")
        token = self.client.get(route).context["form"]["submission_token"].value()
        data = {"submission_token": token, **kwargs}
        for _ in range(2):
            response = self.client.post(route, data)
            self.assertEqual(response.status_code, 302)
        return Report.objects.get(reporter=owner, submission_id=token)

    def test_all_sender_priority_combinations_and_handoff(self):
        for owner in (self.student, self.teacher):
            for sos in (False, True):
                with self.subTest(role=owner.role, sos=sos):
                    report = self.submit(
                        owner, sos, building=self.building.pk, emergency_type="medical" if sos else "fire",
                        floor="2", room="205", location_details="Entrance", description="Restricted narrative",
                    )
                    self.assertEqual(report.priority, "sos" if sos else "standard")
                    self.assertGreaterEqual(report.received_at, report.created_at)
                    recipients = [self.nurse, self.guard, self.admin]
                    if owner == self.student:
                        recipients.append(self.parent)
                    notices = Notification.objects.filter(report=report)
                    self.assertCountEqual(notices.values_list("recipient_id", flat=True), [u.pk for u in recipients])
                    detail = reverse("responder_detail", args=[report.pk])
                    for user in recipients:
                        self.client.force_login(user)
                        detail_response = self.client.get(detail)
                        if user == self.parent:
                            if sos:
                                self.assertContains(detail_response, self.building.name)
                                self.assertNotContains(detail_response, report.room)
                            else:
                                self.assertNotContains(detail_response, report.location_display)
                        else:
                            self.assertContains(detail_response, report.location_display)
                        if user in (self.nurse, self.guard):
                            board = self.client.get(reverse(user.dashboard_url_name))
                            for label in ("Incoming emergencies", "View all reports", report.location_display,
                                          owner.role.role_name, "Incident history", "View Details", "Respond"):
                                self.assertContains(board, label)
                            if sos:
                                self.assertContains(board, "SOS")
                            self.assertContains(board, f'data-report="{report.pk}"', count=1)
                            self.assertNotContains(board, ">Resolve<")
                    stale = Report.objects.get(pk=report.pk)
                    for user, status in ((self.nurse, "responding"), (self.guard, "resolved")):
                        self.client.force_login(user)
                        self.assertRedirects(self.client.post(detail, {"status": status}), detail)
                        self.assertFalse(update_status(self.guard, stale, "responding"))
                        self.client.post(detail, {"status": status})
                        report.refresh_from_db()
                        self.assertEqual(report.status, status)
                        stage = report.history.get(new_status=status)
                        self.assertEqual(stage.updated_by, user)
                        self.assertGreaterEqual(stage.updated_at, report.received_at)
                        if status == "responding" and user in (self.nurse, self.guard):
                            board = self.client.get(reverse(user.dashboard_url_name))
                            self.assertContains(board, ">Resolve<")
                            self.assertNotContains(board, ">Respond<")
                        self.assertCountEqual(
                            notices.filter(kind="status", status=status).values_list("recipient_id", flat=True),
                            [u.pk for u in [owner, *recipients]],
                        )
                        for viewer in [owner, *recipients]:
                            self.client.force_login(viewer)
                            route = reverse("report_detail", args=[report.pk]) if viewer == owner else detail
                            self.assertContains(self.client.get(route), "Acknowledged by")
                            self.assertEqual(self.client.get(route).context["report"].status, status)
                    self.assertEqual(report.history.count(), 2)
        self.assertEqual(Report.objects.count(), 4)

    def test_minimal_sos_and_missing_receipt(self):
        for user in (self.nurse, self.guard):
            set_direct_permission(user, RESPOND, False)
        report = self.submit(self.student, True)
        self.assertIsNone(report.building_id)
        self.assertIsNone(report.received_at)
        self.assertEqual(report.emergency_type, "other")
        detail = self.client.get(reverse("report_detail", args=[report.pk]))
        for label in ("Location not provided", "No responder inbox delivery recorded", "Awaiting acknowledgment"):
            self.assertContains(detail, label)
        self.assertTrue(self.admin.notifications.filter(report=report).exists())
        self.assertFalse(self.inactive.notifications.filter(report=report).exists())

    def test_sos_is_sent_before_optional_location_and_can_be_updated_once_sent(self):
        self.client.force_login(self.student)
        url = reverse("sos_create")
        page = self.client.get(url)
        token = page.context["form"]["submission_token"].value()
        self.assertContains(page, "Send an urgent alert now")
        self.assertContains(page, "Send an urgent SOS?")
        self.assertNotContains(page, 'id="id_building"')
        self.assertNotContains(page, 'id="id_description"')

        response = self.client.post(url, {"submission_token": token})
        report = Report.objects.get(reporter=self.student, submission_id=token)
        detail = reverse("report_detail", args=[report.pk])
        self.assertRedirects(response, detail)
        self.assertEqual(report.emergency_type, Report.EmergencyType.OTHER)
        self.assertIsNone(report.building_id)
        submitted_at = report.created_at
        self.assertEqual(Notification.objects.filter(report=report).count(), 4)

        response = self.client.post(detail, {
            "submission_token": token, "building": self.building.pk, "floor": "2",
            "room": "205", "location_details": "North entrance",
        })
        self.assertRedirects(response, detail)
        report.refresh_from_db()
        self.assertEqual(report.location_display, "RTL Building / Floor 2 / Room 205 / North entrance")
        self.assertEqual(report.created_at, submitted_at)
        self.assertEqual(Notification.objects.filter(report=report).count(), 4)

    def test_sender_dashboard_is_compact_and_prioritizes_active_reports(self):
        resolved = Report.objects.create(
            reporter=self.student, building=self.building, emergency_type="fire",
            submission_id=uuid4(), status=Report.Status.RESOLVED,
        )
        older_active = Report.objects.create(
            reporter=self.student, building=self.building, emergency_type="medical",
            submission_id=uuid4(),
        )
        urgent = Report.objects.create(
            reporter=self.student, priority=Report.Priority.SOS, emergency_type=Report.EmergencyType.OTHER,
            submission_id=uuid4(),
        )
        newest_active = Report.objects.create(
            reporter=self.student, building=self.building, emergency_type="security",
            submission_id=uuid4(),
        )

        self.client.force_login(self.student)
        dashboard = self.client.get(reverse("student_dashboard"))
        self.assertEqual(list(dashboard.context["recent"]), [urgent, newest_active, older_active])
        self.assertContains(dashboard, "My Recent Reports")
        self.assertContains(dashboard, "SOS Emergency")
        self.assertContains(dashboard, f'href="{reverse("my_reports")}?status=pending"')
        self.assertContains(dashboard, f'href="{reverse("my_reports")}?status=responding"')
        self.assertContains(dashboard, f'href="{reverse("my_reports")}?status=resolved"')
        self.assertNotContains(dashboard, "Active emergencies")
        self.assertNotContains(dashboard, f"#{resolved.pk}")
        self.assertContains(dashboard, f'href="{reverse("locator")}"')

        self.client.force_login(self.teacher)
        without_assignment = self.client.get(reverse("teacher_dashboard"))
        self.assertNotContains(without_assignment, 'class="received-summary"')
        self.teacher.monitored_reporters.add(self.student)
        with_assignment = self.client.get(reverse("teacher_dashboard"))
        self.assertContains(with_assignment, 'class="received-summary"')
        self.assertContains(with_assignment, "Received Reports")

    def test_sos_location_validation_and_standard_requirements(self):
        self.client.force_login(self.teacher)
        data = {"submission_token": uuid4(), "building": self.building.pk, "floor": "2"}
        for bad in ({"room": "329"}, {"floor": "9"}, {"emergency_type": "invalid"}):
            response = self.client.post(reverse("sos_create"), {**data, **bad})
            self.assertTrue(response.context["form"].errors)
        result = self.client.post(reverse("report_create"), {**data, "priority": "sos"})
        self.assertIn("description", result.context["form"].errors)
        self.assertFalse(Report.objects.exists())
        self.assertEqual(self.client.post(reverse("sos_create"), data).status_code, 302)
        self.assertEqual(Report.objects.get().location_display, "RTL Building / Floor 2")

    def test_private_fields_not_rendered_or_searchable_outside_duty(self):
        self.teacher.monitored_reporters.add(self.student)
        self.student.full_name = "Private Student"
        self.student.save()
        for kind, secondary, primary in (("medical", self.guard, self.nurse), ("fire", self.nurse, self.guard)):
            text = kind + " private narrative"
            report = self.submit(self.teacher, True, affected_student=self.student.pk,
                                 description=text, emergency_type=kind)
            url = reverse("responder_detail", args=[report.pk])
            self.client.force_login(secondary)
            for route in (url, reverse(secondary.dashboard_url_name), reverse("responder_queue"),
                          reverse("notifications"), reverse("updates")):
                result = self.client.get(route)
                self.assertNotContains(result, text)
                self.assertNotContains(result, self.student.full_name)
            self.assertEqual(len(self.client.post(reverse("responder_queue"), {"q": text}).context["reports"]), 0)
            self.client.force_login(primary)
            self.assertContains(self.client.get(url), text)
            self.assertContains(self.client.get(url), self.student.full_name)

    def test_unrelated_accounts_revocation_and_no_read_acknowledgment(self):
        report = self.submit(self.student, True)
        url = reverse("responder_detail", args=[report.pk])
        own = reverse("report_detail", args=[report.pk])
        for user in (self.teacher, self.unapproved, self.outsider):
            self.client.force_login(user)
            self.assertEqual(self.client.get(own).status_code, 404)
            self.assertIn(self.client.get(url).status_code, [403, 404])
            self.assertIn(self.client.post(url, {"status": "responding"}).status_code, [403, 404])
            self.assertEqual(self.client.get(reverse("updates")).json()["urgent"], 0)
            self.assertFalse(user.notifications.filter(report=report).exists())
        self.client.force_login(self.parent)
        before = self.client.get(reverse("updates")).json()
        self.assertEqual(before["urgent"], 1)
        self.assertEqual(before["latest_alert"]["priority"], Report.Priority.SOS)
        self.guardian_link.status = "revoked"
        self.guardian_link.save(update_fields=["status"])
        after = self.client.get(reverse("updates")).json()
        self.assertNotEqual(before["scope"], after["scope"])
        self.assertEqual(after["unread"], 0)
        self.assertIsNone(after["latest_alert"])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.guard)
        notice = self.guard.notifications.get(report=report)
        read = reverse("mark_read", args=[notice.pk])
        self.assertRedirects(self.client.post(read), reverse("notifications"))
        self.assertEqual(self.client.get(reverse("updates")).json()["urgent"], 0)
        self.assertFalse(report.history.exists())
        set_direct_permission(self.guard, RESPOND, False)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(read).status_code, 404)
        self.assertFalse(self.client.get(reverse("updates")).json()["approved"])
        self.assertEqual(self.client.get(reverse("updates")).json()["unread"], 0)

    def test_inbox_polling_and_csrf(self):
        self.assertEqual(self.client.get(reverse("updates")).status_code, 302)
        self.client.force_login(self.student)
        poll = self.client.get(reverse("updates"))
        self.assertNotIn(settings.SESSION_COOKIE_NAME, poll.cookies)
        self.assertIn("no-store", poll["Cache-Control"])
        dashboard = reverse("student_dashboard")
        self.assertNotIn(settings.SESSION_COOKIE_NAME, self.client.get(dashboard, HTTP_X_SCHOOLAID_POLL="1").cookies)
        self.assertIn(settings.SESSION_COOKIE_NAME, self.client.get(dashboard).cookies)
        secured = Client(enforce_csrf_checks=True)
        secured.force_login(self.student)
        self.assertEqual(secured.post(reverse("sos_create"), {"submission_token": uuid4()}).status_code, 403)
        report = self.submit(self.student, True)
        secured.force_login(self.guard)
        self.assertEqual(secured.post(reverse("responder_detail", args=[report.pk]),
                                      {"status": "responding"}).status_code, 403)
        self.assertEqual(secured.post(reverse("read_all")).status_code, 403)
        for user in (self.admin, self.nurse, self.guard, self.parent):
            self.client.force_login(user)
            self.assertRedirects(self.client.post(reverse("sos_create"), {"submission_token": uuid4()}),
                                 reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(Report.objects.count(), 1)

    def test_failed_delivery_rolls_back_the_alert(self):
        with patch("incident_reports.services.notify_users", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.submit(self.student, True)
        self.assertFalse(Report.objects.exists())

    def test_queue_defaults_to_newest_with_optional_sos_priority_and_current_role_scope(self):
        first = self.submit(self.student, True)
        second = self.submit(self.teacher, True)
        update_status(self.nurse, second, "responding")
        regular = self.submit(self.teacher, False, emergency_type="medical", building=self.building.pk,
                              floor="2", room="205", description="Newer standard report")
        self.client.force_login(self.guard)
        queue = self.client.get(reverse("responder_queue"))
        self.assertEqual(list(queue.context["reports"]), [regular, second, first])
        priority = self.client.get(reverse("responder_queue"), {"order": "sos"})
        self.assertEqual(list(priority.context["reports"]), [first, second, regular])
        self.assertContains(priority, "Show newest first")
        self.assertTrue(update_status(self.guard, first, "responding"))
        self.student.role = self.parent.role
        self.student.save()
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("report_detail", args=[first.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("updates")).json()["unread"], 0)
        self.assertEqual(self.client.get(reverse("my_reports")).context["page"].paginator.count, 0)
