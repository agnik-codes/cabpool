from django import forms
from django.utils import timezone

from .models import Destination, RideRequest, StudentProfile

DUPLICATE_MESSAGE = "You already have a waiting request for this trip."


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ["phone", "hostel"]


class RideRequestForm(forms.ModelForm):
    """Needs an instance whose student is already set (the views do this)."""

    class Meta:
        model = RideRequest
        fields = ["destination", "date", "time_slot"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["destination"].queryset = Destination.objects.filter(served=True)
        self.fields["date"].widget.attrs["min"] = timezone.localdate().isoformat()

    def clean(self):
        cleaned = super().clean()
        trip = {name: cleaned.get(name) for name in ("destination", "date", "time_slot")}
        if all(trip.values()):
            duplicates = RideRequest.objects.filter(
                student=self.instance.student,
                status=RideRequest.Status.WAITING,
                **trip,
            ).exclude(pk=self.instance.pk)
            if duplicates.exists():
                self.add_error("time_slot", DUPLICATE_MESSAGE)
        return cleaned
