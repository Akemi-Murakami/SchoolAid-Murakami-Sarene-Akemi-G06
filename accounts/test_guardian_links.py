from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from campus_safety.models import Building
from incident_reports.models import Notification, Report
from incident_reports.services import update_status

from .models import GuardianLinkEvent, GuardianLinkRequest, Role
from .services import review_guardian_link, submit_guardian_link
from .tests import make_user


class GuardianLinkTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("admin@school.test", Role.ADMIN)
        cls.student = make_user("student@school.test", Role.STUDENT, student_id="S-001", full_name="Jordan Student")
        cls.other_student = make_user("other-student@school.test", Role.STUDENT, student_id="S-002", full_name="Casey Student")
        cls.guardian = make_user("guardian@school.test", Role.PARENT, full_name="Alex Guardian")
        cls.second_guardian = make_user("second-guardian@school.test", Role.PARENT)
        cls.unrelated = make_user("unrelated@school.test", Role.PARENT)
        cls.nurse = make_user("nurse@school.test", Role.NURSE)
        cls.security = make_user("security@school.test", Role.SECURITY)
        permission = Permission.objects.get(content_type__app_label="incident_reports", codename="respond_to_report")
        cls.nurse.user_permissions.add(permission)
        cls.security.user_permissions.add(permission)
        cls.building = Building.objects.get(name="RTL Building")

    def request_link(self, guardian=None, student=None, **overrides):
        guardian = guardian or self.guardian
        student = student or self.student
        number = student.student_id or str(student.pk)
        data = {
            "student_number": number,
            "student_name": student.full_name,
            "relationship_type": GuardianLinkRequest.Relationship.GUARDIAN,
        }
        data.update(overrides)
        self.client.force_login(guardian)
        response = self.client.post(reverse("link_student"), data)
        self.assertRedirects(response, reverse("parent_dashboard"))
        return GuardianLinkRequest.objects.get(guardian=guardian, student_number=number)

    def approve(self, link):
        self.client.force_login(self.admin)
        return self.client.post(reverse("relationship_review", args=[link.pk]), {
            "decision": "approve", "records_checked": "on", "notes": "Matched school records.",
        })

    def submit_sos(self, student=None, description="Confidential health details"):
        student = student or self.student
        self.client.force_login(student)
        url = reverse("sos_create")
        token = self.client.get(url).context["form"]["submission_token"].value()
        response = self.client.post(url, {
            "submission_token": token,
            "emergency_type": Report.EmergencyType.MEDICAL,
            "building": self.building.pk,
            "description": description,
        })
        self.assertEqual(response.status_code, 302)
        return Report.objects.get(reporter=student, submission_id=token)

    def submit_regular(self, student=None):
        student = student or self.student
        self.client.force_login(student)
        url = reverse("report_create")
        token = self.client.get(url).context["form"]["submission_token"].value()
        response = self.client.post(url, {
            "submission_token": token,
            "emergency_type": Report.EmergencyType.MEDICAL,
            "building": self.building.pk,
            "floor": "2",
            "room": "205",
            "description": "Private non-SOS medical details",
        })
        self.assertEqual(response.status_code, 302)
        return Report.objects.get(reporter=student, submission_id=token)

    def test_guardian_request_waits_for_school_approval_and_notifies_student(self):
        self.client.force_login(self.guardian)
        link_form = self.client.get(reverse("link_student"))
        for field in ("Student ID", "Student full name", "Relationship"):
            self.assertContains(link_form, field)
        self.assertContains(self.client.get(reverse("parent_dashboard")), "Link Student")
        link = self.request_link(student_name="Unverified Name")
        duplicate, created = submit_guardian_link(self.guardian, {
            "student_number": self.student.student_id, "student_name": "Unverified Name",
            "relationship_type": GuardianLinkRequest.Relationship.GUARDIAN,
        })
        self.assertFalse(created)
        self.assertEqual(duplicate, link)
        self.assertEqual(link.status, GuardianLinkRequest.Status.PENDING)
        self.assertIsNotNone(link.student)
        self.assertIsNone(link.verified_at)
        self.assertIsNone(link.verified_by)
        self.assertTrue(self.student.notifications.filter(kind=Notification.Kind.LINK).exists())
        self.assertTrue(self.guardian.notifications.filter(kind=Notification.Kind.LINK).exists())
        self.assertFalse(self.unrelated.notifications.filter(kind=Notification.Kind.LINK).exists())

        report = self.submit_sos()
        self.assertFalse(self.guardian.notifications.filter(report=report).exists())
        self.client.force_login(self.guardian)
        self.assertEqual(self.client.get(reverse("responder_detail", args=[report.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("parent_dashboard")), self.student.full_name)

        self.client.force_login(self.admin)
        self.assertContains(
            self.client.get(reverse("relationship_management")),
            f"Claimed ID {self.student.student_id}",
        )
        self.approve(link)
        link.refresh_from_db()
        self.assertEqual(link.status, GuardianLinkRequest.Status.PENDING)
        link = self.request_link()
        self.assertRedirects(self.approve(link), reverse("relationship_management"))
        link.refresh_from_db()
        self.assertEqual(link.status, GuardianLinkRequest.Status.VERIFIED)
        self.assertEqual(link.verified_by, self.admin)
        self.assertIsNotNone(link.verified_at)
        self.assertTrue(link.events.filter(
            action=GuardianLinkEvent.Action.APPROVE, actor=self.admin,
            notes="Matched school records.",
        ).exists())
        self.assertTrue(self.student.notifications.filter(
            kind=Notification.Kind.LINK, link_event__action=GuardianLinkEvent.Action.APPROVE,
        ).exists())
        self.client.force_login(self.guardian)
        self.assertContains(self.client.get(reverse("parent_dashboard")), self.student.full_name)

    def test_only_verified_guardians_receive_sos_and_status_updates(self):
        link = self.request_link()
        self.approve(link)
        report = self.submit_sos()
        recipients = set(Notification.objects.filter(report=report).values_list("recipient_id", flat=True))
        self.assertEqual(
            recipients,
            {self.admin.pk, self.nurse.pk, self.security.pk, self.guardian.pk},
        )
        self.assertFalse(self.unrelated.notifications.filter(report=report).exists())

        self.client.force_login(self.guardian)
        inbox = self.client.get(reverse("notifications"))
        for expected in (
            "URGENT SOS ALERT", self.student.full_name, f"Reference #{report.pk}",
            "Medical Emergency", "Current status: Pending", self.building.name,
        ):
            self.assertContains(inbox, expected)
        self.assertGreater(self.client.get(reverse("updates")).json()["unread"], 0)
        self.assertTrue(self.guardian.notifications.filter(
            report=report, read_at__isnull=True,
        ).exists())
        self.assertNotContains(inbox, "Confidential health details")
        self.assertContains(self.client.get(reverse("responder_detail", args=[report.pk])), self.student.full_name)
        self.assertNotContains(self.client.get(reverse("responder_detail", args=[report.pk])), "Confidential health details")
        search = self.client.post(reverse("responder_queue"), {"q": "Confidential health details"})
        self.assertEqual(search.context["page"].paginator.count, 0)
        self.assertEqual(
            self.client.post(reverse("responder_detail", args=[report.pk]), {"status": "responding"}).status_code,
            403,
        )

        self.assertTrue(update_status(self.nurse, report, Report.Status.RESPONDING))
        self.assertTrue(update_status(self.security, report, Report.Status.RESOLVED))
        self.assertEqual(
            set(self.guardian.notifications.filter(report=report, kind=Notification.Kind.STATUS)
                .values_list("status", flat=True)),
            {Report.Status.RESPONDING, Report.Status.RESOLVED},
        )
        self.client.force_login(self.guardian)
        updates = self.client.get(reverse("parent_dashboard"))
        self.assertContains(updates, "Active Emergency Updates")
        self.assertContains(updates, "Recent Notifications")
        self.assertContains(updates, self.student.full_name)

    def test_guardians_cannot_search_for_withheld_report_locations(self):
        link = self.request_link()
        self.approve(link)
        report = self.submit_regular()
        self.assertTrue(self.guardian.notifications.filter(
            report=report, kind=Notification.Kind.NEW,
        ).exists())
        self.client.force_login(self.guardian)
        queue = self.client.get(reverse("responder_queue"))
        for private_value in ("205", self.building.name, "Private non-SOS medical details"):
            self.assertNotContains(queue, private_value)
        for term in ("205", self.building.name, "Private non-SOS medical details"):
            result = self.client.post(reverse("responder_queue"), {"q": term})
            self.assertEqual(result.context["page"].paginator.count, 0)
        filtered = self.client.post(reverse("responder_queue"), {"building": self.building.pk})
        self.assertIn(report, filtered.context["page"].object_list)

    def test_one_guardian_can_link_multiple_students_and_multiple_guardians_can_link_one_student(self):
        first = self.request_link(self.guardian, self.student)
        second = self.request_link(self.guardian, self.other_student)
        third = self.request_link(self.second_guardian, self.student)
        for link in (first, second, third):
            self.approve(link)
        self.assertEqual(
            GuardianLinkRequest.objects.filter(
                guardian=self.guardian, status=GuardianLinkRequest.Status.VERIFIED,
            ).count(),
            2,
        )
        self.assertEqual(
            GuardianLinkRequest.objects.filter(
                student=self.student, status=GuardianLinkRequest.Status.VERIFIED,
            ).count(),
            2,
        )
        self.client.force_login(self.guardian)
        dashboard = self.client.get(reverse("parent_dashboard"))
        self.assertContains(dashboard, self.student.full_name)
        self.assertContains(dashboard, self.other_student.full_name)

        with self.assertRaises(IntegrityError), transaction.atomic():
            GuardianLinkRequest.objects.create(
                guardian=self.guardian,
                student=self.student,
                student_number=self.student.student_id,
                student_name=self.student.full_name,
                relationship_type=GuardianLinkRequest.Relationship.GUARDIAN,
                status=GuardianLinkRequest.Status.PENDING,
            )

    def test_revocation_and_student_flag_remove_access_immediately(self):
        link = self.request_link()
        self.approve(link)
        report = self.submit_sos()
        self.client.force_login(self.student)
        profile = self.client.get(reverse("profile"))
        self.assertContains(profile, self.guardian.full_name)
        self.assertContains(profile, "Legal Guardian")
        self.assertEqual(self.client.post(reverse("flag_guardian_relationship", args=[link.pk]), {
            "reason": "I do not recognize this guardian.",
        }).status_code, 302)
        link.refresh_from_db()
        self.assertEqual(link.status, GuardianLinkRequest.Status.REVOKED)
        self.assertIsNotNone(link.flagged_at)
        self.assertTrue(self.guardian.notifications.filter(report=report).exists())
        self.client.force_login(self.guardian)
        self.assertEqual(self.client.get(reverse("responder_detail", args=[report.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("updates")).json()["urgent"], 0)
        self.assertNotContains(self.client.get(reverse("notifications")), f"Reference #{report.pk}")
        later_report = self.submit_sos()
        self.assertFalse(self.guardian.notifications.filter(report=later_report).exists())
        self.assertTrue(self.admin.notifications.filter(
            kind=Notification.Kind.LINK, link_event__action=GuardianLinkEvent.Action.FLAG,
        ).exists())
        self.assertTrue(link.events.filter(action=GuardianLinkEvent.Action.FLAG, actor=self.student).exists())

    def test_guardian_resubmission_does_not_clear_a_student_flag(self):
        link = self.request_link()
        self.client.force_login(self.student)
        self.client.post(reverse("flag_guardian_relationship", args=[link.pk]), {
            "reason": "I do not recognize this guardian.",
        })
        link.refresh_from_db()
        flagged_at = link.flagged_at
        submit_guardian_link(self.guardian, {
            "student_number": self.student.student_id,
            "student_name": "A changed claim",
            "relationship_type": GuardianLinkRequest.Relationship.MOTHER,
        })
        link.refresh_from_db()
        self.assertEqual(link.flagged_at, flagged_at)
        self.assertEqual(link.status, GuardianLinkRequest.Status.PENDING)

    def test_admin_requires_school_records_and_rejects_nonstudent_claims(self):
        link = self.request_link(student=self.other_student)
        self.client.force_login(self.admin)
        url = reverse("relationship_review", args=[link.pk])
        response = self.client.post(url, {"decision": "approve"})
        self.assertRedirects(response, reverse("relationship_management"))
        link.refresh_from_db()
        self.assertEqual(link.status, GuardianLinkRequest.Status.PENDING)

        response = self.client.post(url, {
            "decision": "approve", "records_checked": "on",
        })
        self.assertRedirects(response, reverse("relationship_management"))
        link.refresh_from_db()
        self.assertEqual(link.status, GuardianLinkRequest.Status.VERIFIED)
        self.assertRedirects(self.client.post(url, {
            "decision": "revoke", "notes": "School record review found a mismatch.",
        }), reverse("relationship_management"))
        link.refresh_from_db()
        self.assertEqual(link.status, GuardianLinkRequest.Status.REVOKED)
        self.assertTrue(link.events.filter(action=GuardianLinkEvent.Action.REVOKE, actor=self.admin).exists())
        self.assertTrue(self.other_student.notifications.filter(
            kind=Notification.Kind.LINK, link_event__action=GuardianLinkEvent.Action.REVOKE,
        ).exists())

        unresolved = self.request_link(self.second_guardian, student=self.nurse)
        with self.assertRaises(ValidationError):
            review_guardian_link(
                unresolved.pk, self.admin, "approve", "Should not match a staff account.",
            )
        unresolved.refresh_from_db()
        self.assertEqual(unresolved.status, GuardianLinkRequest.Status.PENDING)

    def test_internal_key_cannot_authorize_link(self):
        self.client.force_login(self.guardian)
        self.client.post(reverse("link_student"), {
            "student_number": self.student.pk, "student_name": self.student.full_name,
            "relationship_type": "mother",
        })
        link = GuardianLinkRequest.objects.get(guardian=self.guardian)
        self.assertIsNone(link.student)
        self.approve(link)
        link.refresh_from_db()
        self.assertEqual(link.status, GuardianLinkRequest.Status.PENDING)

    def test_linking_views_enforce_role_and_csrf(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.guardian)
        self.assertEqual(strict.post(reverse("link_student"), {}).status_code, 403)
        link = self.request_link()
        strict.force_login(self.student)
        self.assertEqual(strict.get(reverse("link_student")).status_code, 302)
        self.assertEqual(strict.get(reverse("relationship_management")).status_code, 302)
        self.assertEqual(strict.post(reverse("flag_guardian_relationship", args=[link.pk]), {
            "reason": "Not mine.",
        }).status_code, 403)
        strict.force_login(self.admin)
        self.assertEqual(strict.post(reverse("relationship_review", args=[link.pk]), {
            "decision": "reject",
        }).status_code, 403)
        self.client.force_login(self.student)
        self.assertRedirects(
            self.client.post(reverse("link_student"), {}),
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.assertEqual(GuardianLinkRequest.objects.count(), 1)

    def test_legacy_link_rows_do_not_grant_emergency_access(self):
        self.guardian.linked_students.add(self.student)
        report = self.submit_sos()
        self.assertFalse(self.guardian.notifications.filter(report=report).exists())
        self.client.force_login(self.guardian)
        self.assertEqual(self.client.get(reverse("responder_detail", args=[report.pk])).status_code, 404)
