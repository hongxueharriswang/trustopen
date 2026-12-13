from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from . import api, views

router = DefaultRouter()
router.register(r"sessions", api.ChatSessionViewSet, basename="api-session")
router.register(r"entries", api.ChatEntryViewSet, basename="entry")
router.register(r"categories", api.CategoryViewSet, basename="category")

app_name = "chat"

urlpatterns = [
    path("", views.home, name="chat-home"),
    path("sessions/new/", views.create_session, name="session-create"),
    path("sessions/<uuid:pk>/", views.session_detail, name="session-detail"),
    path("api/v1/", include(router.urls)),
    path("api/v1/models/", api.ModelListView.as_view(), name="model-list"),
    path("api/v1/health/", api.HealthView.as_view(), name="health"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/v1/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger",
    ),
    path(
        "api/v1/attachments/upload/",
        api.AttachmentUploadView.as_view(),
        name="attachment-upload",
    ),
    path(
        "api/v1/attachments/<uuid:pk>/",
        api.AttachmentDetailView.as_view(),
        name="attachment-detail",
    ),
]
