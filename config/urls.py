from django.contrib import admin
from django.urls import include, path

from campus_safety.views import safety_information

urlpatterns = [
    path("admin/", admin.site.urls),
    path("safety/", safety_information, name="safety_information"),
    path("reports/", include("incident_reports.urls")),
    path("", include("accounts.urls")),
]
