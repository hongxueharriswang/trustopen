from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from . import views, api

router = DefaultRouter()
router.register(r"cohorts",       api.CohortViewSet,       basename="api-cohort")
router.register(r"memberships",   api.MembershipViewSet,   basename="api-membership")
router.register(r"channels",      api.ChannelViewSet,      basename="api-channel")
router.register(r"messages",      api.MessageViewSet,      basename="api-message")
router.register(r"events",        api.EventViewSet,        basename="api-event")
router.register(r"polls",         api.PollViewSet,         basename="api-poll")
router.register(r"poll-votes",    api.PollVoteViewSet,     basename="api-poll-vote")
router.register(r"projects",      api.ProjectViewSet,      basename="api-project")
router.register(r"tasks",         api.TaskViewSet,         basename="api-task")
router.register(r"documents",     api.DocumentViewSet,     basename="api-document")
router.register(r"announcements", api.AnnouncementViewSet, basename="api-announcement")

app_name = "cohort"

urlpatterns = [
    path("", views.home, name="cohort-home"),
    path("explore/", views.explore, name="cohort-explore"),
    path("my-cohorts/", views.my_cohorts, name="cohort-my-cohorts"),
    path("new/", views.cohort_create, name="cohort-create"),
    path("ai/", views.ai_workbench, name="cohort-ai"),

    path("c/<slug:slug>/", views.cohort_detail, name="cohort-detail"),
    path("c/<slug:slug>/join/", views.cohort_join, name="cohort-join"),
    path("c/<slug:slug>/members/", views.members, name="cohort-members"),
    path("c/<slug:slug>/channels/<uuid:pk>/", views.channel_detail,
         name="cohort-channel"),
    path("c/<slug:slug>/events/", views.events, name="cohort-events"),
    path("c/<slug:slug>/events/new/", views.event_create, name="cohort-event-create"),
    path("c/<slug:slug>/polls/", views.polls, name="cohort-polls"),
    path("c/<slug:slug>/polls/new/", views.poll_create, name="cohort-poll-create"),
    path("c/<slug:slug>/polls/<uuid:pk>/vote/", views.poll_vote,
         name="cohort-poll-vote"),
    path("c/<slug:slug>/projects/", views.projects, name="cohort-projects"),
    path("c/<slug:slug>/projects/new/", views.project_create,
         name="cohort-project-create"),
    path("c/<slug:slug>/projects/<uuid:pk>/", views.project_detail,
         name="cohort-project-detail"),
    path("c/<slug:slug>/projects/<uuid:pk>/tasks/new/", views.task_create,
         name="cohort-task-create"),
    path("c/<slug:slug>/documents/", views.documents, name="cohort-documents"),
    path("c/<slug:slug>/documents/new/", views.document_create,
         name="cohort-document-create"),
    path("c/<slug:slug>/documents/<uuid:pk>/", views.document_detail,
         name="cohort-document-detail"),

    path("api/v1/", include(router.urls)),
    path("api/v1/me/", api.MeView.as_view(), name="cohort-api-me"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="cohort-schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="cohort-schema"), name="cohort-swagger"),
]
