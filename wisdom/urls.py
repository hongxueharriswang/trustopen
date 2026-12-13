from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from . import api, views

router = DefaultRouter()
router.register(r"subjects",      api.SubjectViewSet,      basename="api-subject")
router.register(r"contributions", api.ContributionViewSet, basename="api-contribution")
router.register(r"votes",         api.VoteViewSet,         basename="api-vote")
router.register(r"verdicts",      api.VerdictViewSet,      basename="api-verdict")
router.register(r"ratings",       api.RatingViewSet,       basename="api-rating")
router.register(r"comments",      api.CommentViewSet,      basename="api-comment")
router.register(r"criteria",      api.CriterionViewSet,    basename="api-criterion")

app_name = "wisdom"

urlpatterns = [
    path("", views.home, name="wisdom-home"),
    path("<slug:kind_slug>/", views.subject_list, name="wisdom-subject-list"),
    path("<slug:kind_slug>/new/", views.subject_create, name="wisdom-subject-create"),
    path("<slug:kind_slug>/<uuid:pk>/", views.subject_detail, name="wisdom-subject-detail"),

    path("api/v1/", include(router.urls)),
    path("api/v1/me/",      api.MeView.as_view(),     name="wisdom-api-me"),
    path("api/v1/reports/", api.ReportView.as_view(), name="wisdom-api-report"),
    path("api/v1/schema/",  SpectacularAPIView.as_view(), name="wisdom-schema"),
    path("api/v1/docs/",    SpectacularSwaggerView.as_view(url_name="wisdom-schema"), name="wisdom-swagger"),
]
