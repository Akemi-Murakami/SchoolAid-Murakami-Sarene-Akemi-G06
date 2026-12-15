"""End-to-end checks for the Philippine calendar day used by reports."""
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests import make_user
from campus_safety.models import Building

from .models import Report
from .services import RESPOND, set_direct_permission


class ReportTimestampTests(TestCase):
    midnight = datetime(2026, 12, 14, 16, tzinfo=UTC)                         

    @classmethod
    def setUpTestData(cls):
        cls.student = make_user("sender@example.test", Role.STUDENT)
        cls.nurse = make_user("responder@example.test", Role.NURSE)
        set_direct_permission(cls.nurse, RESPOND, True)
        cls.building = Building.objects.get(name="RTL Building")

    def setUp(self):
        self.before = self.midnight - timedelta(seconds=1)
        self.clock = self.enterContext(patch("django.utils.timezone.now", return_value=self.before))

    def test_submission_and_later_status_changes_keep_separate_server_times(self):
        self.client.force_login(self.student)
        url = reverse("report_create")
        form = self.client.get(url).context["form"]
        self.assertFalse({"date", "time", "created_at", "updated_at"} & form.fields.keys())
        response = self.client.post(url, {
            "submission_token": form["submission_token"].value(), "emergency_type": "medical",
            "building": self.building.pk, "floor": "2", "room": "205", "description": "Test report",
            "created_at": "2000-01-01T00:00:00Z",
        })
        report = Report.objects.get()
        detail = reverse("report_detail", args=[report.pk])
        self.assertRedirects(response, detail)
        self.assertEqual(report.created_at, self.before)
        self.assertTrue(timezone.is_aware(report.created_at))
        original = "Dec 14, 2026, 11:59:59 PM PHT"
        self.assertContains(self.client.get(reverse("my_reports")), original)
        self.client.force_login(self.nurse)
        received = reverse("responder_detail", args=[report.pk])
        for path in (reverse("responder_queue"), received, reverse("notifications")):
            self.assertContains(self.client.get(path), original)

        resolved = self.midnight + timedelta(minutes=5, seconds=7)
        for stage, moment in (("responding", self.midnight), ("resolved", resolved)):
            self.clock.return_value = moment
            response = self.client.post(received, {
                "status": stage, "created_at": "2000-01-01", "updated_at": "2000-01-01",
            })
            self.assertRedirects(response, received)
            report.refresh_from_db()
            self.assertEqual(report.created_at, self.before)
            self.assertEqual(report.history.get(new_status=stage).updated_at, moment)

        self.client.force_login(self.student)
        detail_page = self.client.get(detail)
        inbox = self.client.get(reverse("notifications"))
        for page in (detail_page, inbox):
            self.assertContains(page, original)
            self.assertContains(page, "Dec 15, 2026, 12:00:00 AM PHT")
            self.assertContains(page, "Dec 15, 2026, 12:05:07 AM PHT")
            self.assertContains(page, 'datetime="2026-12-14T23:59:59+08:00"')
        url = reverse("my_reports")
        self.assertEqual(list(self.client.post(url, {"date": "2026-12-14"}).context["reports"]), [report])
        self.assertEqual(list(self.client.post(url, {"date": "2026-12-15"}).context["reports"]), [])

    def test_sos_retry_after_midnight_keeps_original_submission(self):
        self.client.force_login(self.student)
        url = reverse("sos_create")
        token = self.client.get(url).context["form"]["submission_token"].value()
        for moment in (self.before, self.midnight):
            self.clock.return_value = moment
            self.assertEqual(self.client.post(url, {"submission_token": token}).status_code, 302)
        self.assertEqual(Report.objects.get().created_at, self.before)
        self.assertContains(self.client.get(reverse("my_reports")), "Dec 14, 2026, 11:59:59 PM PHT")

    def test_optional_date_filter_uses_both_edges_of_the_manila_day(self):
        def submit(moment):
            self.clock.return_value = moment
            return Report.objects.create(
                reporter=self.student, priority="sos", emergency_type="other", submission_id=uuid4(),
            )

                                                                 
        end = submit(self.midnight + timedelta(days=1))
        start = submit(self.midnight)
        tied = submit(self.midnight)
        earlier = submit(self.before)
        last_second = submit(self.midnight + timedelta(hours=23, minutes=59, seconds=59))
        self.client.force_login(self.student)
        url = reverse("my_reports")
        for response in (self.client.get(url), self.client.post(url, {"date": ""})):
            self.assertFalse(response.context["filters"].fields["date"].required)
            self.assertEqual(list(response.context["reports"]), [end, last_second, tied, start, earlier])
        with timezone.override("UTC"):
            page = self.client.post(url, {"date": "2026-12-15"})
            self.assertEqual(list(page.context["reports"]), [last_second, tied, start])
            self.assertContains(page, "Dec 15, 2026, 12:00:00 AM PHT")
        self.assertIn("date", self.client.post(url, {"date": "invalid"}).context["filters"].errors)
