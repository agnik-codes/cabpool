"""Queue rules shared by the student pages and, in Phase 4, the coordinator panel."""

from collections import defaultdict

from django.db.models import Count, F, Q
from django.utils import timezone

from .models import Cab, RideRequest, TimeSlot


def waiting_requests():
    """Every Waiting request, most senior first, then earliest, then lowest id."""
    return RideRequest.objects.filter(status=RideRequest.Status.WAITING).order_by(
        F("student__student_profile__joining_year").asc(nulls_last=True),
        "created_at",
        "id",
    )


def waiting_queue(destination, date, time_slot):
    """The queue for one trip."""
    return waiting_requests().filter(
        destination=destination, date=date, time_slot=time_slot
    )


def queue_positions(ride_requests):
    """Return {request id: (position, queue length)} using a single query."""
    trips = Q()
    for ride in ride_requests:
        trips |= Q(
            destination=ride.destination_id, date=ride.date, time_slot=ride.time_slot
        )
    if not trips:
        return {}

    queues = defaultdict(list)
    rows = waiting_requests().filter(trips)
    for pk, *trip in rows.values_list("id", "destination_id", "date", "time_slot"):
        queues[tuple(trip)].append(pk)

    return {
        pk: (position, len(queue))
        for queue in queues.values()
        for position, pk in enumerate(queue, start=1)
    }


def upcoming_trips():
    """Trips from today onwards that have a cab or someone waiting (two queries)."""
    today = timezone.localdate()
    trips = {}

    def trip_for(name, date, slot):
        return trips.setdefault(
            (date, TimeSlot.values.index(slot), name),
            {
                "destination": name,
                "date": date,
                "time_slot": TimeSlot(slot).label,
                "waiting": 0,
                "cabs": [],
            },
        )

    cabs = (
        Cab.objects.filter(date__gte=today)
        .select_related("destination")
        .annotate(filled=Count("passengers"))
        .order_by("id")
    )
    for cab in cabs:
        trip_for(cab.destination.name, cab.date, cab.time_slot)["cabs"].append(cab)

    counts = (
        RideRequest.objects.filter(
            status=RideRequest.Status.WAITING, date__gte=today
        )
        .order_by()
        .values_list("destination__name", "date", "time_slot")
        .annotate(waiting=Count("id"))
    )
    for name, date, slot, waiting in counts:
        trip_for(name, date, slot)["waiting"] = waiting

    return [trips[key] for key in sorted(trips)]
