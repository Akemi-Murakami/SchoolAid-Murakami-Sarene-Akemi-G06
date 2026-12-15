from incident_reports.services import responder_reports, visible_notifications

from .models import Role

SHARED_END = [
    ("Safety Information", "safety_information"),
    ("Emergency Contacts", "contacts"), ("My Profile", "profile"),
]
HOME = [("Dashboard", "dashboard")]
SUBMIT = [("Report Emergency", "report_create"), ("My Reports", "my_reports")]
RECEIVE = [("Received Reports", "responder_queue")]
NEWS = [("Announcements", "announcements")]

NAV = {
    Role.ADMIN: HOME + [
        ("Received Reports", "responder_queue"), ("Verification", "access"),
        ("Student–Guardian relationships", "relationship_management"),
    ] + NEWS + [("Incident history", "history")],
    Role.STUDENT: HOME + SUBMIT,
    Role.TEACHER: HOME + SUBMIT + RECEIVE + [("Incident history", "history")],
    Role.NURSE: HOME + RECEIVE + [("Incident history", "history")],
    Role.SECURITY: HOME + RECEIVE + [("Incident history", "history")],
    Role.PARENT: HOME + [("Link a student", "link_student")] + RECEIVE + NEWS + [("Incident history", "history")],
}

PROFILE_PAGES = {"profile", "profile_edit", "password_change", "flag_guardian_relationship"}


def navigation(request):
    """Give every template the sidebar items that fit the user's role."""
    user = request.user
    if not user.is_authenticated or not request.resolver_match:
        return {}
    current = (request.resolver_match.url_name or "") if request.resolver_match else ""
    items = []
    role = user.role.role_name
    approved = role not in (Role.NURSE, Role.SECURITY) or user.has_perm("incident_reports.respond_to_report")
    page = {
        "sos_create": "Urgent SOS", "my_reports": "My Reports", "report_detail": "Report details", "responder_detail": "Report details",
        "locator": "Building Locator", "location_add": "Add location", "location_edit": "Edit location",
        "contact_add": "Add contact", "contact_edit": "Edit contact", "contact_delete": "Delete contact",
        "access_edit": "Account verification", "profile_edit": "Edit profile", "password_change": "Change password",
        "relationship_review": "Student–Guardian relationships", "flag_guardian_relationship": "My Parents/Guardians",
    }.get(current)
    pending = None
    for label, name in NAV.get(role, HOME) + [("Notifications", "notifications")] + SHARED_END:
        if name == current or (name == "dashboard" and current == user.dashboard_url_name):
            page = label
        if name == "history" and role in (Role.NURSE, Role.SECURITY) and not approved:
            items.append({"label": label, "icon": name, "approval_required": True})
            continue
        if name == "responder_queue":
            if not approved:
                items.append({"label": label, "icon": name, "approval_required": True})
                continue
            pending = responder_reports(user).filter(status="pending").count()
            label = f"{label} ({pending})"
            active = current in {"responder_queue", "responder_detail"}
        elif name == "dashboard":
            active = current in {"dashboard", user.dashboard_url_name}
        elif name == "profile":
            active = current in PROFILE_PAGES
        elif name == "my_reports":
            active = current in {"my_reports", "report_detail"}
        elif name == "contacts":
            active = current == name or current.startswith("contact_")
        elif name == "access":
            active = current in {"access", "access_edit"}
        elif name == "relationship_management":
            active = current in {"relationship_management", "relationship_review"}
        elif name == "link_student":
            active = current == "link_student"
        else:
            active = name == current
        icon = {
            "relationship_management": "people",
            "link_student": "people",
        }.get(name, name)
        items.append({"label": label, "url_name": name, "icon": icon, "active": active})
    unread = visible_notifications(user).filter(read_at__isnull=True).count()
    return {
        "nav_items": items, "approved": approved, "pending_count": pending, "unread_count": unread,
        "current_page": page or "SchoolAid", "report_sender": role in (Role.STUDENT, Role.TEACHER),
    }
