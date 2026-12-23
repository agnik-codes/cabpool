from django.urls import path

from . import views

urlpatterns = [
    path("", views.trip_board, name="home"),
    path("profile/", views.profile, name="profile"),
    path("requests/", views.my_requests, name="my_requests"),
    path("requests/new/", views.new_request, name="new_request"),
    path("requests/<int:pk>/edit/", views.edit_request, name="edit_request"),
    path("requests/<int:pk>/cancel/", views.cancel_request, name="cancel_request"),
    path("requests/<int:pk>/cab/", views.my_cab, name="my_cab"),
]
