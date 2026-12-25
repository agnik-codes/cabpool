from django.urls import path
from django.views.generic import TemplateView

from . import panel, views

urlpatterns = [
    path("", views.trip_board, name="home"),
    path("profile/", views.profile, name="profile"),
    path("requests/", views.my_requests, name="my_requests"),
    path("requests/new/", views.new_request, name="new_request"),
    path("requests/<int:pk>/edit/", views.edit_request, name="edit_request"),
    path("requests/<int:pk>/cancel/", views.cancel_request, name="cancel_request"),
    path("requests/<int:pk>/cab/", views.my_cab, name="my_cab"),
    path(
        "privacy/",
        TemplateView.as_view(template_name="rides/privacy.html"),
        name="privacy",
    ),
    # Coordinator panel
    path("panel/", panel.dashboard, name="dashboard"),
    path("panel/matches/", panel.matches, name="matches"),
    path("panel/cabs/", panel.cab_list, name="cab_list"),
    path("panel/cabs/new/", panel.cab_add, name="cab_add"),
    path("panel/cabs/<int:pk>/edit/", panel.cab_edit, name="cab_edit"),
    path("panel/cabs/<int:pk>/delete/", panel.cab_delete, name="cab_delete"),
    path("panel/cabs/<int:pk>/dispatch/", panel.cab_dispatch, name="cab_dispatch"),
    path("panel/destinations/", panel.destination_list, name="destination_list"),
    path("panel/destinations/new/", panel.destination_add, name="destination_add"),
    path(
        "panel/destinations/<int:pk>/edit/",
        panel.destination_edit,
        name="destination_edit",
    ),
    path(
        "panel/destinations/<int:pk>/delete/",
        panel.destination_delete,
        name="destination_delete",
    ),
]
