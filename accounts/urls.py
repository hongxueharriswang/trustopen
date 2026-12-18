from django.urls import path

from root.views import profile

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.TrustLoginView.as_view(), name="login"),
    path("logout/", views.TrustLogoutView.as_view(), name="logout"),
    path("register/", views.RegisterView.as_view(), name="register"),
    path(
        "password-reset/", views.TrustPasswordResetView.as_view(), name="password_reset"
    ),
    path(
        "password-reset/done/",
        views.TrustPasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path(
        "password-reset/<uidb64>/<token>/",
        views.TrustPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        views.TrustPasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
    path("profile/", profile, name="profile"),
    # Roles
    path("roles/", views.my_roles, name="my-roles"),
    path("roles/request/", views.request_role, name="request-role"),
    path("roles/approvals/", views.role_approvals, name="role-approvals"),
    path(
        "roles/approvals/<uuid:role_id>/<str:action>/",
        views.role_action,
        name="role-action",
    ),
]
