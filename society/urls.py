from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from . import views, api

router = DefaultRouter()
router.register(r"organizations", api.OrganizationViewSet, basename="api-org")
router.register(r"proposals",     api.ProposalViewSet,     basename="api-proposal")
router.register(r"arguments",     api.ArgumentViewSet,     basename="api-argument")
router.register(r"deliberations", api.DeliberationViewSet, basename="api-deliberation")
router.register(r"evidence",      api.EvidenceViewSet,     basename="api-evidence")
router.register(r"endorsements",  api.EndorsementViewSet,  basename="api-endorse")
router.register(r"amendments",    api.AmendmentViewSet,    basename="api-amendment")
router.register(r"ballots",       api.BallotViewSet,       basename="api-ballot")
router.register(r"ballot-votes",  api.BallotVoteViewSet,   basename="api-ballot-vote")
router.register(r"disputes",      api.DisputeViewSet,      basename="api-dispute")
router.register(r"mediations",    api.MediationViewSet,    basename="api-mediation")
router.register(r"oversight",     api.OversightViewSet,    basename="api-oversight")

app_name = "society"

urlpatterns = [
    path("", views.home, name="society-home"),
    path("analytics/", views.analytics, name="society-analytics"),
    path("organizations/<slug:slug>/", views.organization_detail, name="society-org-detail"),
    path("proposals/<uuid:pk>/", views.proposal_detail, name="society-proposal-detail"),
    path("<slug:kind_slug>/", views.app_view, name="society-app"),
    path("<slug:kind_slug>/new/", views.proposal_create, name="society-proposal-create"),
    path("justice/new/", views.dispute_create, name="society-dispute-create"),
    path("justice/<uuid:pk>/", views.dispute_detail, name="society-dispute-detail"),
    path("oversight/new/", views.oversight_create, name="society-oversight-create"),

    path("api/v1/", include(router.urls)),
    path("api/v1/me/", api.MeView.as_view(), name="society-api-me"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="society-schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="society-schema"), name="society-swagger"),
]
