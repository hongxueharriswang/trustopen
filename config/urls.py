from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("root.urls")),
    path("education/", include("education.urls")),   # if consolidating
    path("health/", include("health.urls")),
    path("research/", include("research.urls")),
    path("press/", include("press.urls")),
    path("wisdom/", include("wisdom.urls")),
    path("society/", include("society.urls")),
    path("cohort/", include("cohort.urls")),
    path("chat/", include("chat.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)