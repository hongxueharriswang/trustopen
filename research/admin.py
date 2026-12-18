from django.contrib import admin
from .models import (
    Institution, Discipline, ResearcherProfile, ResearchOpportunity,
    FundingCall, Proposal, ProposalCollaborator, Project, Milestone,
    Deliverable, LiteratureItem, Dataset, Publication, Review, ImpactMetric,
    AIContribution, ReputationEvent, AuditLog,
)

@admin.register(Institution)
class InstitutionAdmin(admin.ModelAdmin):
    list_display = ("name","kind","country","verified","created_at")
    list_filter = ("kind","verified")
    search_fields = ("name","description")
    prepopulated_fields = {"slug": ("name",)}

@admin.register(Discipline)
class DisciplineAdmin(admin.ModelAdmin):
    list_display = ("name","slug","parent")
    prepopulated_fields = {"slug": ("name",)}

@admin.register(ResearcherProfile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user","headline","affiliation","is_accepting_collaborators","is_public")
    list_filter = ("is_public","is_accepting_collaborators")

@admin.register(ResearchOpportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = ("title","kind","discipline","confidence","state","created_at")
    list_filter = ("kind","state")
    search_fields = ("title","body")

@admin.register(FundingCall)
class FundingCallAdmin(admin.ModelAdmin):
    list_display = ("title","institution","amount_max","deadline","state")
    list_filter = ("state","institution")

@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = ("title","lead_researcher","state","institution","updated_at")
    list_filter = ("state",)
    search_fields = ("title","abstract")

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("title","lead_researcher","state","start_date","end_date")
    list_filter = ("state",)

@admin.register(LiteratureItem)
class LiteratureAdmin(admin.ModelAdmin):
    list_display = ("title","kind","year","venue","is_ai_generated")
    list_filter = ("kind","is_ai_generated")

@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ("title","kind","owner","access_level","version","created_at")
    list_filter = ("kind","access_level")

@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    list_display = ("title","kind","lead_author","state","year")
    list_filter = ("kind","state")
    search_fields = ("title","abstract")

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("kind","target_type","reviewer","recommendation","state","created_at")
    list_filter = ("kind","state","recommendation")

@admin.register(ImpactMetric)
class ImpactAdmin(admin.ModelAdmin):
    list_display = ("target_type","category","value","unit","recorded_at")
    list_filter = ("category","target_type")

@admin.register(AIContribution)
class AIAdmin(admin.ModelAdmin):
    list_display = ("action","model","invoked_by","target_type","created_at")
    list_filter = ("action","model")

@admin.register(ReputationEvent)
class ReputationAdmin(admin.ModelAdmin):
    list_display = ("user","delta","domain","reason","created_at")
    list_filter = ("domain","reason")
    readonly_fields = [f.name for f in ReputationEvent._meta.fields]

admin.site.register([ProposalCollaborator, Milestone, Deliverable, AuditLog])
