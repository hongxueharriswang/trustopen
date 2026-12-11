from django.db.models import Q
from rest_framework import viewsets, views, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import (
    Institution,
    Program,
    Course,
    Module,
    Unit,
    Lesson,
    Term,
    ClassOffering,
    Enrollment,
    Assessment,
    Submission,
    Credential,
    CredentialAward,
    ServiceConfig,
    ServiceKind,
    ServiceScope,
)
from .reputation import total
from .injection import effective_services
from .serializers import (
    InstitutionSerializer,
    ProgramSerializer,
    CourseSerializer,
    ModuleSerializer,
    UnitSerializer,
    LessonSerializer,
    TermSerializer,
    ClassOfferingSerializer,
    EnrollmentSerializer,
    AssessmentSerializer,
    SubmissionSerializer,
    CredentialSerializer,
    CredentialAwardSerializer,
    ServiceConfigSerializer,
    ReputationSerializer,
    AIContributionSerializer,
)


class InstitutionViewSet(viewsets.ModelViewSet):
    serializer_class = InstitutionSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = Institution.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        if k := self.request.query_params.get("kind"):
            qs = qs.filter(kind=k)
        return qs


class ProgramViewSet(viewsets.ModelViewSet):
    serializer_class = ProgramSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = Program.objects.select_related("institution", "director")
        if self.action == "list":
            qs = qs.filter(is_published=True, is_archived=False)
        if k := self.request.query_params.get("kind"):
            qs = qs.filter(kind=k)
        return qs


class CourseViewSet(viewsets.ModelViewSet):
    serializer_class = CourseSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = Course.objects.select_related("professor", "program")
        if self.action == "list":
            qs = qs.filter(is_published=True)
        if d := self.request.query_params.get("discipline"):
            qs = qs.filter(discipline__icontains=d)
        if p := self.request.query_params.get("program"):
            qs = qs.filter(program_id=p)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(
                Q(title__icontains=q)
                | Q(description__icontains=q)
                | Q(code__icontains=q)
            )
        return qs


class ModuleViewSet(viewsets.ModelViewSet):
    serializer_class = ModuleSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = Module.objects.all()
        if c := self.request.query_params.get("course"):
            qs = qs.filter(course_id=c)
        return qs


class UnitViewSet(viewsets.ModelViewSet):
    serializer_class = UnitSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = Unit.objects.all()
        if m := self.request.query_params.get("module"):
            qs = qs.filter(module_id=m)
        return qs


class LessonViewSet(viewsets.ModelViewSet):
    serializer_class = LessonSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = Lesson.objects.all()
        if u := self.request.query_params.get("unit"):
            qs = qs.filter(unit_id=u)
        return qs


class TermViewSet(viewsets.ModelViewSet):
    serializer_class = TermSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = Term.objects.all()


class ClassOfferingViewSet(viewsets.ModelViewSet):
    serializer_class = ClassOfferingSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = ClassOffering.objects.select_related("course", "term", "instructor")
        if c := self.request.query_params.get("course"):
            qs = qs.filter(course_id=c)
        return qs


class EnrollmentViewSet(viewsets.ModelViewSet):
    serializer_class = EnrollmentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Enrollment.objects.filter(user=self.request.user)

    @action(detail=False, methods=["post"])
    def enroll(self, request):
        cid = request.data.get("course")
        course = Course.objects.filter(id=cid).first()
        if not course:
            return Response({"error": "course not found"}, status=404)
        offering = course.offerings.filter(enrollment_open=True).first()
        if not offering:
            return Response({"error": "no open offering"}, status=400)
        e, created = Enrollment.objects.get_or_create(
            offering=offering,
            user=request.user,
        )
        return Response(EnrollmentSerializer(e).data, status=201 if created else 200)


class AssessmentViewSet(viewsets.ModelViewSet):
    serializer_class = AssessmentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = Assessment.objects.all()
        if c := self.request.query_params.get("course"):
            qs = qs.filter(course_id=c)
        return qs


class SubmissionViewSet(viewsets.ModelViewSet):
    serializer_class = SubmissionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Submission.objects.filter(user=self.request.user)


class CredentialViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CredentialSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = Credential.objects.all()


class CredentialAwardViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CredentialAwardSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return CredentialAward.objects.filter(user=self.request.user)


class ServiceConfigViewSet(viewsets.ModelViewSet):
    serializer_class = ServiceConfigSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = ServiceConfig.objects.all()
        if st := self.request.query_params.get("scope_type"):
            qs = qs.filter(scope_type=st)
        if sid := self.request.query_params.get("scope_id"):
            qs = qs.filter(scope_id=sid)
        return qs


class LearnManifestView(views.APIView):
    """Return the effective service manifest for a course page."""

    permission_classes = []
    authentication_classes = []

    def get(self, request, course_slug):
        course = Course.objects.filter(slug=course_slug, is_deployed=True).first()
        if not course:
            return Response({"error": "course not found"}, status=404)
        # Optional scope
        module = Unit = topic = None
        topic_id = request.query_params.get("topic")
        if topic_id:
            from .models import Topic as T

            topic = T.objects.filter(id=topic_id).first()
            if topic:
                module = topic.unit.module
                Unit = topic.unit
        services = effective_services(course, module=module, unit=Unit, topic=topic)
        return Response(
            {
                "course": {
                    "id": str(course.id),
                    "slug": course.slug,
                    "code": course.code,
                    "title": course.title,
                },
                "services": services,
            }
        )


class MeView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        enr = Enrollment.objects.filter(user=request.user).select_related(
            "offering__course"
        )[:20]
        return Response(
            {
                "uuid": str(request.user.pk),
                "username": request.user.username,
                "display_name": request.user.display_name,
                "primary_role": request.user.primary_role,
                "reputation": {
                    "total": total(request.user),
                    "learning": total(request.user, "learning"),
                    "teaching": total(request.user, "teaching"),
                },
                "enrollments": [
                    {
                        "course_code": e.offering.course.code,
                        "course_title": e.offering.course.title,
                        "status": e.status,
                    }
                    for e in enr
                ],
            }
        )
