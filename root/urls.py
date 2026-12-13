from django.urls import path

from . import views

app_name = "root"

urlpatterns = [
    path("", views.home, name="home"),
    path("profile/", views.profile, name="profile"),
    path("roles/", views.roles, name="roles"),
    path("roles/request/", views.request_role, name="request-role"),
    path("zones/", views.zones_view, name="zones"),
    path("zones/home/", views.set_home_zone, name="set-home-zone"),
    path("approvals/", views.approvals, name="approvals"),
    path("approvals/<uuid:role_id>/<str:action>/",
         views.role_action, name="role-action"),
]