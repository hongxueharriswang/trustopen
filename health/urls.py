from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from . import views, api

router = DefaultRouter()
router.register(r"patient-profiles", api.PatientProfileViewSet, basename="api-patient")
router.register(r"caregivers",       api.CaregiverLinkViewSet, basename="api-caregiver")
router.register(r"providers",        api.ProviderProfileViewSet, basename="api-provider")
router.register(r"consents",         api.ConsentViewSet, basename="api-consent")
router.register(r"access-log",       api.AccessLogViewSet, basename="api-access-log")
router.register(r"appointments",     api.AppointmentViewSet, basename="api-appointment")
router.register(r"consultations",    api.ConsultationViewSet, basename="api-consultation")
router.register(r"records",          api.HealthRecordViewSet, basename="api-record")
router.register(r"medications",      api.MedicationViewSet, basename="api-medication")
router.register(r"vaccinations",     api.VaccinationViewSet, basename="api-vaccination")
router.register(r"wellness",         api.WellnessEntryViewSet, basename="api-wellness")
router.register(r"wellness-goals",   api.WellnessGoalViewSet, basename="api-wellness-goal")
router.register(r"chronic",          api.ChronicConditionViewSet, basename="api-chronic")
router.register(r"care-plans",       api.CarePlanViewSet, basename="api-care-plan")
router.register(r"mental-health",    api.MentalHealthScreeningViewSet, basename="api-screening")
router.register(r"public-health",    api.PublicHealthAlertViewSet, basename="api-public-health")
router.register(r"knowledge",        api.KnowledgePostViewSet, basename="api-knowledge")
router.register(r"trials",           api.ClinicalTrialViewSet, basename="api-trial")
router.register(r"precision",        api.PrecisionProfileViewSet, basename="api-precision")
router.register(r"ai-history",       api.AIContributionViewSet, basename="api-ai-history")

app_name = "health"

urlpatterns = [
    path("", views.home, name="health-home"),

    # Patient portal
    path("me/", views.patient_portal, name="health-patient-portal"),
    path("me/profile/edit/", views.patient_profile_edit, name="health-profile-edit"),
    path("me/records/new/", views.record_create, name="health-record-create"),
    path("me/medications/new/", views.medication_create, name="health-medication-create"),
    path("me/consents/", views.consent_list, name="health-consent-list"),
    path("me/consents/new/", views.consent_create, name="health-consent-create"),
    path("me/consents/<uuid:pk>/revoke/", views.consent_revoke, name="health-consent-revoke"),

    # AI assistant
    path("assistant/", views.ai_assistant, name="health-ai-assistant"),

    # Virtual care
    path("clinic/", views.clinic, name="health-clinic"),
    path("clinic/request/<uuid:provider_id>/", views.appointment_request, name="health-appointment-request"),
    path("clinic/appointments/<uuid:pk>/", views.appointment_detail, name="health-appointment-detail"),

    # Care coordination
    path("coordination/", views.coordination, name="health-coordination"),
    path("coordination/care-plans/new/", views.care_plan_create, name="health-care-plan-create"),

    # Chronic
    path("chronic/", views.chronic, name="health-chronic"),
    path("chronic/new/", views.chronic_create, name="health-chronic-create"),

    # Wellness
    path("wellness/", views.wellness, name="health-wellness"),
    path("wellness/new/", views.wellness_entry_create, name="health-wellness-create"),

    # Mental health
    path("mental-health/", views.mental_health, name="health-mental-health"),
    path("mental-health/screen/new/", views.screening_create, name="health-screening-create"),

    # Public health
    path("public-health/", views.public_health, name="health-public-health"),

    # Knowledge
    path("knowledge/", views.knowledge, name="health-knowledge"),
    path("knowledge/new/", views.knowledge_create, name="health-knowledge-create"),

    # Trials
    path("trials/", views.trials, name="health-trials"),

    # Provider
    path("provider/", views.provider_portal, name="health-provider"),
    path("provider/patient/<uuid:user_id>/", views.provider_patient_detail,
         name="health-provider-patient"),

    # Precision
    path("precision/", views.precision, name="health-precision"),
    path("precision/edit/", views.precision_edit, name="health-precision-edit"),

    # API
    path("api/v1/", include(router.urls)),
    path("api/v1/me/", api.MeView.as_view(), name="health-api-me"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="health-schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="health-schema"), name="health-swagger"),
]
