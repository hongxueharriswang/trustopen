from django.db.models import Q
from rest_framework import viewsets, views, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import (
    Organization, Membership, Proposal, Argument, Deliberation, Evidence,
    Endorsement, Amendment, Ballot, BallotOption, BallotVote,
    Dispute, Mediation, OversightRequest,
)
from .reputation import award, total, POINTS
from .serializers import (
    OrganizationSerializer, MembershipSerializer, ProposalSerializer,
    ProposalDetailSerializer, ArgumentSerializer, DeliberationSerializer,
    EvidenceSerializer, EndorsementSerializer, AmendmentSerializer,
    BallotSerializer, BallotVoteSerializer, DisputeSerializer,
    MediationSerializer, OversightSerializer,
)


class OrganizationViewSet(viewsets.ModelViewSet):
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Organization.objects.all()
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
        return qs
    def perform_create(self, serializer):
        if self.request.user.role not in ("staff","admin"):
            raise PermissionError("Only staff can create organizations")
        serializer.save()


class ProposalViewSet(viewsets.ModelViewSet):
    serializer_class = ProposalSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Proposal.objects.exclude(state="deleted").select_related("author","organization")
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        if o := self.request.query_params.get("organization"): qs = qs.filter(organization_id=o)
        if org_kind := self.request.query_params.get("org_kind"):
            qs = qs.filter(organization__kind=org_kind)
        if a := self.request.query_params.get("author"):
            qs = qs.filter(author__username=a)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
        return qs
    def get_serializer_class(self):
        if self.action == "retrieve": return ProposalDetailSerializer
        return ProposalSerializer
    def perform_create(self, serializer):
        prop = serializer.save(author=self.request.user)
        award(self.request.user, POINTS["proposal_create"], "proposal_create",
              domain="governance", target_type="proposal", target_id=prop.id)
    def perform_destroy(self, instance):
        instance.state = "deleted"
        instance.save(update_fields=["state"])


class ArgumentViewSet(viewsets.ModelViewSet):
    serializer_class = ArgumentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Argument.objects.all().select_related("author","proposal")
        if pid := self.request.query_params.get("proposal"):
            qs = qs.filter(proposal_id=pid)
        if s := self.request.query_params.get("stance"):
            qs = qs.filter(stance=s)
        return qs
    def perform_create(self, serializer):
        a = serializer.save(author=self.request.user)
        award(self.request.user, POINTS["argument_create"], "argument_create",
              domain="governance", target_type="argument", target_id=a.id)


class DeliberationViewSet(viewsets.ModelViewSet):
    serializer_class = DeliberationSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Deliberation.objects.all()
        if pid := self.request.query_params.get("proposal"):
            qs = qs.filter(proposal_id=pid)
        return qs
    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class EvidenceViewSet(viewsets.ModelViewSet):
    serializer_class = EvidenceSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Evidence.objects.all()
        if pid := self.request.query_params.get("proposal"):
            qs = qs.filter(proposal_id=pid)
        return qs
    def perform_create(self, serializer):
        e = serializer.save(author=self.request.user)
        award(self.request.user, POINTS["evidence_submitted"], "evidence_submitted",
              domain="governance", target_type="evidence", target_id=e.id)


class EndorsementViewSet(viewsets.ModelViewSet):
    serializer_class = EndorsementSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self): return Endorsement.objects.none()
    def create(self, request):
        pid = request.data.get("proposal")
        stance = request.data.get("stance")
        if stance not in ("support","oppose","critical"):
            return Response({"error":"invalid stance"}, status=400)
        e, created = Endorsement.objects.update_or_create(
            proposal_id=pid, user=request.user,
            defaults={"stance": stance, "note": request.data.get("note","")},
        )
        return Response(EndorsementSerializer(e).data,
                        status=201 if created else 200)


class AmendmentViewSet(viewsets.ModelViewSet):
    serializer_class = AmendmentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Amendment.objects.all()
        if pid := self.request.query_params.get("proposal"):
            qs = qs.filter(proposal_id=pid)
        return qs
    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class BallotViewSet(viewsets.ModelViewSet):
    serializer_class = BallotSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Ballot.objects.all().prefetch_related("options")
        if pid := self.request.query_params.get("proposal"):
            qs = qs.filter(proposal_id=pid)
        return qs


class BallotVoteViewSet(viewsets.ModelViewSet):
    serializer_class = BallotVoteSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self): return BallotVote.objects.none()
    def create(self, request):
        ballot = Ballot.objects.filter(id=request.data.get("ballot")).first()
        if not ballot:
            return Response({"error":"ballot not found"}, status=404)
        if not ballot.is_open():
            return Response({"error":"ballot is closed"}, status=400)
        payload = request.data.get("payload") or {}
        vote, created = BallotVote.objects.update_or_create(
            ballot=ballot, user=request.user, defaults={"payload": payload})
        return Response(BallotVoteSerializer(vote).data, status=201 if created else 200)


class DisputeViewSet(viewsets.ModelViewSet):
    serializer_class = DisputeSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Dispute.objects.all()
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        return qs
    def perform_create(self, serializer):
        serializer.save(claimant=self.request.user)


class MediationViewSet(viewsets.ModelViewSet):
    serializer_class = MediationSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Mediation.objects.filter(dispute__claimant=self.request.user) | \
               Mediation.objects.filter(dispute__respondent=self.request.user)
    def perform_create(self, serializer):
        serializer.save(mediator=self.request.user)


class OversightViewSet(viewsets.ModelViewSet):
    serializer_class = OversightSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = OversightRequest.objects.all()
        if o := self.request.query_params.get("organization"):
            qs = qs.filter(organization_id=o)
        return qs
    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class MeView(views.APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        return Response({
            "uuid": str(request.user.pk),
            "username": request.user.username,
            "display_name": request.user.display_name,
            "identity_level": request.user.identity_level,
            "reputation": {
                "total": total(request.user),
                "governance": total(request.user, "governance"),
                "policy":     total(request.user, "policy"),
                "law":        total(request.user, "law"),
                "justice":    total(request.user, "justice"),
            },
            "memberships": list(
                Membership.objects.filter(user=request.user)
                .values("organization__name", "role", "verified")
            ),
        })
