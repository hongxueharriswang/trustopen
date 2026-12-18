from django.contrib import admin
from .models import (
    Organization, Membership, Proposal, Deliberation, Argument, Evidence,
    Endorsement, Amendment, Ballot, BallotOption, BallotVote,
    Dispute, Mediation, OversightRequest, AIContribution, ReputationEvent,
    AuditLog, ArgumentVote,
)

@admin.register(Organization)
class OrgAdmin(admin.ModelAdmin):
    list_display = ("name","kind","jurisdiction","verified","created_at")
    list_filter = ("kind","verified")
    search_fields = ("name","description")
    prepopulated_fields = {"slug": ("name",)}

@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = ("title","kind","state","organization","author","updated_at")
    list_filter = ("kind","state")
    search_fields = ("title","body")
    readonly_fields = ("id","slug","created_at","updated_at")

@admin.register(Argument)
class ArgumentAdmin(admin.ModelAdmin):
    list_display = ("proposal","stance","author","is_ai","created_at")
    list_filter = ("stance","is_ai")
    search_fields = ("body",)

@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display = ("title","kind","state","claimant","created_at")
    list_filter = ("kind","state")

@admin.register(OversightRequest)
class OversightAdmin(admin.ModelAdmin):
    list_display = ("title","kind","organization","state","created_at")
    list_filter = ("kind","state")

@admin.register(AIContribution)
class AIContributionAdmin(admin.ModelAdmin):
    list_display = ("action","model","invoked_by","proposal","dispute","created_at")
    list_filter = ("action","model")

@admin.register(ReputationEvent)
class ReputationAdmin(admin.ModelAdmin):
    list_display = ("user","delta","domain","reason","created_at")
    list_filter = ("domain","reason")
    readonly_fields = [f.name for f in ReputationEvent._meta.fields]

admin.site.register([Membership, Deliberation, Evidence, Endorsement, Amendment,
                     Ballot, BallotOption, BallotVote, Mediation, ArgumentVote, AuditLog])
