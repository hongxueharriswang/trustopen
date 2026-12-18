from django.contrib import admin

from .models import (
    AdvisingMessage,
    AdvisingRelationship,
    AdvisingSession,
    AIContribution,
    Assessment,
    AuditLog,
    Catalog,
    CatalogAsset,
    CatalogNode,
    ClassOffering,
    Course,
    CourseAsset,
    CourseDeployment,
    CourseOutcome,
    Credential,
    CredentialAward,
    CredentialRequirement,
    Enrollment,
    Institution,
    Module,
    PeerReview,
    PeerReviewConfig,
    Program,
    ProgramOutcome,
    ReputationEvent,
    Rubric,
    RubricCriterion,
    ServiceConfig,
    SessionAttendance,
    Submission,
    Term,
    Lesson,
    Unit,
    VirtualSession,
)

from education.models import Lesson, DraftLesson

from django.contrib import admin
from .models import Lesson, DraftLesson, Topic


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = (
        "unit",
        "number",
        "title",
        "is_published",
        "is_ai_assisted",
        "version",
    )
    list_filter = ("is_published", "is_ai_assisted", "unit__module__course")
    search_fields = ("title", "body_md")
    readonly_fields = ("id", "content_html", "created_at", "updated_at", "version")
    fieldsets = (
        (None, {"fields": ("unit", "number", "title", "description")}),
        (
            "Content",
            {
                "fields": (
                    "body_md",
                    "content_html",
                    "learning_objectives",
                    "readings",
                    "activities",
                )
            },
        ),
        (
            "Publishing",
            {"fields": ("asset_path", "estimated_minutes", "is_published", "version")},
        ),
        (
            "Provenance",
            {"fields": ("last_edited_by", "is_ai_assisted", "ai_disclosure")},
        ),
    )


@admin.register(DraftLesson)
class DraftLessonAdmin(admin.ModelAdmin):
    list_display = (
        "unit",
        "number",
        "title",
        "state",
        "version",
        "last_edited_by",
        "updated_at",
    )
    list_filter = ("state", "is_ai_assisted", "unit__module__course")
    search_fields = ("title", "body_md")
    readonly_fields = ("id", "created_at", "updated_at", "version")
    fieldsets = (
        (None, {"fields": ("unit", "number", "title", "description")}),
        (
            "Content",
            {"fields": ("body_md", "learning_objectives", "readings", "activities")},
        ),
        (
            "Workflow",
            {"fields": ("state", "author_notes", "version", "estimated_minutes")},
        ),
        (
            "Provenance",
            {"fields": ("last_edited_by", "is_ai_assisted", "ai_disclosure")},
        ),
    )


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(PeerReviewConfig)
class PeerReviewConfigAdmin(admin.ModelAdmin):
    list_display = ("assessment", "reviewers_per_submission", "anonymize_authors")
    filter_horizontal = ()


@admin.register(PeerReview)
class PeerReviewAdmin(admin.ModelAdmin):
    list_display = ("submission", "reviewer", "status", "submitted_at")
    list_filter = ("status",)
    search_fields = ("reviewer__username", "submission__assessment__code")


@admin.register(VirtualSession)
class VirtualSessionAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "host", "starts_at", "status")
    list_filter = ("status", "kind")
    search_fields = ("title",)
    readonly_fields = ("room_name",)


@admin.register(SessionAttendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("session", "user", "joined_at")


@admin.register(AdvisingRelationship)
class AdvisingRelAdmin(admin.ModelAdmin):
    list_display = ("advisor", "advisee", "course", "active")
    list_filter = ("active",)


@admin.register(AdvisingSession)
class AdvisingSessionAdmin(admin.ModelAdmin):
    list_display = ("title", "relationship", "scheduled_for", "status")
    list_filter = ("status",)


@admin.register(AdvisingMessage)
class AdvisingMessageAdmin(admin.ModelAdmin):
    list_display = ("relationship", "author", "created_at")
    search_fields = ("body",)


@admin.register(CatalogNode)
class CatalogNodeAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "catalog", "depth", "parent")
    list_filter = ("catalog", "depth")
    search_fields = ("name", "slug", "path")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Catalog)
class CatalogAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "institution", "is_published", "deployed_at")
    list_filter = ("is_published",)
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)


@admin.register(CatalogAsset)
class CatalogAssetAdmin(admin.ModelAdmin):
    list_display = ("catalog", "path", "role", "course_path", "size_bytes")
    list_filter = ("role",)
    search_fields = ("path", "course_path")


@admin.register(Institution)
class InstAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "parent", "city", "country")
    list_filter = ("kind",)
    search_fields = ("name",)


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "institution", "director", "is_published")
    list_filter = ("kind", "is_published")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "title",
        "professor",
        "is_deployed",
        "is_published",
        "asset_count",
    )
    list_filter = ("is_deployed", "is_published", "difficulty")
    search_fields = ("code", "title")


@admin.register(ServiceConfig)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("scope_type", "service", "enabled")
    list_filter = ("scope_type", "service", "enabled")


@admin.register(CourseAsset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ("course", "path", "content_type", "size_bytes")
    search_fields = ("path",)


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("user", "offering", "status", "enrolled_at")
    list_filter = ("status",)


@admin.register(CredentialAward)
class AwardAdmin(admin.ModelAdmin):
    list_display = ("user", "credential", "awarded_at", "verified")
    list_filter = ("verified",)


admin.site.register(
    [
        ProgramOutcome,
        CourseOutcome,
        Module,
        Unit,
        Term,
        ClassOffering,
        Assessment,
        Rubric,
        RubricCriterion,
        Submission,
        Credential,
        CredentialRequirement,
        CourseDeployment,
        AIContribution,
        ReputationEvent,
        AuditLog,
    ]
)
