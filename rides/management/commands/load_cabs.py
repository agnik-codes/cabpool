import csv
from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from rides.models import Cab, Destination, TimeSlot


class Command(BaseCommand):
    help = "Load cabs from a CSV file. Skips invalid rows and cabs that already exist."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", help="Path to the cabs CSV file")

    def handle(self, *args, **options):
        path = options["csv_path"]
        created = duplicates = invalid = 0

        try:
            f = open(path, newline="", encoding="utf-8")
        except FileNotFoundError:
            raise CommandError(f"File not found: {path}")

        with f:
            reader = csv.DictReader(f)
            for row_num, row in enumerate(reader, start=2):
                try:
                    trip_date = date.fromisoformat(row["date"].strip())
                    seats = int(row["seats"])
                    fare = Decimal(row["fare"].strip())
                    slot = row["time_slot"].strip().upper()
                    name = row["destination"].strip()

                    if slot not in TimeSlot.values:
                        raise ValueError(f"unknown time slot '{slot}'")
                    if not name:
                        raise ValueError("destination is empty")

                    if Cab.objects.filter(
                        destination__name=name,
                        date=trip_date,
                        time_slot=slot,
                        driver_phone=row["driver_phone"].strip(),
                    ).exists():
                        duplicates += 1
                        continue

                    destination, _ = Destination.objects.get_or_create(name=name)
                    cab = Cab(
                        destination=destination,
                        date=trip_date,
                        time_slot=slot,
                        seats=seats,
                        fare=fare,
                        driver_name=row["driver_name"].strip(),
                        driver_phone=row["driver_phone"].strip(),
                    )
                    cab.full_clean()
                    cab.save()
                    created += 1

                except (ValueError, InvalidOperation, ValidationError, KeyError) as e:
                    invalid += 1
                    self.stderr.write(f"Row {row_num} skipped: {e}")

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Created {created}, skipped {duplicates} duplicate(s), "
                f"{invalid} invalid row(s)."
            )
        )