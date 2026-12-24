"""Queue and dispatch rules shared by the student pages and the coordinator panel."""

from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Exists, F, OuterRef, Q, Sum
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


class DispatchError(Exception):
    """The cab can't be dispatched. Nothing has been changed."""


def open_cabs():
    """Cabs that can still be dispatched, soonest first."""
    return (
        Cab.objects.filter(status=Cab.Status.OPEN, date__gte=timezone.localdate())
        .select_related("destination")
        .order_by("date", "id")
    )


def find_matches(cabs, lock=False):
    """Return {cab id: requests that would get a seat if that cab left now}.

    Find Matches and Dispatch both use this, so they always pick the same people.
    With lock=True, the waiting requests are locked until the transaction ends.
    """
    trips = Q()
    for destination, date, slot in {
        (cab.destination_id, cab.date, cab.time_slot) for cab in cabs
    }:
        trips |= Q(destination=destination, date=date, time_slot=slot)
    if not trips:
        return {}

    rows = (
        waiting_requests().filter(trips).select_related("student__student_profile")
    )
    if lock:
        # Lock the whole queue, not only the first few: if another dispatch has
        # just taken the front, the next students in line are still in our list.
        rows = rows.select_for_update(of=("self",))

    queues = defaultdict(list)
    for ride in rows:
        queues[(ride.destination_id, ride.date, ride.time_slot)].append(ride)

    return {
        cab.pk: queues[(cab.destination_id, cab.date, cab.time_slot)][: cab.seats]
        for cab in cabs
    }


def split_fare(fare, people):
    """Split a fare so the shares add up to it exactly, to the paisa."""
    share, leftover = divmod(int(fare * 100), people)
    return [
        Decimal(share + 1 if i < leftover else share) / 100 for i in range(people)
    ]


@transaction.atomic
def dispatch_cab(cab_id):
    """Fill the cab from its queue and mark it dispatched. All of it, or nothing."""
    cab = Cab.objects.select_for_update().filter(pk=cab_id).first()
    if cab is None:
        raise DispatchError("This cab no longer exists.")
    if cab.status != Cab.Status.OPEN:
        raise DispatchError("This cab has already left.")
    if cab.date < timezone.localdate():
        raise DispatchError("This cab's date has passed.")

    passengers = find_matches([cab], lock=True)[cab.pk]
    if not passengers:
        raise DispatchError("Nobody is waiting for this trip.")

    for ride, share in zip(passengers, split_fare(cab.fare, len(passengers))):
        ride.status = RideRequest.Status.ASSIGNED
        ride.cab = cab
        ride.fare_share = share
    RideRequest.objects.bulk_update(passengers, ["status", "cab", "fare_share"])

    cab.status = Cab.Status.DISPATCHED
    cab.dispatched_at = timezone.now()
    cab.save(update_fields=["status", "dispatched_at"])
    return cab, passengers


def dashboard_numbers():
    """Everything on the dashboard, counted by the database in two queries."""
    today = timezone.localdate()
    is_open = Q(status=Cab.Status.OPEN, date__gte=today)

    numbers = Cab.objects.aggregate(
        dispatched_today=Count(
            "id", filter=Q(status=Cab.Status.DISPATCHED, dispatched_at__date=today)
        ),
        open_cabs=Count("id", filter=is_open),
        free_seats=Sum("seats", filter=is_open, default=0),
    )

    open_cab_for_trip = Cab.objects.filter(
        status=Cab.Status.OPEN,
        destination=OuterRef("destination"),
        date=OuterRef("date"),
        time_slot=OuterRef("time_slot"),
    )
    trips = list(
        RideRequest.objects.filter(
            status=RideRequest.Status.WAITING, date__gte=today
        )
        .values("destination", "destination__name", "date", "time_slot")
        .annotate(waiting=Count("id"), has_open_cab=Exists(open_cab_for_trip))
        .order_by("date", "destination__name", "time_slot")
    )
    for trip in trips:
        trip["time_slot"] = TimeSlot(trip["time_slot"]).label
    return {**numbers, "trips": trips}
