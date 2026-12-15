"""Notify responders when school staff grant direct or group access."""
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import Group, Permission
from django.db.models import Q

from accounts.models import Role, User

from .models import Notification
from .services import RESPOND, notify_users


def responder_granted(sender, instance, action, reverse, pk_set, **kwargs):
                                                                                       
    if action != "pre_add" or not pk_set:
        return
    affected = User.objects.filter(role__role_name__in=[Role.NURSE, Role.SECURITY])
    permission = Q(codename="respond_to_report", content_type__app_label="incident_reports")
    added_ids = [instance.pk] if reverse else pk_set
    owner_ids = pk_set if reverse else [instance.pk]
    if sender == User.groups.through:
        if not Permission.objects.filter(permission, group__pk__in=added_ids).exists():
            return
        affected = affected.filter(pk__in=owner_ids)
    else:
        if not Permission.objects.filter(permission, pk__in=added_ids).exists():
            return
        if sender == Group.permissions.through:
            affected = affected.filter(groups__pk__in=owner_ids)
        else:
            affected = affected.filter(pk__in=owner_ids)
    notify_users(affected.exclude(pk__in=ModelBackend().with_perm(RESPOND)), Notification.Kind.ACCESS)
