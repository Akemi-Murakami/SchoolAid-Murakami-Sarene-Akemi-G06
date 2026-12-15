from uuid import uuid4

from django.contrib.auth.models import Permission
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests import make_user, verified_guardian_link
from incident_reports.models import Notification, Report

from .models import Building


class LocatorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = make_user("reporter@school.test", Role.STUDENT, student_id="S-017")
        cls.teacher = make_user("assigned@school.test", Role.TEACHER)
        cls.parent = make_user("linked@school.test", Role.PARENT)
        cls.unrelated = make_user("unrelated@school.test", Role.PARENT)
        cls.admin = make_user("administrator@school.test", Role.ADMIN)
        cls.nurse = make_user("clinic@school.test", Role.NURSE)
        cls.guard = make_user("guard@school.test", Role.SECURITY)
        permission = Permission.objects.get(codename="respond_to_report")
        cls.nurse.user_permissions.add(permission)
        cls.guard.user_permissions.add(permission)
        cls.teacher.monitored_reporters.add(cls.student)
        cls.parent_link = verified_guardian_link(cls.parent, cls.student, cls.admin)
        cls.rtl = Building.objects.get(name="RTL Building")

    def setUp(self):
        self.client.force_login(self.student)

    def submit(self, name, **overrides):
        form = {
            "building": Building.objects.get(name=name).pk, "description": "Test incident",
            "emergency_type": "medical", "submission_token": uuid4(),
        }
        return self.client.post(reverse("report_create"), {**form, **overrides})

    def test_directory_uses_only_provided_rooms(self):
        places = {place.name: place for place in Building.objects.all()}
        self.assertEqual(len(places), 16)
        self.assertTrue(all(p.status == "unverified" and not p.updated_at for p in places.values()))
        self.assertEqual(places["Allied Building"].floors[""], ["Junior Library"])
        self.assertEqual(places["Allied Building"].floors["2"], ["201"])
        self.assertEqual(self.rtl.floors["3"], [str(n) for n in range(301, 330)])
        self.assertEqual([len(rooms) for _, rooms in self.rtl.floor_groups], [24, 29, 28])
        self.assertEqual([len(rooms) for _, rooms in places["SAL Building"].floor_groups], [16] * 4)
        self.assertEqual([len(rooms) for _, rooms in places["NGE Building"].floor_groups], [5, 7, 7])
        for name, first, last, size in [("GLE Building", 2, 8, 7), ("ACAD Building", 2, 4, 9),
                                        ("Learning Pad", 1, 4, 7)]:
            expected = {str(n): [] for n in range(first, last + 1)}
            expected[str(first)] = [str(first * 100 + n) for n in range(1, size + 1)]
            self.assertEqual(places[name].floors, expected)

    def test_authenticated_search_and_location_prefill(self):
        url = reverse("locator")
        self.assertRedirects(Client().get(url), f"{reverse('login')}?next={url}")
        for user in (self.student, self.teacher, self.guard, self.nurse, self.admin, self.parent):
            self.client.force_login(user)
            dashboard = self.client.get(reverse(user.dashboard_url_name))
            self.assertNotIn("locator", [item.get("url_name") for item in dashboard.context["nav_items"]])
            self.assertContains(dashboard, "Building Locator")
            self.assertContains(dashboard, f'href="{url}"')
            self.assertContains(dashboard, 'class="btn sos-primary"',
                                count=int(user in (self.student, self.teacher)))
            result = self.client.get(url, {"q": "329"})
            self.assertContains(result, self.rtl.name)
            self.assertNotContains(result, "Allied Building")
            if user != self.admin:
                self.assertNotContains(result, "Edit location")
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("report_create"), {"building": self.rtl.pk, "floor": "3", "room": "329"})
        self.assertEqual(response.context["form"]["room"].value(), "329")
        self.assertContains(response, "Campus Building Locator")
        self.assertContains(response, 'id="place-search"')
        self.assertEqual(response.context["locations"][str(self.rtl.pk)]["floors"], self.rtl.floors)
        self.assertNotContains(response, 'class="locator-dialog"')

    def test_invalid_location_is_rejected_before_notifications(self):
        for floor, room in (("2", "225"), ("4", "429"), ("5", "501"), ("", "201"), ("3", ""), ("named", "201")):
            response = self.submit(self.rtl.name, floor=floor, room=room)
            self.assertTrue(response.context["form"].errors)
        response = self.submit("GLE Building", floor="8", room="201")
        self.assertIn("room", response.context["form"].errors)
        for fields in ({"floor": "2"}, {"room": "201"}, {"floor": "2", "room": "201"}):
            self.assertIn("building", self.submit("Gym", **fields).context["form"].errors)
        response = self.submit("Gym", location_details="x" * 251)
        self.assertIn("location_details", response.context["form"].errors)
        self.assertFalse(Report.objects.exists())
        self.assertFalse(Notification.objects.filter(report__isnull=False).exists())

    def test_manual_rooms_named_rooms_and_optional_areas(self):
        for name in ("Gym", "P.E. Area", "Link Area", "Accounting Office", "CCS Office",
                     "G-Lecroom", "G-Smart Classroom", "G-Physics Laboratory", "RTL Smart Classroom"):
            self.assertEqual(self.submit(name).status_code, 302)
            self.assertEqual(Report.objects.first().location_display, name)
        self.assertEqual(self.submit("Allied Building", floor="named", room="Junior Library").status_code, 302)
        self.assertEqual(Report.objects.first().location_display, "Allied Building / Junior Library")
        for name, level in (("GLE Building", "8"), ("ACAD Building", "4"), ("Learning Pad", "3")):
            self.assertEqual(self.submit(name, floor=level, room="Manual entry").status_code, 302)
            self.assertEqual(Report.objects.first().room, "Manual entry")

    def test_authorized_location_access_and_guardian_status(self):
        self.client.force_login(self.teacher)
        self.submit(self.rtl.name, floor="2", room="205", location_details="Beside the stairwell",
                    affected_student=self.student.pk)
        report = Report.objects.get()
        detail = reverse("responder_detail", args=[report.pk])
        for user in (self.nurse, self.guard, self.admin, self.parent):
            self.assertTrue(user.notifications.filter(kind="new", report=report).exists())
            self.client.force_login(user)
            detail_response = self.client.get(detail)
            if user == self.parent:
                self.assertNotContains(detail_response, report.location_display)
                self.assertContains(detail_response, "Detailed location is withheld")
                self.assertNotContains(detail_response, report.location_details)
            else:
                self.assertContains(detail_response, report.location_display)
        self.assertFalse(self.unrelated.notifications.filter(report=report).exists())
        self.client.force_login(self.unrelated)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertNotContains(self.client.get(reverse(self.unrelated.dashboard_url_name)), report.location_details)
        self.client.force_login(self.nurse)
        for status in ("responding", "resolved"):
            self.assertRedirects(self.client.post(detail, {"status": status}), detail)
            for user in (self.teacher, self.parent):
                self.assertTrue(user.notifications.filter(kind="status", report=report, status=status).exists())
        self.client.force_login(self.parent)
        self.assertContains(self.client.get(reverse("parent_dashboard")), f"Student ID {self.student.student_id}")
        self.parent_link.status = "revoked"
        self.parent_link.save(update_fields=["status"])
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get(reverse("notifications")).context["unread_count"], 0)

    def test_nonmedical_routing(self):
        for kind in ("fire", "security", "natural_disaster", "other"):
            self.client.force_login(self.student)
            self.submit("Gym", emergency_type=kind, location_details="Near the entrance")
            report = Report.objects.first()
            self.assertTrue(self.guard.notifications.filter(report=report, kind="new").exists())
            self.assertTrue(self.nurse.notifications.filter(report=report, kind="new").exists())
            self.client.force_login(self.guard)
            self.assertContains(self.client.get(reverse("responder_queue")), report.location_display)

    def test_manage_locations_without_losing_historical_reports(self):
        self.submit(self.rtl.name, floor="2", room="205")
        report = Report.objects.get()
        add = reverse("location_add")
        edit = reverse("location_edit", args=[self.rtl.pk])
        archive = reverse("location_archive", args=[self.rtl.pk])
        restore = reverse("location_restore", args=[self.rtl.pk])
        data = {"name": "Test location", "directory": "1: 101-103, Office\n2:"}
        for user in (self.guard, self.nurse, self.parent, self.student, self.teacher):
            self.client.force_login(user)
            for path in (add, edit, archive, restore):
                self.assertRedirects(self.client.post(path, data), reverse("dashboard"), fetch_redirect_response=False)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(archive).status_code, 405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)
        self.assertEqual(csrf_client.post(add, data).status_code, 403)
        self.assertRedirects(self.client.post(add, data), reverse("locator"))
        place = Building.objects.get(name=data["name"])
        self.assertEqual(place.floors, {"1": ["101", "102", "103", "Office"], "2": []})
        self.assertEqual(self.client.post(add, data).status_code, 200)
        place_edit = reverse("location_edit", args=[place.pk])
        self.assertContains(self.client.post(place_edit, {**data, "directory": "1: 101,101"}), "unique room")
        self.assertRedirects(self.client.post(place_edit, {**data, "directory": "2: 201"}), reverse("locator"))
        place.refresh_from_db()
        self.assertEqual(place.floors, {"2": ["201"]})
        self.assertRedirects(self.client.post(archive), reverse("locator"))
        self.client.force_login(self.student)
        self.assertNotContains(self.client.get(reverse("locator")), self.rtl.name)
        self.assertContains(self.client.get(reverse("report_detail", args=[report.pk])), report.location_display)
        self.assertEqual(self.submit(self.rtl.name, floor="2", room="205").status_code, 200)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(restore), reverse("locator"))
        self.assertEqual(Report.objects.count(), 1)
