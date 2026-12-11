from django.contrib import admin
from .models import (
    PatientProfile, CaregiverLink, ProviderProfile, Consent, AccessLog,
    Appointment, Consultation, HealthRecord, Medication, Vaccination,
    WellnessEntry, WellnessGoal, ChronicCondition, CarePlan,
    MentalHealthScreening, PublicHealthAlert, KnowledgePost, ClinicalTrial,
    PrecisionProfile, AIContribution, ReputationEvent, AuditLog,
)

@admin.register(PatientProfile)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("user","blood_type","region","created_at")
    search_fields = ("user__username","user__email")

@admin.register(ProviderProfile)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ("user","specialty","accepting_new_patients","is_public")
    list_filter = ("specialty","accepting_new_patients","is_public")

@admin.register(HealthRecord)
class RecordAdmin(admin.ModelAdmin):
    list_display = ("patient","kind","title","recorded_on","visibility")
    list_filter = ("kind","visibility")

@admin.register(Medication)
class MedicationAdmin(admin.ModelAdmin):
    list_display = ("patient","name","dose","frequency","visibility")
    search_fields = ("name","patient__username")

@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("patient","provider","kind","state","scheduled_for")
    list_filter = ("kind","state")

@admin.register(Consent)
class ConsentAdmin(admin.ModelAdmin):
    list_display = ("granter","grantee","scope","granted_at","revoked_at")
    list_filter = ("scope",)

@admin.register(AccessLog)
class AccessLogAdmin(admin.ModelAdmin):
    list_display = ("accessed_by","patient","record_type","access_kind","created_at")
    readonly_fields = [f.name for f in AccessLog._meta.fields]

@admin.register(AIContribution)
class AIAdmin(admin.ModelAdmin):
    list_display = ("action","model","invoked_by","patient","risk_level","escalated","created_at")
    list_filter = ("action","risk_level","escalated")

admin.site.register([
    CaregiverLink, Consultation, Vaccination, WellnessEntry, WellnessGoal,
    ChronicCondition, CarePlan, MentalHealthScreening, PublicHealthAlert,
    KnowledgePost, ClinicalTrial, PrecisionProfile, ReputationEvent, AuditLog,
])
