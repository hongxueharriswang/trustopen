from rest_framework import serializers
from .models import (
    Organization, Membership, Proposal, Deliberation, Argument, ArgumentVote,
    Evidence, Endorsement, Amendment, Ballot, BallotOption, BallotVote,
    Dispute, Mediation, OversightRequest, ReputationEvent, AIContribution,
)


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ["id","slug","name","kind","description","jurisdiction",
                  "parent","verified","metadata","created_at"]
        read_only_fields = ["slug","verified","created_at"]


class MembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = ["id","user","organization","role","verified","joined_at"]
        read_only_fields = ["user","joined_at"]


class ArgumentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    score = serializers.SerializerMethodField()
    class Meta:
        model = Argument
        fields = ["id","proposal","deliberation","author","author_name",
                  "parent","stance","body","is_ai","ai_model","ai_provider",
                  "generated_at","created_at","score"]
        read_only_fields = ["author","is_ai","ai_model","ai_provider","generated_at","created_at"]
    def get_score(self, obj): return obj.score()


class DeliberationSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    class Meta:
        model = Deliberation
        fields = ["id","proposal","title","body","author","author_name",
                  "parent","is_ai","ai_model","created_at"]
        read_only_fields = ["author","is_ai","created_at"]


class EvidenceSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    class Meta:
        model = Evidence
        fields = ["id","proposal","argument","author","author_name",
                  "title","url","body","credibility","created_at"]
        read_only_fields = ["author","created_at"]


class EndorsementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Endorsement
        fields = ["id","proposal","user","stance","note","created_at"]
        read_only_fields = ["user","created_at"]


class AmendmentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    class Meta:
        model = Amendment
        fields = ["id","proposal","author","author_name","title","body",
                  "rationale","status","created_at"]
        read_only_fields = ["author","status","created_at"]


class BallotOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = BallotOption
        fields = ["id","ballot","label","description","order"]


class BallotSerializer(serializers.ModelSerializer):
    options = BallotOptionSerializer(many=True, read_only=True)
    class Meta:
        model = Ballot
        fields = ["id","proposal","title","description","voting_system",
                  "opens_at","closes_at","state","created_by","metadata",
                  "options","created_at"]
        read_only_fields = ["created_by","created_at"]


class BallotVoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = BallotVote
        fields = ["id","ballot","user","payload","created_at"]
        read_only_fields = ["user","created_at"]


class ProposalSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    organization_name = serializers.CharField(source="organization.name",
                                              read_only=True, default="")
    endorsement_tally = serializers.SerializerMethodField()
    class Meta:
        model = Proposal
        fields = ["id","kind","state","title","body","author","author_name",
                  "organization","organization_name","slug","metadata","tags",
                  "deadline","views_count","created_at","updated_at",
                  "endorsement_tally"]
        read_only_fields = ["author","slug","views_count","created_at","updated_at"]
    def get_endorsement_tally(self, obj): return obj.endorsement_tally


class ProposalDetailSerializer(ProposalSerializer):
    arguments = ArgumentSerializer(many=True, read_only=True)
    amendments = AmendmentSerializer(many=True, read_only=True)
    ballots = BallotSerializer(many=True, read_only=True)
    class Meta(ProposalSerializer.Meta):
        fields = ProposalSerializer.Meta.fields + [
            "arguments","amendments","ballots"
        ]


class DisputeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dispute
        fields = ["id","kind","title","body","claimant","respondent",
                  "state","jurisdiction","created_at"]
        read_only_fields = ["claimant","state","created_at"]


class MediationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Mediation
        fields = ["id","dispute","mediator","body","proposed_resolution",
                  "resolved","created_at"]
        read_only_fields = ["mediator","resolved","created_at"]


class OversightSerializer(serializers.ModelSerializer):
    class Meta:
        model = OversightRequest
        fields = ["id","kind","title","body","author","organization",
                  "state","response","responded_at","created_at"]
        read_only_fields = ["author","state","response","responded_at","created_at"]


class ReputationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReputationEvent
        fields = ["id","delta","domain","reason","target_type","created_at"]


class AIContributionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIContribution
        fields = "__all__"
