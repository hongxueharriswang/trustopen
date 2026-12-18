from django.db.models import Q, Count
from django.utils import timezone
from rest_framework import viewsets, views, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import (
    Journal, Conference, Publication, PublicationVersion, Format,
    TrustIndicator, ReviewAssignment, ReviewReport, EditorialDecision,
    Citation, ImpactMetric, AIContribution, PublicationState,
)
from .reputation import award, total, POINTS
from .serializers import (
    JournalSerializer, ConferenceSerializer, PublicationSerializer,
    PublicationDetailSerializer, TrustIndicatorSerializer, FormatSerializer,
    PublicationVersionSerializer, ReviewAssignmentSerializer,
    ReviewReportSerializer, DecisionSerializer, CitationSerializer,
    ImpactSerializer, AIContributionSerializer, ReputationSerializer,
)


class JournalViewSet(viewsets.ModelViewSet):
    serializer_class = JournalSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = Journal.objects.all()


class ConferenceViewSet(viewsets.ModelViewSet):
    serializer_class = ConferenceSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = Conference.objects.all()


class PublicationViewSet(viewsets.ModelViewSet):
    serializer_class = PublicationSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Publication.objects.select_related("journal","conference")
        # Only show published / public to non-owners
        if not self.request.user.is_authenticated:
            qs = qs.filter(state=PublicationState.PUBLISHED, visibility="public")
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        if j := self.request.query_params.get("journal"): qs = qs.filter(journal_id=j)
        if c := self.request.query_params.get("conference"): qs = qs.filter(conference_id=c)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q) | Q(body__icontains=q))
        return qs
    def get_serializer_class(self):
        if self.action == "retrieve": return PublicationDetailSerializer
        return PublicationSerializer
    def perform_create(self, serializer):
        p = serializer.save(corresponding_author=self.request.user)
        award(self.request.user, POINTS["publish"], "publish",
              domain="authoring", target_type="publication", target_id=p.id)
    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        p = self.get_object()
        if request.user != p.corresponding_author and request.user.role not in ("staff","admin"):
            return Response({"error":"Not allowed"}, status=403)
        # Snapshot current version
        PublicationVersion.objects.create(
            publication=p, version=p.version, notes="Published",
            body_snapshot=p.body, created_by=request.user,
        )
        p.state = PublicationState.PUBLISHED
        if not p.publication_date: p.publication_date = timezone.localdate()
        p.save(update_fields=["state","publication_date","updated_at"])
        return Response(PublicationSerializer(p).data)


class ReviewAssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewAssignmentSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return ReviewAssignment.objects.filter(reviewer=self.request.user) | \
               ReviewAssignment.objects.filter(publication__corresponding_author=self.request.user)
    def perform_create(self, serializer):
        serializer.save(invited_by=self.request.user)


class ReviewReportViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewReportSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return ReviewReport.objects.filter(assignment__reviewer=self.request.user)
    def perform_create(self, serializer):
        r = serializer.save(submitted_at=timezone.now())
        award(self.request.user, POINTS["review_complete"], "review_complete",
              domain="reviewing", target_type="review_report", target_id=r.id)


class DecisionViewSet(viewsets.ModelViewSet):
    serializer_class = DecisionSerializer
    permission_classes = [IsAuthenticated]
    queryset = EditorialDecision.objects.all()
    def perform_create(self, serializer):
        serializer.save(editor=self.request.user)


class CitationViewSet(viewsets.ModelViewSet):
    serializer_class = CitationSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = Citation.objects.all()


class ImpactViewSet(viewsets.ModelViewSet):
    serializer_class = ImpactSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = ImpactMetric.objects.all()
        if c := self.request.query_params.get("category"): qs = qs.filter(category=c)
        return qs


class TrustIndicatorViewSet(viewsets.ModelViewSet):
    serializer_class = TrustIndicatorSerializer
    permission_classes = [IsAuthenticated]
    queryset = TrustIndicator.objects.all()


class AIContributionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AIContributionSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return AIContribution.objects.filter(invoked_by=self.request.user)


class MeView(views.APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        return Response({
            "uuid": str(request.user.pk),
            "username": request.user.username,
            "display_name": request.user.display_name,
            "press_role": request.user.press_role,
            "orcid": request.user.orcid,
            "reputation": {
                "total": total(request.user),
                "authoring": total(request.user, "authoring"),
                "reviewing": total(request.user, "reviewing"),
                "editing": total(request.user, "editing"),
                "publishing": total(request.user, "publishing"),
            },
        })
