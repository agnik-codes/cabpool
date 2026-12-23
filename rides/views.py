from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import DUPLICATE_MESSAGE, RideRequestForm, StudentProfileForm
from .models import RideRequest, StudentProfile
from .services import queue_positions, upcoming_trips


def profile_required(view):
    """Send students to the details form until they have filled it in."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not hasattr(request.user, "student_profile"):
            messages.info(request, "Please add your phone number and hostel first.")
            return redirect("profile")
        return view(request, *args, **kwargs)

    return wrapper


def save_ride(form):
    """Save the form. False if the database finds a duplicate Waiting request."""
    try:
        with transaction.atomic():
            form.save()
    except IntegrityError:
        form.add_error("time_slot", DUPLICATE_MESSAGE)
        return False
    return True


@login_required
def profile(request):
    student_profile = StudentProfile.objects.filter(user=request.user).first()
    if request.method == "POST":
        form = StudentProfileForm(request.POST, instance=student_profile)
        if form.is_valid():
            student_profile = form.save(commit=False)
            student_profile.user = request.user
            student_profile.save()
            messages.success(request, "Your details are saved.")
            return redirect("home")
    else:
        form = StudentProfileForm(instance=student_profile)
    return render(request, "rides/form.html", {"form": form, "title": "Your details"})


@login_required
def trip_board(request):
    return render(request, "rides/trip_board.html", {"trips": upcoming_trips()})


@login_required
@profile_required
def new_request(request):
    ride = RideRequest(student=request.user)
    if request.method == "POST":
        form = RideRequestForm(request.POST, instance=ride)
        if form.is_valid() and save_ride(form):
            messages.success(request, "You've joined the queue.")
            return redirect("my_requests")
    else:
        form = RideRequestForm(instance=ride)
    return render(request, "rides/form.html", {"form": form, "title": "Request a ride"})


@login_required
@profile_required
def my_requests(request):
    today = timezone.localdate()
    rides = list(
        request.user.ride_requests.select_related("destination").order_by(
            "-created_at", "-id"
        )
    )
    positions = queue_positions(
        [r for r in rides if r.status == r.Status.WAITING and r.date >= today]
    )
    for ride in rides:
        ride.position, ride.queue_length = positions.get(ride.pk, (None, None))
    return render(request, "rides/my_requests.html", {"rides": rides})


@login_required
@profile_required
@transaction.atomic
def edit_request(request, pk):
    ride = get_object_or_404(
        RideRequest.objects.select_for_update(),
        pk=pk,
        student=request.user,
        status=RideRequest.Status.WAITING,
    )
    if request.method == "POST":
        form = RideRequestForm(request.POST, instance=ride)
        if form.is_valid():
            if form.has_changed():
                # A different trip is a different queue, so join it at the back.
                ride.created_at = timezone.now()
            if save_ride(form):
                messages.success(request, "Your request is updated.")
                return redirect("my_requests")
    else:
        form = RideRequestForm(instance=ride)
    return render(request, "rides/form.html", {"form": form, "title": "Edit request"})


@login_required
@profile_required
@require_POST
def cancel_request(request, pk):
    get_object_or_404(RideRequest, pk=pk, student=request.user)
    cancelled = RideRequest.objects.filter(
        pk=pk, student=request.user, status=RideRequest.Status.WAITING
    ).update(status=RideRequest.Status.CANCELLED)
    if cancelled:
        messages.success(request, "Your request is cancelled.")
    else:
        messages.error(request, "Only a waiting request can be cancelled.")
    return redirect("my_requests")


@login_required
@profile_required
def my_cab(request, pk):
    ride = get_object_or_404(
        RideRequest.objects.select_related("cab__destination"),
        pk=pk,
        student=request.user,
        status=RideRequest.Status.ASSIGNED,
    )
    cabmates = (
        ride.cab.passengers.exclude(student=request.user)
        .select_related("student__student_profile")
        .order_by("id")
    )
    return render(request, "rides/my_cab.html", {"ride": ride, "cabmates": cabmates})
