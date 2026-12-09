from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.models import Role

from .forms import StatusForm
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
        selected = get_object_or_404(Building, pk=building_id)
        status_form = StatusForm(request.POST, auto_id=f"building-{selected.pk}-%s")
        if status_form.is_valid():
            selected.status = status_form.cleaned_data["status"]
            selected.updated_at = timezone.now()
            selected.save(update_fields=["status", "updated_at"])
            messages.success(request, f"Safety status updated for {selected.name}.")
            return redirect("safety_information")

    cards = []
    for building in Building.objects.all():
        form = None
        if building == selected:
            form = status_form
        elif can_update:
            form = StatusForm(initial={"status": building.status}, auto_id=f"building-{building.pk}-%s")
        cards.append({"building": building, "form": form})
    return render(request, "campus_safety/status.html", {"cards": cards, "statuses": Building.Status.choices})
