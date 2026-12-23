from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class TimeSlot(models.TextChoices):
    MORNING = "MORNING", "Morning (6 a.m. - 12 p.m.)"
    AFTERNOON = "AFTERNOON", "Afternoon (12 p.m. - 5 p.m.)"
    EVENING = "EVENING", "Evening (5 p.m. - 9 p.m.)"
    NIGHT = "NIGHT", "Night (9 p.m. - 6 a.m.)"


phone_validator = RegexValidator(
    regex=r"^[6-9]\d{9}$",
    message="Phone number must be a 10-digit number starting with 6, 7, 8, or 9.",
)


class Destination(models.Model):
    name = models.CharField(max_length=100, unique=True)
    served = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class StudentProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )
    phone = models.CharField(max_length=10, validators=[phone_validator])
    hostel = models.CharField(max_length=50)
    joining_year = models.PositiveSmallIntegerField(
        null=True, blank=True, editable=False
    )

    def __str__(self):
        return self.user.email

    def save(self, *args, **kwargs):
        self.joining_year = self.joining_year_from_email()
        super().save(*args, **kwargs)

    def joining_year_from_email(self):
        local_part = self.user.email.split("@")[0]
        year_str = local_part[1:5]
        if year_str.isdigit():
            return int(year_str)
        return None

    def current_year(self):
        joined = self.joining_year or self.joining_year_from_email()
        if joined is None:
            return None
        today = timezone.localdate()
        start_year = today.year if today.month >= 8 else today.year - 1
        return start_year - joined + 1


class Cab(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        DISPATCHED = "DISPATCHED", "Dispatched"

    destination = models.ForeignKey(
        Destination, on_delete=models.PROTECT, related_name="cabs"
    )
    date = models.DateField()
    time_slot = models.CharField(max_length=10, choices=TimeSlot.choices)
    seats = models.PositiveIntegerField()
    fare = models.DecimalField(max_digits=10, decimal_places=2)
    driver_name = models.CharField(max_length=100)
    driver_phone = models.CharField(max_length=10, validators=[phone_validator])
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.OPEN
    )
    dispatched_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["date"]
        permissions = [("dispatch_cab", "Can dispatch cabs")]
        constraints = [
            models.CheckConstraint(
                condition=Q(seats__gt=0), name="check_positive_seats"
            ),
            models.CheckConstraint(
                condition=Q(fare__gte=0), name="check_non_negative_fare"
            ),
        ]
        indexes = [
            models.Index(fields=["destination", "date", "time_slot", "status"]),
        ]

    def __str__(self):
        return f"{self.destination} | {self.date} | {self.get_time_slot_display()}"

    def clean(self):
        if self.date and self.date < timezone.localdate():
            raise ValidationError({"date": "Date cannot be in the past."})


class RideRequest(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        ASSIGNED = "ASSIGNED", "Assigned"
        CANCELLED = "CANCELLED", "Cancelled"

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ride_requests",
    )
    destination = models.ForeignKey(
        Destination, on_delete=models.PROTECT, related_name="ride_requests"
    )
    date = models.DateField()
    time_slot = models.CharField(max_length=10, choices=TimeSlot.choices)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.WAITING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    cab = models.ForeignKey(
        Cab,
        on_delete=models.PROTECT,
        related_name="passengers",
        null=True,
        blank=True,
    )
    fare_share = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "destination", "date", "time_slot"],
                condition=Q(status="WAITING"),
                name="one_waiting_request_per_trip",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="ASSIGNED", cab__isnull=False)
                    | (~Q(status="ASSIGNED") & Q(cab__isnull=True))
                ),
                name="cab_set_only_when_assigned",
            ),
        ]
        indexes = [
            models.Index(fields=["destination", "date", "time_slot", "status"]),
        ]

    def __str__(self):
        return f"{self.student.email} -> {self.destination} {self.date} [{self.status}]"

    def clean(self):
        if self.date and self.date < timezone.localdate():
            raise ValidationError({"date": "Date cannot be in the past."})