from .models import Role

# (label, url name). A url name of None means the feature arrives in a later phase.
SHARED_END = [("Safety information", "safety_information"), ("Emergency contacts", None), ("My profile", "profile")]

NAV = {
    Role.ADMIN: [
        ("Dashboard", "dashboard"),
        ("Emergency reports", "responder_queue"),
        ("Verification", None),
        ("Announcements", None),
        ("Incident history", None),
    ] + SHARED_END,
    Role.STUDENT: [("Dashboard", "dashboard"), ("Report an emergency", "report_create"), ("My reports", "my_reports")] + SHARED_END,
    Role.TEACHER: [("Dashboard", "dashboard"), ("Report an emergency", "report_create"), ("My reports", "my_reports")] + SHARED_END,
    Role.NURSE: [("Dashboard", "dashboard"), ("Medical reports", None), ("Notifications", None)] + SHARED_END,
    Role.SECURITY: [("Dashboard", "dashboard"), ("Security reports", None), ("Notifications", None)] + SHARED_END,
    Role.PARENT: [("Dashboard", "dashboard"), ("Announcements", None)] + SHARED_END,
}

PROFILE_PAGES = {"profile", "profile_edit", "password_change"}


def navigation(request):
    """Give every template the sidebar items that fit the user's role."""
    user = request.user
    if not user.is_authenticated:
        return {}
    current = request.resolver_match.url_name if request.resolver_match else ""
    items = []
    for label, name in NAV.get(user.role.role_name, [("My profile", "profile")]):
        if name == "dashboard":
            active = current in {"dashboard", user.dashboard_url_name}
        elif name == "profile":
            active = current in PROFILE_PAGES
        elif name == "my_reports":
            active = current in {"my_reports", "report_detail"}
        elif name == "responder_queue":
            active = current in {"responder_queue", "responder_detail"}
        else:
            active = name == current
        items.append({"label": label, "url_name": name, "active": active})
    if user.role.role_name in {Role.NURSE, Role.SECURITY} and user.has_perm("incident_reports.respond_to_report"):
        items[1] = {"label": items[1]["label"], "url_name": "responder_queue",
                    "active": current in {"responder_queue", "responder_detail"}}
    return {"nav_items": items}
