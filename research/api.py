from django.db.models import Q
from rest_framework import viewsets, views, status
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import (
    Institution, Discipline, ResearcherProfile, ResearchOpportunity,
    FundingCall, Proposal, Project, Milestone, Deliverable,
    LiteratureItem, Dataset, Publication, Review, ImpactMetric,
)
from .reputation import award, total, POINTS
from .serializers import (
    InstitutionSerializer, DisciplineSerializer, ResearcherProfileSerializer,
    OpportunitySerializer, FundingCallSerializer, ProposalSerializer,
    ProjectSerializer, MilestoneSerializer, DeliverableSerializer,
    LiteratureSerializer, DatasetSerializer, PublicationSerializer,
    ReviewSerializer, ImpactSerializer,
)


class InstitutionViewSet(viewsets.ModelViewSet):
    serializer_class = InstitutionSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Institution.objects.all()
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
        return qs


class DisciplineViewSet(viewsets.ModelViewSet):
    serializer_class = DisciplineSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = Discipline.objects.all()


class ResearcherProfileViewSet(viewsets.ModelViewSet):
    serializer_class = ResearcherProfileSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = ResearcherProfile.objects.select_related("user","affiliation")
        if self.action == "list": qs = qs.filter(is_public=True)
        return qs


class OpportunityViewSet(viewsets.ModelViewSet):
    serializer_class = OpportunitySerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = ResearchOpportunity.objects.all()
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        if d := self.request.query_params.get("discipline"):
            qs = qs.filter(discipline__slug=d)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
        return qs
    def perform_create(self, serializer):
        o = serializer.save(discovered_by=self.request.user)
        award(self.request.user, POINTS["opportunity_create"],
              "opportunity_create", domain="research",
              target_type="opportunity", target_id=o.id)


class FundingCallViewSet(viewsets.ModelViewSet):
    serializer_class = FundingCallSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = FundingCall.objects.select_related("institution")
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        if i := self.request.query_params.get("institution"):
            qs = qs.filter(institution_id=i)
        return qs


class ProposalViewSet(viewsets.ModelViewSet):
    serializer_class = ProposalSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Proposal.objects.select_related("lead_researcher","institution","funding_call")
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
        if mine := self.request.query_params.get("mine"):
            if mine.lower() in ("1","true") and self.request.user.is_authenticated:
                qs = qs.filter(lead_researcher=self.request.user)
        return qs
    def perform_create(self, serializer):
        p = serializer.save(lead_researcher=self.request.user)
        award(self.request.user, POINTS["proposal_create"],
              "proposal_create", domain="research",
              target_type="proposal", target_id=p.id)


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Project.objects.select_related("lead_researcher","institution","funded_by")
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        return qs
    def perform_create(self, serializer):
        p = serializer.save(lead_researcher=self.request.user)
        award(self.request.user, POINTS["project_create"],
              "project_create", domain="research",
              target_type="project", target_id=p.id)


class MilestoneViewSet(viewsets.ModelViewSet):
    serializer_class = MilestoneSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Milestone.objects.all()
        if p := self.request.query_params.get("project"): qs = qs.filter(project_id=p)
        return qs


class DeliverableViewSet(viewsets.ModelViewSet):
    serializer_class = DeliverableSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Deliverable.objects.all()
        if p := self.request.query_params.get("project"): qs = qs.filter(project_id=p)
        return qs


class LiteratureViewSet(viewsets.ModelViewSet):
    serializer_class = LiteratureSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = LiteratureItem.objects.all()
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if o := self.request.query_params.get("opportunity"):
            qs = qs.filter(opportunity_id=o)
        if p := self.request.query_params.get("project"):
            qs = qs.filter(project_id=p)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
        return qs
    def perform_create(self, serializer):
        serializer.save(added_by=self.request.user)


class DatasetViewSet(viewsets.ModelViewSet):
    serializer_class = DatasetSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Dataset.objects.select_related("owner","institution","project")
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if a := self.request.query_params.get("access"): qs = qs.filter(access_level=a)
        return qs
    def perform_create(self, serializer):
        d = serializer.save(owner=self.request.user)
        award(self.request.user, POINTS["dataset_publish"],
              "dataset_publish", domain="data_sharing",
              target_type="dataset", target_id=d.id)


class PublicationViewSet(viewsets.ModelViewSet):
    serializer_class = PublicationSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Publication.objects.select_related("lead_author","project")
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
        return qs
    def perform_create(self, serializer):
        p = serializer.save(lead_author=self.request.user)
        award(self.request.user, POINTS["publication_create"],
              "publication_create", domain="publication",
              target_type="publication", target_id=p.id)


class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        qs = Review.objects.select_related("reviewer")
        if t := self.request.query_params.get("target_type"):
            qs = qs.filter(target_type=t)
        if tid := self.request.query_params.get("target_id"):
            qs = qs.filter(target_id=tid)
        return qs
    def perform_create(self, serializer):
        r = serializer.save(reviewer=self.request.user)
        award(self.request.user, POINTS["review_completed"],
              "review_completed", domain="review",
              target_type="review", target_id=r.id)


class ImpactViewSet(viewsets.ModelViewSet):
    serializer_class = ImpactSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = ImpactMetric.objects.all()
        if c := self.request.query_params.get("category"):
            qs = qs.filter(category=c)
        if t := self.request.query_params.get("target_type"):
            qs = qs.filter(target_type=t)
        return qs


class MeView(views.APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        profile = getattr(request.user, "research_profile", None)
        return Response({
            "uuid": str(request.user.pk),
            "username": request.user.username,
            "display_name": request.user.display_name,
            "identity_level": request.user.identity_level,
            "profile": ResearcherProfileSerializer(profile).data if profile else None,
            "reputation": {
                "total": total(request.user),
                "research": total(request.user, "research"),
                "publication": total(request.user, "publication"),
                "review": total(request.user, "review"),
                "integrity": total(request.user, "integrity"),
                "data_sharing": total(request.user, "data_sharing"),
            },
        })
