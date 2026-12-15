from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.decorators import role_required
from accounts.models import Role

from .forms import BuildingForm, StatusForm
from .models import Building


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def safety_information(request):
    role = request.user.role.role_name
    can_update = role == Role.ADMIN or (
        role == Role.SECURITY and request.user.has_perm("campus_safety.update_safety_status")
    )
    selected = None
    status_form = None
    if request.method == "POST":
        if not can_update:
            raise PermissionDenied
        building_id = request.POST.get("building", "")
        if not building_id.isascii() or not building_id.isdecimal() or len(building_id) > 18:
            building_id = 0
        selected = get_object_or_404(Building, pk=building_id, is_listed=True)
        status_form = StatusForm(request.POST, auto_id=f"building-{selected.pk}-%s")
        if status_form.is_valid():
            selected.status = status_form.cleaned_data["status"]
            selected.updated_at = timezone.now()
            selected.save(update_fields=["status", "updated_at"])
            messages.success(request, f"Safety status updated for {selected.name}.")
            return redirect("safety_information")

    cards = []
    for building in Building.objects.filter(is_listed=True).order_by("is_area", "name"):
        form = None
        if building == selected:
            form = status_form
        elif can_update:
            form = StatusForm(initial={"status": building.status}, auto_id=f"building-{building.pk}-%s")
        cards.append({"building": building, "form": form})
    return render(request, "campus_safety/status.html", {"cards": cards, "statuses": Building.Status.choices})


@login_required
@require_safe
def locator(request):
    role = request.user.role.role_name
    query = request.GET.get("q", "").strip()[:100]
    term = query.casefold()
    results = []
    for place in Building.objects.filter(is_listed=True).order_by("is_area", "name"):
        match = term in place.name.casefold()
        groups = []
        for floor, rooms in place.floor_groups:
            floor_label = f"floor {floor}" if floor else "unconfirmed floor"
            if match or term in floor_label:
                groups.append((floor, rooms))
            elif matches := [room for room in rooms if term in room.casefold()]:
                groups.append((floor, matches))
        if match or groups:
            results.append((place, groups))
    return render(request, "campus_safety/locator.html", {
        "results": results, "query": query,
        "can_report": role in (Role.STUDENT, Role.TEACHER), "manage": role == Role.ADMIN,
        "archived": Building.objects.filter(is_listed=False).order_by("name") if role == Role.ADMIN else [],
    })


@role_required(Role.ADMIN)
@require_http_methods(["GET", "HEAD", "POST"])
def location_edit(request, pk=None):
    place = get_object_or_404(Building, pk=pk) if pk is not None else None
    form = BuildingForm(request.POST if request.method == "POST" else None, instance=place)
    if request.method == "POST" and form.is_valid():
        location = form.save(commit=False)
                                                                                     
        location.save(update_fields=["name", "is_area", "floors"] if place else None)
        messages.success(request, "Location saved.")
        return redirect("locator")
    return render(request, "campus_safety/edit.html", {"form": form, "place": place})


@role_required(Role.ADMIN)
@require_POST
def location_visibility(request, pk, listed):
    place = get_object_or_404(Building, pk=pk)
    place.is_listed = listed
    place.save(update_fields=["is_listed"])
    messages.success(request, "Location restored." if listed else "Location archived. Existing reports are unchanged.")
    return redirect("locator")
