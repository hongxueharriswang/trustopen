from rest_framework import serializers
from .models import (
    PatientProfile, CaregiverLink, ProviderProfile, Consent, AccessLog,
    Appointment, Consultation, HealthRecord, Medication, Vaccination,
    WellnessEntry, WellnessGoal, ChronicCondition, CarePlan,
    MentalHealthScreening, PublicHealthAlert, KnowledgePost, ClinicalTrial,
    PrecisionProfile, AIContribution, ReputationEvent,
)


class PatientProfileSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    class Meta:
        model = PatientProfile
        fields = "__all__"
        read_only_fields = ["user"]


class CaregiverLinkSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.display_name", read_only=True)
    caregiver_name = serializers.CharField(source="caregiver.display_name", read_only=True)
    class Meta:
        model = CaregiverLink
        fields = "__all__"


class ProviderProfileSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    class Meta:
        model = ProviderProfile
        fields = "__all__"
        read_only_fields = ["user"]


class ConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Consent
        fields = "__all__"
        read_only_fields = ["granter", "granted_at", "revoked_at"]


class AccessLogSerializer(serializers.ModelSerializer):
    accessed_by_name = serializers.CharField(source="accessed_by.display_name",
                                              read_only=True, default="")
    class Meta:
        model = AccessLog
        fields = "__all__"
        read_only_fields = "__all__"


class AppointmentSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.display_name", read_only=True)
    provider_name = serializers.CharField(source="provider.display_name", read_only=True)
    class Meta:
        model = Appointment
        fields = "__all__"
        read_only_fields = ["patient"]


class ConsultationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Consultation
        fields = "__all__"


class HealthRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = HealthRecord
        fields = "__all__"
        read_only_fields = ["patient", "recorded_by"]


class MedicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Medication
        fields = "__all__"
        read_only_fields = ["patient"]


class VaccinationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vaccination
        fields = "__all__"
        read_only_fields = ["patient"]


class WellnessEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = WellnessEntry
        fields = "__all__"
        read_only_fields = ["patient"]


class WellnessGoalSerializer(serializers.ModelSerializer):
    class Meta:
        model = WellnessGoal
        fields = "__all__"
        read_only_fields = ["patient"]


class ChronicConditionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChronicCondition
        fields = "__all__"
        read_only_fields = ["patient"]


class CarePlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = CarePlan
        fields = "__all__"
        read_only_fields = ["patient"]


class MentalHealthScreeningSerializer(serializers.ModelSerializer):
    class Meta:
        model = MentalHealthScreening
        fields = "__all__"
        read_only_fields = ["patient", "risk_level"]


class PublicHealthAlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = PublicHealthAlert
        fields = "__all__"


class KnowledgePostSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    class Meta:
        model = KnowledgePost
        fields = "__all__"
        read_only_fields = ["author", "score", "view_count"]


class ClinicalTrialSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClinicalTrial
        fields = "__all__"


class PrecisionProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrecisionProfile
        fields = "__all__"
        read_only_fields = ["patient"]


class AIContributionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIContribution
        fields = "__all__"
        read_only_fields = "__all__"


class ReputationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReputationEvent
        fields = ["id","delta","domain","reason","created_at"]
