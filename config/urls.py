from django.contrib import admin
from django.urls import include, path

from campus_safety import views as campus

urlpatterns = [
    path("admin/", admin.site.urls),
    path("safety/", campus.safety_information, name="safety_information"),
    path("locator/", campus.locator, name="locator"),
    path("locator/add/", campus.location_edit, name="location_add"),
    path("locator/<int:pk>/edit/", campus.location_edit, name="location_edit"),
    path("locator/<int:pk>/archive/", campus.location_visibility, {"listed": False}, name="location_archive"),
    path("locator/<int:pk>/restore/", campus.location_visibility, {"listed": True}, name="location_restore"),
    path("reports/", include("incident_reports.urls")),
    path("", include("accounts.urls")),
]
