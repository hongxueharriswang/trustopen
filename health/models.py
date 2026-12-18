import uuid
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: abstract = True


# ---- Enumerations ------------------------------------------------------
class Visibility(models.TextChoices):
    PRIVATE   = "private",   "Private"                # only the patient
    CAREGIVERS = "caregivers","Caregivers"            # patient + consenting caregivers
    PROVIDERS = "providers", "Providers"              # patient + authorized providers
    RESEARCH  = "research",  "Research"               # patient + consented research use
    PUBLIC    = "public",    "Public"                 # for public-health reports only

class ConsentScope(models.TextChoices):
    READ_RECORDS   = "read_records",   "Read Records"
    WRITE_RECORDS  = "write_records",  "Write Records"
    WELLNESS       = "wellness",       "Wellness Data"
    MENTAL_HEALTH  = "mental_health",  "Mental Health Data"
    RESEARCH       = "research",       "Research Participation"
    PRECISION      = "precision",      "Precision / Genomic Data"
    EMERGENCY      = "emergency",      "Emergency Access"

class AppointmentKind(models.TextChoices):
    VIRTUAL     = "virtual",     "Virtual Visit"
    IN_PERSON   = "in_person",   "In-Person Visit"
    FOLLOW_UP   = "follow_up",   "Follow-up"
    URGENT      = "urgent",      "Urgent"

class AppointmentState(models.TextChoices):
    REQUESTED   = "requested",   "Requested"
    CONFIRMED   = "confirmed",   "Confirmed"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED   = "completed",   "Completed"
    CANCELLED   = "cancelled",   "Cancelled"
    NO_SHOW     = "no_show",     "No Show"

class RecordKind(models.TextChoices):
    LAB         = "lab",         "Laboratory"
    IMAGING     = "imaging",     "Imaging"
    DIAGNOSIS   = "diagnosis",   "Diagnosis"
    ALLERGY     = "allergy",     "Allergy"
    IMMUNIZATION = "immunization", "Immunization"
    PROCEDURE   = "procedure",   "Procedure"
    NOTE        = "note",        "Clinical Note"

class ChronicConditionKind(models.TextChoices):
    DIABETES      = "diabetes",      "Diabetes"
    HYPERTENSION  = "hypertension",  "Hypertension"
    CARDIOVASCULAR = "cardiovascular", "Cardiovascular Disease"
    COPD          = "copd",          "COPD"
    ASTHMA        = "asthma",        "Asthma"
    ARTHRITIS     = "arthritis",     "Arthritis"
    MENTAL_HEALTH = "mental_health", "Mental Health"
    CANCER        = "cancer",        "Cancer Survivorship"

class RiskLevel(models.TextChoices):
    GREEN  = "green",  "Low Risk"
    YELLOW = "yellow", "Monitor"
    RED    = "red",    "Urgent"

class TrialState(models.TextChoices):
    RECRUITING  = "recruiting",  "Recruiting"
    ACTIVE      = "active",      "Active"
    COMPLETED   = "completed",   "Completed"
    CLOSED      = "closed",      "Closed"


# ---- Patient profile ---------------------------------------------------
class PatientProfile(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="patient_profile")
    preferred_name = models.CharField(max_length=80, blank=True)
    pronouns = models.CharField(max_length=40, blank=True)
    blood_type = models.CharField(max_length=8, blank=True)
    height_cm = models.FloatField(null=True, blank=True)
    weight_kg = models.FloatField(null=True, blank=True)
    primary_language = models.CharField(max_length=40, blank=True)
    region = models.CharField(max_length=120, blank=True)
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=40, blank=True)
    family_history = models.JSONField(default=list, blank=True)
    allergies_summary = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True)

    def __str__(self): return f"Patient: {self.user.display_name}"
    @property
    def bmi(self):
        if self.height_cm and self.weight_kg and self.height_cm > 0:
            h = self.height_cm / 100
            return round(self.weight_kg / (h * h), 1)
        return None


class CaregiverLink(TimeStampedModel):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="caregivers")
    caregiver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name="caring_for")
    relationship = models.CharField(max_length=60, blank=True)
    can_view_records = models.BooleanField(default=False)
    can_view_wellness = models.BooleanField(default=False)
    can_view_mental_health = models.BooleanField(default=False)
    can_book_appointments = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    class Meta:
        unique_together = [("patient", "caregiver")]
        ordering = ["-created_at"]


class ProviderProfile(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="provider_profile")
    headline = models.CharField(max_length=200, blank=True)
    bio = models.TextField(blank=True)
    specialty = models.CharField(max_length=80, blank=True)
    subspecialties = models.JSONField(default=list, blank=True)
    years_experience = models.IntegerField(null=True, blank=True)
    languages = models.JSONField(default=list, blank=True)
    accepting_new_patients = models.BooleanField(default=True)
    clinic_name = models.CharField(max_length=200, blank=True)
    clinic_address = models.CharField(max_length=300, blank=True)
    telemedicine = models.BooleanField(default=True)
    is_public = models.BooleanField(default=True)
    class Meta: ordering = ["-created_at"]
    def __str__(self): return f"Provider: {self.user.display_name}"


# ---- Consent & access --------------------------------------------------
class Consent(TimeStampedModel):
    granter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="consents_granted")
    grantee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="consents_received")
    scope = models.CharField(max_length=20, choices=ConsentScope.choices)
    granted_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=300, blank=True)
    class Meta:
        ordering = ["-granted_at"]

    def is_active(self):
        if self.revoked_at: return False
        if self.expires_at and self.expires_at < timezone.now(): return False
        return True


class AccessLog(TimeStampedModel):
    ACCESS_KINDS = [
        ("view", "View"), ("create", "Create"), ("update", "Update"),
        ("delete", "Delete"), ("export", "Export"), ("emergency", "Emergency Override"),
    ]
    accessed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="health_access_logs")
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="access_to_my_data")
    record_type = models.CharField(max_length=60)
    record_id = models.UUIDField(null=True, blank=True)
    access_kind = models.CharField(max_length=20, choices=ACCESS_KINDS, default="view")
    reason = models.CharField(max_length=200, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=400, blank=True)
    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["patient","-created_at"]),
                   models.Index(fields=["accessed_by","-created_at"])]


# ---- Appointments & consultations -------------------------------------
class Appointment(TimeStampedModel):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="appointments")
    provider = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                  related_name="provider_appointments")
    kind = models.CharField(max_length=20, choices=AppointmentKind.choices,
                             default=AppointmentKind.VIRTUAL)
    state = models.CharField(max_length=20, choices=AppointmentState.choices,
                              default=AppointmentState.REQUESTED)
    scheduled_for = models.DateTimeField()
    duration_minutes = models.IntegerField(default=20)
    reason_for_visit = models.TextField(blank=True)
    patient_notes = models.TextField(blank=True)
    class Meta:
        ordering = ["-scheduled_for"]


class Consultation(TimeStampedModel):
    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE,
                                        related_name="consultation")
    clinical_note = models.TextField(blank=True)
    assessment = models.TextField(blank=True)
    plan = models.TextField(blank=True)
    ai_generated_note = models.BooleanField(default=False)
    ai_model = models.CharField(max_length=100, blank=True)
    finalized = models.BooleanField(default=False)


# ---- Health records ----------------------------------------------------
class HealthRecord(TimeStampedModel):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="health_records")
    kind = models.CharField(max_length=20, choices=RecordKind.choices)
    title = models.CharField(max_length=300)
    recorded_on = models.DateField(default=timezone.localdate)
    summary = models.TextField(blank=True)
    raw_data = models.JSONField(default=dict, blank=True)
    source = models.CharField(max_length=120, blank=True,
        help_text="e.g. hospital, lab, wearable")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="records_recorded")
    visibility = models.CharField(max_length=20, choices=Visibility.choices,
                                   default=Visibility.PRIVATE)
    class Meta:
        ordering = ["-recorded_on", "-created_at"]
        indexes = [models.Index(fields=["patient","kind","-recorded_on"])]


class Medication(TimeStampedModel):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="medications")
    name = models.CharField(max_length=200)
    dose = models.CharField(max_length=100, blank=True)
    frequency = models.CharField(max_length=100, blank=True)
    route = models.CharField(max_length=40, blank=True)
    started_on = models.DateField(null=True, blank=True)
    ended_on = models.DateField(null=True, blank=True)
    prescriber = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True,
                                    related_name="prescribed_medications")
    notes = models.TextField(blank=True)
    visibility = models.CharField(max_length=20, choices=Visibility.choices,
                                   default=Visibility.PROVIDERS)
    class Meta: ordering = ["-started_on", "name"]


class Vaccination(TimeStampedModel):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="vaccinations")
    vaccine = models.CharField(max_length=120)
    dose = models.CharField(max_length=40, blank=True)
    administered_on = models.DateField()
    lot_number = models.CharField(max_length=80, blank=True)
    administered_by = models.CharField(max_length=200, blank=True)
    visibility = models.CharField(max_length=20, choices=Visibility.choices,
                                   default=Visibility.PROVIDERS)
    class Meta: ordering = ["-administered_on"]


# ---- Wellness ----------------------------------------------------------
class WellnessEntry(TimeStampedModel):
    ENTRY_KINDS = [
        ("fitness","Fitness"), ("nutrition","Nutrition"), ("sleep","Sleep"),
        ("stress","Stress"), ("mood","Mood"), ("substance","Substance Use"),
    ]
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="wellness_entries")
    kind = models.CharField(max_length=20, choices=ENTRY_KINDS)
    occurred_on = models.DateField(default=timezone.localdate)
    value = models.FloatField(null=True, blank=True,
        help_text="Numeric value — minutes of exercise, hours of sleep, etc.")
    unit = models.CharField(max_length=20, blank=True)
    notes = models.TextField(blank=True)
    visibility = models.CharField(max_length=20, choices=Visibility.choices,
                                   default=Visibility.PRIVATE)
    class Meta:
        ordering = ["-occurred_on", "-created_at"]


class WellnessGoal(TimeStampedModel):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="wellness_goals")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    target_date = models.DateField(null=True, blank=True)
    target_value = models.FloatField(null=True, blank=True)
    current_value = models.FloatField(null=True, blank=True)
    unit = models.CharField(max_length=20, blank=True)
    achieved = models.BooleanField(default=False)


# ---- Chronic care ------------------------------------------------------
class ChronicCondition(TimeStampedModel):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="chronic_conditions")
    kind = models.CharField(max_length=30, choices=ChronicConditionKind.choices)
    label = models.CharField(max_length=200, blank=True)
    diagnosed_on = models.DateField(null=True, blank=True)
    care_plan = models.TextField(blank=True)
    target_metrics = models.JSONField(default=dict, blank=True)
    active = models.BooleanField(default=True)
    visibility = models.CharField(max_length=20, choices=Visibility.choices,
                                   default=Visibility.PROVIDERS)
    class Meta:
        ordering = ["-created_at"]


class CarePlan(TimeStampedModel):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="care_plans")
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    goals = models.JSONField(default=list, blank=True)
    team = models.JSONField(default=list, blank=True)
    review_date = models.DateField(null=True, blank=True)
    visibility = models.CharField(max_length=20, choices=Visibility.choices,
                                   default=Visibility.PROVIDERS)
    class Meta: ordering = ["-created_at"]


# ---- Mental health -----------------------------------------------------
class MentalHealthScreening(TimeStampedModel):
    INSTRUMENTS = [("phq9","PHQ-9 (Depression)"), ("gad7","GAD-7 (Anxiety)"),
                    ("pss","Perceived Stress Scale"), ("custom","Custom")]

    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="mental_health_screens")
    instrument = models.CharField(max_length=20, choices=INSTRUMENTS)
    score = models.IntegerField()
    risk_level = models.CharField(max_length=10, choices=RiskLevel.choices,
                                   default=RiskLevel.GREEN)
    answers = models.JSONField(default=list, blank=True)
    interpreted_summary = models.TextField(blank=True)
    visibility = models.CharField(max_length=20, choices=Visibility.choices,
                                   default=Visibility.PRIVATE)
    class Meta: ordering = ["-created_at"]


# ---- Public health -----------------------------------------------------
class PublicHealthAlert(TimeStampedModel):
    ALERT_KINDS = [("outbreak","Outbreak"),("advisory","Advisory"),
                    ("surveillance","Surveillance"),("vaccination","Vaccination Campaign")]
    title = models.CharField(max_length=300)
    body = models.TextField()
    kind = models.CharField(max_length=20, choices=ALERT_KINDS, default="advisory")
    region = models.CharField(max_length=200, blank=True)
    severity = models.CharField(max_length=10, choices=RiskLevel.choices,
                                 default=RiskLevel.YELLOW)
    issued_by = models.CharField(max_length=200, blank=True)
    issued_on = models.DateField(default=timezone.localdate)
    expires_on = models.DateField(null=True, blank=True)
    tags = models.JSONField(default=list, blank=True)
    class Meta:
        ordering = ["-issued_on", "-created_at"]


# ---- Knowledge commons -------------------------------------------------
class KnowledgePost(TimeStampedModel):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="health_knowledge_posts")
    title = models.CharField(max_length=300)
    body = models.TextField()
    tags = models.JSONField(default=list, blank=True)
    is_expert = models.BooleanField(default=False)
    is_evidence_summary = models.BooleanField(default=False)
    is_ai_assisted = models.BooleanField(default=False)
    view_count = models.IntegerField(default=0)
    score = models.IntegerField(default=0)
    class Meta: ordering = ["-created_at"]


# ---- Clinical trials ---------------------------------------------------
class ClinicalTrial(TimeStampedModel):
    title = models.CharField(max_length=400)
    description = models.TextField(blank=True)
    condition = models.CharField(max_length=200)
    state = models.CharField(max_length=20, choices=TrialState.choices,
                              default=TrialState.RECRUITING)
    sponsor = models.CharField(max_length=200, blank=True)
    region = models.CharField(max_length=200, blank=True)
    eligibility = models.TextField(blank=True)
    enrollment_target = models.IntegerField(null=True, blank=True)
    enrollment_current = models.IntegerField(default=0)
    contact_email = models.EmailField(blank=True)
    registry_url = models.URLField(blank=True)
    tags = models.JSONField(default=list, blank=True)
    class Meta: ordering = ["-created_at"]


# ---- Precision ---------------------------------------------------------
class PrecisionProfile(TimeStampedModel):
    patient = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name="precision_profile")
    genomic_data = models.JSONField(default=dict, blank=True,
        help_text="Summary-level genomic risk factors (no raw sequences here)")
    wearable_data = models.JSONField(default=dict, blank=True)
    environmental_factors = models.JSONField(default=list, blank=True)
    risk_scores = models.JSONField(default=dict, blank=True,
        help_text="category -> score (0..1)")
    consented = models.BooleanField(default=False,
        help_text="Patient has explicitly consented to precision analytics")
    visibility = models.CharField(max_length=20, choices=Visibility.choices,
                                   default=Visibility.PRIVATE)


# ---- AI contributions --------------------------------------------------
class AIContribution(TimeStampedModel):
    ACTIONS = [
        ("explain","Explain Health Info"),
        ("symptoms","Symptom Guidance"),
        ("lab_review","Lab Result Review"),
        ("medication","Medication Info"),
        ("care_pathway","Care Pathway"),
        ("triage","Triage / Risk Assessment"),
        ("summarize","Summarize Records"),
        ("wellness_coach","Wellness Coaching"),
        ("clinical_note","Clinical Note Draft"),
        ("literature","Literature Summary"),
    ]
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                 null=True, blank=True,
                                 related_name="ai_health_contributions_about")
    invoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True,
                                    related_name="ai_health_invocations")
    action = models.CharField(max_length=30, choices=ACTIONS)
    model = models.CharField(max_length=100)
    provider = models.CharField(max_length=100, default="ollama")
    prompt = models.TextField(blank=True)
    body = models.TextField()
    risk_level = models.CharField(max_length=10, choices=RiskLevel.choices,
                                   default=RiskLevel.GREEN)
    escalated = models.BooleanField(default=False)
    class Meta: ordering = ["-created_at"]


# ---- Reputation --------------------------------------------------------
class ReputationEvent(TimeStampedModel):
    DOMAINS = [
        ("care","Care Quality"),("knowledge","Health Knowledge"),
        ("community","Community Support"),("research","Health Research"),
        ("wellness","Wellness Coaching"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="health_reputation")
    delta = models.IntegerField()
    domain = models.CharField(max_length=20, choices=DOMAINS, default="care")
    reason = models.CharField(max_length=64)
    target_type = models.CharField(max_length=32, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    class Meta: ordering = ["-created_at"]


# ---- Audit (general) ---------------------------------------------------
class AuditLog(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="health_audit_logs", on_delete=models.SET_NULL,
                             null=True, blank=True)
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    original_value = models.JSONField(default=dict, blank=True)
    modified_value = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    class Meta: ordering = ["-created_at"]
