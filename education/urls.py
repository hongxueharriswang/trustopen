from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from . import views, api, serve, services

router = DefaultRouter()
router.register(r"institutions", api.InstitutionViewSet, basename="api-institution")
router.register(r"programs", api.ProgramViewSet, basename="api-program")
router.register(r"courses", api.CourseViewSet, basename="api-course")
router.register(r"modules", api.ModuleViewSet, basename="api-module")
router.register(r"units", api.UnitViewSet, basename="api-unit")
router.register(r"lessons", api.LessonViewSet, basename="api-lesson")
router.register(r"terms", api.TermViewSet, basename="api-term")
router.register(r"offerings", api.ClassOfferingViewSet, basename="api-offering")
router.register(r"enrollments", api.EnrollmentViewSet, basename="api-enrollment")
router.register(r"assessments", api.AssessmentViewSet, basename="api-assessment")
router.register(r"submissions", api.SubmissionViewSet, basename="api-submission")
router.register(r"credentials", api.CredentialViewSet, basename="api-credential")
router.register(r"awards", api.CredentialAwardViewSet, basename="api-award")
router.register(r"services", api.ServiceConfigViewSet, basename="api-service")

app_name = "education"

urlpatterns = [
    # Platform UI
    path("", views.home, name="education-home"),
    path("catalog/", views.catalog, name="education-catalog"),
    path("programs/", views.program_list, name="education-programs"),
    path("programs/<slug:slug>/", views.program_detail, name="education-program"),
    path("courses/<slug:slug>/", views.course_detail, name="education-course"),
    path("courses/<slug:slug>/enroll/", views.enroll, name="education-enroll"),

    # Dashboards
    path("my-learning/", views.learner_dashboard, name="education-learner"),
    path("teaching/", views.professor_dashboard, name="education-professor"),
    path("directing/", views.program_director_dashboard, name="education-director"),
    # Credentials + help
    path("credentials/", views.credentials_list, name="education-credentials"),
    path("help/deploy/", views.deploy_help, name="education-deploy-help"),
    # THE course serving endpoint — everything static goes through here
    path("learn/<slug:slug>/<path:path>", serve.serve, name="education-learn"),
    path("learn/<slug:slug>/", serve.serve, {"path": ""}, name="education-learn-root"),
    # API
    path("api/v1/", include(router.urls)),
    path("api/v1/me/", api.MeView.as_view(), name="education-api-me"),
    path(
        "api/v1/learn/<slug:course_slug>/manifest/",
        api.LearnManifestView.as_view(),
        name="education-api-manifest",
    ),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="education-schema"),
    path(
        "api/v1/docs/",
        SpectacularSwaggerView.as_view(url_name="education-schema"),
        name="education-swagger",
    ),
    # Catalog serving — one entry point, serves everything
    path("catalog/", views.catalog_list, name="education-catalog-list"),
    path(
        "catalog/<slug:catalog_slug>/",
        serve.serve_catalog,
        {"path": "index.html"},
        name="education-catalog-root",
    ),
    path(
        "catalog/<slug:catalog_slug>/<path:path>",
        serve.serve_catalog,
        name="education-catalog",
    ),
    # =========================================================================
    # Injected service APIs — Forum, Dropbox, Assessment, Analytics
    # =========================================================================
    path("api/v1/services/forum/threads/", services.forum_list, name="svc-forum-list"),
    path(
        "api/v1/services/forum/threads/create/",
        services.forum_create_thread,
        name="svc-forum-create",
    ),
    path(
        "api/v1/services/forum/threads/<uuid:thread_id>/",
        services.forum_thread,
        name="svc-forum-thread",
    ),
    path(
        "api/v1/services/forum/threads/<uuid:thread_id>/reply/",
        services.forum_reply,
        name="svc-forum-reply",
    ),
    path(
        "api/v1/services/dropbox/list/", services.dropbox_list, name="svc-dropbox-list"
    ),
    path(
        "api/v1/services/dropbox/submit/",
        services.dropbox_submit,
        name="svc-dropbox-submit",
    ),
    path(
        "api/v1/services/assessment/list/",
        services.assessment_list,
        name="svc-assessment-list",
    ),
    path(
        "api/v1/services/assessment/<uuid:assessment_id>/start/",
        services.assessment_start,
        name="svc-assessment-start",
    ),
    path(
        "api/v1/services/assessment/<uuid:assessment_id>/submit/",
        services.assessment_submit,
        name="svc-assessment-submit",
    ),
    path(
        "api/v1/services/analytics/summary/",
        services.analytics_summary,
        name="svc-analytics-summary",
    ),
    # Collaboration (peer review)
    path("api/v1/services/collab/list/", services.collab_list, name="svc-collab-list"),
    path(
        "api/v1/services/collab/review/<uuid:review_id>/",
        services.collab_review,
        name="svc-collab-review",
    ),
    path(
        "api/v1/services/collab/review/<uuid:review_id>/submit/",
        services.collab_review_submit,
        name="svc-collab-submit",
    ),
    # Virtual classroom
    path(
        "api/v1/services/classroom/list/",
        services.classroom_list,
        name="svc-classroom-list",
    ),
    path(
        "api/v1/services/classroom/<uuid:session_id>/join/",
        services.classroom_join,
        name="svc-classroom-join",
    ),
    # Advising
    path(
        "api/v1/services/advising/list/",
        services.advising_list,
        name="svc-advising-list",
    ),
    path(
        "api/v1/services/advising/message/",
        services.advising_send_message,
        name="svc-advising-message",
    ),
    # Video rooms (ad-hoc WebRTC)
    path("api/v1/services/video/list/", services.video_list, name="svc-video-list"),
    path(
        "api/v1/services/video/create/", services.video_create, name="svc-video-create"
    ),
    path(
        "api/v1/services/video/<uuid:room_id>/join/",
        services.video_join_track,
        name="svc-video-join-track",
    ),
    path(
        "api/v1/services/video/<uuid:room_id>/leave/",
        services.video_leave_track,
        name="svc-video-leave-track",
    ),
    # Full-screen conference page
    path(
        "courses/<slug:slug>/conference/<slug:room_name>/",
        views.video_room_page,
        name="education-conference",
    ),
]

from . import views_authoring, views_program, views_taxonomy

urlpatterns += [
    # ---------------------------------------------------------------------
    # Authoring (professor dashboard)
    # ---------------------------------------------------------------------
    path(
        "authoring/",
        views_authoring.authoring_dashboard,
        name="education-authoring-dashboard",
    ),
    path(
        "authoring/new/",
        views_authoring.authoring_create,
        name="education-authoring-create",
    ),
    path(
        "authoring/<slug:slug>/",
        views_authoring.authoring_edit,
        name="education-authoring-edit",
    ),
    path(
        "authoring/<slug:slug>/update/",
        views_authoring.authoring_update_course,
        name="education-authoring-update",
    ),
    path(
        "authoring/<slug:slug>/modules/add/",
        views_authoring.authoring_add_module,
        name="education-authoring-add-module",
    ),
    path(
        "authoring/<slug:slug>/modules/<uuid:module_id>/update/",
        views_authoring.authoring_update_module,
        name="education-authoring-update-module",
    ),
    path(
        "authoring/<slug:slug>/modules/<uuid:module_id>/units/add/",
        views_authoring.authoring_add_unit,
        name="education-authoring-add-unit",
    ),
    path(
        "authoring/<slug:slug>/units/<uuid:unit_id>/lessons/add/",
        views_authoring.authoring_add_lesson,
        name="education-authoring-add-lesson",
    ),
    path(
        "authoring/<slug:slug>/lessons/<uuid:lesson_id>/update/",
        views_authoring.authoring_update_lesson,
        name="education-authoring-update-lesson",
    ),
    path(
        "authoring/<slug:slug>/deploy/",
        views_authoring.authoring_deploy,
        name="education-authoring-deploy",
    ),
    path(
        "authoring/<slug:slug>/lessons/<uuid:lesson_id>/",
        views_authoring.authoring_lesson_edit,
        name="education-authoring-lesson",
    ),
    path(
        "authoring/<slug:slug>/lessons/<uuid:lesson_id>/save/",
        views_authoring.authoring_lesson_save,
        name="education-authoring-lesson-save",
    ),
    path(
        "authoring/<slug:slug>/lessons/<uuid:lesson_id>/state/",
        views_authoring.authoring_lesson_state,
        name="education-authoring-lesson-state",
    ),
    # ---------------------------------------------------------------------
    # Program development
    # ---------------------------------------------------------------------
    path(
        "programs-dev/",
        views_program.program_dashboard,
        name="education-programs-dashboard",
    ),
    path(
        "programs-dev/new/",
        views_program.program_create,
        name="education-program-create",
    ),
    path(
        "programs-dev/<slug:slug>/",
        views_program.program_edit,
        name="education-program-edit",
    ),
    path(
        "programs-dev/<slug:slug>/update/",
        views_program.program_update,
        name="education-program-update",
    ),
    path(
        "programs-dev/<slug:slug>/outcomes/add/",
        views_program.program_add_outcome,
        name="education-program-add-outcome",
    ),
    path(
        "programs-dev/<slug:slug>/courses/add/",
        views_program.program_add_course,
        name="education-program-add-course",
    ),
    path(
        "programs-dev/<slug:slug>/courses/<uuid:pc_id>/mapping/",
        views_program.program_set_mapping,
        name="education-program-set-mapping",
    ),
    path(
        "programs-dev/<slug:slug>/deploy/",
        views_program.program_deploy,
        name="education-program-deploy",
    ),
    # ---------------------------------------------------------------------
    # Taxonomy CRUD (for dashboards)
    # ---------------------------------------------------------------------
    path(
        "taxonomy/edit/",
        views_taxonomy.taxonomy_editor,
        name="education-taxonomy-editor",
    ),
    path(
        "taxonomy/edit/save/",
        views_taxonomy.taxonomy_save,
        name="education-taxonomy-save",
    ),
    path(
        "taxonomy/edit/apply/",
        views_taxonomy.taxonomy_apply,
        name="education-taxonomy-apply",
    ),
]
