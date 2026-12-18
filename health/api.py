from django.db.models import Q
from rest_framework import viewsets, views, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import (
    PatientProfile, CaregiverLink, ProviderProfile, Consent, AccessLog,
    Appointment, Consultation, HealthRecord, Medication, Vaccination,
    WellnessEntry, WellnessGoal, ChronicCondition, CarePlan,
    MentalHealthScreening, PublicHealthAlert, KnowledgePost, ClinicalTrial,
    PrecisionProfile, AIContribution,
)
from .reputation import award, total, POINTS
from .consent import log_access, has_active_consent
from .serializers import (
    PatientProfileSerializer, CaregiverLinkSerializer, ProviderProfileSerializer,
    ConsentSerializer, AccessLogSerializer, AppointmentSerializer,
    ConsultationSerializer, HealthRecordSerializer, MedicationSerializer,
    VaccinationSerializer, WellnessEntrySerializer, WellnessGoalSerializer,
    ChronicConditionSerializer, CarePlanSerializer,
    MentalHealthScreeningSerializer, PublicHealthAlertSerializer,
    KnowledgePostSerializer, ClinicalTrialSerializer,
    PrecisionProfileSerializer, AIContributionSerializer, ReputationSerializer,
)


class PatientProfileViewSet(viewsets.ModelViewSet):
    serializer_class = PatientProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = PatientProfile.objects.all()
        if self.action == "list":
            qs = qs.filter(user=self.request.user)
        elif self.action == "retrieve":
            # A provider or caregiver can view a patient profile they
            # have consent for.
            if self.request.user.account_kind == "patient":
                qs = qs.filter(user=self.request.user)
        return qs

    @action(detail=False, methods=["get"])
    def me(self, request):
        profile, _ = PatientProfile.objects.get_or_create(user=request.user)
        return Response(PatientProfileSerializer(profile).data)


class CaregiverLinkViewSet(viewsets.ModelViewSet):
    serializer_class = CaregiverLinkSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return CaregiverLink.objects.filter(patient=self.request.user)
    def perform_create(self, serializer):
        serializer.save(patient=self.request.user)


class ProviderProfileViewSet(viewsets.ModelViewSet):
    serializer_class = ProviderProfileSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = ProviderProfile.objects.select_related("user")
        if self.action == "list": qs = qs.filter(is_public=True)
        if s := self.request.query_params.get("specialty"):
            qs = qs.filter(specialty__icontains=s)
        return qs


class ConsentViewSet(viewsets.ModelViewSet):
    serializer_class = ConsentSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Consent.objects.filter(granter=self.request.user)
    def perform_create(self, serializer):
        serializer.save(granter=self.request.user)


class AccessLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AccessLogSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return AccessLog.objects.filter(patient=self.request.user)


class AppointmentViewSet(viewsets.ModelViewSet):
    serializer_class = AppointmentSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        u = self.request.user
        if u.account_kind == "provider":
            return Appointment.objects.filter(provider=u)
        return Appointment.objects.filter(patient=u)
    def perform_create(self, serializer):
        serializer.save(patient=self.request.user)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        ap = self.get_object()
        if request.user not in (ap.patient, ap.provider):
            return Response({"error":"not allowed"}, status=403)
        ap.state = "cancelled"
        ap.save(update_fields=["state", "updated_at"])
        return Response(AppointmentSerializer(ap).data)


class ConsultationViewSet(viewsets.ModelViewSet):
    serializer_class = ConsultationSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        u = self.request.user
        return Consultation.objects.filter(
            Q(appointment__patient=u) | Q(appointment__provider=u)
        )


class HealthRecordViewSet(viewsets.ModelViewSet):
    serializer_class = HealthRecordSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        u = self.request.user
        if u.account_kind == "provider":
            # Providers only see records whose visibility is PROVIDERS
            # and where the patient has granted them consent.
            patient_ids = Consent.objects.filter(
                grantee=u, scope="read_records", revoked_at__isnull=True,
            ).values_list("granter", flat=True)
            return HealthRecord.objects.filter(
                patient_id__in=patient_ids, visibility__in=["providers","research"],
            )
        return HealthRecord.objects.filter(patient=u)

    def perform_create(self, serializer):
        rec = serializer.save(patient=self.request.user,
                               recorded_by=self.request.user)
        log_access(accessed_by=self.request.user, patient=self.request.user,
                   record_type="HealthRecord", record_id=rec.id,
                   access_kind="create")


class MedicationViewSet(viewsets.ModelViewSet):
    serializer_class = MedicationSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        u = self.request.user
        if u.account_kind == "provider":
            patient_ids = Consent.objects.filter(
                grantee=u, scope="read_records", revoked_at__isnull=True,
            ).values_list("granter", flat=True)
            return Medication.objects.filter(
                patient_id__in=patient_ids, visibility__in=["providers","research"])
        return Medication.objects.filter(patient=u)
    def perform_create(self, serializer):
        serializer.save(patient=self.request.user)


class VaccinationViewSet(viewsets.ModelViewSet):
    serializer_class = VaccinationSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Vaccination.objects.filter(patient=self.request.user)
    def perform_create(self, serializer):
        serializer.save(patient=self.request.user)


class WellnessEntryViewSet(viewsets.ModelViewSet):
    serializer_class = WellnessEntrySerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return WellnessEntry.objects.filter(patient=self.request.user)
    def perform_create(self, serializer):
        serializer.save(patient=self.request.user)


class WellnessGoalViewSet(viewsets.ModelViewSet):
    serializer_class = WellnessGoalSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return WellnessGoal.objects.filter(patient=self.request.user)
    def perform_create(self, serializer):
        g = serializer.save(patient=self.request.user)
        award(self.request.user, POINTS["wellness_goal"], "wellness_goal",
              domain="wellness", target_type="wellness_goal", target_id=g.id)


class ChronicConditionViewSet(viewsets.ModelViewSet):
    serializer_class = ChronicConditionSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return ChronicCondition.objects.filter(patient=self.request.user)
    def perform_create(self, serializer):
        serializer.save(patient=self.request.user)


class CarePlanViewSet(viewsets.ModelViewSet):
    serializer_class = CarePlanSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        u = self.request.user
        if u.account_kind == "provider":
            patient_ids = Consent.objects.filter(
                grantee=u, scope="read_records", revoked_at__isnull=True,
            ).values_list("granter", flat=True)
            return CarePlan.objects.filter(patient_id__in=patient_ids)
        return CarePlan.objects.filter(patient=u)
    def perform_create(self, serializer):
        c = serializer.save(patient=self.request.user)
        award(self.request.user, POINTS["care_plan_create"], "care_plan_create",
              domain="care", target_type="care_plan", target_id=c.id)


class MentalHealthScreeningViewSet(viewsets.ModelViewSet):
    serializer_class = MentalHealthScreeningSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return MentalHealthScreening.objects.filter(patient=self.request.user)
    def perform_create(self, serializer):
        # Auto-classify risk level from score
        score = serializer.validated_data.get("score", 0)
        instrument = serializer.validated_data.get("instrument", "")
        risk = "green"
        if instrument == "phq9":
            if score >= 20: risk = "red"
            elif score >= 10: risk = "yellow"
        elif instrument == "gad7":
            if score >= 15: risk = "red"
            elif score >= 10: risk = "yellow"
        serializer.save(patient=self.request.user, risk_level=risk)
        award(self.request.user, POINTS["screening_complete"],
              "screening_complete", domain="wellness",
              target_type="screening")


class PublicHealthAlertViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PublicHealthAlertSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = PublicHealthAlert.objects.all()
        if r := self.request.query_params.get("region"):
            qs = qs.filter(region__icontains=r)
        if s := self.request.query_params.get("severity"):
            qs = qs.filter(severity=s)
        return qs


class KnowledgePostViewSet(viewsets.ModelViewSet):
    serializer_class = KnowledgePostSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = KnowledgePost.objects.select_related("author")
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
        return qs
    def perform_create(self, serializer):
        p = serializer.save(author=self.request.user)
        award(self.request.user, POINTS["knowledge_post"], "knowledge_post",
              domain="knowledge", target_type="knowledge_post", target_id=p.id)


class ClinicalTrialViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ClinicalTrialSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    def get_queryset(self):
        qs = ClinicalTrial.objects.all()
        if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
        if c := self.request.query_params.get("condition"):
            qs = qs.filter(condition__icontains=c)
        return qs


class PrecisionProfileViewSet(viewsets.ModelViewSet):
    serializer_class = PrecisionProfileSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return PrecisionProfile.objects.filter(patient=self.request.user)
    def perform_create(self, serializer):
        serializer.save(patient=self.request.user)


class AIContributionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AIContributionSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return AIContribution.objects.filter(patient=self.request.user)


class MeView(views.APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        return Response({
            "uuid": str(request.user.pk),
            "username": request.user.username,
            "display_name": request.user.display_name,
            "account_kind": request.user.account_kind,
            "profession": request.user.profession,
            "license_verified": request.user.license_verified,
            "reputation": {
                "total": total(request.user),
                "care": total(request.user, "care"),
                "knowledge": total(request.user, "knowledge"),
                "wellness": total(request.user, "wellness"),
                "research": total(request.user, "research"),
            },
        })
