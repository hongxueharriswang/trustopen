from rest_framework import serializers
from .models import (
    Institution,
    Program,
    ProgramOutcome,
    Course,
    CourseOutcome,
    Module,
    Unit,
    Lesson,
    Term,
    ClassOffering,
    Enrollment,
    Assessment,
    Rubric,
    RubricCriterion,
    Submission,
    Credential,
    CredentialAward,
    ServiceConfig,
    CourseAsset,
    CourseDeployment,
    ReputationEvent,
    AIContribution,
)


class InstitutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Institution
        fields = [
            "id",
            "slug",
            "name",
            "kind",
            "parent",
            "description",
            "city",
            "country",
            "website",
        ]
        read_only_fields = ["slug"]


class ProgramSerializer(serializers.ModelSerializer):
    director_name = serializers.CharField(
        source="director.display_name", read_only=True, default=""
    )
    institution_name = serializers.CharField(
        source="institution.name", read_only=True, default=""
    )

    class Meta:
        model = Program
        fields = [
            "id",
            "slug",
            "code",
            "name",
            "kind",
            "description",
            "mission",
            "admission_requirements",
            "graduation_requirements",
            "total_credits",
            "estimated_months",
            "is_published",
            "is_archived",
            "institution",
            "institution_name",
            "director",
            "director_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["slug", "created_at", "updated_at"]


class ProgramOutcomeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgramOutcome
        fields = "__all__"


class CourseSerializer(serializers.ModelSerializer):
    professor_name = serializers.CharField(
        source="professor.display_name", read_only=True, default=""
    )

    class Meta:
        model = Course
        fields = [
            "id",
            "slug",
            "code",
            "title",
            "tagline",
            "description",
            "discipline",
            "subject",
            "prerequisites",
            "learning_outcomes",
            "difficulty",
            "estimated_hours",
            "cover_emoji",
            "tags",
            "is_deployed",
            "deployed_at",
            "entry_point",
            "asset_count",
            "is_published",
            "is_oer",
            "license",
            "professor",
            "professor_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "slug",
            "is_deployed",
            "deployed_at",
            "asset_count",
            "created_at",
            "updated_at",
        ]


class ModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Module
        fields = "__all__"


class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = "__all__"


class LessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = "__all__"


class TermSerializer(serializers.ModelSerializer):
    class Meta:
        model = Term
        fields = "__all__"


class ClassOfferingSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    instructor_name = serializers.CharField(
        source="instructor.display_name", read_only=True, default=""
    )
    term_code = serializers.CharField(source="term.code", read_only=True)

    class Meta:
        model = ClassOffering
        fields = "__all__"


class EnrollmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Enrollment
        fields = "__all__"
        read_only_fields = ["user", "enrolled_at"]


class AssessmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Assessment
        fields = "__all__"


class SubmissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Submission
        fields = "__all__"
        read_only_fields = [
            "user",
            "submitted_at",
            "grade",
            "graded_at",
            "graded_by",
            "feedback",
            "rubric_scores",
        ]


class CredentialSerializer(serializers.ModelSerializer):
    class Meta:
        model = Credential
        fields = "__all__"


class CredentialAwardSerializer(serializers.ModelSerializer):
    credential_name = serializers.CharField(source="credential.name", read_only=True)

    class Meta:
        model = CredentialAward
        fields = "__all__"


class ServiceConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceConfig
        fields = "__all__"


class ReputationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReputationEvent
        fields = ["id", "delta", "domain", "reason", "created_at"]


class AIContributionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIContribution
        fields = "__all__"
        read_only_fields = "__all__"
