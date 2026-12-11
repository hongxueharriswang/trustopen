from rest_framework import serializers
from .models import (
    WisdomSubject, Contribution, Rating, Vote, Verdict, Comment,
    EvaluationCriterion, ReputationEvent, ModerationReport,
)


class CriterionSerializer(serializers.ModelSerializer):
    class Meta:
        model = EvaluationCriterion
        fields = ["id","kind","slug","name","description","weight","order"]


class ContributionSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    vote_score  = serializers.SerializerMethodField()
    rating_avg  = serializers.SerializerMethodField()

    class Meta:
        model = Contribution
        fields = ["id","subject","author","author_name","body","parent","state",
                  "is_ai","ai_model","ai_provider","invoked_by","generated_at",
                  "is_accepted","accepted_at","accepted_by","version",
                  "created_at","updated_at","vote_score","rating_avg"]
        read_only_fields = ["author","is_ai","ai_model","ai_provider","invoked_by",
                            "generated_at","is_accepted","accepted_at","accepted_by",
                            "version","created_at","updated_at"]

    def get_vote_score(self, obj): return obj.vote_score()
    def get_rating_avg(self, obj): return round(obj.rating_average(), 2)


class SubjectSerializer(serializers.ModelSerializer):
    author_name        = serializers.CharField(source="author.display_name", read_only=True)
    contribution_count = serializers.SerializerMethodField()
    consensus          = serializers.SerializerMethodField()

    class Meta:
        model = WisdomSubject
        fields = ["id","kind","title","body","slug","author","author_name","state",
                  "metadata","tags","views_count","created_at","updated_at",
                  "contribution_count","consensus"]
        read_only_fields = ["slug","author","views_count","created_at","updated_at"]

    def get_contribution_count(self, obj): return obj.contribution_count
    def get_consensus(self, obj):
        v, c = obj.consensus()
        return {"verdict": v, "confidence": c}


class VerdictSerializer(serializers.ModelSerializer):
    class Meta:
        model = Verdict
        fields = "__all__"
        read_only_fields = ["user"]


class RatingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rating
        fields = "__all__"
        read_only_fields = ["user"]


class VoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vote
        fields = "__all__"
        read_only_fields = ["user"]


class CommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    class Meta:
        model = Comment
        fields = "__all__"
        read_only_fields = ["author"]


class ReputationEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReputationEvent
        fields = ["id","delta","reason","subject_kind","created_at"]


class ReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ModerationReport
        fields = "__all__"
        read_only_fields = ["reporter","state","resolved_by","resolution_note"]
