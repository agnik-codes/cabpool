from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

PERMISSIONS = ["dispatch_cab"] + [
    f"{action}_{model}"
    for model in ("cab", "destination")
    for action in ("view", "add", "change", "delete")
]


class Command(BaseCommand):
    help = "Create the Coordinator group with its permissions. Safe to run again."

    def handle(self, *args, **options):
        group, _ = Group.objects.get_or_create(name="Coordinator")
        permissions = Permission.objects.filter(
            content_type__app_label="rides", codename__in=PERMISSIONS
        )
        group.permissions.set(permissions)
        self.stdout.write(
            self.style.SUCCESS(f"Coordinator group has {len(permissions)} permissions.")
        )
