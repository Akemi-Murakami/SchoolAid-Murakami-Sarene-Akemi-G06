from django.urls import path

from . import views

urlpatterns = [
    path("history/", views.responder_queue, {"status": "resolved"}, name="history"),
    path("updates/", views.updates, name="updates"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/read/", views.mark_read, name="read_all"),
    path("notifications/<int:pk>/read/", views.mark_read, name="mark_read"),
    path("contacts/", views.contacts, name="contacts"),
    path("contacts/add/", views.contact_edit, name="contact_add"),
    path("contacts/<int:pk>/", views.contact_edit, name="contact_edit"),
    path("contacts/<int:pk>/delete/", views.contact_edit, {"delete": True}, name="contact_delete"),
    path("announcements/", views.announcements, name="announcements"),
    path("access/", views.access, name="access"),
    path("access/<int:pk>/", views.access, name="access_edit"),
    path("sos/", views.report_create, {"sos": True}, name="sos_create"),
    path("new/", views.report_create, name="report_create"),
    path("", views.my_reports, name="my_reports"),
    path("<int:pk>/", views.report_detail, name="report_detail"),
    path("respond/", views.responder_queue, name="responder_queue"),
    path("respond/<int:pk>/", views.responder_detail, name="responder_detail"),
]
