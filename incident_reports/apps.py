from django.apps import AppConfig
from django.db.models.signals import m2m_changed


class IncidentReportsConfig(AppConfig):
    name = "incident_reports"

    def ready(self):
        from django.contrib.auth.models import Group

        from accounts.models import User
        from .signals import responder_granted

        for relation in (User.user_permissions, User.groups, Group.permissions):
            m2m_changed.connect(responder_granted, sender=relation.through)
