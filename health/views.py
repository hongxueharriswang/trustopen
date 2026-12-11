import asyncio
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum, Q
from django.http import Http404, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone

from accounts.models import User
from .models import (
    PatientProfile, CaregiverLink, ProviderProfile, Consent, AccessLog,
    Appointment, Consultation, HealthRecord, Medication, Vaccination,
    WellnessEntry, WellnessGoal, ChronicCondition, CarePlan,
    MentalHealthScreening, PublicHealthAlert, KnowledgePost, ClinicalTrial,
    PrecisionProfile, AIContribution, RiskLevel,
)
from .ollama_client import OllamaClient
from .reputation import award, POINTS


RIBBON = [
    # stage -> list of apps
    ("Prevent", [
        ("portal",       "My Health",       "/me/",           "#0891B2"),
        ("assistant",    "AI Assistant",    "/assistant/",    "#059669"),
        ("wellness",     "Wellness",        "/wellness/",     "#0891B2"),
    ]),
    ("Care", [
        ("clinic",       "Virtual Care",    "/clinic/",       "#0891B2"),
        ("coordination", "Care Coordination","/coordination/","#059669"),
    ]),
    ("Manage", [
        ("chronic",      "Chronic Care",    "/chronic/",      "#0891B2"),
        ("precision",    "Precision",       "/precision/",    "#059669"),
    ]),
    ("Support", [
        ("mental",       "Mental Health",   "/mental-health/","#059669"),
        ("knowledge",    "Knowledge",       "/knowledge/",    "#0891B2"),
    ]),
    ("Research", [
        ("public",       "Public Health",   "/public-health/","#0891B2"),
        ("trials",       "Clinical Trials", "/trials/",       "#059669"),
    ]),
    ("Portal", [
        ("provider",     "Provider Portal", "/provider/",     "#DC2626"),
    ]),
]

FLAT_APPS = {slug: {"label": label, "accent": accent}
             for _, apps in RIBBON for slug, label, _, accent in apps}


def _models():
    try: return asyncio.run(OllamaClient().list_model_names())
    except Exception: return ["llama3"]


def _ctx(request, active_slug):
    return {"ribbon": RIBBON, "active_slug": active_slug, "models": _models()}


def home(request):
    stats = {
        "patients":       PatientProfile.objects.count(),
        "providers":      ProviderProfile.objects.count(),
        "appointments":   Appointment.objects.count(),
        "active_alerts":  PublicHealthAlert.objects.filter(
                              expires_on__gte=timezone.localdate()).count(),
    }
    recent_alerts = PublicHealthAlert.objects.filter(
        expires_on__gte=timezone.localdate())[:3]
    ctx = _ctx(request, "home")
    ctx.update({"stats": stats, "recent_alerts": recent_alerts,
                 "apps": FLAT_APPS})
    return render(request, "health/home.html", ctx)


# ---- Patient portal ----------------------------------------------------
@login_required
def patient_portal(request):
    profile, _ = PatientProfile.objects.get_or_create(user=request.user)
    records = HealthRecord.objects.filter(patient=request.user)[:10]
    meds = Medication.objects.filter(patient=request.user)[:10]
    vaccinations = Vaccination.objects.filter(patient=request.user)[:5]
    wellness = WellnessEntry.objects.filter(patient=request.user)[:10]
    goals = WellnessGoal.objects.filter(patient=request.user)[:5]
    chronic = ChronicCondition.objects.filter(patient=request.user, active=True)
    care_plans = CarePlan.objects.filter(patient=request.user)[:5]
    caregivers = CaregiverLink.objects.filter(patient=request.user, active=True)
    consents = Consent.objects.filter(granter=request.user, revoked_at__isnull=True)
    access_log = AccessLog.objects.filter(patient=request.user)[:15]
    ctx = _ctx(request, "portal")
    ctx.update({
        "profile": profile, "records": records, "meds": meds,
        "vaccinations": vaccinations, "wellness": wellness, "goals": goals,
        "chronic": chronic, "care_plans": care_plans,
        "caregivers": caregivers, "consents": consents,
        "access_log": access_log,
    })
    return render(request, "health/patient_portal.html", ctx)


@login_required
def patient_profile_edit(request):
    profile, _ = PatientProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        profile.preferred_name = request.POST.get("preferred_name", "").strip()
        profile.pronouns = request.POST.get("pronouns", "").strip()
        profile.blood_type = request.POST.get("blood_type", "").strip()
        try:
            if request.POST.get("height_cm"):
                profile.height_cm = float(request.POST["height_cm"])
            if request.POST.get("weight_kg"):
                profile.weight_kg = float(request.POST["weight_kg"])
        except (ValueError, TypeError):
            pass
        profile.primary_language = request.POST.get("primary_language", "").strip()
        profile.region = request.POST.get("region", "").strip()
        profile.emergency_contact_name  = request.POST.get("emergency_contact_name", "").strip()
        profile.emergency_contact_phone = request.POST.get("emergency_contact_phone", "").strip()
        profile.allergies_summary = [x.strip() for x in
            (request.POST.get("allergies") or "").split(",") if x.strip()]
        profile.family_history = [x.strip() for x in
            (request.POST.get("family_history") or "").splitlines() if x.strip()]
        profile.save()
        return redirect("health-patient-portal")
    return render(request, "health/profile_form.html",
                   {"profile": profile, **_ctx(request, "portal")})


@login_required
def record_create(request):
    if request.method == "POST":
        HealthRecord.objects.create(
            patient=request.user,
            kind=request.POST.get("kind", "note"),
            title=request.POST.get("title", "").strip(),
            summary=request.POST.get("summary", "").strip(),
            recorded_by=request.user,
            visibility=request.POST.get("visibility", "private"),
        )
        AccessLog.objects.create(
            accessed_by=request.user, patient=request.user,
            record_type="HealthRecord", access_kind="create",
            ip_address=request.META.get("REMOTE_ADDR"),
        )
        return redirect("health-patient-portal")
    return render(request, "health/record_form.html", _ctx(request, "portal"))


@login_required
def medication_create(request):
    if request.method == "POST":
        Medication.objects.create(
            patient=request.user,
            name=request.POST.get("name", "").strip(),
            dose=request.POST.get("dose", "").strip(),
            frequency=request.POST.get("frequency", "").strip(),
            route=request.POST.get("route", "").strip(),
            notes=request.POST.get("notes", "").strip(),
            visibility=request.POST.get("visibility", "providers"),
        )
        return redirect("health-patient-portal")
    return render(request, "health/medication_form.html", _ctx(request, "portal"))


# ---- AI Health Assistant ----------------------------------------------
@login_required
def ai_assistant(request):
    recent = AIContribution.objects.filter(
        invoked_by=request.user).order_by("-created_at")[:15]
    return render(request, "health/ai_assistant.html", {
        **_ctx(request, "assistant"),
        "history": recent,
    })


# ---- Virtual care -----------------------------------------------------
@login_required
def clinic(request):
    u = request.user
    my_appointments = Appointment.objects.filter(patient=u).select_related("provider")
    upcoming = my_appointments.filter(state__in=["requested","confirmed","in_progress"])
    past     = my_appointments.filter(state__in=["completed","cancelled","no_show"])[:10]
    # Suggested providers — public profile, accepting new patients
    providers = ProviderProfile.objects.filter(
        is_public=True, accepting_new_patients=True).select_related("user")[:20]
    return render(request, "health/clinic.html", {
        **_ctx(request, "clinic"),
        "upcoming": upcoming, "past": past, "providers": providers,
    })


@login_required
def appointment_request(request, provider_id):
    prov = get_object_or_404(User, id=provider_id, account_kind="provider")
    if request.method == "POST":
        try:
            scheduled = timezone.datetime.fromisoformat(
                request.POST["scheduled_for"]).astimezone(timezone.get_current_timezone())
        except Exception:
            return render(request, "health/appointment_form.html", {
                "provider": prov, "error": "Invalid date/time.",
                **_ctx(request, "clinic"),
            })
        Appointment.objects.create(
            patient=request.user, provider=prov,
            kind=request.POST.get("kind", "virtual"),
            scheduled_for=scheduled,
            reason_for_visit=request.POST.get("reason_for_visit", "").strip(),
        )
        return redirect("health-clinic")
    return render(request, "health/appointment_form.html", {
        "provider": prov, **_ctx(request, "clinic"),
    })


@login_required
def appointment_detail(request, pk):
    ap = get_object_or_404(Appointment, id=pk)
    if request.user not in (ap.patient, ap.provider):
        raise Http404
    consultation = getattr(ap, "consultation", None)
    return render(request, "health/appointment_detail.html", {
        **_ctx(request, "clinic"),
        "appointment": ap, "consultation": consultation,
    })


# ---- Care coordination -------------------------------------------------
@login_required
def coordination(request):
    u = request.user
    care_plans = CarePlan.objects.filter(patient=u)
    chronic = ChronicCondition.objects.filter(patient=u, active=True)
    # Providers the patient has consented to share records with
    consents = Consent.objects.filter(
        granter=u, scope="read_records", revoked_at__isnull=True)
    shared_with = [c.grantee for c in consents]
    return render(request, "health/coordination.html", {
        **_ctx(request, "coordination"),
        "care_plans": care_plans, "chronic": chronic, "shared_with": shared_with,
    })


@login_required
def care_plan_create(request):
    if request.method == "POST":
        cp = CarePlan.objects.create(
            patient=request.user,
            title=request.POST.get("title", "").strip(),
            body=request.POST.get("body", "").strip(),
            goals=[g.strip() for g in
                   (request.POST.get("goals") or "").splitlines() if g.strip()],
            visibility=request.POST.get("visibility", "providers"),
        )
        award(request.user, POINTS["care_plan_create"], "care_plan_create",
              domain="care", target_type="care_plan", target_id=cp.id)
        return redirect("health-coordination")
    return render(request, "health/care_plan_form.html", _ctx(request, "coordination"))


# ---- Chronic care ------------------------------------------------------
@login_required
def chronic(request):
    conditions = ChronicCondition.objects.filter(patient=request.user)
    return render(request, "health/chronic.html", {
        **_ctx(request, "chronic"), "conditions": conditions,
    })


@login_required
def chronic_create(request):
    if request.method == "POST":
        ChronicCondition.objects.create(
            patient=request.user,
            kind=request.POST.get("kind", "diabetes"),
            label=request.POST.get("label", "").strip(),
            care_plan=request.POST.get("care_plan", "").strip(),
            visibility=request.POST.get("visibility", "providers"),
        )
        return redirect("health-chronic")
    return render(request, "health/chronic_form.html", _ctx(request, "chronic"))


# ---- Wellness ----------------------------------------------------------
@login_required
def wellness(request):
    entries = WellnessEntry.objects.filter(patient=request.user)[:30]
    goals = WellnessGoal.objects.filter(patient=request.user)
    return render(request, "health/wellness.html", {
        **_ctx(request, "wellness"), "entries": entries, "goals": goals,
    })


@login_required
def wellness_entry_create(request):
    if request.method == "POST":
        WellnessEntry.objects.create(
            patient=request.user,
            kind=request.POST.get("kind", "fitness"),
            value=float(request.POST["value"]) if request.POST.get("value") else None,
            unit=request.POST.get("unit", "").strip(),
            notes=request.POST.get("notes", "").strip(),
        )
        return redirect("health-wellness")
    return render(request, "health/wellness_entry_form.html", _ctx(request, "wellness"))


# ---- Mental health -----------------------------------------------------
@login_required
def mental_health(request):
    screens = MentalHealthScreening.objects.filter(patient=request.user)[:10]
    # Surface a RED-flagged screen if recent
    urgent = [s for s in screens if s.risk_level == "red"][:1]
    return render(request, "health/mental_health.html", {
        **_ctx(request, "mental"), "screens": screens, "urgent": urgent,
    })


@login_required
def screening_create(request):
    if request.method == "POST":
        instrument = request.POST.get("instrument", "phq9")
        answers = []
        total = 0
        for i in range(1, 10):
            v = request.POST.get(f"q{i}")
            if v is not None:
                try: iv = int(v)
                except ValueError: iv = 0
                answers.append(iv)
                total += iv
        risk = "green"
        if instrument == "phq9":
            if total >= 20: risk = "red"
            elif total >= 10: risk = "yellow"
        elif instrument == "gad7":
            if total >= 15: risk = "red"
            elif total >= 10: risk = "yellow"
        MentalHealthScreening.objects.create(
            patient=request.user,
            instrument=instrument, score=total, risk_level=risk,
            answers=answers,
        )
        award(request.user, POINTS["screening_complete"],
              "screening_complete", domain="wellness",
              target_type="screening")
        return redirect("health-mental-health")
    return render(request, "health/screening_form.html", _ctx(request, "mental"))


# ---- Public health -----------------------------------------------------
def public_health(request):
    alerts = PublicHealthAlert.objects.filter(
        expires_on__gte=timezone.localdate())
    stats = {
        "alerts": alerts.count(),
        "outbreaks": alerts.filter(kind="outbreak").count(),
        "regions": alerts.values("region").distinct().count(),
    }
    return render(request, "health/public_health.html", {
        **_ctx(request, "public"), "alerts": alerts, "stats": stats,
    })


# ---- Knowledge commons -------------------------------------------------
def knowledge(request):
    qs = KnowledgePost.objects.select_related("author")
    if q := request.GET.get("q"):
        qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
    return render(request, "health/knowledge.html", {
        **_ctx(request, "knowledge"), "posts": qs[:50], "filter_q": q or "",
    })


@login_required
def knowledge_create(request):
    if request.method == "POST":
        p = KnowledgePost.objects.create(
            author=request.user,
            title=request.POST.get("title", "").strip(),
            body=request.POST.get("body", "").strip(),
            tags=[t.strip().lower() for t in
                  (request.POST.get("tags") or "").split(",") if t.strip()],
            is_evidence_summary=request.POST.get("is_evidence_summary") == "on",
        )
        award(request.user, POINTS["knowledge_post"], "knowledge_post",
              domain="knowledge", target_type="knowledge_post", target_id=p.id)
        return redirect("health-knowledge")
    return render(request, "health/knowledge_form.html", _ctx(request, "knowledge"))


# ---- Clinical trials ---------------------------------------------------
def trials(request):
    qs = ClinicalTrial.objects.all()
    if s := request.GET.get("state"): qs = qs.filter(state=s)
    if c := request.GET.get("condition"):
        qs = qs.filter(condition__icontains=c)
    return render(request, "health/trials.html", {
        **_ctx(request, "trials"), "trials": qs,
        "filter_state": s or "", "filter_condition": c or "",
    })


# ---- Provider portal ---------------------------------------------------
@login_required
def provider_portal(request):
    if request.user.account_kind != "provider":
        return render(request, "health/provider_portal.html", {
            **_ctx(request, "provider"),
            "not_provider": True,
        })
    u = request.user
    todays_appointments = Appointment.objects.filter(
        provider=u, scheduled_for__date=timezone.localdate())
    upcoming = Appointment.objects.filter(
        provider=u, scheduled_for__gte=timezone.now()
    ).select_related("patient")[:10]
    # Patients who have consented to this provider reading records
    consents = Consent.objects.filter(grantee=u, scope="read_records",
                                       revoked_at__isnull=True)
    patient_ids = [c.granter_id for c in consents]
    patients = User.objects.filter(id__in=patient_ids)
    return render(request, "health/provider_portal.html", {
        **_ctx(request, "provider"),
        "todays_appointments": todays_appointments,
        "upcoming": upcoming, "patients": patients,
    })


@login_required
def provider_patient_detail(request, user_id):
    if request.user.account_kind != "provider":
        raise Http404
    patient = get_object_or_404(User, id=user_id)
    # Verify consent
    has_consent = Consent.objects.filter(
        granter=patient, grantee=request.user, scope="read_records",
        revoked_at__isnull=True,
    ).exists()
    if not has_consent:
        raise Http404
    records = HealthRecord.objects.filter(
        patient=patient, visibility__in=["providers","research"])[:20]
    meds = Medication.objects.filter(
        patient=patient, visibility__in=["providers","research"])[:20]
    # Log the access
    AccessLog.objects.create(
        accessed_by=request.user, patient=patient,
        record_type="ProviderPortalView", access_kind="view",
        reason="provider portal",
        ip_address=request.META.get("REMOTE_ADDR"),
    )
    return render(request, "health/provider_patient.html", {
        **_ctx(request, "provider"),
        "patient": patient, "records": records, "meds": meds,
    })


# ---- Precision health --------------------------------------------------
@login_required
def precision(request):
    profile, _ = PrecisionProfile.objects.get_or_create(patient=request.user)
    return render(request, "health/precision.html", {
        **_ctx(request, "precision"), "profile": profile,
    })


@login_required
def precision_edit(request):
    profile, _ = PrecisionProfile.objects.get_or_create(patient=request.user)
    if request.method == "POST":
        profile.consented = request.POST.get("consented") == "on"
        profile.environmental_factors = [x.strip() for x in
            (request.POST.get("environmental_factors") or "").splitlines() if x.strip()]
        profile.wearable_data = {
            "source": request.POST.get("wearable_source", "").strip(),
            "notes":  request.POST.get("wearable_notes", "").strip(),
        }
        profile.save()
        return redirect("health-precision")
    return render(request, "health/precision_form.html", {
        **_ctx(request, "precision"), "profile": profile,
    })


# ---- Consent management -----------------------------------------------
@login_required
def consent_list(request):
    given = Consent.objects.filter(granter=request.user).select_related("grantee")
    received = Consent.objects.filter(grantee=request.user).select_related("granter")
    return render(request, "health/consent_list.html", {
        **_ctx(request, "portal"), "given": given, "received": received,
    })


@login_required
def consent_create(request):
    if request.method == "POST":
        try:
            grantee_username = request.POST["grantee_username"].strip()
            grantee = User.objects.get(username=grantee_username)
        except (KeyError, User.DoesNotExist):
            return render(request, "health/consent_form.html", {
                "error": "User not found.",
                **_ctx(request, "portal"),
            })
        Consent.objects.create(
            granter=request.user, grantee=grantee,
            scope=request.POST.get("scope", "read_records"),
            notes=request.POST.get("notes", "").strip(),
        )
        return redirect("health-consent-list")
    return render(request, "health/consent_form.html", _ctx(request, "portal"))


@login_required
def consent_revoke(request, pk):
    c = get_object_or_404(Consent, id=pk, granter=request.user)
    c.revoked_at = timezone.now()
    c.save(update_fields=["revoked_at", "updated_at"])
    return redirect("health-consent-list")
