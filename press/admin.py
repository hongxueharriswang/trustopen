from django.contrib import admin
from .models import (
    Journal, Conference, Publication, PublicationVersion, Format,
    TrustIndicator, ReviewAssignment, ReviewReport, EditorialDecision,
    Citation, ImpactMetric, AIContribution, ReputationEvent, AuditLog,
)

@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    list_display = ("title","kind","state","corresponding_author","publication_date","retracted")
    list_filter = ("kind","state","retracted","is_ai_assisted")
    search_fields = ("title","abstract","doi")
    readonly_fields = ("id","slug","view_count","download_count","created_at","updated_at")

@admin.register(Journal)
class JournalAdmin(admin.ModelAdmin):
    list_display = ("name","review_model","open_access","editor_in_chief")
    list_filter = ("review_model","open_access")
    prepopulated_fields = {"slug": ("name",)}

@admin.register(Conference)
class ConferenceAdmin(admin.ModelAdmin):
    list_display = ("name","year","location","proceedings_published")
    list_filter = ("year","proceedings_published")

@admin.register(AIContribution)
class AIAdmin(admin.ModelAdmin):
    list_display = ("action","model","invoked_by","publication","accepted","created_at")
    list_filter = ("action","accepted")

@admin.register(ReputationEvent)
class ReputationAdmin(admin.ModelAdmin):
    list_display = ("user","delta","domain","reason","created_at")
    list_filter = ("domain","reason")

admin.site.register([PublicationVersion, Format, TrustIndicator,
                     ReviewAssignment, ReviewReport, EditorialDecision,
                     Citation, ImpactMetric, AuditLog])
