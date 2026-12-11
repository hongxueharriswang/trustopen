from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="root-home"),
    path("profile/", views.profile, name="root-profile"),
    path("roles/", views.roles, name="root-roles"),
    path("roles/request/", views.request_role, name="root-request-role"),
    path("zones/", views.zones_view, name="root-zones"),
    path("zones/home/", views.set_home_zone, name="root-set-home-zone"),
    path("approvals/", views.approvals, name="root-approvals"),
    path("approvals/<uuid:role_id>/<str:action>/",
         views.role_action, name="root-role-action"),
]