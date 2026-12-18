from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from . import views, api

router = DefaultRouter()
router.register(r"institutions", api.InstitutionViewSet, basename="api-institution")
router.register(r"disciplines",  api.DisciplineViewSet,  basename="api-discipline")
router.register(r"researchers",  api.ResearcherProfileViewSet, basename="api-researcher")
router.register(r"opportunities", api.OpportunityViewSet, basename="api-opportunity")
router.register(r"funding-calls", api.FundingCallViewSet, basename="api-funding")
router.register(r"proposals",    api.ProposalViewSet,     basename="api-proposal")
router.register(r"projects",     api.ProjectViewSet,      basename="api-project")
router.register(r"milestones",   api.MilestoneViewSet,    basename="api-milestone")
router.register(r"deliverables", api.DeliverableViewSet,  basename="api-deliverable")
router.register(r"literature",   api.LiteratureViewSet,   basename="api-literature")
router.register(r"datasets",     api.DatasetViewSet,      basename="api-dataset")
router.register(r"publications", api.PublicationViewSet,  basename="api-publication")
router.register(r"reviews",      api.ReviewViewSet,       basename="api-review")
router.register(r"impact",       api.ImpactViewSet,       basename="api-impact")


app_name = "research"

urlpatterns = [
    path("", views.home, name="research-home"),
    path("analytics/", views.analytics, name="research-analytics"),

    path("opportunities/", views.opportunity_list, name="research-opportunity-list"),
    path("opportunities/new/", views.opportunity_create, name="research-opportunity-create"),
    path("opportunities/<uuid:pk>/", views.opportunity_detail, name="research-opportunity-detail"),

    path("literature/", views.literature_list, name="research-literature-list"),
    path("literature/new/", views.literature_create, name="research-literature-create"),
    path("literature/<uuid:pk>/", views.literature_detail, name="research-literature-detail"),

    path("funding/", views.funding_list, name="research-funding-list"),
    path("funding/<uuid:pk>/", views.funding_detail, name="research-funding-detail"),

    path("team/", views.team_list, name="research-team-list"),
    path("team/<str:username>/", views.researcher_detail, name="research-researcher-detail"),
    path("team/profile/edit/", views.profile_edit, name="research-profile-edit"),

    path("proposals/", views.proposal_list, name="research-proposal-list"),
    path("proposals/new/", views.proposal_create, name="research-proposal-create"),
    path("proposals/<uuid:pk>/", views.proposal_detail, name="research-proposal-detail"),

    path("projects/", views.project_list, name="research-project-list"),
    path("projects/new/", views.project_create, name="research-project-create"),
    path("projects/<uuid:pk>/", views.project_detail, name="research-project-detail"),

    path("data/", views.dataset_list, name="research-dataset-list"),
    path("data/new/", views.dataset_create, name="research-dataset-create"),
    path("data/<uuid:pk>/", views.dataset_detail, name="research-dataset-detail"),

    path("ai/", views.ai_workbench, name="research-ai-workbench"),

    path("integrity/", views.integrity_list, name="research-integrity-list"),
    path("integrity/new/", views.integrity_create, name="research-integrity-create"),

    path("publications/", views.publication_list, name="research-publication-list"),
    path("publications/new/", views.publication_create, name="research-publication-create"),
    path("publications/<uuid:pk>/", views.publication_detail, name="research-publication-detail"),

    path("review/", views.review_list, name="research-review-list"),
    path("review/new/", views.review_create, name="research-review-create"),
    path("review/<uuid:pk>/", views.review_detail, name="research-review-detail"),

    path("impact/", views.impact_list, name="research-impact-list"),

    path("portals/funding/", views.funding_portal, name="research-funding-portal"),
    path("portals/admin/", views.admin_portal, name="research-admin-portal"),

    path("api/v1/", include(router.urls)),
    path("api/v1/me/", api.MeView.as_view(), name="research-api-me"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="research-schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="research-schema"), name="research-swagger"),
]
