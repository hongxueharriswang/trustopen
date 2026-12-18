from django.db.models import Q
from rest_framework import viewsets, views, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticatedOrReadOnly, IsAuthenticated
from rest_framework.response import Response

from .models import (WisdomSubject, Contribution, Rating, Vote, Verdict, Comment,
                     EvaluationCriterion, ModerationReport)
from .reputation import award, total, POINTS
from .serializers import (SubjectSerializer, ContributionSerializer, CriterionSerializer,
                          VerdictSerializer, RatingSerializer, VoteSerializer,
                          CommentSerializer, ReportSerializer, ReputationEventSerializer)


class SubjectViewSet(viewsets.ModelViewSet):
    serializer_class = SubjectSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = WisdomSubject.objects.exclude(state="deleted").select_related("author")
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        if t := self.request.query_params.get("tag"): qs = qs.filter(tags__contains=[t])
        if a := self.request.query_params.get("author"): qs = qs.filter(author__username=a)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
        return qs
    def perform_create(self, serializer):
        subj = serializer.save(author=self.request.user)
        award(self.request.user, POINTS["subject_create"], "subject_create",
              subject_kind=subj.kind, target_type="subject", target_id=subj.id)
    def perform_destroy(self, instance):
        instance.state = "deleted"
        instance.save(update_fields=["state"])


class ContributionViewSet(viewsets.ModelViewSet):
    serializer_class = ContributionSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Contribution.objects.filter(deleted_at__isnull=True).select_related("author","subject")
        if sid := self.request.query_params.get("subject"): qs = qs.filter(subject_id=sid)
        if ai := self.request.query_params.get("is_ai"):
            qs = qs.filter(is_ai=ai.lower() in ("1","true"))
        return qs
    def perform_create(self, serializer):
        c = serializer.save(author=self.request.user)
        award(self.request.user, POINTS["contribution_create"], "contribution_create",
              subject_kind=c.subject.kind, target_type="contribution", target_id=c.id)
    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        c = self.get_object()
        if not (request.user == c.subject.author or request.user.role in ("staff","admin")):
            return Response({"error":"Not allowed"}, status=403)
        from django.utils import timezone
        Contribution.objects.filter(subject=c.subject, is_accepted=True).update(
            is_accepted=False, accepted_at=None, accepted_by=None)
        c.is_accepted = True; c.accepted_at = timezone.now(); c.accepted_by = request.user
        c.save(update_fields=["is_accepted","accepted_at","accepted_by"])
        award(c.author, POINTS["accepted_author"], "accepted_author",
              subject_kind=c.subject.kind, target_type="contribution", target_id=c.id)
        award(request.user, POINTS["accepted_actor"], "accepted_actor",
              subject_kind=c.subject.kind, target_type="contribution", target_id=c.id)
        return Response(self.get_serializer(c).data)


class VoteViewSet(viewsets.ModelViewSet):
    serializer_class = VoteSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["post","get"]
    def get_queryset(self): return Vote.objects.none()
    def create(self, request, *args, **kwargs):
        cid = request.data.get("contribution")
        value = int(request.data.get("value", 0))
        if value not in (-1, 1):
            return Response({"error":"value must be +1 or -1"}, status=400)
        c = Contribution.objects.filter(id=cid).first()
        if not c: return Response({"error":"contribution not found"}, status=404)
        vote, created = Vote.objects.update_or_create(
            contribution=c, user=request.user, defaults={"value": value})
        if created:
            award(c.author, POINTS["upvote_received" if value > 0 else "downvote_received"],
                  "upvote_received" if value > 0 else "downvote_received",
                  subject_kind=c.subject.kind, target_type="contribution", target_id=c.id)
        return Response(VoteSerializer(vote).data)


class VerdictViewSet(viewsets.ModelViewSet):
    serializer_class = VerdictSerializer
    permission_classes = [IsAuthenticated]
    queryset = Verdict.objects.all()
    def perform_create(self, serializer):
        v = serializer.save(user=self.request.user)
        award(self.request.user, POINTS["verdict_cast"], "verdict_cast",
              subject_kind=v.subject.kind, target_type="subject", target_id=v.subject.id)


class RatingViewSet(viewsets.ModelViewSet):
    serializer_class = RatingSerializer
    permission_classes = [IsAuthenticated]
    queryset = Rating.objects.all()
    def perform_create(self, serializer):
        r = serializer.save(user=self.request.user)
        award(self.request.user, POINTS["rating_cast"], "rating_cast",
              subject_kind=r.contribution.subject.kind,
              target_type="contribution", target_id=r.contribution.id)


class CommentViewSet(viewsets.ModelViewSet):
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = Comment.objects.filter(state="open")
    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class CriterionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CriterionSerializer
    queryset = EvaluationCriterion.objects.all()
    def get_queryset(self):
        qs = super().get_queryset()
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        return qs


class ReportView(views.APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        s = ReportSerializer(data=request.data); s.is_valid(raise_exception=True)
        s.save(reporter=request.user)
        return Response(s.data, status=status.HTTP_201_CREATED)


class MeView(views.APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        return Response({
            "uuid": str(request.user.pk),
            "username": request.user.username,
            "display_name": request.user.display_name,
            "reputation": total(request.user),
            "badges": _badges(request.user),
        })

def _badges(user):
    score = total(user); badges = []
    if score >= 10:  badges.append("contributor")
    if score >= 100: badges.append("trusted")
    if score >= 500: badges.append("expert")
    if user.wisdom_contributions.filter(is_accepted=True).count() >= 5:
        badges.append("accepted-five")
    return badges
