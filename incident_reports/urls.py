from django.urls import path

from . import views

urlpatterns = [
    path("new/", views.report_create, name="report_create"),
    path("", views.my_reports, name="my_reports"),
    path("<int:pk>/", views.report_detail, name="report_detail"),
    path("respond/", views.responder_queue, name="responder_queue"),
    path("respond/<int:pk>/", views.responder_detail, name="responder_detail"),
]
