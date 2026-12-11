from django.contrib import admin
from .models import (WisdomSubject, Contribution, Revision, EvaluationCriterion,
                     Rating, Vote, Verdict, Comment, ReputationEvent, ModerationReport, Tag)

@admin.register(WisdomSubject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("title","kind","author","state","views_count","updated_at")
    list_filter  = ("kind","state")
    search_fields = ("title","body","author__username")
    readonly_fields = ("id","slug","created_at","updated_at")

@admin.register(Contribution)
class ContributionAdmin(admin.ModelAdmin):
    list_display = ("subject","author","is_ai","ai_model","is_accepted","created_at")
    list_filter  = ("is_ai","is_accepted","state")
    search_fields = ("body","author__username")
    readonly_fields = ("id","created_at","updated_at")

@admin.register(EvaluationCriterion)
class CriterionAdmin(admin.ModelAdmin):
    list_display = ("kind","name","slug","weight","order")
    list_filter  = ("kind",)

@admin.register(Verdict)
class VerdictAdmin(admin.ModelAdmin):
    list_display = ("subject","user","verdict","confidence","created_at")
    list_filter  = ("verdict",)

@admin.register(ReputationEvent)
class ReputationAdmin(admin.ModelAdmin):
    list_display = ("user","delta","reason","subject_kind","created_at")
    list_filter  = ("reason",)
    readonly_fields = [f.name for f in ReputationEvent._meta.fields]

@admin.register(ModerationReport)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("target_type","reason","reporter","state","created_at")
    list_filter  = ("state","reason")

admin.site.register([Revision, Rating, Vote, Comment, Tag])
