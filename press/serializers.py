from rest_framework import serializers
from .models import (
    Journal, Conference, Publication, PublicationVersion, Format,
    TrustIndicator, ReviewAssignment, ReviewReport, EditorialDecision,
    Citation, ImpactMetric, AIContribution, ReputationEvent,
)


class JournalSerializer(serializers.ModelSerializer):
    editor_name = serializers.CharField(source="editor_in_chief.display_name",
                                         read_only=True, default="")
    class Meta:
        model = Journal
        fields = "__all__"
        read_only_fields = ["slug"]


class ConferenceSerializer(serializers.ModelSerializer):
    chair_name = serializers.CharField(source="program_chair.display_name",
                                        read_only=True, default="")
    class Meta:
        model = Conference
        fields = "__all__"
        read_only_fields = ["slug"]


class TrustIndicatorSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrustIndicator
        fields = "__all__"


class FormatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Format
        fields = "__all__"


class PublicationVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PublicationVersion
        fields = "__all__"
        read_only_fields = ["created_by"]


class PublicationSerializer(serializers.ModelSerializer):
    trust_chips = serializers.SerializerMethodField()
    trust_indicators = TrustIndicatorSerializer(many=True, read_only=True)
    formats = FormatSerializer(many=True, read_only=True)
    journal_name = serializers.CharField(source="journal.name",
                                          read_only=True, default="")
    conference_name = serializers.CharField(source="conference.name",
                                             read_only=True, default="")
    class Meta:
        model = Publication
        fields = ["id","kind","state","title","subtitle","abstract","slug",
                  "authors","corresponding_author","journal","journal_name",
                  "conference","conference_name","doi","isbn","issn",
                  "publication_date","language","license","keywords",
                  "category","metadata","version","retracted",
                  "retraction_note","is_ai_assisted","ai_disclosure",
                  "visibility","embargo_until","view_count","download_count",
                  "created_at","updated_at",
                  "trust_chips","trust_indicators","formats"]
        read_only_fields = ["slug","view_count","download_count",
                            "created_at","updated_at"]
    def get_trust_chips(self, obj): return obj.trust_chips()


class PublicationDetailSerializer(PublicationSerializer):
    versions = PublicationVersionSerializer(many=True, read_only=True)
    class Meta(PublicationSerializer.Meta):
        fields = PublicationSerializer.Meta.fields + ["body","versions"]


class ReviewAssignmentSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.CharField(source="reviewer.display_name",
                                           read_only=True)
    class Meta:
        model = ReviewAssignment
        fields = "__all__"
        read_only_fields = ["invited_by"]


class ReviewReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewReport
        fields = "__all__"


class DecisionSerializer(serializers.ModelSerializer):
    editor_name = serializers.CharField(source="editor.display_name",
                                         read_only=True)
    class Meta:
        model = EditorialDecision
        fields = "__all__"
        read_only_fields = ["editor"]


class CitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Citation
        fields = "__all__"


class ImpactSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImpactMetric
        fields = "__all__"


class AIContributionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIContribution
        fields = "__all__"
        read_only_fields = "__all__"


class ReputationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReputationEvent
        fields = ["id","delta","domain","reason","created_at"]
