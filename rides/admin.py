
# Register your models here.
from django.contrib import admin, messages

from .models import Cab, Destination, RideRequest, StudentProfile


@admin.register(Destination)
class DestinationAdmin(admin.ModelAdmin):
    list_display = ["name", "served"]
    list_filter = ["served"]
    search_fields = ["name"]
    actions = ["mark_served", "mark_not_served"]

    @admin.action(description="Mark selected destinations as served")
    def mark_served(self, request, queryset):
        updated = queryset.update(served=True)
        self.message_user(request, f"{updated} destination(s) marked as served.")

    @admin.action(description="Stop serving selected destinations")
    def mark_not_served(self, request, queryset):
        updated = queryset.update(served=False)
        self.message_user(request, f"{updated} destination(s) no longer served.")


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "phone", "hostel", "joining_year", "current_year"]
    search_fields = ["user__email", "user__first_name", "user__last_name", "phone"]
    list_filter = ["hostel"]
    list_select_related = ["user"]


class PassengerInline(admin.TabularInline):
    model = RideRequest
    fk_name = "cab"
    fields = ["student", "status", "fare_share", "created_at"]
    readonly_fields = fields
    extra = 0
    can_delete = False
    show_change_link = True


@admin.register(Cab)
class CabAdmin(admin.ModelAdmin):
    list_display = [
        "destination",
        "date",
        "time_slot",
        "seats",
        "fare",
        "driver_name",
        "status",
        "dispatched_at",
    ]
    list_filter = ["status", "destination", "time_slot", "date"]
    search_fields = ["driver_name", "driver_phone", "destination__name"]
    list_select_related = ["destination"]
    date_hierarchy = "date"
    inlines = [PassengerInline]


@admin.register(RideRequest)
class RideRequestAdmin(admin.ModelAdmin):
    list_display = [
        "student",
        "destination",
        "date",
        "time_slot",
        "status",
        "cab",
        "fare_share",
        "created_at",
    ]
    list_filter = ["status", "destination", "time_slot", "date"]
    search_fields = ["student__email", "destination__name"]
    list_select_related = ["student", "destination", "cab", "cab__destination"]
    date_hierarchy = "date"
    readonly_fields = ["created_at"]
    autocomplete_fields = ["student", "cab"]
    actions = ["cancel_waiting_requests"]

    @admin.action(description="Cancel selected waiting requests")
    def cancel_waiting_requests(self, request, queryset):
        waiting = queryset.filter(status=RideRequest.Status.WAITING)
        cancelled = waiting.update(status=RideRequest.Status.CANCELLED)
        skipped = queryset.count() - cancelled
        self.message_user(request, f"Cancelled {cancelled} waiting request(s).")
        if skipped:
            self.message_user(
                request,
                f"Skipped {skipped} request(s) that were not waiting.",
                level=messages.WARNING,
            )