from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from . import views, api

router = DefaultRouter()
router.register(r"journals",       api.JournalViewSet,       basename="api-journal")
router.register(r"conferences",    api.ConferenceViewSet,    basename="api-conference")
router.register(r"publications",   api.PublicationViewSet,   basename="api-publication")
router.register(r"reviews",        api.ReviewAssignmentViewSet, basename="api-review")
router.register(r"review-reports", api.ReviewReportViewSet,  basename="api-review-report")
router.register(r"decisions",      api.DecisionViewSet,      basename="api-decision")
router.register(r"citations",      api.CitationViewSet,      basename="api-citation")
router.register(r"impact",         api.ImpactViewSet,        basename="api-impact")
router.register(r"trust",          api.TrustIndicatorViewSet,basename="api-trust")
router.register(r"ai-history",     api.AIContributionViewSet,basename="api-ai-history")

app_name = "press"

urlpatterns = [
    path("", views.home, name="press-home"),
    path("analytics/", views.analytics, name="press-analytics"),
    path("impact/", views.impact_dashboard, name="press-impact"),

    # Per-kind listings
    path("journals/", views.journal_list, name="press-journal-list"),
    path("journals/<slug:slug>/", views.journal_detail, name="press-journal-detail"),
    path("conferences/", views.conference_list, name="press-conference-list"),
    path("conferences/<slug:slug>/<int:year>/", views.conference_detail, name="press-conference-detail"),

    path("news/", views.app_view, {"kind_slug": "news"}, name="press-news"),
    path("books/", views.app_view, {"kind_slug": "books"}, name="press-books"),
    path("magazines/", views.app_view, {"kind_slug": "magazines"}, name="press-magazines"),
    path("dissemination/", views.app_view, {"kind_slug": "research"}, name="press-dissem"),
    path("education/", views.app_view, {"kind_slug": "education"}, name="press-education"),
    path("creative/", views.app_view, {"kind_slug": "creative"}, name="press-creative"),
    path("community/", views.app_view, {"kind_slug": "community"}, name="press-community"),

    # Publication detail (shared across kinds)
    path("p/<slug:slug>/", views.publication_detail, name="press-publication-detail"),
    path("p/<slug:slug>/edit/", views.publication_edit, name="press-publication-edit"),
    path("publish/<slug:kind_slug>/new/", views.publication_create, name="press-publication-create"),

    # Review & editorial
    path("my-reviews/", views.my_reviews, name="press-my-reviews"),
    path("my-reviews/<uuid:assignment_id>/", views.review_workspace, name="press-review-workspace"),
    path("editorial/", views.editorial_queue, name="press-editorial"),

    # AI
    path("ai/", views.ai_workbench, name="press-ai-workbench"),

    # API
    path("api/v1/", include(router.urls)),
    path("api/v1/me/", api.MeView.as_view(), name="press-api-me"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="press-schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="press-schema"), name="press-swagger"),
]
