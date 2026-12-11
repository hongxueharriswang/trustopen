from rest_framework import serializers
from .models import (
    Cohort, Membership, Channel, ChannelMessage, Event, EventAttendance,
    Poll, PollOption, PollVote, Project, Task, Document, Announcement,
    Badge, UserBadge, ReputationEvent, AIContribution,
)


class CohortSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.display_name", read_only=True)
    member_count = serializers.IntegerField(source="member_count", read_only=True)
    class Meta:
        model = Cohort
        fields = ["id","slug","name","tagline","description","kind","visibility",
                  "owner","owner_name","emoji","cover_color","region","language",
                  "tags","rules","is_archived","member_count","created_at","updated_at"]
        read_only_fields = ["slug","owner","created_at","updated_at"]


class MembershipSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.display_name", read_only=True)
    user_initials = serializers.CharField(source="user.initials", read_only=True)
    class Meta:
        model = Membership
        fields = "__all__"
        read_only_fields = ["user","joined_at"]


class ChannelSerializer(serializers.ModelSerializer):
    class Meta:
        model = Channel
        fields = "__all__"


class MessageSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    author_initials = serializers.CharField(source="author.initials", read_only=True)
    class Meta:
        model = ChannelMessage
        fields = "__all__"
        read_only_fields = ["author","is_ai","ai_model","edited_at","reactions"]


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = "__all__"
        read_only_fields = ["created_by","ai_summary"]


class PollSerializer(serializers.ModelSerializer):
    options = serializers.SerializerMethodField()
    class Meta:
        model = Poll
        fields = ["id","cohort","question","description","kind","created_by",
                  "closes_at","is_closed","created_at","options"]
        read_only_fields = ["created_by","created_at"]
    def get_options(self, obj):
        return [{"id": str(o.id), "label": o.label} for o in obj.options.all()]


class PollVoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = PollVote
        fields = "__all__"
        read_only_fields = ["user"]


class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = "__all__"
        read_only_fields = ["created_by"]


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = "__all__"


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = "__all__"
        read_only_fields = ["created_by","last_edited_by","version"]


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = "__all__"
        read_only_fields = ["author"]


class ReputationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReputationEvent
        fields = ["id","delta","domain","reason","created_at"]


class AIContributionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIContribution
        fields = "__all__"
        read_only_fields = "__all__"
