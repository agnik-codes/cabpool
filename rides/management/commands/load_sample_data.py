import csv

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import BaseCommand

from rides.models import Destination, RideRequest, StudentProfile

DATA = settings.BASE_DIR / "data"


class Command(BaseCommand):
    help = "Load sample cabs, students and ride requests. Safe to run again."

    def handle(self, *args, **options):
        call_command("load_cabs", str(DATA / "cabs.csv"), stdout=self.stdout, stderr=self.stderr)

        created = 0
        with open(DATA / "requests.csv", newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                student = self.get_student(row)
                destination, _ = Destination.objects.get_or_create(
                    name=row["destination"]
                )
                # Any status counts, so a dispatched student isn't queued again.
                _, is_new = RideRequest.objects.get_or_create(
                    student=student,
                    destination=destination,
                    date=row["date"],
                    time_slot=row["time_slot"],
                )
                created += is_new
        self.stdout.write(self.style.SUCCESS(f"Created {created} sample request(s)."))

    def get_student(self, row):
        student, is_new = User.objects.get_or_create(
            username=row["email"],
            defaults={
                "email": row["email"],
                "first_name": row["first_name"],
                "last_name": row["last_name"],
            },
        )
        if is_new:
            student.set_unusable_password()
            student.save()
            StudentProfile.objects.create(
                user=student, phone=row["phone"], hostel=row["hostel"]
            )
        return student
