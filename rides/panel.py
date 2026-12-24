"""Coordinator pages. Each view checks a Django permission, never a username."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .emails import email_passengers
from .forms import CabForm, DestinationForm
from .models import Cab, Destination
from .services import (
    DispatchError,
    dashboard_numbers,
    dispatch_cab,
    find_matches,
    open_cabs,
)


def coordinator_required(permission):
    """Logged out: go to login. Logged in without the permission: 403."""

    def decorator(view):
        return login_required(permission_required(permission, raise_exception=True)(view))

    return decorator


@coordinator_required("rides.dispatch_cab")
def dashboard(request):
    return render(request, "rides/panel/dashboard.html", dashboard_numbers())


@coordinator_required("rides.dispatch_cab")
def matches(request):
    cabs = list(open_cabs())
    matched = find_matches(cabs)
    for cab in cabs:
        cab.matches = matched[cab.pk]
    return render(request, "rides/panel/matches.html", {"cabs": cabs})


@coordinator_required("rides.dispatch_cab")
@require_POST
def cab_dispatch(request, pk):
    try:
        cab, passengers = dispatch_cab(pk)
    except DispatchError as error:
        messages.error(request, str(error))
        return redirect("matches")

    # The transaction has ended, so a failed email can't undo the dispatch.
    failed = email_passengers(cab, passengers)
    messages.success(request, f"Cab dispatched with {len(passengers)} passenger(s).")
    if failed:
        messages.error(request, "Could not email: " + ", ".join(failed))
    return redirect("matches")


@coordinator_required("rides.view_cab")
def cab_list(request):
    cabs = (
        Cab.objects.filter(Q(date__gte=timezone.localdate()) | Q(status=Cab.Status.OPEN))
        .select_related("destination")
        .annotate(filled=Count("passengers"))
        .order_by("date", "id")
    )
    return render(request, "rides/panel/cabs.html", {"cabs": cabs})


@coordinator_required("rides.add_cab")
def cab_add(request):
    form = CabForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Cab added.")
        return redirect("cab_list")
    return render(request, "rides/panel/form.html", {"form": form, "title": "Add a cab"})


def get_open_cab(pk):
    """Lock an open cab so it can't be dispatched halfway through a change."""
    return get_object_or_404(
        Cab.objects.select_for_update(), pk=pk, status=Cab.Status.OPEN
    )


@coordinator_required("rides.change_cab")
@transaction.atomic
def cab_edit(request, pk):
    form = CabForm(request.POST or None, instance=get_open_cab(pk))
    if form.is_valid():
        form.save()
        messages.success(request, "Cab updated.")
        return redirect("cab_list")
    return render(request, "rides/panel/form.html", {"form": form, "title": "Edit cab"})


@coordinator_required("rides.delete_cab")
@transaction.atomic
def cab_delete(request, pk):
    cab = get_open_cab(pk)
    if request.method == "POST":
        cab.delete()
        messages.success(request, "Cab removed. Waiting students stay in the queue.")
        return redirect("cab_list")
    return render(
        request, "rides/panel/confirm_delete.html", {"object": cab, "back": "cab_list"}
    )


@coordinator_required("rides.view_destination")
def destination_list(request):
    return render(
        request,
        "rides/panel/destinations.html",
        {"destinations": Destination.objects.all()},
    )


@coordinator_required("rides.add_destination")
def destination_add(request):
    form = DestinationForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Destination added.")
        return redirect("destination_list")
    return render(
        request, "rides/panel/form.html", {"form": form, "title": "Add a destination"}
    )


@coordinator_required("rides.change_destination")
def destination_edit(request, pk):
    destination = get_object_or_404(Destination, pk=pk)
    form = DestinationForm(request.POST or None, instance=destination)
    if form.is_valid():
        form.save()
        messages.success(request, "Destination updated.")
        return redirect("destination_list")
    return render(
        request, "rides/panel/form.html", {"form": form, "title": "Edit destination"}
    )


@coordinator_required("rides.delete_destination")
def destination_delete(request, pk):
    destination = get_object_or_404(Destination, pk=pk)
    if request.method == "POST":
        try:
            destination.delete()
            messages.success(request, "Destination removed.")
        except ProtectedError:
            messages.error(
                request,
                f"{destination.name} has cabs or requests, so it can't be removed. "
                "Edit it and untick Served instead.",
            )
        return redirect("destination_list")
    return render(
        request,
        "rides/panel/confirm_delete.html",
        {"object": destination, "back": "destination_list"},
    )
