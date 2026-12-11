from rest_framework import serializers
from .models import (
    Institution, Discipline, ResearcherProfile, ResearchOpportunity,
    FundingCall, Proposal, ProposalCollaborator, Project, Milestone,
    Deliverable, LiteratureItem, Dataset, Publication, Review, ImpactMetric,
    ReputationEvent, AIContribution,
)


class InstitutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Institution
        fields = ["id","slug","name","kind","description","country","city",
                  "website","verified","created_at"]
        read_only_fields = ["slug","verified","created_at"]


class DisciplineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Discipline
        fields = ["id","slug","name","parent"]


class ResearcherProfileSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    class Meta:
        model = ResearcherProfile
        fields = ["id","user","display_name","headline","affiliation","disciplines",
                  "expertise","methods","research_interests","datasets","orcid",
                  "homepage_url","google_scholar_url",
                  "is_accepting_collaborators","is_public"]
        read_only_fields = ["user"]


class OpportunitySerializer(serializers.ModelSerializer):
    discipline_name = serializers.CharField(source="discipline.name",
                                             read_only=True, default="")
    class Meta:
        model = ResearchOpportunity
        fields = ["id","kind","title","body","discipline","discipline_name",
                  "discovered_by","is_ai_generated","ai_model","confidence",
                  "state","supporting_literature","tags","views_count",
                  "created_at","updated_at"]
        read_only_fields = ["discovered_by","is_ai_generated","ai_model",
                            "views_count","created_at","updated_at"]


class FundingCallSerializer(serializers.ModelSerializer):
    institution_name = serializers.CharField(source="institution.name", read_only=True)
    class Meta:
        model = FundingCall
        fields = ["id","title","description","institution","institution_name",
                  "amount_min","amount_max","currency","deadline",
                  "eligible_kinds","discipline_scope","state",
                  "strategic_priorities","tags","created_at"]
        read_only_fields = ["created_at"]


class ProposalSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source="lead_researcher.display_name",
                                      read_only=True)
    institution_name = serializers.CharField(source="institution.name",
                                              read_only=True, default="")
    class Meta:
        model = Proposal
        fields = ["id","title","abstract","lead_researcher","lead_name",
                  "institution","institution_name","funding_call","state",
                  "budget","timeline","work_packages","edi_plan","km_plan",
                  "risk_plan","body","version","is_ai_assisted","tags",
                  "created_at","updated_at"]
        read_only_fields = ["lead_researcher","version","created_at","updated_at"]


class ProjectSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source="lead_researcher.display_name",
                                      read_only=True)
    institution_name = serializers.CharField(source="institution.name",
                                              read_only=True, default="")
    class Meta:
        model = Project
        fields = ["id","title","abstract","proposal","lead_researcher","lead_name",
                  "institution","institution_name","state","start_date","end_date",
                  "total_budget","funded_by","metadata","tags","created_at","updated_at"]
        read_only_fields = ["lead_researcher","created_at","updated_at"]


class MilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Milestone
        fields = "__all__"


class DeliverableSerializer(serializers.ModelSerializer):
    class Meta:
        model = Deliverable
        fields = "__all__"


class LiteratureSerializer(serializers.ModelSerializer):
    class Meta:
        model = LiteratureItem
        fields = ["id","kind","title","abstract","authors","year","venue",
                  "doi","url","tags","added_by","is_ai_generated","ai_model",
                  "opportunity","project","created_at"]
        read_only_fields = ["added_by","is_ai_generated","ai_model","created_at"]


class DatasetSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.display_name", read_only=True)
    class Meta:
        model = Dataset
        fields = ["id","kind","title","description","owner","owner_name",
                  "institution","project","doi","url","version","licence",
                  "size_bytes","access_level","metadata","tags","created_at"]
        read_only_fields = ["owner","created_at"]


class PublicationSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source="lead_author.display_name",
                                      read_only=True)
    class Meta:
        model = Publication
        fields = ["id","kind","title","abstract","authors","lead_author",
                  "lead_name","project","state","venue","doi","url","year",
                  "full_text","tags","is_ai_assisted","created_at","updated_at"]
        read_only_fields = ["lead_author","created_at","updated_at"]


class ReviewSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.CharField(source="reviewer.display_name",
                                          read_only=True)
    class Meta:
        model = Review
        fields = ["id","kind","target_type","target_id","reviewer",
                  "reviewer_name","criteria","body","recommendation",
                  "is_ai_assisted","ai_model","state","created_at"]
        read_only_fields = ["reviewer","created_at"]


class ImpactSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImpactMetric
        fields = "__all__"


class ReputationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReputationEvent
        fields = ["id","delta","domain","reason","target_type","created_at"]


class AIContributionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIContribution
        fields = "__all__"
