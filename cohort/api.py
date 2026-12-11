from django.db.models import Q
from rest_framework import viewsets, views, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import (
    Cohort, Membership, Channel, ChannelMessage, Event, EventAttendance,
    Poll, PollOption, PollVote, Project, Task, Document, Announcement,
    Badge, UserBadge,
)
from .reputation import total
from .serializers import (
    CohortSerializer, MembershipSerializer, ChannelSerializer,
    MessageSerializer, EventSerializer, PollSerializer, PollVoteSerializer,
    ProjectSerializer, TaskSerializer, DocumentSerializer,
    AnnouncementSerializer, ReputationSerializer, AIContributionSerializer,
)


class CohortViewSet(viewsets.ModelViewSet):
    serializer_class = CohortSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = Cohort.objects.filter(is_archived=False)
        if self.action == "list" and not self.request.user.is_authenticated:
            qs = qs.filter(visibility="public")
        if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(name__icontains=q) | Q(tagline__icontains=q)
                            | Q(description__icontains=q))
        return qs
    def perform_create(self, serializer):
        c = serializer.save(owner=self.request.user)
        Membership.objects.create(cohort=c, user=self.request.user, role="owner")
    @action(detail=True, methods=["post"])
    def join(self, request, pk=None):
        c = self.get_object()
        if c.visibility == "private":
            return Response({"error":"Invite only"}, status=403)
        m, created = Membership.objects.get_or_create(
            cohort=c, user=request.user,
            defaults={"role":"member"},
        )
        return Response(MembershipSerializer(m).data, status=201 if created else 200)
    @action(detail=True, methods=["post"])
    def leave(self, request, pk=None):
        c = self.get_object()
        Membership.objects.filter(cohort=c, user=request.user).delete()
        return Response(status=204)


class MembershipViewSet(viewsets.ModelViewSet):
    serializer_class = MembershipSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Membership.objects.filter(user=self.request.user)


class ChannelViewSet(viewsets.ModelViewSet):
    serializer_class = ChannelSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        cohort_id = self.request.query_params.get("cohort")
        if not cohort_id: return Channel.objects.none()
        if not Membership.objects.filter(cohort_id=cohort_id,
                                          user=self.request.user).exists():
            return Channel.objects.none()
        return Channel.objects.filter(cohort_id=cohort_id)


class MessageViewSet(viewsets.ModelViewSet):
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        channel_id = self.request.query_params.get("channel")
        if not channel_id: return ChannelMessage.objects.none()
        ch = Channel.objects.filter(id=channel_id).first()
        if not ch: return ChannelMessage.objects.none()
        if not Membership.objects.filter(cohort=ch.cohort,
                                          user=self.request.user).exists():
            return ChannelMessage.objects.none()
        return ChannelMessage.objects.filter(channel=ch)
    def perform_create(self, serializer):
        ch_id = self.request.data.get("channel")
        ch = Channel.objects.filter(id=ch_id).first()
        if not ch: return
        if not Membership.objects.filter(cohort=ch.cohort,
                                          user=self.request.user).exists():
            return
        serializer.save(author=self.request.user, channel=ch)


class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        cohort_id = self.request.query_params.get("cohort")
        if not cohort_id: return Event.objects.none()
        if not Membership.objects.filter(cohort_id=cohort_id,
                                          user=self.request.user).exists():
            return Event.objects.none()
        return Event.objects.filter(cohort_id=cohort_id)
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class PollViewSet(viewsets.ModelViewSet):
    serializer_class = PollSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        cohort_id = self.request.query_params.get("cohort")
        if not cohort_id: return Poll.objects.none()
        if not Membership.objects.filter(cohort_id=cohort_id,
                                          user=self.request.user).exists():
            return Poll.objects.none()
        return Poll.objects.filter(cohort_id=cohort_id)
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class PollVoteViewSet(viewsets.ModelViewSet):
    serializer_class = PollVoteSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self): return PollVote.objects.none()
    def create(self, request):
        poll = Poll.objects.filter(id=request.data.get("poll")).first()
        if not poll: return Response({"error":"poll not found"}, status=404)
        if not poll.is_open(): return Response({"error":"poll closed"}, status=400)
        if not Membership.objects.filter(cohort=poll.cohort,
                                          user=request.user).exists():
            return Response({"error":"not a member"}, status=403)
        vote, _ = PollVote.objects.update_or_create(
            poll=poll, user=request.user,
            defaults={"payload": request.data.get("payload") or {}},
        )
        return Response(PollVoteSerializer(vote).data, status=201)


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        cohort_id = self.request.query_params.get("cohort")
        if not cohort_id: return Project.objects.none()
        if not Membership.objects.filter(cohort_id=cohort_id,
                                          user=self.request.user).exists():
            return Project.objects.none()
        return Project.objects.filter(cohort_id=cohort_id)
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        project_id = self.request.query_params.get("project")
        if not project_id: return Task.objects.none()
        pr = Project.objects.filter(id=project_id).first()
        if not pr: return Task.objects.none()
        if not Membership.objects.filter(cohort=pr.cohort,
                                          user=self.request.user).exists():
            return Task.objects.none()
        return Task.objects.filter(project=pr)


class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        cohort_id = self.request.query_params.get("cohort")
        if not cohort_id: return Document.objects.none()
        if not Membership.objects.filter(cohort_id=cohort_id,
                                          user=self.request.user).exists():
            return Document.objects.none()
        return Document.objects.filter(cohort_id=cohort_id)
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user,
                         last_edited_by=self.request.user)


class AnnouncementViewSet(viewsets.ModelViewSet):
    serializer_class = AnnouncementSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        cohort_id = self.request.query_params.get("cohort")
        if not cohort_id: return Announcement.objects.none()
        if not Membership.objects.filter(cohort_id=cohort_id,
                                          user=self.request.user).exists():
            return Announcement.objects.none()
        return Announcement.objects.filter(cohort_id=cohort_id)
    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class MeView(views.APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        memberships = list(Membership.objects.filter(
            user=request.user).select_related("cohort"))
        return Response({
            "uuid": str(request.user.pk),
            "username": request.user.username,
            "display_name": request.user.display_name,
            "initials": request.user.initials,
            "reputation": {"total": total(request.user)},
            "cohorts": [
                {"slug": m.cohort.slug, "name": m.cohort.name,
                 "role": m.role}
                for m in memberships
            ],
        })
