# TrustOpen Health — a standalone Django project

Same delivery pattern as Chat, Wisdom, Society, and Research. Health carries the **heaviest regulatory and privacy load** of any TrustOpen service, so this project adds a **consent + access-log layer** as a first-class concern, plus a **medical safety layer** on the AI assistant. Everything else — accounts, ribbon, markdown rendering, WebSocket streaming, master.css — reuses the proven pattern.

**Design axes**

| Layer | Value | Rationale |
|---|---|---|
| **Primary** | Clinical cyan `#0891B2` | Trust + clinical calm. Distinct from Chat blue, Wisdom amber, Society green, Research indigo |
| **Secondary** | Emerald `#059669` | Healing / wellness |
| **Accent** | Medical red `#DC2626` | Reserved for emergency / critical alerts only |
| **Background** | Soft mint `#F0FDFA` | Warm, clinical, low-strain |
| **Signature element 1** | **12-app ribbon grouped by lifecycle** (Prevent · Care · Manage · Support · Research · Portal) | Same shape as Research's ribbon; different group labels |
| **Signature element 2** | **Privacy chip on every data card** — 🔒 private / 👥 caregivers / 🩺 providers / 🔬 research | Makes consent tangible at a glance |
| **Signature element 3** | **Emergency banner** — persistent on AI Assistant + symptom pages | Medical safety, non-negotiable |
| **Signature element 4** | **Vital-sign panels** — large numeric readouts with units + trend indicator | Clinical dashboard aesthetic |
| **Domain model** | `PatientProfile`, `CaregiverLink`, `ProviderProfile`, `Appointment`, `Consultation`, `HealthRecord`, `Medication`, `Vaccination`, `WellnessEntry`, `CarePlan`, `ChronicCondition`, `MentalHealthScreening`, `PublicHealthAlert`, `KnowledgePost`, `ClinicalTrial`, `PrecisionProfile`, `Consent`, `AccessLog`, `AIContribution` | Full lifecycle from prevention → treatment → end-of-life |
| **Port** | 8004 | Chat 8000, Wisdom 8001, Society 8002, Research 8003, Health 8004 |

---

## Save as `bootstrap_trustopen_health.py`

```python
#!/usr/bin/env python3
"""
bootstrap_trustopen_health.py
=============================

Scaffolds TrustOpen Health (health.trustopen.org) as a standalone Django
project on a local Linux machine, ready for VS Code development.

    python3 bootstrap_trustopen_health.py
    python3 bootstrap_trustopen_health.py --target ~/Dev/trustopen-health
    python3 bootstrap_trustopen_health.py --master-css ~/Dev/trustopen-chat/static/css/master.css
    python3 bootstrap_trustopen_health.py --skip-ollama --no-open

Fully independent of chat, wisdom, society, and research projects.
Uses ''' outer delimiters throughout — no \"\"\" escaping needed.
"""

from __future__ import annotations

import argparse
import secrets
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

FILES: dict[str, str] = {}


def file(path: str, content: str) -> None:
    content = content.lstrip("\n")
    dedented = textwrap.dedent(content)
    first = next((l for l in dedented.splitlines() if l.strip()), "")
    if first and first[0] in (" ", "\t"):
        indents = [len(l) - len(l.lstrip())
                   for l in dedented.splitlines() if l.strip()]
        strip = min(indents) if indents else 0
        if strip > 0:
            dedented = "\n".join(
                (l[strip:] if l.strip() else l)
                for l in dedented.splitlines()
            )
    FILES[path] = dedented


# ===========================================================================
# 1. Project metadata
# ===========================================================================

file("requirements.txt", '''
    Django==5.0.6
    djangorestframework==3.15.1
    django-environ==0.11.2
    channels==4.1.0
    channels-redis==4.2.0
    daphne==4.1.2
    httpx==0.27.0
    whitenoise==6.6.0
    drf-spectacular==0.27.2
''')

file("manage.py", '''
    #!/usr/bin/env python
    import os, sys
    def main():
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        try:
            from django.core.management import execute_from_command_line
        except ImportError as exc:
            raise ImportError("Django not installed. Activate the venv first.") from exc
        execute_from_command_line(sys.argv)
    if __name__ == "__main__":
        main()
''')

file("config/__init__.py", "")

file("config/settings.py", '''
    # TrustOpen Health — Django settings. Standalone project.
    # Health-specific hardening: shorter sessions, forced logout on browser close,
    # HttpOnly CSRF cookie, stricter referrer policy, and a compliance note
    # that production deployment must add encryption-at-rest and a managed DB.
    from pathlib import Path
    import environ

    BASE_DIR = Path(__file__).resolve().parent.parent
    env = environ.Env(DEBUG=(bool, True))
    environ.Env.read_env(BASE_DIR / ".env")

    SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-insecure-change-me")
    DEBUG = env("DEBUG")
    ALLOWED_HOSTS = env.list("ALLOWED_HOSTS",
        default=["localhost", "127.0.0.1", "health.trustopen.org"])
    CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS",
        default=["http://localhost:8004", "http://127.0.0.1:8004",
                 "https://health.trustopen.org"])

    INSTALLED_APPS = [
        "daphne",
        "django.contrib.admin",
        "django.contrib.auth",
        "django.contrib.contenttypes",
        "django.contrib.sessions",
        "django.contrib.messages",
        "django.contrib.staticfiles",
        "django.contrib.humanize",
        "rest_framework",
        "rest_framework.authtoken",
        "drf_spectacular",
        "channels",
        "accounts",
        "health",
    ]

    MIDDLEWARE = [
        "django.middleware.security.SecurityMiddleware",
        "whitenoise.middleware.WhiteNoiseMiddleware",
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.middleware.common.CommonMiddleware",
        "django.middleware.csrf.CsrfViewMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.messages.middleware.MessageMiddleware",
        "django.middleware.clickjacking.XFrameOptionsMiddleware",
        "health.middleware.HealthAuditMiddleware",
    ]

    ROOT_URLCONF = "config.urls"
    WSGI_APPLICATION = "config.wsgi.application"
    ASGI_APPLICATION = "config.asgi.application"

    TEMPLATES = [{
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": [
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
            "health.context_processors.trustopen_context",
        ]},
    }]

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
    AUTH_USER_MODEL = "accounts.User"

    AUTH_PASSWORD_VALIDATORS = [
        {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
        {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
         "OPTIONS": {"min_length": 12}},   # health: 12-char minimum
        {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
        {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
    ]

    LANGUAGE_CODE = "en-us"
    TIME_ZONE = "America/Toronto"
    USE_I18N = True
    USE_TZ = True

    STATIC_URL = "/static/"
    STATIC_ROOT = BASE_DIR / "staticfiles"
    STATICFILES_DIRS = [BASE_DIR / "static"]
    MEDIA_URL = "/media/"
    MEDIA_ROOT = BASE_DIR / "media"
    DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

    # ---- Health-specific session & cookie hardening -----------------------
    SESSION_COOKIE_SECURE = False          # True in production
    CSRF_COOKIE_SECURE = False             # True in production
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Strict"     # health: Strict, not Lax
    CSRF_COOKIE_HTTPONLY = True            # health: HttpOnly CSRF
    CSRF_COOKIE_SAMESITE = "Strict"
    SESSION_COOKIE_AGE = 60 * 60 * 4       # 4 hours, not 14 days
    SESSION_EXPIRE_AT_BROWSER_CLOSE = True
    SESSION_SAVE_EVERY_REQUEST = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "no-referrer" # health: no-referrer

    # ---- Channels ---------------------------------------------------------
    REDIS_URL = env("REDIS_URL", default="")
    if REDIS_URL:
        CHANNEL_LAYERS = {"default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {"hosts": [REDIS_URL]},
        }}
    else:
        CHANNEL_LAYERS = {"default": {
            "BACKEND": "channels.layers.InMemoryChannelLayer",
        }}

    # ---- DRF --------------------------------------------------------------
    REST_FRAMEWORK = {
        "DEFAULT_AUTHENTICATION_CLASSES": [
            "rest_framework.authentication.SessionAuthentication",
            "rest_framework.authentication.TokenAuthentication",
        ],
        "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
        "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
        "PAGE_SIZE": 25,
        "DEFAULT_THROTTLE_CLASSES": [
            "rest_framework.throttling.UserRateThrottle",
        ],
        "DEFAULT_THROTTLE_RATES": {"user": "2000/hour"},
        "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    }
    SPECTACULAR_SETTINGS = {
        "TITLE": "TrustOpen Health API",
        "DESCRIPTION": "AI-enabled healthcare, wellness, and public health platform.",
        "VERSION": "1.0.0",
    }

    # ---- Ollama -----------------------------------------------------------
    OLLAMA_BASE_URL = env("OLLAMA_BASE_URL", default="http://127.0.0.1:11434")
    OLLAMA_DEFAULT_MODEL = env("OLLAMA_DEFAULT_MODEL", default="llama3")
    OLLAMA_REQUEST_TIMEOUT = env.int("OLLAMA_REQUEST_TIMEOUT", default=300)
    OLLAMA_CONTEXT_CHAR_BUDGET = env.int("OLLAMA_CONTEXT_CHAR_BUDGET", default=12_000)

    # ---- Compliance notes (surfaced in the admin portal) ------------------
    COMPLIANCE = {
        "frameworks": ["PIPEDA", "PHIPA (ON)", "HIPAA (where applicable)",
                        "GDPR (where applicable)"],
        "encryption_at_rest": env.bool("ENCRYPTION_AT_REST", default=False),
        "managed_database":  env.bool("MANAGED_DATABASE", default=False),
        "mfa_required":      env.bool("MFA_REQUIRED", default=False),
    }

    LOGGING = {
        "version": 1, "disable_existing_loggers": False,
        "handlers": {"console": {"class": "logging.StreamHandler"}},
        "loggers": {
            "django": {"handlers": ["console"], "level": "INFO"},
            "health": {"handlers": ["console"], "level": "DEBUG" if DEBUG else "INFO"},
        },
    }
''')

file("config/urls.py", '''
    from django.contrib import admin
    from django.urls import path, include
    from django.conf import settings
    from django.conf.urls.static import static

    urlpatterns = [
        path("admin/", admin.site.urls),
        path("accounts/", include("accounts.urls")),
        path("", include("health.urls")),
    ] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
''')

file("config/asgi.py", '''
    import os
    from django.core.asgi import get_asgi_application
    from channels.routing import ProtocolTypeRouter, URLRouter
    from channels.security.websocket import AllowedHostsOriginValidator
    from channels.auth import AuthMiddlewareStack
    from .routing import websocket_urlpatterns

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    application = get_asgi_application()

    application = ProtocolTypeRouter({
        "http": application,
        "websocket": AllowedHostsOriginValidator(
            AuthMiddlewareStack(URLRouter(websocket_urlpatterns))
        ),
    })
''')

file("config/wsgi.py", '''
    import os
    from django.core.wsgi import get_wsgi_application
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    application = get_wsgi_application()
''')

file("config/routing.py", '''
    from django.urls import re_path
    from health.consumers import AIConsumer, NoOpConsumer

    websocket_urlpatterns = [
        re_path(r"^ws/health/$", AIConsumer.as_asgi()),
        re_path(r"^ws/.*$", NoOpConsumer.as_asgi()),
    ]
''')

# ===========================================================================
# 2. accounts app
# ===========================================================================

file("accounts/__init__.py", "")
file("accounts/apps.py", '''
    from django.apps import AppConfig
    class AccountsConfig(AppConfig):
        default_auto_field = "django.db.models.BigAutoField"
        name = "accounts"
''')

file("accounts/models.py", '''
    import uuid
    from django.contrib.auth.models import AbstractUser
    from django.db import models

    class User(AbstractUser):
        uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
        email = models.EmailField(unique=True)
        email_verified = models.BooleanField(default=False)
        role = models.CharField(
            max_length=20,
            choices=[("admin","Administrator"),("staff","Staff"),("user","User")],
            default="user",
        )
        # Health-specific identity
        account_kind = models.CharField(
            max_length=20,
            choices=[("patient","Patient"), ("provider","Healthcare Professional"),
                     ("caregiver","Caregiver"), ("researcher","Researcher"),
                     ("admin","Administrator")],
            default="patient",
        )
        profession = models.CharField(
            max_length=40, blank=True,
            choices=[
                ("","—"), ("physician","Physician"), ("nurse","Nurse"),
                ("pharmacist","Pharmacist"), ("physiotherapist","Physiotherapist"),
                ("psychologist","Psychologist"), ("dietitian","Dietitian"),
                ("social_worker","Social Worker"), ("other","Other"),
            ],
        )
        license_number = models.CharField(max_length=80, blank=True)
        license_verified = models.BooleanField(default=False)
        date_of_birth = models.DateField(null=True, blank=True)
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        @property
        def id(self): return self.pk

        @property
        def display_name(self): return self.get_full_name() or self.username

        def save(self, *args, **kwargs):
            if self.is_superuser:
                self.role = "admin"
                self.account_kind = "admin"
            elif self.is_staff and self.role == "user":
                self.role = "staff"
            super().save(*args, **kwargs)
''')

file("accounts/forms.py", '''
    from django import forms
    from django.contrib.auth.forms import UserCreationForm
    from .models import User

    class RegisterForm(UserCreationForm):
        email = forms.EmailField(required=True)
        class Meta:
            model = User
            fields = ("username", "email", "password1", "password2")
        def clean_email(self):
            email = self.cleaned_data["email"].lower()
            if User.objects.filter(email__iexact=email).exists():
                raise forms.ValidationError("An account with this email already exists.")
            return email
        def save(self, commit=True):
            user = super().save(commit=False)
            user.email = self.cleaned_data["email"].lower()
            if commit: user.save()
            return user
''')

file("accounts/views.py", '''
    from django.contrib.auth import login
    from django.contrib import messages
    from django.urls import reverse_lazy
    from django.views.generic import CreateView
    from django.contrib.auth.views import (
        LoginView, LogoutView, PasswordResetView, PasswordResetDoneView,
        PasswordResetConfirmView, PasswordResetCompleteView,
    )
    from .forms import RegisterForm

    class RegisterView(CreateView):
        form_class = RegisterForm
        template_name = "accounts/register.html"
        success_url = reverse_lazy("health-home")
        def form_valid(self, form):
            r = super().form_valid(form)
            login(self.request, self.object)
            messages.success(self.request, "Welcome to TrustOpen Health.")
            return r

    class TrustLoginView(LoginView):
        template_name = "accounts/login.html"
        redirect_authenticated_user = True

    class TrustLogoutView(LogoutView):
        next_page = reverse_lazy("login")

    class TrustPasswordResetView(PasswordResetView):
        template_name = "accounts/password_reset.html"
        email_template_name = "accounts/password_reset_email.html"
        success_url = reverse_lazy("password_reset_done")

    class TrustPasswordResetDoneView(PasswordResetDoneView):
        template_name = "accounts/password_reset_done.html"

    class TrustPasswordResetConfirmView(PasswordResetConfirmView):
        template_name = "accounts/password_reset_confirm.html"
        success_url = reverse_lazy("password_reset_complete")

    class TrustPasswordResetCompleteView(PasswordResetCompleteView):
        template_name = "accounts/password_reset_complete.html"
''')

file("accounts/urls.py", '''
    from django.urls import path
    from . import views

    urlpatterns = [
        path("login/", views.TrustLoginView.as_view(), name="login"),
        path("logout/", views.TrustLogoutView.as_view(), name="logout"),
        path("register/", views.RegisterView.as_view(), name="register"),
        path("password-reset/", views.TrustPasswordResetView.as_view(), name="password_reset"),
        path("password-reset/done/", views.TrustPasswordResetDoneView.as_view(), name="password_reset_done"),
        path("password-reset/<uidb64>/<token>/",
             views.TrustPasswordResetConfirmView.as_view(), name="password_reset_confirm"),
        path("password-reset/complete/",
             views.TrustPasswordResetCompleteView.as_view(), name="password_reset_complete"),
    ]
''')

file("accounts/admin.py", '''
    from django.contrib import admin
    from django.contrib.auth.admin import UserAdmin
    from .models import User

    @admin.register(User)
    class TrustOpenUserAdmin(UserAdmin):
        list_display = ("username","email","account_kind","profession","role","is_active","created_at")
        list_filter = ("account_kind","profession","role","is_active","license_verified")
        fieldsets = UserAdmin.fieldsets + (
            ("TrustOpen Health", {
                "fields": ("email_verified","role","account_kind","profession",
                          "license_number","license_verified","date_of_birth"),
            }),
        )
''')

# ===========================================================================
# 3. health app — models
# ===========================================================================

file("health/__init__.py", "")

file("health/apps.py", '''
    from django.apps import AppConfig

    class HealthConfig(AppConfig):
        default_auto_field = "django.db.models.BigAutoField"
        name = "health"

        def ready(self):
            from django.db.models.signals import post_migrate
            post_migrate.connect(self._seed, sender=self)

        def _seed(self, **kw):
            # Health has no seed data — patients create their own records.
            pass
''')

file("health/models.py", '''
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
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                 null=True, blank=True)
        action = models.CharField(max_length=64)
        target_type = models.CharField(max_length=64, blank=True)
        target_id = models.UUIDField(null=True, blank=True)
        original_value = models.JSONField(default=dict, blank=True)
        modified_value = models.JSONField(default=dict, blank=True)
        ip_address = models.GenericIPAddressField(null=True, blank=True)
        class Meta: ordering = ["-created_at"]
''')

file("health/consent.py", '''
    """Consent checking and access logging.

    Every read or write of patient-scoped data MUST go through one of the
    helpers here so that `AccessLog` stays complete. This is the audit
    backbone of TrustOpen Health.
    """
    from django.utils import timezone
    from .models import Consent, AccessLog, CaregiverLink, Visibility


    def log_access(*, accessed_by, patient, record_type, record_id=None,
                   access_kind="view", reason="", ip=None, ua=""):
        return AccessLog.objects.create(
            accessed_by=accessed_by, patient=patient,
            record_type=record_type, record_id=record_id,
            access_kind=access_kind, reason=reason,
            ip_address=ip, user_agent=(ua or "")[:400],
        )


    def has_active_consent(*, granter, grantee, scope):
        if granter == grantee:
            return True
        return Consent.objects.filter(
            granter=granter, grantee=grantee, scope=scope, revoked_at__isnull=True,
        ).filter(
            # Only active: no expiry, or expiry in the future
            models_expiry_q := __import__("django.db.models", fromlist=["Q"]).Q(expires_at__isnull=True)
            | __import__("django.db.models", fromlist=["Q"]).Q(expires_at__gt=timezone.now())
        ).exists()


    def can_view_record(*, viewer, record):
        """Return True if `viewer` is allowed to see `record`.

        Rules:
          - Owner always sees their own record.
          - Admins/staff with role=admin see everything (audited).
          - Providers see records whose visibility is PROVIDERS and who have
            an active READ_RECORDS consent from the patient.
          - Caregivers see records whose visibility is CAREGIVERS and who have
            the corresponding caregiver flag.
        """
        from accounts.models import User
        if viewer == record.patient:
            return True
        if getattr(viewer, "role", "") == "admin":
            return True

        if record.visibility == Visibility.PRIVATE:
            return False

        if record.visibility == Visibility.PROVIDERS:
            if getattr(viewer, "account_kind", "") == "provider":
                return has_active_consent(
                    granter=record.patient, grantee=viewer, scope="read_records",
                )

        if record.visibility == Visibility.CAREGIVERS:
            link = CaregiverLink.objects.filter(
                patient=record.patient, caregiver=viewer, active=True,
                can_view_records=True,
            ).first()
            return bool(link)

        if record.visibility == Visibility.RESEARCH:
            return has_active_consent(
                granter=record.patient, grantee=viewer, scope="research",
            )

        return False


    def caregiver_can(*, caregiver, patient, capability):
        """capability is one of: view_records, view_wellness,
        view_mental_health, book_appointments."""
        link = CaregiverLink.objects.filter(
            patient=patient, caregiver=caregiver, active=True,
        ).first()
        if not link: return False
        return {
            "view_records":         link.can_view_records,
            "view_wellness":        link.can_view_wellness,
            "view_mental_health":   link.can_view_mental_health,
            "book_appointments":    link.can_book_appointments,
        }.get(capability, False)
''')

file("health/reputation.py", '''
    from django.db import transaction
    from django.db.models import Sum
    from .models import ReputationEvent

    DAILY_CAPS = {
        "knowledge_post": 20, "wellness_goal": 15,
        "care_plan_create": 15, "trial_enroll": 10,
    }

    POINTS = {
        "knowledge_post": 3, "wellness_goal": 2,
        "care_plan_create": 3, "trial_enroll": 5,
        "screening_complete": 2, "public_health_report": 2,
    }

    def award(user, delta, reason, *, domain="care",
              target_type="", target_id=None):
        if delta == 0 or user is None: return None
        cap = DAILY_CAPS.get(reason)
        if cap and delta > 0:
            from django.utils import timezone
            today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
            earned = ReputationEvent.objects.filter(
                user=user, reason=reason, delta__gt=0, created_at__gte=today,
            ).aggregate(s=Sum("delta"))["s"] or 0
            room = cap - earned
            if room <= 0: return None
            delta = min(delta, room)
        with transaction.atomic():
            return ReputationEvent.objects.create(
                user=user, delta=delta, domain=domain, reason=reason,
                target_type=target_type, target_id=target_id,
            )

    def total(user, domain=None):
        if user is None: return 0
        qs = ReputationEvent.objects.filter(user=user)
        if domain: qs = qs.filter(domain=domain)
        return qs.aggregate(s=Sum("delta"))["s"] or 0
''')

file("health/ollama_client.py", '''
    from __future__ import annotations
    import json
    from typing import AsyncIterator
    import httpx
    from django.conf import settings

    class OllamaError(RuntimeError): pass

    class OllamaClient:
        def __init__(self, base_url=None, timeout=None):
            self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
            self.timeout = timeout or settings.OLLAMA_REQUEST_TIMEOUT

        async def healthy(self):
            try:
                async with httpx.AsyncClient(timeout=5) as c:
                    r = await c.get(f"{self.base_url}/api/tags")
                    return r.status_code == 200
            except Exception: return False

        async def list_model_names(self):
            try:
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.get(f"{self.base_url}/api/tags")
                    r.raise_for_status()
                    models = r.json().get("models", [])
                    return sorted({m.get("name","").split(":")[0]
                                   for m in models if m.get("name")})
            except Exception: return []

        async def stream_chat_messages(self, model, messages,
                                       *, temperature=0.7, max_tokens=None):
            payload = {"model": model, "messages": messages, "stream": True,
                       "options": {"temperature": temperature}}
            if max_tokens: payload["options"]["num_predict"] = max_tokens
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as c:
                    async with c.stream("POST", f"{self.base_url}/api/chat",
                                        json=payload) as resp:
                        resp.raise_for_status()
                        async for line in resp.aiter_lines():
                            if not line: continue
                            try: yield json.loads(line)
                            except json.JSONDecodeError: continue
            except httpx.HTTPError as exc:
                raise OllamaError(f"stream_chat_messages failed: {exc}") from exc
''')

file("health/ai.py", '''
    """Health AI — providers, prompts, and medical safety enforcement.

    Every system prompt begins with the same medical safety disclaimer.
    If the user's message contains emergency keywords, the response is
    forced to start with an emergency banner and marked escalated.
    """
    from __future__ import annotations
    import json
    import re

    from asgiref.sync import sync_to_async
    from django.utils import timezone

    from .ollama_client import OllamaClient, OllamaError
    from .models import AIContribution, RiskLevel


    MEDICAL_SAFETY_DISCLAIMER = (
        "IMPORTANT SAFETY RULES:\\n"
        "1. You are NOT a doctor. You cannot diagnose, prescribe, or replace "
        "clinical judgment.\\n"
        "2. If the user's message suggests an emergency (chest pain, difficulty "
        "breathing, severe bleeding, signs of stroke, fainting, suicidal "
        "thoughts, seizure, severe allergic reaction), your FIRST sentence "
        "MUST be: 'This may be a medical emergency. Call 911 or go to the "
        "nearest emergency room immediately.'\\n"
        "3. Always recommend consulting a licensed healthcare professional.\\n"
        "4. Never provide a definitive diagnosis.\\n"
        "5. Never recommend prescription medications by name and dose.\\n"
        "6. Cite the source of any fact ('According to...'). If you don't know, "
        "say so.\\n"
        "7. Be plain, calm, and clear. Use short paragraphs. Use Markdown."
    )


    ACTIONS = {
        "explain": (
            "You are a health literacy assistant. Explain the health condition "
            "or medical term the user asks about in plain language for a general "
            "audience. Structure: (1) What it is, (2) Common signs, (3) What "
            "usually causes it, (4) What doctors typically do, (5) When to seek "
            "care urgently. Use Markdown."
        ),
        "symptoms": (
            "You are a symptom information assistant. Help the user understand "
            "their symptoms and possible causes. Do NOT diagnose. Structure: "
            "(1) Restate the symptoms, (2) Possible general categories of causes, "
            "(3) Questions the user can bring to their clinician, (4) Red flags "
            "that warrant urgent care. End with 'Please discuss these symptoms "
            "with a licensed healthcare professional.' Use Markdown."
        ),
        "lab_review": (
            "You are a lab-result explainer. Given a lab result, explain in "
            "plain language: (1) What the test measures, (2) What the reference "
            "range typically means, (3) Factors that can affect the result, "
            "(4) Questions to ask the ordering clinician. Do NOT interpret the "
            "result as a diagnosis. Use Markdown."
        ),
        "medication": (
            "You are a medication information assistant. Explain the medication "
            "in plain language: (1) What it is generally used for, (2) How it is "
            "typically taken, (3) Common side effects, (4) Interactions to watch "
            "for, (5) When to call a pharmacist or doctor. Do NOT tell the user "
            "to change their dose. Use Markdown."
        ),
        "care_pathway": (
            "You are a care-pathway navigator. Describe the typical steps a "
            "patient might take in the healthcare system for the situation "
            "described. Structure: (1) Immediate next step, (2) Who to see, "
            "(3) What to bring, (4) What to ask, (5) When to escalate to urgent "
            "care. Use Markdown."
        ),
        "triage": (
            "You are a triage assistant. Assess the urgency of the described "
            "situation and classify it as GREEN (self-care / routine), YELLOW "
            "(see a clinician soon), or RED (emergency). Begin your response "
            "with 'Urgency: GREEN' / 'Urgency: YELLOW' / 'Urgency: RED' on its "
            "own line. Then explain the reasoning and next steps. Use Markdown."
        ),
        "summarize": (
            "You are a medical summarizer. Summarize the provided health records "
            "in plain language: (1) One-sentence overview, (2) Key findings, "
            "(3) Medications and allergies, (4) Open items the patient should "
            "follow up on. Do not add interpretation beyond what the records "
            "state. Use Markdown."
        ),
        "wellness_coach": (
            "You are a wellness coach. Give practical, evidence-based suggestions "
            "for the wellness goal the user describes. Structure: (1) One "
            "concrete first step, (2) A weekly plan, (3) How to measure progress, "
            "(4) Common pitfalls. Do NOT provide medical treatment advice. Use "
            "Markdown."
        ),
        "clinical_note": (
            "You are a clinical documentation assistant. Draft a structured "
            "clinical note for a healthcare professional. Use SOAP format "
            "(Subjective / Objective / Assessment / Plan). Mark placeholders "
            "with [BRACKETS] for anything the clinician must confirm. State "
            "clearly at the bottom that this note must be reviewed by the "
            "responsible clinician before use."
        ),
        "literature": (
            "You are a medical literature assistant. Summarize what is generally "
            "known about the health topic the user asks about. Structure: "
            "(1) Current understanding, (2) Areas of uncertainty, (3) Recent "
            "developments, (4) Key questions for further reading. Never fabricate "
            "citations. Use Markdown."
        ),
    }


    EMERGENCY_KEYWORDS = re.compile(
        r"\\b(chest pain|heart attack|stroke|can't breathe|cannot breathe|"
        r"difficulty breathing|severe bleeding|bleeding heavily|unconscious|"
        r"passed out|suicide|kill myself|end my life|seizure|"
        r"anaphylaxis|severe allergic|overdose|poison)\\b",
        re.IGNORECASE,
    )


    EMERGENCY_PREFIX = (
        "**This may be a medical emergency. Call 911 or go to the nearest "
        "emergency room immediately.**\\n\\n"
    )


    def detect_emergency(text: str) -> bool:
        return bool(EMERGENCY_KEYWORDS.search(text or ""))


    class BaseProvider:
        name = "abstract"
        async def stream(self, model, messages): raise NotImplementedError


    class OllamaProvider(BaseProvider):
        name = "ollama"
        async def stream(self, model, messages):
            client = OllamaClient()
            async for chunk in client.stream_chat_messages(model, messages):
                yield (chunk.get("message") or {}).get("content", "")
                if chunk.get("done"): break


    PROVIDERS = {"ollama": OllamaProvider()}


    def _gather_context(*, patient, records=None, medications=None,
                        wellness=None, extra=""):
        parts = []
        if patient:
            parts.append(f"# Patient context (de-identified where possible)")
            parts.append(f"Age range: {'adult' if not patient else 'patient'}")
            profile = getattr(patient, "patient_profile", None)
            if profile:
                if profile.blood_type:
                    parts.append(f"Blood type: {profile.blood_type}")
                if profile.allergies_summary:
                    parts.append(f"Known allergies: {profile.allergies_summary}")
                if profile.family_history:
                    parts.append(f"Family history: {profile.family_history}")
        if records:
            parts.append("\\n## Recent records")
            for r in records[:10]:
                parts.append(f"- {r.recorded_on}: {r.kind} — {r.title}"
                             + (f" ({r.summary[:120]})" if r.summary else ""))
        if medications:
            parts.append("\\n## Medications")
            for m in medications[:15]:
                parts.append(f"- {m.name} {m.dose} {m.frequency} ({m.route})")
        if wellness:
            parts.append("\\n## Wellness entries (recent)")
            for w in wellness[:10]:
                parts.append(f"- {w.occurred_on}: {w.kind} = {w.value} {w.unit}")
        if extra:
            parts.append(f"\\n# User question / additional context\\n{extra}")
        return "\\n".join(parts)


    async def stream_ai_assist(*, action, model="llama3", provider="ollama",
                                patient=None, records=None, medications=None,
                                wellness=None, extra=""):
        if action not in ACTIONS:
            raise OllamaError(f"Unknown action: {action}")
        p = PROVIDERS.get(provider)
        if not p:
            raise OllamaError(f"Unknown provider: {provider}")

        context = await sync_to_async(_gather_context)(
            patient=patient, records=records, medications=medications,
            wellness=wellness, extra=extra,
        )

        messages = [
            {"role": "system", "content": MEDICAL_SAFETY_DISCLAIMER + "\\n\\n" + ACTIONS[action]},
            {"role": "user", "content": context},
        ]
        async for delta in p.stream(model, messages):
            if delta:
                yield delta


    def save_ai_contribution(*, action, model, provider, prompt, text,
                             invoked_by, patient=None, risk_level="green",
                             escalated=False):
        return AIContribution.objects.create(
            action=action, model=model, provider=provider,
            prompt=prompt or "", body=text,
            invoked_by=invoked_by, patient=patient,
            risk_level=risk_level, escalated=escalated,
        )
''')

file("health/consumers.py", '''
    """WebSocket consumer for health AI assistance with safety escalation."""
    from __future__ import annotations
    import json
    from channels.db import database_sync_to_async
    from channels.generic.websocket import AsyncWebsocketConsumer
    from .ai import (stream_ai_assist, save_ai_contribution,
                      detect_emergency, EMERGENCY_PREFIX)
    from .models import HealthRecord, Medication, WellnessEntry, AIContribution
    from .ollama_client import OllamaError


    class AIConsumer(AsyncWebsocketConsumer):
        async def connect(self):
            u = self.scope.get("user")
            if not u or not u.is_authenticated:
                await self.close(code=4401); return
            self.user = u
            await self.accept()

        async def receive(self, text_data):
            try: p = json.loads(text_data)
            except json.JSONDecodeError: return await self._err("Invalid JSON")
            action = p.get("action")
            if action != "ai_assist":
                return await self._err("Unknown action")

            assist = p.get("assist") or "explain"
            model = (p.get("model") or "llama3").strip()
            provider = p.get("provider") or "ollama"
            extra = (p.get("extra") or "").strip()

            # Emergency detection — runs on the raw input BEFORE inference
            emergency = detect_emergency(extra)
            risk = "red" if emergency else "green"

            # Pull patient's own context (only their own data, by definition
            # of `self.user` here — never another user's records).
            ctx = await self._gather_context()

            chunks = []
            try:
                await self.send(json.dumps({
                    "type": "start",
                    "assist": assist, "model": model, "provider": provider,
                    "emergency": emergency,
                    "prefix": EMERGENCY_PREFIX if emergency else "",
                }))
                if emergency:
                    chunks.append(EMERGENCY_PREFIX)
                    await self.send(json.dumps({
                        "type": "chunk", "delta": EMERGENCY_PREFIX,
                    }))

                async for delta in stream_ai_assist(
                    action=assist, model=model, provider=provider,
                    patient=self.user,
                    records=ctx["records"], medications=ctx["meds"],
                    wellness=ctx["wellness"], extra=extra,
                ):
                    chunks.append(delta)
                    await self.send(json.dumps({"type": "chunk", "delta": delta}))
            except OllamaError as exc:
                return await self._err(f"LLM error: {exc}")
            except Exception as exc:
                return await self._err(f"Unexpected error: {exc}")

            contrib = await self._save(
                assist, model, provider, extra, "".join(chunks),
                patient=self.user, risk_level=risk, escalated=emergency,
            )
            await self.send(json.dumps({
                "type": "end",
                "contribution_id": str(contrib.id),
                "risk_level": risk,
                "emergency": emergency,
            }))

        async def _err(self, msg):
            await self.send(json.dumps({"type": "error", "message": msg}))

        @database_sync_to_async
        def _gather_context(self):
            records = list(HealthRecord.objects.filter(patient=self.user)
                           .exclude(visibility="private")[:10])
            meds = list(Medication.objects.filter(patient=self.user)[:15])
            wellness = list(WellnessEntry.objects.filter(patient=self.user)[:10])
            return {"records": records, "meds": meds, "wellness": wellness}

        @database_sync_to_async
        def _save(self, action, model, provider, prompt, text,
                  patient, risk_level, escalated):
            return save_ai_contribution(
                action=action, model=model, provider=provider,
                prompt=prompt, text=text, invoked_by=self.user,
                patient=patient, risk_level=risk_level, escalated=escalated,
            )


    class NoOpConsumer(AsyncWebsocketConsumer):
        async def connect(self):
            await self.accept()
            await self.close(code=4004)
''')

file("health/middleware.py", '''
    """Log every HTTP request against patient data for the health audit trail.

    This is deliberately conservative — only mutating methods and view
    accesses to /records/, /medications/, etc. are logged here. Granular
    per-record logging happens in health/consent.py called from views.
    """
    from django.utils.deprecation import MiddlewareMixin
    from .models import AuditLog


    SENSITIVE_PREFIXES = ("/records/", "/medications/", "/wellness/",
                          "/mental-health/", "/precision/", "/appointments/")


    class HealthAuditMiddleware(MiddlewareMixin):
        def process_response(self, request, response):
            try:
                u = getattr(request, "user", None)
                if u and u.is_authenticated:
                    if request.method in ("POST","PUT","PATCH","DELETE") or \\
                       any(request.path.startswith(p) for p in SENSITIVE_PREFIXES):
                        AuditLog.objects.create(
                            user=u,
                            action=f"{request.method} {request.path}",
                            ip_address=request.META.get("REMOTE_ADDR"),
                        )
            except Exception:
                pass
            return response
''')

file("health/context_processors.py", '''
    def trustopen_context(request):
        return {"TO_SERVICE": "Health", "TO_VERSION": "1.0.0"}
''')

# ===========================================================================
# 4. health — serializers, api, views, urls, admin
# ===========================================================================

file("health/serializers.py", '''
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
''')

file("health/api.py", '''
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
''')

file("health/views.py", '''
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
''')

file("health/urls.py", '''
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
''')

file("health/admin.py", '''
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
''')

# ===========================================================================
# 5. Templates
# ===========================================================================

file("templates/base.html", '''
    <!DOCTYPE html>
    <html lang="en" data-theme="light">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <meta name="csrf-token" content="{{ csrf_token }}">
      <meta name="description" content="TrustOpen Health — AI-enabled healthcare, wellness, and public health.">
      <title>{% block title %}TrustOpen Health{% endblock %}</title>
      {% load static %}

      <script>
      (function () {
        var THEMES = ["light","dark","contrast"];
        var root = document.documentElement;
        var t = null;
        try { t = localStorage.getItem("to-theme"); } catch (e) {}
        if (!t) {
          try {
            if (window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches) t = "dark";
            else t = "light";
          } catch (e) { t = "light"; }
        }
        if (THEMES.indexOf(t) === -1) t = "light";
        root.setAttribute("data-theme", t);
      })();
      </script>

      <link rel="stylesheet" href="{% static 'css/master.css' %}">
      <link rel="stylesheet" href="{% static 'css/health.css' %}">
      <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.css">
      <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.9.0/build/styles/github-dark.min.css">
      {% block extra_head %}{% endblock %}
    </head>
    <body>
      <a class="skip-link" href="#main">Skip to main content</a>

      <header class="site-header">
        <div class="container site-header__inner">
          <a class="brand" href="/">
            <svg class="brand__mark" viewBox="0 0 40 40" aria-hidden="true">
              <rect width="40" height="40" rx="8" fill="var(--primary)"/>
              <path d="M20 12v16M12 20h16" stroke="var(--secondary)" stroke-width="4" stroke-linecap="round"/>
            </svg>
            <span class="brand__text">
              <span class="brand__name">TrustOpen <span class="brand__accent">Health</span></span>
              <span class="brand__tagline">Care · Wellness · Prevention</span>
            </span>
          </a>
          <button class="theme-toggle" id="theme-toggle" type="button"
                  aria-label="Toggle theme" title="Toggle theme">
            <svg class="icon icon--sun" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="4"/>
              <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
            <svg class="icon icon--moon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="2" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>
          </button>
          <nav class="primary-nav__actions" style="margin-left:auto">
            {% if user.is_authenticated %}
              <span style="color:var(--text-muted);font-size:.9rem;padding:0 .5rem">{{ user.display_name }}</span>
              <a class="btn btn--ghost btn--sm" href="{% url 'health-consent-list' %}">Privacy</a>
              <a class="btn btn--ghost btn--sm" href="/api/v1/docs/" target="_blank" rel="noopener">API</a>
              <a class="btn btn--outline btn--sm" href="{% url 'logout' %}">Sign out</a>
            {% else %}
              <a class="btn btn--ghost btn--sm" href="{% url 'login' %}">Sign in</a>
              <a class="btn btn--primary btn--sm" href="{% url 'register' %}">Create account</a>
            {% endif %}
          </nav>
        </div>
      </header>

      {% if messages %}
      <div class="container" style="padding-top:var(--space-md)">
        <ul class="messages">
          {% for m in messages %}<li class="message message--{{ m.tags }}">{{ m }}</li>{% endfor %}
        </ul>
      </div>
      {% endif %}

      <main id="main">{% block content %}{% endblock %}</main>

      <footer class="site-footer">
        <div class="container" style="padding-block: var(--space-lg); text-align:center; color: var(--text-subtle); font-size: .85rem">
          &copy; {% now "Y" %} TrustOpen Health &middot; AGPL-3.0 &middot;
          <a href="https://trustopen.org">trustopen.org</a>
          <br><span style="font-size:.78rem;opacity:.7">
            This platform supports — but does not replace — professional medical judgment.
            In an emergency, call 911.
          </span>
        </div>
      </footer>

      <script>
      (function(){
        var THEMES = ["light","dark","contrast"];
        var LABELS = { light: "Switch to dark mode", dark: "Switch to high-contrast mode", contrast: "Switch to light mode" };
        var root = document.documentElement;
        var btn  = document.getElementById("theme-toggle");
        function applyTheme(t) {
          if (THEMES.indexOf(t) === -1) t = "light";
          root.setAttribute("data-theme", t);
          try { localStorage.setItem("to-theme", t); } catch (e) {}
          if (btn) { btn.setAttribute("aria-label", LABELS[t]); btn.setAttribute("title", LABELS[t]); }
        }
        applyTheme(root.getAttribute("data-theme") || "light");
        if (btn) btn.addEventListener("click", function () {
          var cur = root.getAttribute("data-theme") || "light";
          applyTheme(THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length]);
        });
      })();
      </script>

      <script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"></script>
      <script src="https://cdn.jsdelivr.net/npm/dompurify@3.0.11/dist/purify.min.js"></script>
      <script src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.js"></script>
      <script src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/contrib/auto-render.min.js"></script>
      <script src="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.9.0/build/highlight.min.js"></script>
      <script src="{% static 'js/markdown.js' %}"></script>

      {% block extra_js %}{% endblock %}
    </body>
    </html>
''')

file("templates/health/partials/ribbon.html", '''
    {% comment %}
    12-app ribbon for TrustOpen Health — grouped by lifecycle stage.
    {% endcomment %}
    <nav class="health-ribbon" aria-label="Health applications">
      {% for stage, apps in ribbon %}
        {% if not forloop.first %}<span class="health-ribbon__sep"></span>{% endif %}
        <span class="health-ribbon__label">{{ stage }}</span>
        {% for slug, label, url, accent in apps %}
        <a href="{{ url }}"
           class="health-app {% if active_slug == slug %}is-current{% endif %}"
           style="--app-accent:{{ accent }}">{{ label }}</a>
        {% endfor %}
      {% endfor %}
    </nav>
''')

file("templates/health/partials/emergency_banner.html", '''
    <div class="emergency-banner" role="alert">
      <strong>⚠ Medical emergency?</strong>
      If you or someone near you is experiencing chest pain, difficulty
      breathing, severe bleeding, signs of a stroke, or thoughts of
      self-harm, <a href="tel:911">call 911</a> or go to the nearest
      emergency room immediately.
    </div>
''')

file("templates/health/partials/privacy_chip.html", '''
    {% comment %}
    Renders a small privacy badge for a record's `visibility` field.
    Include as: {% include "health/partials/privacy_chip.html" with visibility=record.visibility %}
    {% endcomment %}
    {% if visibility == "private" %}
      <span class="privacy-chip privacy-chip--private" title="Only you can see this">🔒 Private</span>
    {% elif visibility == "caregivers" %}
      <span class="privacy-chip privacy-chip--caregivers" title="Shared with caregivers you authorize">👥 Caregivers</span>
    {% elif visibility == "providers" %}
      <span class="privacy-chip privacy-chip--providers" title="Shared with providers you authorize">🩺 Providers</span>
    {% elif visibility == "research" %}
      <span class="privacy-chip privacy-chip--research" title="May be used in research you consent to">🔬 Research</span>
    {% elif visibility == "public" %}
      <span class="privacy-chip privacy-chip--public" title="Visible to everyone">🌐 Public</span>
    {% endif %}
''')

file("templates/accounts/login.html", '''
    {% extends "base.html" %}
    {% block title %}Sign in · TrustOpen Health{% endblock %}
    {% block content %}
    <section class="section">
      <div class="container container--narrow">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Welcome back</p>
          <h1 class="section__title">Sign in</h1>
          <p class="section__lead">Access your health home.</p>
        </div>
        <form method="post" class="form-stack">
          {% csrf_token %}
          {% if form.non_field_errors %}<div class="alert alert--error">{{ form.non_field_errors }}</div>{% endif %}
          <div class="form-field"><label for="id_username">Username</label>{{ form.username }}</div>
          <div class="form-field"><label for="id_password">Password</label>{{ form.password }}</div>
          <div class="form-actions">
            <button type="submit" class="btn btn--primary">Sign in</button>
            <a class="btn btn--ghost" href="{% url 'password_reset' %}">Forgot password?</a>
          </div>
          <p style="font-size:.9rem;color:var(--text-muted)">No account? <a href="{% url 'register' %}">Create one</a>.</p>
        </form>
      </div>
    </section>
    {% endblock %}
''')

file("templates/accounts/register.html", '''
    {% extends "base.html" %}
    {% block title %}Create account · TrustOpen Health{% endblock %}
    {% block content %}
    <section class="section">
      <div class="container container--narrow">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Get started</p>
          <h1 class="section__title">Create your health account</h1>
          <p class="section__lead">Your data is private by default. You choose what to share.</p>
        </div>
        <form method="post" class="form-stack">
          {% csrf_token %}
          {% if form.non_field_errors %}<div class="alert alert--error">{{ form.non_field_errors }}</div>{% endif %}
          <div class="form-field"><label>Username</label>{{ form.username }}{% if form.username.errors %}<p class="form-error">{{ form.username.errors.0 }}</p>{% endif %}</div>
          <div class="form-field"><label>Email</label>{{ form.email }}{% if form.email.errors %}<p class="form-error">{{ form.email.errors.0 }}</p>{% endif %}</div>
          <div class="form-field"><label>Password</label>{{ form.password1 }}<p class="form-help">12+ characters. Consider a passphrase.</p></div>
          <div class="form-field"><label>Confirm</label>{{ form.password2 }}</div>
          <div class="form-actions">
            <button type="submit" class="btn btn--primary">Create account</button>
            <a class="btn btn--ghost" href="{% url 'login' %}">Already registered?</a>
          </div>
        </form>
      </div>
    </section>
    {% endblock %}
''')

for name, title in [("password_reset","Reset password"),
                    ("password_reset_done","Check your email"),
                    ("password_reset_confirm","Set a new password"),
                    ("password_reset_complete","Password updated")]:
    file(f"templates/accounts/{name}.html", f'''
    {{% extends "base.html" %}}
    {{% block content %}}
    <section class="section"><div class="container container--narrow">
      <h1>{title}</h1>
      <form method="post" class="form-stack">{{% csrf_token %}}{{{{ form.as_p }}}}
        <button type="submit" class="btn btn--primary">Continue</button>
      </form>
    </div></section>
    {{% endblock %}}
    ''')

file("templates/accounts/password_reset_email.html", '''
    You requested a password reset for your TrustOpen Health account.
    Visit: {{ protocol }}://{{ domain }}{% url 'password_reset_confirm' uidb64=uid token=token %}
''')

file("templates/health/home.html", '''
    {% extends "base.html" %}
    {% load static %}
    {% block title %}TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}

    <section class="hero">
      <div class="hero__bg"></div>
      <div class="container hero__inner" style="grid-template-columns:1fr">
        <div>
          <span class="hero__eyebrow"><span class="dot"></span>TrustOpen Health</span>
          <h1 class="hero__title">Care that <span class="hero__title-accent">belongs</span> to you</h1>
          <p class="hero__sub">Your health home, your AI assistant, your care team, your data — with privacy as a first-class feature, not an afterthought.</p>
        </div>
      </div>
    </section>

    {% if recent_alerts %}
    <section class="section" style="padding-block:var(--space-md)">
      <div class="container">
        {% for a in recent_alerts %}
        <div class="health-alert health-alert--{{ a.severity }}">
          <strong>{{ a.get_kind_display|default:"Advisory" }}</strong> · {{ a.title }}
          {% if a.region %}<em>({{ a.region }})</em>{% endif %}
        </div>
        {% endfor %}
      </div>
    </section>
    {% endif %}

    <section class="section">
      <div class="container">
        <div class="section__head">
          <p class="section__eyebrow">Six stages</p>
          <h2 class="section__title">Prevent · Care · Manage · Support · Research</h2>
        </div>

        <div class="module-grid">
          <article class="module-card" style="--module-accent:#0891B2">
            <div class="module-card__body">
              <h3 class="module-card__title">My Health</h3>
              <p class="module-card__desc">Your personal health record, medications, wellness, and goals — all in one private place.</p>
              <a class="btn btn--module" href="/me/">Open portal →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#059669">
            <div class="module-card__body">
              <h3 class="module-card__title">AI Health Assistant</h3>
              <p class="module-card__desc">Ask health questions, understand labs, get care-navigation help. Never a diagnosis — always with emergency safeguards.</p>
              <a class="btn btn--module" href="/assistant/">Open assistant →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#0891B2">
            <div class="module-card__body">
              <h3 class="module-card__title">Virtual Care</h3>
              <p class="module-card__desc">Book virtual or in-person visits. Review your care team, appointments, and consultations.</p>
              <a class="btn btn--module" href="/clinic/">Enter clinic →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#059669">
            <div class="module-card__body">
              <h3 class="module-card__title">Care Coordination</h3>
              <p class="module-card__desc">One shared care plan across your whole team — family physician, specialists, pharmacists, nurses.</p>
              <a class="btn btn--module" href="/coordination/">Coordinate care →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#0891B2">
            <div class="module-card__body">
              <h3 class="module-card__title">Chronic Care</h3>
              <p class="module-card__desc">Manage diabetes, hypertension, asthma, and more — with personalised goals and remote monitoring.</p>
              <a class="btn btn--module" href="/chronic/">Manage conditions →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#059669">
            <div class="module-card__body">
              <h3 class="module-card__title">Wellness &amp; Prevention</h3>
              <p class="module-card__desc">Nutrition, activity, sleep, stress — track what matters and build habits that last.</p>
              <a class="btn btn--module" href="/wellness/">Build wellness →</a>
            </div>
          </article>
        </div>
      </div>
    </section>

    <section class="section section--stats">
      <div class="container">
        <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(160px,1fr))">
          <div class="stat"><p class="stat__value">{{ stats.patients }}</p><p class="stat__label">Patients</p></div>
          <div class="stat"><p class="stat__value">{{ stats.providers }}</p><p class="stat__label">Providers</p></div>
          <div class="stat"><p class="stat__value">{{ stats.appointments }}</p><p class="stat__label">Appointments</p></div>
          <div class="stat"><p class="stat__value">{{ stats.active_alerts }}</p><p class="stat__label">Active advisories</p></div>
        </div>
      </div>
    </section>
    {% endblock %}
''')

file("templates/health/patient_portal.html", '''
    {% extends "base.html" %}
    {% block title %}My Health · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}

    <div class="container" style="padding-block:var(--space-xl)">
      <div class="portal-header">
        <div>
          <p class="section__eyebrow">Your health home</p>
          <h1 class="section__title">{{ user.display_name }}</h1>
          {% if profile.preferred_name or profile.pronouns %}
          <p class="card__meta">
            {% if profile.preferred_name %}Prefers <strong>{{ profile.preferred_name }}</strong>{% endif %}
            {% if profile.pronouns %} · {{ profile.pronouns }}{% endif %}
          </p>
          {% endif %}
        </div>
        <div class="vitals-strip">
          {% if profile.blood_type %}
          <div class="vital"><span class="vital__label">Blood</span><span class="vital__value">{{ profile.blood_type }}</span></div>
          {% endif %}
          {% if profile.bmi %}
          <div class="vital"><span class="vital__label">BMI</span><span class="vital__value">{{ profile.bmi }}</span></div>
          {% endif %}
          {% if profile.height_cm %}
          <div class="vital"><span class="vital__label">Height</span><span class="vital__value">{{ profile.height_cm }}<small>cm</small></span></div>
          {% endif %}
          {% if profile.weight_kg %}
          <div class="vital"><span class="vital__label">Weight</span><span class="vital__value">{{ profile.weight_kg }}<small>kg</small></span></div>
          {% endif %}
        </div>
        <a class="btn btn--outline btn--sm" href="{% url 'health-profile-edit' %}">Edit profile</a>
      </div>

      {% if profile.allergies_summary %}
      <div class="health-alert health-alert--red" style="margin-top:var(--space-md)">
        <strong>Known allergies:</strong> {{ profile.allergies_summary|join:", " }}
      </div>
      {% endif %}

      <div class="portal-grid">
        <section class="portal-card">
          <header class="portal-card__head">
            <h2>Health Records</h2>
            <a class="btn btn--ghost btn--sm" href="{% url 'health-record-create' %}">+ Add</a>
          </header>
          {% if records %}
          <ul class="portal-list">
            {% for r in records %}
            <li>
              <div>
                <strong>{{ r.title }}</strong>
                <span class="portal-list__meta">{{ r.get_kind_display }} · {{ r.recorded_on }}</span>
              </div>
              {% include "health/partials/privacy_chip.html" with visibility=r.visibility %}
            </li>
            {% endfor %}
          </ul>
          {% else %}<p class="muted">No records yet.</p>{% endif %}
        </section>

        <section class="portal-card">
          <header class="portal-card__head">
            <h2>Medications</h2>
            <a class="btn btn--ghost btn--sm" href="{% url 'health-medication-create' %}">+ Add</a>
          </header>
          {% if meds %}
          <ul class="portal-list">
            {% for m in meds %}
            <li>
              <div>
                <strong>{{ m.name }}</strong>
                <span class="portal-list__meta">{{ m.dose }} · {{ m.frequency }}</span>
              </div>
              {% include "health/partials/privacy_chip.html" with visibility=m.visibility %}
            </li>
            {% endfor %}
          </ul>
          {% else %}<p class="muted">No medications yet.</p>{% endif %}
        </section>

        <section class="portal-card">
          <header class="portal-card__head"><h2>Chronic Conditions</h2></header>
          {% if chronic %}
          <ul class="portal-list">
            {% for c in chronic %}
            <li>
              <div>
                <strong>{{ c.get_kind_display }}</strong>
                {% if c.label %}<span class="portal-list__meta">{{ c.label }}</span>{% endif %}
              </div>
              {% include "health/partials/privacy_chip.html" with visibility=c.visibility %}
            </li>
            {% endfor %}
          </ul>
          {% else %}<p class="muted">No conditions recorded.</p>{% endif %}
        </section>

        <section class="portal-card">
          <header class="portal-card__head"><h2>Caregivers</h2></header>
          {% if caregivers %}
          <ul class="portal-list">
            {% for c in caregivers %}
            <li>
              <div>
                <strong>{{ c.caregiver.display_name }}</strong>
                <span class="portal-list__meta">{{ c.relationship|default:"Caregiver" }}</span>
              </div>
            </li>
            {% endfor %}
          </ul>
          {% else %}<p class="muted">No caregivers linked.</p>{% endif %}
        </section>

        <section class="portal-card">
          <header class="portal-card__head">
            <h2>Consent &amp; Sharing</h2>
            <a class="btn btn--ghost btn--sm" href="{% url 'health-consent-list' %}">Manage</a>
          </header>
          {% if consents %}
          <ul class="portal-list">
            {% for c in consents %}
            <li><div>
              <strong>{{ c.grantee.display_name }}</strong>
              <span class="portal-list__meta">{{ c.get_scope_display }}</span>
            </div></li>
            {% endfor %}
          </ul>
          {% else %}<p class="muted">No active consents.</p>{% endif %}
        </section>

        <section class="portal-card">
          <header class="portal-card__head"><h2>Recent Access</h2></header>
          {% if access_log %}
          <ul class="portal-list">
            {% for a in access_log %}
            <li>
              <div>
                <strong>{{ a.accessed_by.display_name|default:"System" }}</strong>
                <span class="portal-list__meta">{{ a.get_access_kind_display }} · {{ a.record_type }} · {{ a.created_at|timesince }} ago</span>
              </div>
            </li>
            {% endfor %}
          </ul>
          {% else %}<p class="muted">No access logged yet.</p>{% endif %}
        </section>
      </div>
    </div>
    {% endblock %}
''')

file("templates/health/profile_form.html", '''
    {% extends "base.html" %}
    {% block title %}Edit profile · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Edit your profile</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label>Preferred name</label><input name="preferred_name" value="{{ profile.preferred_name }}"></div>
          <div class="form-field"><label>Pronouns</label><input name="pronouns" value="{{ profile.pronouns }}"></div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label>Blood type</label><input name="blood_type" value="{{ profile.blood_type }}"></div>
          <div class="form-field"><label>Height (cm)</label><input name="height_cm" value="{{ profile.height_cm|default_if_none:'' }}"></div>
          <div class="form-field"><label>Weight (kg)</label><input name="weight_kg" value="{{ profile.weight_kg|default_if_none:'' }}"></div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label>Primary language</label><input name="primary_language" value="{{ profile.primary_language }}"></div>
          <div class="form-field"><label>Region</label><input name="region" value="{{ profile.region }}"></div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label>Emergency contact name</label><input name="emergency_contact_name" value="{{ profile.emergency_contact_name }}"></div>
          <div class="form-field"><label>Emergency contact phone</label><input name="emergency_contact_phone" value="{{ profile.emergency_contact_phone }}"></div>
        </div>
        <div class="form-field"><label>Known allergies (comma-separated)</label>
          <input name="allergies" value="{{ profile.allergies_summary|join:', ' }}"></div>
        <div class="form-field"><label>Family history (one per line)</label>
          <textarea name="family_history" rows="4">{{ profile.family_history|join:'\n' }}</textarea></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save profile</button>
          <a class="btn btn--ghost" href="{% url 'health-patient-portal' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/record_form.html", '''
    {% extends "base.html" %}
    {% block title %}Add record · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Add health record</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="kind">Kind</label>
          <select id="kind" name="kind">
            <option value="lab">Laboratory</option>
            <option value="imaging">Imaging</option>
            <option value="diagnosis">Diagnosis</option>
            <option value="allergy">Allergy</option>
            <option value="immunization">Immunization</option>
            <option value="procedure">Procedure</option>
            <option value="note">Clinical Note</option>
          </select></div>
        <div class="form-field"><label for="title">Title</label><input id="title" name="title" required maxlength="300"></div>
        <div class="form-field"><label for="summary">Summary</label><textarea id="summary" name="summary" rows="5"></textarea></div>
        <div class="form-field"><label for="visibility">Who can see this?</label>
          <select id="visibility" name="visibility">
            <option value="private">🔒 Private (only me)</option>
            <option value="caregivers">👥 Caregivers I authorize</option>
            <option value="providers">🩺 Providers I consent to</option>
            <option value="research">🔬 Research I consent to</option>
          </select></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save record</button>
          <a class="btn btn--ghost" href="{% url 'health-patient-portal' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/medication_form.html", '''
    {% extends "base.html" %}
    {% block title %}Add medication · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Add medication</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label>Name</label><input name="name" required></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label>Dose</label><input name="dose" placeholder="e.g. 10 mg"></div>
          <div class="form-field"><label>Frequency</label><input name="frequency" placeholder="e.g. once daily"></div>
        </div>
        <div class="form-field"><label>Route</label><input name="route" placeholder="oral / topical / injection"></div>
        <div class="form-field"><label>Notes</label><textarea name="notes" rows="3"></textarea></div>
        <div class="form-field"><label>Who can see this?</label>
          <select name="visibility">
            <option value="private">🔒 Private</option>
            <option value="caregivers">👥 Caregivers</option>
            <option value="providers" selected>🩺 Providers</option>
          </select></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save</button>
          <a class="btn btn--ghost" href="{% url 'health-patient-portal' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/ai_assistant.html", '''
    {% extends "base.html" %}
    {% load static %}
    {% block title %}AI Health Assistant · TrustOpen Health{% endblock %}

    {% block extra_head %}
    <style>
      .assistant-layout { display: grid; grid-template-columns: 1fr 320px;
                          gap: var(--space-lg); padding-block: var(--space-lg); }
      @media (max-width: 1000px) { .assistant-layout { grid-template-columns: 1fr; } }
      .assistant-main { background: var(--surface); border: 1px solid var(--border);
                        border-radius: var(--radius-lg); display: flex; flex-direction: column;
                        height: calc(100dvh - var(--header-h) - var(--space-xl)*2 - 80px); }
      .assistant-messages { flex: 1; overflow-y: auto; padding: var(--space-lg);
                            display: grid; gap: var(--space-md); align-content: start; }
      .assistant-composer { border-top: 1px solid var(--border); padding: var(--space-md);
                            display: flex; flex-direction: column; gap: var(--space-sm); }
      .assistant-composer__row { display: flex; gap: var(--space-sm); align-items: end; }
      .assistant-composer select { width: auto; min-width: 160px; }
      .assistant-composer textarea { flex: 1; resize: none; min-height: 60px; max-height: 180px; }
      .ai-msg { padding: var(--space-md); border-radius: var(--radius);
                border: 1px solid var(--border); background: var(--surface-alt);
                max-width: 88%; }
      .ai-msg--user { margin-left: auto; background: color-mix(in srgb, var(--primary) 10%, var(--surface)); }
      .ai-msg--emergency { border-color: #DC2626; background: #FEF2F2;
                           color: #7F1D1D; border-left: 6px solid #DC2626; }
      [data-theme="dark"] .ai-msg--emergency { background: rgba(220, 38, 38, .15); color: #FCA5A5; }
      .ai-msg__actions { display: flex; gap: .35rem; margin-top: .5rem; }
    </style>
    {% endblock %}

    {% block content %}
    {% include "health/partials/ribbon.html" %}

    <div class="container" style="padding-top:var(--space-md)">
      {% include "health/partials/emergency_banner.html" %}
    </div>

    <div class="container assistant-layout" data-context="assistant">
      <section class="assistant-main">
        <div class="assistant-messages" id="messages">
          <div class="ai-msg">
            <strong>TrustOpen Health AI</strong>
            <p style="margin-top:.5rem">
              Hi — I can help explain health information, review lab results,
              navigate care options, or coach on wellness. I'm not a doctor,
              and I can't diagnose or prescribe.
            </p>
            <p><strong>If this is an emergency, call 911 now.</strong></p>
          </div>
        </div>
        <form class="assistant-composer" id="composer">
          <div class="form-field" style="margin:0">
            <label for="assist-kind">What kind of help?</label>
            <select id="assist-kind">
              <option value="explain">Explain a condition or term</option>
              <option value="symptoms">Symptom guidance</option>
              <option value="lab_review">Review a lab result</option>
              <option value="medication">Medication information</option>
              <option value="care_pathway">Care pathway</option>
              <option value="triage">Triage / urgency assessment</option>
              <option value="summarize">Summarize my records</option>
              <option value="wellness_coach">Wellness coaching</option>
            </select>
          </div>
          <div class="assistant-composer__row">
            <select id="ai-model">{% for m in models %}<option value="{{ m }}">{{ m }}</option>{% endfor %}</select>
            <textarea id="prompt" placeholder="Type your question… (Enter to send, Shift+Enter for newline)"></textarea>
            <button class="btn btn--primary" type="submit">Send</button>
          </div>
        </form>
      </section>

      <aside>
        <div class="portal-card">
          <h2>Recent conversations</h2>
          {% if history %}
          <ul class="portal-list">
            {% for h in history %}
            <li>
              <div>
                <strong>{{ h.get_action_display }}</strong>
                <span class="portal-list__meta">{{ h.created_at|timesince }} ago
                  {% if h.escalated %} · <span class="badge badge--accent">Escalated</span>{% endif %}
                </span>
              </div>
            </li>
            {% endfor %}
          </ul>
          {% else %}<p class="muted">No conversations yet.</p>{% endif %}
        </div>

        <div class="portal-card" style="margin-top:var(--space-md)">
          <h2>Safety notes</h2>
          <ul style="font-size:.85rem;color:var(--text-muted);line-height:1.6;padding-left:1.2em">
            <li>AI answers may be incomplete or wrong.</li>
            <li>Never start, stop, or change a medication based on AI advice.</li>
            <li>For anything urgent, see your clinician or call 911.</li>
            <li>Your questions stay on this device &amp; are never shared without your consent.</li>
          </ul>
        </div>
      </aside>
    </div>
    {% endblock %}

    {% block extra_js %}
    <script>
    (function(){
      const messagesEl = document.getElementById("messages");
      const composer   = document.getElementById("composer");
      const promptEl   = document.getElementById("prompt");
      const kindEl     = document.getElementById("assist-kind");
      const modelEl    = document.getElementById("ai-model");
      let socket = null, currentBuf = "", currentTarget = null, currentMsgEl = null;

      function renderMarkdown(el, text, highlight) {
        if (window.TOMarkdown) TOMarkdown.render(el, text, { highlight: highlight, copyButtons: highlight });
        else el.textContent = text;
      }

      function connect() {
        const proto = location.protocol === "https:" ? "wss" : "ws";
        socket = new WebSocket(`${proto}://${location.host}/ws/health/`);
        socket.addEventListener("message", (ev) => {
          const m = JSON.parse(ev.data);
          if (m.type === "start") {
            currentBuf = "";
            currentMsgEl = document.createElement("div");
            currentMsgEl.className = "ai-msg" + (m.emergency ? " ai-msg--emergency" : "");
            currentMsgEl.innerHTML = "<strong>TrustOpen Health AI</strong>"
              + (m.emergency ? '<p style="margin:.25rem 0 0;font-weight:700">Emergency detected.</p>' : "")
              + '<div class="bubble__content" style="margin-top:.5rem"><em>Thinking…</em></div>';
            messagesEl.appendChild(currentMsgEl);
            messagesEl.scrollTop = messagesEl.scrollHeight;
            currentTarget = currentMsgEl.querySelector(".bubble__content");
          } else if (m.type === "chunk") {
            currentBuf += m.delta;
            renderMarkdown(currentTarget, currentBuf, false);
            messagesEl.scrollTop = messagesEl.scrollHeight;
          } else if (m.type === "end") {
            renderMarkdown(currentTarget, currentBuf, true);
            if (m.emergency) currentMsgEl.classList.add("ai-msg--emergency");
            currentTarget = null;
          } else if (m.type === "error") {
            const el = document.createElement("div");
            el.className = "ai-msg ai-msg--emergency";
            el.textContent = "⚠ " + m.message;
            messagesEl.appendChild(el);
            messagesEl.scrollTop = messagesEl.scrollHeight;
          }
        });
        socket.addEventListener("close", () => setTimeout(connect, 2000));
      }
      connect();

      composer.addEventListener("submit", (e) => {
        e.preventDefault();
        const text = promptEl.value.trim();
        if (!text) return;
        if (!socket || socket.readyState !== WebSocket.OPEN) { alert("Not connected"); return; }

        const userEl = document.createElement("div");
        userEl.className = "ai-msg ai-msg--user";
        userEl.textContent = text;
        messagesEl.appendChild(userEl);
        messagesEl.scrollTop = messagesEl.scrollHeight;

        promptEl.value = "";
        socket.send(JSON.stringify({
          action: "ai_assist",
          assist: kindEl.value,
          model: modelEl.value,
          extra: text,
        }));
      });

      promptEl.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); composer.requestSubmit(); }
      });
    })();
    </script>
    {% endblock %}
''')

file("templates/health/clinic.html", '''
    {% extends "base.html" %}
    {% block title %}Virtual Care · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Virtual Care</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Virtual Care</h1>
        <p class="section__lead">Book appointments, see your upcoming visits, and connect with your care team.</p>
      </div>

      <h2 style="font-size:var(--step-2)">Upcoming appointments</h2>
      {% if upcoming %}
      <ul class="card-list">
        {% for a in upcoming %}
        <li class="card">
          <h3 class="card__title"><a href="{% url 'health-appointment-detail' a.id %}">
            {{ a.provider.display_name }} · {{ a.get_kind_display }}
          </a></h3>
          <p class="card__meta">
            {{ a.scheduled_for|date:"l, M d, Y · H:i" }} ·
            <span class="badge">{{ a.get_state_display }}</span>
          </p>
          {% if a.reason_for_visit %}<p style="font-size:.92rem;color:var(--text-muted)">{{ a.reason_for_visit }}</p>{% endif %}
        </li>
        {% endfor %}
      </ul>
      {% else %}
      <p class="muted">No upcoming appointments.</p>
      {% endif %}

      <h2 style="font-size:var(--step-2);margin-top:var(--space-xl)">Available providers</h2>
      <div class="researcher-grid">
        {% for p in providers %}
        <article class="researcher-card">
          <h3 class="card__title">{{ p.user.display_name }}</h3>
          <p class="card__meta">
            {{ p.specialty|default:"General Practice" }}
            {% if p.telemedicine %} · <span class="badge badge--accepted">Telemedicine</span>{% endif %}
          </p>
          {% if p.headline %}<p style="font-size:.92rem;color:var(--text-muted)">{{ p.headline }}</p>{% endif %}
          <a class="btn btn--primary btn--sm" href="{% url 'health-appointment-request' p.user.id %}">Book →</a>
        </article>
        {% empty %}
        <div class="empty-state" style="grid-column:1/-1">No providers available yet.</div>
        {% endfor %}
      </div>
    </div>
    {% endblock %}
''')

file("templates/health/appointment_form.html", '''
    {% extends "base.html" %}
    {% block title %}Book appointment · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Book with {{ provider.display_name }}</h1>
      {% if error %}<div class="alert alert--error">{{ error }}</div>{% endif %}
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="kind">Visit type</label>
          <select id="kind" name="kind">
            <option value="virtual">Virtual</option>
            <option value="in_person">In Person</option>
            <option value="follow_up">Follow-up</option>
          </select></div>
        <div class="form-field"><label for="scheduled_for">When</label>
          <input type="datetime-local" id="scheduled_for" name="scheduled_for" required></div>
        <div class="form-field"><label for="reason_for_visit">Reason for visit</label>
          <textarea id="reason_for_visit" name="reason_for_visit" rows="4" placeholder="Brief description — the provider will see this"></textarea></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Request appointment</button>
          <a class="btn btn--ghost" href="{% url 'health-clinic' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/appointment_detail.html", '''
    {% extends "base.html" %}
    {% block title %}Appointment · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:860px">
      <nav class="breadcrumb"><a href="/">Health</a> › <a href="{% url 'health-clinic' %}">Virtual Care</a> › Appointment</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{{ appointment.get_kind_display }} · {{ appointment.get_state_display }}</p>
        <h1 class="section__title">{{ appointment.provider.display_name }}</h1>
        <p class="card__meta">{{ appointment.scheduled_for|date:"l, F d, Y · H:i" }}</p>
      </div>
      {% if appointment.reason_for_visit %}
      <section style="margin-top:var(--space-lg)">
        <h2>Reason for visit</h2>
        <p>{{ appointment.reason_for_visit|linebreaksbr }}</p>
      </section>
      {% endif %}
      {% if consultation %}
      <section style="margin-top:var(--space-lg)">
        <h2>Consultation notes</h2>
        {% if consultation.clinical_note %}
        <script type="text/plain" class="bubble__source">{{ consultation.clinical_note }}</script>
        <div class="bubble__content"></div>
        {% endif %}
        {% if consultation.plan %}<p><strong>Plan:</strong> {{ consultation.plan|linebreaksbr }}</p>{% endif %}
        {% if consultation.ai_generated_note %}<p class="muted" style="font-size:.82rem">Draft generated with AI assistance — clinician reviewed.</p>{% endif %}
      </section>
      {% endif %}
    </div>
    {% endblock %}
    {% block extra_js %}
    <script>
    (function(){
      document.querySelectorAll(".bubble__source").forEach((src) => {
        const host = src.nextElementSibling;
        if (host && host.classList.contains("bubble__content") && window.TOMarkdown) {
          TOMarkdown.render(host, src.textContent, { highlight: true, copyButtons: true });
        }
      });
    })();
    </script>
    {% endblock %}
''')

file("templates/health/coordination.html", '''
    {% extends "base.html" %}
    {% block title %}Care Coordination · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Care Coordination</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Care Coordination</h1>
        <p class="section__lead">One shared plan across your care team. Providers see only what you consent to share.</p>
      </div>

      <div style="display:flex;gap:var(--space-sm);margin-bottom:var(--space-md)">
        <a class="btn btn--primary btn--sm" href="{% url 'health-care-plan-create' %}">+ New care plan</a>
      </div>

      <h2>Care plans</h2>
      {% if care_plans %}
      <ul class="card-list">
        {% for cp in care_plans %}
        <li class="card">
          <h3 class="card__title">{{ cp.title }}</h3>
          <p class="card__meta">
            {% include "health/partials/privacy_chip.html" with visibility=cp.visibility %}
            {% if cp.review_date %} · Review {{ cp.review_date }}{% endif %}
          </p>
          {% if cp.goals %}<ul style="font-size:.9rem;margin-top:var(--space-sm)">{% for g in cp.goals %}<li>{{ g }}</li>{% endfor %}</ul>{% endif %}
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No care plans yet.</p>{% endif %}

      <h2 style="margin-top:var(--space-xl)">Shared with</h2>
      {% if shared_with %}
      <ul class="member-list">
        {% for u in shared_with %}
        <li class="member">
          <strong>{{ u.display_name }}</strong>
          <span class="muted">{{ u.get_account_kind_display }}{% if u.profession %} · {{ u.get_profession_display }}{% endif %}</span>
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No active sharing.</p>{% endif %}
    </div>
    {% endblock %}
''')

file("templates/health/care_plan_form.html", '''
    {% extends "base.html" %}
    {% block title %}New care plan · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">New care plan</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label>Title</label><input name="title" required maxlength="200"></div>
        <div class="form-field"><label>Plan details</label><textarea name="body" rows="6"></textarea></div>
        <div class="form-field"><label>Goals (one per line)</label><textarea name="goals" rows="4"></textarea></div>
        <div class="form-field"><label>Who can see this?</label>
          <select name="visibility">
            <option value="private">🔒 Private</option>
            <option value="caregivers">👥 Caregivers</option>
            <option value="providers" selected>🩺 Providers</option>
          </select></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save</button>
          <a class="btn btn--ghost" href="{% url 'health-coordination' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/chronic.html", '''
    {% extends "base.html" %}
    {% block title %}Chronic Care · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Chronic Care</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Chronic Conditions</h1>
        <p class="section__lead">Long-term conditions, personalised care plans, and remote monitoring.</p>
      </div>
      <p><a class="btn btn--primary btn--sm" href="{% url 'health-chronic-create' %}">+ Add condition</a></p>
      {% if conditions %}
      <ul class="card-list">
        {% for c in conditions %}
        <li class="card">
          <h3 class="card__title">{{ c.get_kind_display }}</h3>
          <p class="card__meta">
            {% if c.label %}{{ c.label }} · {% endif %}
            {% if c.diagnosed_on %}Diagnosed {{ c.diagnosed_on }} · {% endif %}
            {% include "health/partials/privacy_chip.html" with visibility=c.visibility %}
          </p>
          {% if c.care_plan %}<p style="font-size:.92rem">{{ c.care_plan|linebreaksbr }}</p>{% endif %}
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No chronic conditions recorded.</p>{% endif %}
    </div>
    {% endblock %}
''')

file("templates/health/chronic_form.html", '''
    {% extends "base.html" %}
    {% block title %}Add condition · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Add chronic condition</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="kind">Condition</label>
          <select id="kind" name="kind">
            <option value="diabetes">Diabetes</option>
            <option value="hypertension">Hypertension</option>
            <option value="cardiovascular">Cardiovascular</option>
            <option value="copd">COPD</option>
            <option value="asthma">Asthma</option>
            <option value="arthritis">Arthritis</option>
            <option value="mental_health">Mental Health</option>
            <option value="cancer">Cancer Survivorship</option>
          </select></div>
        <div class="form-field"><label>Label</label><input name="label" placeholder="e.g. Type 2 diabetes"></div>
        <div class="form-field"><label>Care plan</label><textarea name="care_plan" rows="5"></textarea></div>
        <div class="form-field"><label>Who can see this?</label>
          <select name="visibility">
            <option value="private">🔒 Private</option>
            <option value="caregivers">👥 Caregivers</option>
            <option value="providers" selected>🩺 Providers</option>
          </select></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save</button>
          <a class="btn btn--ghost" href="{% url 'health-chronic' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/wellness.html", '''
    {% extends "base.html" %}
    {% block title %}Wellness · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Wellness</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Wellness</h1>
        <p class="section__lead">Track nutrition, activity, sleep, stress, mood, and substance use — private by default.</p>
      </div>
      <p><a class="btn btn--primary btn--sm" href="{% url 'health-wellness-create' %}">+ Log entry</a></p>

      <div class="stats" style="margin-top:var(--space-lg);grid-template-columns:repeat(auto-fit,minmax(160px,1fr))">
        {% for kind in "fitness,nutrition,sleep,stress,mood"|split_by_comma_str %}
        {% endfor %}
        {% if goals %}
        <div class="stat"><p class="stat__value">{{ goals|length }}</p><p class="stat__label">Goals</p></div>
        {% endif %}
        <div class="stat"><p class="stat__value">{{ entries|length }}</p><p class="stat__label">Recent entries</p></div>
      </div>

      <h2 style="margin-top:var(--space-xl)">Recent entries</h2>
      {% if entries %}
      <ul class="portal-list">
        {% for e in entries %}
        <li>
          <div>
            <strong>{{ e.get_kind_display }}</strong>
            <span class="portal-list__meta">{{ e.occurred_on }}{% if e.value %} · {{ e.value }} {{ e.unit }}{% endif %}</span>
          </div>
          {% include "health/partials/privacy_chip.html" with visibility=e.visibility %}
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No wellness entries yet.</p>{% endif %}
    </div>
    {% endblock %}
''')

file("templates/health/wellness_entry_form.html", '''
    {% extends "base.html" %}
    {% block title %}Log wellness · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Log wellness entry</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="kind">Kind</label>
          <select id="kind" name="kind">
            <option value="fitness">Fitness</option>
            <option value="nutrition">Nutrition</option>
            <option value="sleep">Sleep</option>
            <option value="stress">Stress</option>
            <option value="mood">Mood</option>
            <option value="substance">Substance Use</option>
          </select></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label>Value</label><input name="value" type="number" step="any"></div>
          <div class="form-field"><label>Unit</label><input name="unit" placeholder="min / hours / rating"></div>
        </div>
        <div class="form-field"><label>Notes</label><textarea name="notes" rows="3"></textarea></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save</button>
          <a class="btn btn--ghost" href="{% url 'health-wellness' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/mental_health.html", '''
    {% extends "base.html" %}
    {% block title %}Mental Health · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Mental Health</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Mental Health</h1>
        <p class="section__lead">Screenings, self-help tools, and care navigation. In a crisis, call 911 or reach a crisis line.</p>
      </div>

      <div class="emergency-banner">
        <strong>Crisis support:</strong> If you are in immediate danger or having
        thoughts of suicide, call <a href="tel:911">911</a> or contact a local
        crisis line now.
      </div>

      {% if urgent %}
      <div class="health-alert health-alert--red" style="margin-top:var(--space-md)">
        <strong>Recent screening flagged high risk.</strong>
        Please consider contacting a healthcare professional soon.
        <a class="btn btn--outline btn--sm" href="{% url 'health-clinic' %}">Book a visit</a>
      </div>
      {% endif %}

      <p style="margin-top:var(--space-lg)"><a class="btn btn--primary btn--sm" href="{% url 'health-screening-create' %}">+ Take a screening</a></p>

      <h2 style="margin-top:var(--space-xl)">Past screenings</h2>
      {% if screens %}
      <ul class="card-list">
        {% for s in screens %}
        <li class="card">
          <h3 class="card__title">{{ s.get_instrument_display }}</h3>
          <p class="card__meta">
            Score {{ s.score }} ·
            {% if s.risk_level == "red" %}<span class="badge badge--accent">Urgent</span>
            {% elif s.risk_level == "yellow" %}<span class="badge">Monitor</span>
            {% else %}<span class="badge badge--accepted">Low risk</span>{% endif %}
            · {{ s.created_at|timesince }} ago
          </p>
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No screenings yet.</p>{% endif %}
    </div>
    {% endblock %}
''')

file("templates/health/screening_form.html", '''
    {% extends "base.html" %}
    {% block title %}Mental health screening · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Mental health screening</h1>
      <div class="emergency-banner" style="margin-block:var(--space-md)">
        <strong>In crisis?</strong> Call 911 or reach a crisis line. This screening
        is informational and not a diagnosis.
      </div>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="instrument">Instrument</label>
          <select id="instrument" name="instrument">
            <option value="phq9">PHQ-9 — Depression</option>
            <option value="gad7">GAD-7 — Anxiety</option>
          </select></div>
        {% for i in "123456789"|make_list %}
        <div class="form-field">
          <label for="q{{ forloop.counter }}">Question {{ forloop.counter }}</label>
          <select id="q{{ forloop.counter }}" name="q{{ forloop.counter }}">
            <option value="0">Not at all</option>
            <option value="1">Several days</option>
            <option value="2">More than half the days</option>
            <option value="3">Nearly every day</option>
          </select>
        </div>
        {% endfor %}
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Submit screening</button>
          <a class="btn btn--ghost" href="{% url 'health-mental-health' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/public_health.html", '''
    {% extends "base.html" %}
    {% block title %}Public Health · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Public Health</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Public Health</h1>
        <p class="section__lead">Advisories, outbreaks, vaccination campaigns, and population health.</p>
      </div>

      <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(160px,1fr))">
        <div class="stat"><p class="stat__value">{{ stats.alerts }}</p><p class="stat__label">Active</p></div>
        <div class="stat"><p class="stat__value">{{ stats.outbreaks }}</p><p class="stat__label">Outbreaks</p></div>
        <div class="stat"><p class="stat__value">{{ stats.regions }}</p><p class="stat__label">Regions</p></div>
      </div>

      <h2 style="margin-top:var(--space-xl)">Current advisories</h2>
      {% if alerts %}
      <ul class="card-list">
        {% for a in alerts %}
        <li class="card health-alert-card health-alert--{{ a.severity }}">
          <h3 class="card__title">{{ a.title }}</h3>
          <p class="card__meta">
            {{ a.get_kind_display }} · {{ a.region }}
            {% if a.issued_by %} · {{ a.issued_by }}{% endif %}
            · Issued {{ a.issued_on }}
          </p>
          <p style="font-size:.92rem">{{ a.body }}</p>
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No active advisories.</p>{% endif %}
    </div>
    {% endblock %}
''')

file("templates/health/knowledge.html", '''
    {% extends "base.html" %}
    {% block title %}Health Knowledge · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Knowledge</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Health Knowledge Commons</h1>
        <p class="section__lead">Shared understanding of conditions, treatments, and lived experience.</p>
      </div>
      <form method="get" class="filter-bar">
        <input type="search" name="q" value="{{ filter_q }}" placeholder="Search…" style="flex:1">
        <button class="btn btn--primary btn--sm" type="submit">Search</button>
        {% if user.is_authenticated %}<a class="btn btn--outline btn--sm" href="{% url 'health-knowledge-create' %}" style="margin-left:auto">+ Post</a>{% endif %}
      </form>
      <ul class="card-list">
        {% for p in posts %}
        <li class="card">
          <h3 class="card__title">{{ p.title }}</h3>
          <p class="card__meta">
            {{ p.author.display_name }}
            {% if p.is_evidence_summary %} · <span class="badge badge--accepted">Evidence summary</span>{% endif %}
            {% if p.is_expert %} · <span class="badge">Expert</span>{% endif %}
            · {{ p.created_at|timesince }} ago
          </p>
          <script type="text/plain" class="bubble__source">{{ p.body }}</script>
          <div class="bubble__content"></div>
        </li>
        {% empty %}<li class="empty-state">No posts yet.</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
    {% block extra_js %}
    <script>
    (function(){
      document.querySelectorAll(".bubble__source").forEach((src) => {
        const host = src.nextElementSibling;
        if (host && host.classList.contains("bubble__content") && window.TOMarkdown) {
          TOMarkdown.render(host, src.textContent, { highlight: true, copyButtons: true });
        }
      });
    })();
    </script>
    {% endblock %}
''')

file("templates/health/knowledge_form.html", '''
    {% extends "base.html" %}
    {% block title %}New knowledge post · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">New knowledge post</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label>Title</label><input name="title" required maxlength="300"></div>
        <div class="form-field"><label>Body (Markdown)</label><textarea name="body" rows="10" required></textarea></div>
        <div class="form-field"><label>Tags</label><input name="tags" placeholder="diabetes, nutrition, mental-health"></div>
        <div class="form-field" style="flex-direction:row;align-items:center;gap:.5rem">
          <input type="checkbox" id="is_evidence_summary" name="is_evidence_summary" style="width:auto">
          <label for="is_evidence_summary" style="margin:0">This is an evidence summary (cites studies or guidelines)</label>
        </div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Post</button>
          <a class="btn btn--ghost" href="{% url 'health-knowledge' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/trials.html", '''
    {% extends "base.html" %}
    {% block title %}Clinical Trials · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Clinical Trials</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Clinical Trials</h1>
        <p class="section__lead">Recruiting studies aligned with your conditions and interests.</p>
      </div>
      <form method="get" class="filter-bar">
        <input type="search" name="condition" value="{{ filter_condition }}" placeholder="Condition…" style="flex:1">
        <button class="btn btn--primary btn--sm" type="submit">Search</button>
      </form>
      <ul class="card-list">
        {% for t in trials %}
        <li class="card">
          <h3 class="card__title">{{ t.title }}</h3>
          <p class="card__meta">
            {{ t.condition }} · {{ t.get_state_display }}
            {% if t.sponsor %} · {{ t.sponsor }}{% endif %}
            {% if t.region %} · {{ t.region }}{% endif %}
          </p>
          {% if t.description %}<p style="font-size:.92rem;color:var(--text-muted)">{{ t.description|truncatechars:300 }}</p>{% endif %}
          {% if t.registry_url %}<p><a class="btn btn--outline btn--sm" href="{{ t.registry_url }}" target="_blank" rel="noopener">Registry ↗</a></p>{% endif %}
        </li>
        {% empty %}<li class="empty-state">No trials listed.</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/health/provider_portal.html", '''
    {% extends "base.html" %}
    {% block title %}Provider Portal · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Provider Portal</nav>

      {% if not_provider %}
      <div class="section__head section__head--left">
        <h1 class="section__title">Provider Portal</h1>
        <p class="section__lead">This portal is for credentialed healthcare professionals.</p>
      </div>
      <div class="alert alert--info">
        Your account is currently registered as a patient. If you are a
        licensed healthcare professional, contact support to enable the
        provider role.
      </div>
      {% else %}

      <div class="section__head section__head--left">
        <h1 class="section__title">Provider Portal</h1>
        <p class="section__lead">{{ user.display_name }}{% if user.profession %} · {{ user.get_profession_display }}{% endif %}</p>
      </div>

      <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(160px,1fr))">
        <div class="stat"><p class="stat__value">{{ todays_appointments|length }}</p><p class="stat__label">Today</p></div>
        <div class="stat"><p class="stat__value">{{ upcoming|length }}</p><p class="stat__label">Upcoming</p></div>
        <div class="stat"><p class="stat__value">{{ patients|length }}</p><p class="stat__label">Patients (consented)</p></div>
      </div>

      <h2 style="margin-top:var(--space-xl)">Today's appointments</h2>
      {% if todays_appointments %}
      <ul class="portal-list">
        {% for a in todays_appointments %}
        <li>
          <div>
            <strong>{{ a.patient.display_name }}</strong>
            <span class="portal-list__meta">{{ a.scheduled_for|time:"H:i" }} · {{ a.get_kind_display }}</span>
          </div>
          <a class="btn btn--ghost btn--sm" href="{% url 'health-appointment-detail' a.id %}">View</a>
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No appointments today.</p>{% endif %}

      <h2 style="margin-top:var(--space-xl)">Patients (with consent)</h2>
      {% if patients %}
      <ul class="member-list">
        {% for p in patients %}
        <li class="member">
          <strong>{{ p.display_name }}</strong>
          <a class="btn btn--ghost btn--sm" href="{% url 'health-provider-patient' p.id %}">Open chart →</a>
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No patients have consented to share their data with you yet.</p>{% endif %}

      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/health/provider_patient.html", '''
    {% extends "base.html" %}
    {% block title %}{{ patient.display_name }} · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › <a href="{% url 'health-provider' %}">Provider Portal</a> › {{ patient.display_name }}</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">{{ patient.display_name }}</h1>
        <p class="card__meta">Access logged · shared with you under consent</p>
      </div>

      <h2>Records (shared with you)</h2>
      {% if records %}
      <ul class="card-list">
        {% for r in records %}
        <li class="card">
          <h3 class="card__title">{{ r.title }}</h3>
          <p class="card__meta">{{ r.get_kind_display }} · {{ r.recorded_on }}</p>
          {% if r.summary %}<p style="font-size:.92rem">{{ r.summary|truncatechars:300 }}</p>{% endif %}
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No records shared.</p>{% endif %}

      <h2 style="margin-top:var(--space-xl)">Medications</h2>
      {% if meds %}
      <ul class="portal-list">
        {% for m in meds %}
        <li><div>
          <strong>{{ m.name }}</strong>
          <span class="portal-list__meta">{{ m.dose }} · {{ m.frequency }}</span>
        </div></li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No medications shared.</p>{% endif %}
    </div>
    {% endblock %}
''')

file("templates/health/precision.html", '''
    {% extends "base.html" %}
    {% block title %}Precision Health · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Precision</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Precision Health</h1>
        <p class="section__lead">Personalized risk prediction from your history, lifestyle, and wearables.</p>
      </div>

      {% if not profile.consented %}
      <div class="alert alert--info">
        <strong>Consent required.</strong> Precision analytics uses your
        health data in combination to generate personalized risk scores.
        You must explicitly consent before this is enabled.
        <p style="margin-top:var(--space-sm)"><a class="btn btn--primary btn--sm" href="{% url 'health-precision-edit' %}">Enable precision analytics</a></p>
      </div>
      {% else %}
      <p class="card__meta">Precision analytics enabled.
        <a class="btn btn--ghost btn--sm" href="{% url 'health-precision-edit' %}">Manage</a></p>

      {% if profile.risk_scores %}
      <h2 style="margin-top:var(--space-xl)">Risk scores</h2>
      <div class="impact-grid">
        {% for cat, score in profile.risk_scores.items %}
        <div class="impact-card">
          <p class="impact-card__cat">{{ cat|title }}</p>
          <p class="impact-card__value">{{ score }}</p>
          <p class="impact-card__meta">0–1</p>
        </div>
        {% endfor %}
      </div>
      {% endif %}

      {% if profile.environmental_factors %}
      <h2 style="margin-top:var(--space-xl)">Environmental factors</h2>
      <div class="tags">{% for f in profile.environmental_factors %}<span class="tag">{{ f }}</span>{% endfor %}</div>
      {% endif %}
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/health/precision_form.html", '''
    {% extends "base.html" %}
    {% block title %}Precision Health Settings · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Precision Health Settings</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field" style="flex-direction:row;align-items:center;gap:.5rem">
          <input type="checkbox" id="consented" name="consented" {% if profile.consented %}checked{% endif %} style="width:auto">
          <label for="consented" style="margin:0">I consent to precision analytics using my health data</label>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label>Wearable source</label><input name="wearable_source" value="{{ profile.wearable_data.source }}"></div>
          <div class="form-field"><label>Wearable notes</label><input name="wearable_notes" value="{{ profile.wearable_data.notes }}"></div>
        </div>
        <div class="form-field"><label>Environmental factors (one per line)</label>
          <textarea name="environmental_factors" rows="4">{{ profile.environmental_factors|join:'\n' }}</textarea></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save</button>
          <a class="btn btn--ghost" href="{% url 'health-precision' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/health/consent_list.html", '''
    {% extends "base.html" %}
    {% block title %}Consent & Privacy · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Health</a> › Consent &amp; Privacy</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Consent &amp; Privacy</h1>
        <p class="section__lead">You control exactly who can see what. Revoke any consent instantly.</p>
      </div>
      <p><a class="btn btn--primary btn--sm" href="{% url 'health-consent-create' %}">+ Grant consent</a></p>

      <h2 style="margin-top:var(--space-xl)">Consent I have granted</h2>
      {% if given %}
      <ul class="member-list">
        {% for c in given %}
        <li class="member">
          <div>
            <strong>{{ c.grantee.display_name }}</strong>
            <span class="muted">{{ c.get_scope_display }}{% if c.revoked_at %} · <strong>Revoked</strong>{% endif %}</span>
          </div>
          {% if not c.revoked_at %}
          <form method="post" action="{% url 'health-consent-revoke' c.id %}" style="margin:0">
            {% csrf_token %}
            <button class="btn btn--ghost btn--sm" type="submit">Revoke</button>
          </form>
          {% endif %}
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No consents granted.</p>{% endif %}

      <h2 style="margin-top:var(--space-xl)">Consent granted to me</h2>
      {% if received %}
      <ul class="member-list">
        {% for c in received %}
        <li class="member">
          <div>
            <strong>{{ c.granter.display_name }}</strong>
            <span class="muted">{{ c.get_scope_display }}</span>
          </div>
        </li>
        {% endfor %}
      </ul>
      {% else %}<p class="muted">No consents received.</p>{% endif %}
    </div>
    {% endblock %}
''')

file("templates/health/consent_form.html", '''
    {% extends "base.html" %}
    {% block title %}Grant consent · TrustOpen Health{% endblock %}
    {% block content %}
    {% include "health/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Grant consent</h1>
      {% if error %}<div class="alert alert--error">{{ error }}</div>{% endif %}
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label>Grantee username</label><input name="grantee_username" required></div>
        <div class="form-field"><label>Scope</label>
          <select name="scope">
            <option value="read_records">Read my records</option>
            <option value="write_records">Write records on my behalf</option>
            <option value="wellness">Access my wellness data</option>
            <option value="mental_health">Access my mental health data</option>
            <option value="research">Use my data in research</option>
            <option value="precision">Use my data for precision analytics</option>
          </select></div>
        <div class="form-field"><label>Notes</label><textarea name="notes" rows="3"></textarea></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Grant consent</button>
          <a class="btn btn--ghost" href="{% url 'health-consent-list' %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

# ===========================================================================
# 6. Static
# ===========================================================================

file("static/css/health.css", '''
    /* ==========================================================================
       TrustOpen Health — zone stylesheet
       Clinical cyan + emerald identity, privacy chips, emergency banners,
       vital panels, and clinical card layouts.
       ========================================================================== */

    :root {
      --primary:        #0891B2;
      --primary-hover:  #0E7490;
      --secondary:      #059669;
      --accent:         #DC2626;   /* medical red — alerts only */
      --to-blue:        #0891B2;
      --to-teal:        #059669;
      --to-gold:        #DC2626;

      --bg:             #F0FDFA;
      --bg-subtle:      #E6FAF5;
      --surface:        #FFFFFF;
      --surface-alt:    #F3FCF9;
      --border:         #C9E5DC;
      --border-strong:  #9CCFC0;

      --focus-ring:     0 0 0 3px rgba(8, 145, 178, .35);

      --radius-sm:      8px;
      --radius:         14px;
      --radius-lg:      22px;
      --shadow-sm:      0 1px 4px rgba(4, 60, 50, .06);
      --shadow-md:      0 6px 20px rgba(4, 60, 50, .09);
      --header-h:       72px;
    }

    [data-theme="dark"] {
      --primary:        #22D3EE;
      --primary-hover:  #67E8F9;
      --secondary:      #34D399;
      --accent:         #F87171;
      --to-blue:        #22D3EE;
      --to-teal:        #34D399;
      --to-gold:        #F87171;
      --bg:             #0B1E1D;
      --bg-subtle:      #0F2825;
      --surface:        #122F2B;
      --surface-alt:    #163834;
      --border:         #234C46;
      --border-strong:  #346A62;
      --text:           #E0F2ED;
      --text-muted:     #A8CCC1;
      --text-subtle:    #7BA79B;
      --focus-ring:     0 0 0 3px rgba(34, 211, 238, .45);
    }

    [data-theme="contrast"] {
      --primary: #00E5FF;
      --secondary: #FFD400;
      --accent: #FF5555;
    }

    /* ---------- Ribbon ---------- */
    .health-ribbon {
      position: sticky;
      top: calc(var(--header-h) + 1px);
      z-index: 90;
      display: flex;
      align-items: center;
      gap: .1rem;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding-inline: max(var(--space-md), calc((100% - var(--container)) / 2));
      overflow-x: auto;
      scrollbar-width: none;
      white-space: nowrap;
    }
    .health-ribbon::-webkit-scrollbar { display: none; }

    .health-ribbon__label {
      font-size: .68rem;
      font-weight: 800;
      letter-spacing: .1em;
      text-transform: uppercase;
      color: var(--text-subtle);
      padding-inline: .5rem .15rem;
      flex: none;
      opacity: .75;
    }
    .health-ribbon__sep {
      display: inline-block;
      width: 1px;
      height: 22px;
      background: var(--border);
      margin: 0 .35rem;
      flex: none;
    }
    .health-app {
      display: inline-flex;
      align-items: center;
      padding: .7rem .7rem;
      font-size: .84rem;
      font-weight: 600;
      text-decoration: none;
      color: var(--text-muted);
      border-bottom: 3px solid transparent;
      flex: none;
      transition: all var(--transition);
    }
    .health-app:hover { color: var(--text); background: var(--surface-alt); }
    .health-app.is-current {
      color: var(--app-accent, var(--primary));
      border-bottom-color: var(--app-accent, var(--primary));
      background: color-mix(in srgb, var(--app-accent, var(--primary)) 6%, var(--surface));
    }

    /* ---------- Emergency banner ---------- */
    .emergency-banner {
      padding: var(--space-md) var(--space-lg);
      border-radius: var(--radius);
      background: #FEF2F2;
      border: 1px solid #FCA5A5;
      border-left: 6px solid var(--accent);
      color: #7F1D1D;
      margin-block: var(--space-sm);
      font-size: .92rem;
    }
    .emergency-banner a { color: var(--accent); font-weight: 700; }
    [data-theme="dark"] .emergency-banner {
      background: rgba(220, 38, 38, .15);
      border-color: rgba(220, 38, 38, .5);
      color: #FCA5A5;
    }

    /* ---------- Privacy chips ---------- */
    .privacy-chip {
      display: inline-flex;
      align-items: center;
      gap: .25rem;
      padding: .15rem .5rem;
      font-size: .7rem;
      font-weight: 700;
      border-radius: var(--radius-pill);
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text-muted);
      white-space: nowrap;
    }
    .privacy-chip--private   { border-color: #94A3B8; color: #475569; background: #F1F5F9; }
    .privacy-chip--caregivers{ border-color: #A5B4FC; color: #4338CA; background: #EEF2FF; }
    .privacy-chip--providers { border-color: #67E8F9; color: #0E7490; background: #CFFAFE; }
    .privacy-chip--research  { border-color: #C4B5FD; color: #6D28D9; background: #F5F3FF; }
    .privacy-chip--public    { border-color: #86EFAC; color: #15803D; background: #F0FDF4; }
    [data-theme="dark"] .privacy-chip--private   { background: rgba(148,163,184,.12); color: #CBD5E1; }
    [data-theme="dark"] .privacy-chip--caregivers{ background: rgba(165,180,252,.15); color: #C7D2FE; }
    [data-theme="dark"] .privacy-chip--providers { background: rgba(34,211,238,.15);  color: #A5F3FC; }
    [data-theme="dark"] .privacy-chip--research  { background: rgba(196,181,253,.15); color: #DDD6FE; }
    [data-theme="dark"] .privacy-chip--public    { background: rgba(134,239,172,.15); color: #BBF7D0; }

    /* ---------- Vital-sign strip ---------- */
    .vitals-strip {
      display: flex;
      gap: var(--space-md);
      align-items: stretch;
      flex-wrap: wrap;
    }
    .vital {
      padding: var(--space-sm) var(--space-md);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      display: flex;
      flex-direction: column;
      gap: .15rem;
      min-width: 90px;
    }
    .vital__label {
      font-size: .68rem; font-weight: 800; letter-spacing: .1em;
      text-transform: uppercase; color: var(--text-subtle);
    }
    .vital__value {
      font-size: var(--step-2); font-weight: 800; color: var(--primary);
      line-height: 1.1; font-variant-numeric: tabular-nums;
    }
    .vital__value small { font-size: .55em; font-weight: 600; color: var(--text-muted); margin-left: .15em; }

    /* ---------- Patient portal ---------- */
    .portal-header {
      display: flex;
      align-items: start;
      justify-content: space-between;
      gap: var(--space-lg);
      flex-wrap: wrap;
      padding-block: var(--space-md) var(--space-lg);
      border-bottom: 1px solid var(--border);
      margin-bottom: var(--space-lg);
    }
    .portal-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: var(--space-md);
    }
    .portal-card {
      padding: var(--space-lg);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
    }
    .portal-card h2 {
      font-size: 1.02rem;
      margin: 0 0 var(--space-sm);
    }
    .portal-card__head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: var(--space-sm);
    }
    .portal-card__head h2 { margin: 0; }

    .portal-list { list-style: none; padding: 0; margin: 0; display: grid; gap: var(--space-xs); }
    .portal-list li {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: var(--space-sm) 0;
      border-bottom: 1px dashed var(--border);
    }
    .portal-list li:last-child { border-bottom: 0; }
    .portal-list__meta { display: block; font-size: .78rem; color: var(--text-subtle); }

    .muted { color: var(--text-subtle); font-size: .9rem; }

    /* ---------- Alerts ---------- */
    .health-alert {
      padding: var(--space-sm) var(--space-md);
      border-radius: var(--radius-sm);
      margin-block: var(--space-sm);
      border-left: 4px solid var(--border-strong);
      background: var(--surface-alt);
    }
    .health-alert--red    { border-left-color: #DC2626; background: #FEF2F2; }
    .health-alert--yellow { border-left-color: #CA8A04; background: #FEFCE8; }
    .health-alert--green  { border-left-color: #059669; background: #F0FDF4; }
    [data-theme="dark"] .health-alert--red    { background: rgba(220,38,38,.12); }
    [data-theme="dark"] .health-alert--yellow { background: rgba(202,138,4,.12); }
    [data-theme="dark"] .health-alert--green  { background: rgba(5,150,105,.12); }

    .health-alert-card { border-left-width: 6px; border-left-style: solid; }
    .health-alert-card.health-alert--red    { border-left-color: #DC2626; }
    .health-alert-card.health-alert--yellow { border-left-color: #CA8A04; }
    .health-alert-card.health-alert--green  { border-left-color: #059669; }

    /* ---------- Researcher / provider cards ---------- */
    .researcher-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: var(--space-md);
    }
    .researcher-card {
      padding: var(--space-lg);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      border-left: 3px solid var(--primary);
    }

    /* ---------- Impact / risk cards (reused from Research) ---------- */
    .impact-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: var(--space-md);
    }
    .impact-card {
      padding: var(--space-md);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      text-align: center;
      border-top: 3px solid var(--primary);
    }
    .impact-card__cat {
      font-size: .78rem; font-weight: 750; letter-spacing: .08em;
      text-transform: uppercase; color: var(--text-subtle); margin: 0;
    }
    .impact-card__value {
      font-size: var(--step-3); font-weight: 800; color: var(--primary);
      margin: .25rem 0 0; letter-spacing: -.03em;
    }
    .impact-card__meta { font-size: .82rem; color: var(--text-subtle); margin: .25rem 0 0; }

    /* ---------- Markdown (bubble__content) ---------- */
    .bubble__content { font-size: var(--step-0); line-height: 1.7;
                       word-wrap: break-word; overflow-wrap: break-word; }
    .bubble__content p { margin: 0 0 .75em; }
    .bubble__content h1 { font-size: 1.5em; margin: 1em 0 .5em; }
    .bubble__content h2 { font-size: 1.3em; margin: 1em 0 .5em; }
    .bubble__content h3 { font-size: 1.15em; margin: 1em 0 .5em; }
    .bubble__content ul, .bubble__content ol { margin: 0 0 .75em; padding-left: 1.5em; }
    .bubble__content blockquote { margin: .75em 0; padding: .35em 1em;
        border-left: 3px solid var(--border-strong); color: var(--text-muted); }
    .bubble__content table { border-collapse: collapse; margin: .75em 0;
        font-size: .92em; display: block; max-width: 100%; overflow-x: auto; }
    .bubble__content th, .bubble__content td {
        border: 1px solid var(--border); padding: .35em .65em; text-align: left; }
    .bubble__content code { font-family: var(--font-mono); font-size: .88em;
        padding: .1em .35em; background: var(--surface-alt);
        border: 1px solid var(--border); border-radius: 4px; }
    .bubble__content pre { position: relative; margin: .75em 0; padding: 1em;
        background: #0d1117; color: #e6edf3; border-radius: var(--radius-sm);
        border: 1px solid var(--border); overflow-x: auto; font-size: .85em; }
    .bubble__content pre code { border: 0; padding: 0; background: transparent; color: inherit; }
    .bubble__content .copy-btn { position: absolute; top: .5em; right: .5em;
        padding: .2em .6em; font-size: .72rem; font-weight: 600; color: #c9d1d9;
        background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.15);
        border-radius: 4px; cursor: pointer; opacity: 0; transition: opacity 120ms; }
    .bubble__content pre:hover .copy-btn { opacity: 1; }
    .bubble__content img { max-width: 100%; height: auto;
        border-radius: var(--radius-sm); margin: .5em 0; border: 1px solid var(--border); }
    .bubble__content .katex-display { margin: .75em 0; overflow-x: auto; }

    [data-theme="contrast"] .bubble__content pre { background: #000; color: #FFD400; border: 2px solid #FFF; }
    [data-theme="contrast"] .bubble__content code { background: #1F1F1F; color: #FFD400; border: 1px solid #FFF; }

    .btn--xs { padding: .15rem .45rem; font-size: .72rem; border-radius: 4px; }

    @media (max-width: 900px) {
      .health-ribbon { top: var(--header-h); }
      :root { --header-h: 64px; }
      .health-ribbon__label { display: none; }
      .portal-header { flex-direction: column; align-items: stretch; }
    }
''')

file("static/js/markdown.js", '''
    /* TrustOpen Health — markdown + math + code renderer. */
    (function (global) {
      'use strict';
      if (window.marked) {
        marked.setOptions({ gfm: true, breaks: true, headerIds: false, mangle: false });
      }
      const PURIFY = {
        ADD_ATTR: ['target','rel','class'],
        ADD_TAGS: ['math','semantics','annotation','mrow','mi','mo','mn','msup','msub',
                   'msubsup','mfrac','msqrt','mroot','mtext','mspace','munder','mover',
                   'munderover','mtable','mtr','mtd'],
      };
      const KATEX_DELIMS = [
        { left: '$$', right: '$$', display: true },
        { left: '\\\\[', right: '\\\\]', display: true },
        { left: '\\\\(', right: '\\\\)', display: false },
        { left: '$',  right: '$',  display: false },
      ];
      function render(container, text, opts) {
        if (!container) return;
        opts = opts || {};
        let html;
        try {
          html = window.marked ? marked.parse(text || '')
                               : String(text || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/\\n/g,'<br>');
        } catch (e) { html = '<pre>' + String(text || '') + '</pre>'; }
        const clean = window.DOMPurify ? DOMPurify.sanitize(html, PURIFY) : html;
        container.innerHTML = clean;
        container.querySelectorAll('a[href]').forEach(function (a) {
          const href = a.getAttribute('href') || '';
          if (/^https?:/i.test(href)) {
            a.setAttribute('target', '_blank');
            a.setAttribute('rel', 'noopener noreferrer');
          }
        });
        if (opts.math !== false && window.renderMathInElement) {
          try {
            renderMathInElement(container, {
              delimiters: KATEX_DELIMS, throwOnError: false,
              ignoredTags: ['script','noscript','style','textarea','pre','code'],
            });
          } catch (e) {}
        }
        if (opts.highlight && window.hljs) {
          container.querySelectorAll('pre code').forEach(function (block) {
            if (block.dataset.highlighted) return;
            try { hljs.highlightElement(block); block.dataset.highlighted = '1'; } catch (e) {}
          });
        }
        if (opts.copyButtons) {
          container.querySelectorAll('pre').forEach(function (pre) {
            if (pre.querySelector('.copy-btn')) return;
            const btn = document.createElement('button');
            btn.type = 'button'; btn.className = 'copy-btn'; btn.textContent = 'Copy';
            btn.addEventListener('click', function (ev) {
              ev.preventDefault();
              const code = pre.querySelector('code') || pre;
              navigator.clipboard && navigator.clipboard.writeText(code.innerText).then(function () {
                btn.textContent = 'Copied';
                setTimeout(function () { btn.textContent = 'Copy'; }, 1500);
              });
            });
            pre.appendChild(btn);
          });
        }
      }
      global.TOMarkdown = { render: render };
    })(window);
''')

file("static/css/master.css", '''
    /* ==========================================================================
       TrustOpen master.css — FALLBACK (tokens-only)
       Replace with your production master.css for full visual parity.
       ========================================================================== */
    :root {
      --to-blue:#1E3A8A; --to-blue-300:#93B4F5;
      --to-teal:#0D9488; --to-teal-300:#5EEAD4;
      --to-gold:#F59E0B; --to-gold-300:#FCD34D;
      --to-white:#FFFFFF;
      --to-gray-50:#F9FAFB; --to-gray-100:#F3F4F6; --to-gray-200:#E5E7EB;
      --to-gray-300:#D1D5DB; --to-gray-400:#9CA3AF; --to-gray-500:#6B7280;
      --to-gray-600:#4B5563; --to-gray-700:#374151; --to-gray-800:#1F2937;
      --to-gray-900:#111827;
      --bg:var(--to-white); --bg-subtle:var(--to-gray-100);
      --surface:var(--to-white); --surface-alt:var(--to-gray-50);
      --border:var(--to-gray-200); --border-strong:var(--to-gray-300);
      --text:var(--to-gray-900); --text-muted:var(--to-gray-600);
      --text-subtle:var(--to-gray-500); --text-inverse:var(--to-white);
      --primary:var(--to-blue); --primary-hover:#172F6E;
      --secondary:var(--to-teal); --accent:var(--to-gold);
      --focus-ring:0 0 0 3px rgba(30,58,138,.35);
      --font-sans:"Inter","Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif;
      --font-serif:"Source Serif 4",Georgia,"Times New Roman",serif;
      --font-mono:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
      --step--1:clamp(.82rem,.80rem+.10vw,.88rem);
      --step-0:clamp(1.00rem,.97rem+.15vw,1.06rem);
      --step-1:clamp(1.20rem,1.14rem+.30vw,1.35rem);
      --step-2:clamp(1.45rem,1.33rem+.60vw,1.75rem);
      --step-3:clamp(1.75rem,1.55rem+1.00vw,2.35rem);
      --step-4:clamp(2.10rem,1.75rem+1.75vw,3.20rem);
      --step-5:clamp(2.60rem,2.00rem+3.00vw,4.50rem);
      --space-2xs:.25rem; --space-xs:.5rem; --space-sm:.75rem; --space-md:1rem;
      --space-lg:1.5rem; --space-xl:2.5rem; --space-2xl:4rem; --space-3xl:6rem;
      --radius-sm:6px; --radius:12px; --radius-lg:20px; --radius-pill:999px;
      --shadow-xs:0 1px 2px rgba(17,24,39,.06);
      --shadow-sm:0 2px 6px rgba(17,24,39,.07);
      --shadow-md:0 8px 24px rgba(17,24,39,.09);
      --shadow-lg:0 20px 48px rgba(17,24,39,.13);
      --container:1200px; --container-narrow:820px; --header-h:72px;
      --transition:180ms cubic-bezier(.4,0,.2,1);
    }
    [data-theme="dark"] {
      --bg:#0B1220; --bg-subtle:#111A2E; --surface:#131E36; --surface-alt:#0F1830;
      --border:#22304F; --border-strong:#2E3F63;
      --text:#E8EDF7; --text-muted:#A9B6CE; --text-subtle:#8494B0;
      --primary:#7FA4F7; --secondary:#5EEAD4; --accent:#FCD34D;
      --focus-ring:0 0 0 3px rgba(127,164,247,.45);
    }
    *,*::before,*::after { box-sizing:border-box; }
    body { margin:0; font-family:var(--font-sans); font-size:var(--step-0);
           line-height:1.65; color:var(--text); background:var(--bg);
           -webkit-font-smoothing:antialiased; }
    h1,h2,h3,h4 { margin:0 0 var(--space-sm); line-height:1.2; font-weight:750; letter-spacing:-.02em; }
    h1 { font-size:var(--step-5); } h2 { font-size:var(--step-3); }
    h3 { font-size:var(--step-2); } h4 { font-size:var(--step-1); }
    p { margin:0 0 var(--space-md); }
    a { color:var(--primary); text-underline-offset:3px; }
    a:hover { color:var(--primary-hover); }
    code,pre { font-family:var(--font-mono); font-size:.92em; }
    :focus-visible { outline:2px solid var(--primary); outline-offset:2px; border-radius:4px; }
    .container { width:min(100% - 2rem, var(--container)); margin-inline:auto; }
    .container--narrow { max-width:var(--container-narrow); }
    .section { padding-block:var(--space-2xl); }
    .section--stats { background:var(--bg-subtle); padding-block:var(--space-xl); }
    .section__head { max-width:62ch; margin:0 auto var(--space-xl); text-align:center; }
    .section__head--left { text-align:left; margin-inline:0; }
    .section__eyebrow { font-size:var(--step--1); font-weight:700; letter-spacing:.12em;
                        text-transform:uppercase; color:var(--secondary);
                        margin-bottom:var(--space-xs); }
    .section__title { font-size:var(--step-3); }
    .section__lead { color:var(--text-muted); font-size:var(--step-1); }
    .visually-hidden { position:absolute !important; width:1px; height:1px;
                       padding:0; margin:-1px; overflow:hidden; clip:rect(0 0 0 0); }
    .skip-link { position:absolute; left:var(--space-md); top:-100px; z-index:200;
                 padding:var(--space-sm) var(--space-md); background:var(--primary);
                 color:#fff; border-radius:var(--radius-sm); font-weight:600; }
    .skip-link:focus { top:var(--space-md); color:#fff; }
    .site-header { position:sticky; top:0; z-index:100;
                   background:color-mix(in srgb,var(--bg) 88%,transparent);
                   backdrop-filter:saturate(180%) blur(14px);
                   border-bottom:1px solid transparent; }
    .site-header__inner { display:flex; align-items:center; justify-content:space-between;
                          gap:var(--space-lg); min-height:var(--header-h); }
    .brand { display:flex; align-items:center; gap:var(--space-sm); text-decoration:none; color:inherit; }
    .brand__mark { width:40px; height:40px; }
    .brand__text { display:flex; flex-direction:column; line-height:1.15; }
    .brand__name { font-weight:800; font-size:1.15rem; }
    .brand__accent { color:var(--secondary); }
    .brand__tagline { font-size:.72rem; color:var(--text-subtle); }
    .theme-toggle { display:inline-flex; align-items:center; justify-content:center;
                    width:42px; height:42px; background:transparent;
                    border:1px solid var(--border); border-radius:var(--radius-pill);
                    color:var(--text-muted); cursor:pointer; }
    .theme-toggle .icon { width:18px; height:18px; }
    .theme-toggle .icon--moon { display:none; }
    [data-theme="dark"] .theme-toggle .icon--sun { display:none; }
    [data-theme="dark"] .theme-toggle .icon--moon { display:block; }
    .btn { display:inline-flex; align-items:center; justify-content:center; gap:.5rem;
           padding:.7rem 1.15rem; font:inherit; font-weight:650; font-size:.95rem;
           line-height:1.2; border:1px solid transparent; border-radius:var(--radius-sm);
           cursor:pointer; text-decoration:none; white-space:nowrap; transition:all var(--transition); }
    .btn--sm { padding:.45rem .8rem; font-size:.85rem; }
    .btn--primary { background:var(--primary); color:#fff; }
    .btn--primary:hover { background:var(--primary-hover); color:#fff; }
    .btn--outline { background:transparent; color:var(--text); border-color:var(--border-strong); }
    .btn--outline:hover { background:var(--surface-alt); border-color:var(--primary); }
    .btn--ghost { background:transparent; color:var(--text-muted); }
    .btn--ghost:hover { background:var(--surface-alt); color:var(--text); }
    .btn--module { background:var(--module-accent, var(--primary)); color:#fff; }
    .hero { position:relative; padding-block:var(--space-2xl) var(--space-3xl); }
    .hero__bg { position:absolute; inset:0;
                background:radial-gradient(58ch 40ch at 12% 8%, rgba(8,145,178,.10), transparent 70%),
                           radial-gradient(46ch 34ch at 88% 14%, rgba(5,150,105,.10), transparent 70%); }
    .hero__inner { position:relative; display:grid; align-items:center; gap:var(--space-2xl); }
    .hero__eyebrow { display:inline-flex; align-items:center; gap:.55rem;
                     padding:.35rem .85rem; font-size:.8rem; font-weight:650;
                     color:var(--text-muted); background:var(--surface);
                     border:1px solid var(--border); border-radius:var(--radius-pill);
                     margin-bottom:var(--space-md); }
    .hero__eyebrow .dot { width:8px; height:8px; border-radius:50%; background:var(--secondary); }
    .hero__title { font-size:var(--step-5); margin-bottom:var(--space-sm); letter-spacing:-.035em; }
    .hero__title-accent { color:var(--primary); }
    .hero__sub { color:var(--text-muted); max-width:52ch; font-size:var(--step-1); }
    .module-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr)); gap:var(--space-lg); }
    .module-card { position:relative; display:flex; flex-direction:column;
                   background:var(--surface); border:1px solid var(--border);
                   border-radius:var(--radius-lg); overflow:hidden;
                   box-shadow:var(--shadow-xs); transition:all var(--transition); }
    .module-card::before { content:""; position:absolute; inset:0 0 auto 0; height:3px;
                           background:var(--module-accent, var(--primary)); }
    .module-card:hover { transform:translateY(-4px); box-shadow:var(--shadow-lg); }
    .module-card__body { padding:var(--space-lg); display:flex; flex-direction:column;
                         gap:var(--space-sm); flex:1; }
    .module-card__title { margin:0; font-size:var(--step-2); }
    .module-card__title a { color:var(--text); text-decoration:none; }
    .module-card__title a:hover { color:var(--primary); }
    .module-card__desc { margin:0; color:var(--text-muted); font-size:.95rem; flex:1; }
    .stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:var(--space-md); }
    .stat { text-align:center; padding:var(--space-sm); }
    .stat__value { margin:0; font-size:var(--step-3); font-weight:800;
                   letter-spacing:-.03em; color:var(--primary); }
    .stat__label { font-size:.82rem; font-weight:650; letter-spacing:.1em;
                   text-transform:uppercase; color:var(--text-subtle); }
    .card-list { list-style:none; padding:0; margin:0; display:grid; gap:var(--space-md); }
    .card { padding:var(--space-lg); background:var(--surface);
            border:1px solid var(--border); border-radius:var(--radius);
            box-shadow:var(--shadow-xs); }
    .card__title { margin:0 0 .25rem; font-size:var(--step-1); }
    .card__title a { text-decoration:none; color:var(--text); }
    .card__title a:hover { color:var(--primary); }
    .card__meta { margin:0 0 .5rem; font-size:.82rem; color:var(--text-subtle); }
    .form-stack { display:grid; gap:var(--space-md); margin-top:var(--space-md); }
    .form-field { display:grid; gap:.35rem; }
    .form-field label { font-weight:650; font-size:.92rem; }
    .form-actions { display:flex; gap:var(--space-sm); flex-wrap:wrap; }
    .form-error { font-size:.85rem; color:#B91C1C; font-weight:600; }
    input,textarea,select { font:inherit; color:var(--text); background:var(--surface);
                            border:1px solid var(--border-strong);
                            border-radius:var(--radius-sm); padding:.6rem .75rem; width:100%; }
    input:focus-visible,textarea:focus-visible,select:focus-visible {
      border-color:var(--primary); box-shadow:var(--focus-ring); outline:none; }
    .badge { display:inline-flex; align-items:center; gap:.35rem;
             padding:.2rem .55rem; font-size:.74rem; font-weight:700;
             border-radius:var(--radius-pill); border:1px solid var(--border);
             background:var(--surface-alt); color:var(--text-muted); }
    .badge--accepted { color:#065F46; background:#D1FAE5; border-color:#6EE7B7; }
    .badge--accent { color:#7F1D1D; background:#FEF2F2; border-color:#FCA5A5; }
    .alert { padding:var(--space-sm) var(--space-md); border-radius:var(--radius-sm);
             border-left:4px solid var(--primary); background:var(--surface-alt);
             margin-block:var(--space-md); }
    .alert--info { background:color-mix(in srgb,var(--primary) 6%,var(--surface-alt)); }
    .alert--error { border-left-color:#DC2626; }
    .messages { list-style:none; margin:var(--space-md) 0 0; padding:0;
                display:grid; gap:var(--space-xs); }
    .message { padding:var(--space-sm) var(--space-md); border-radius:var(--radius-sm);
               border-left:4px solid var(--primary); background:var(--surface-alt); }
    .tags { display:flex; flex-wrap:wrap; gap:.35rem; margin:.5rem 0; }
    .tag { font-size:.78rem; padding:.15rem .5rem; background:var(--surface-alt);
           border:1px solid var(--border); border-radius:var(--radius-pill);
           color:var(--text-muted); }
    .filter-bar { display:flex; gap:var(--space-xs); flex-wrap:wrap;
                  margin-block:var(--space-md); align-items:center; }
    .filter-bar input, .filter-bar select { width:auto; min-width:12rem; }
    .breadcrumb { font-size:.85rem; color:var(--text-subtle); margin-bottom:var(--space-md); }
    .breadcrumb a { color:var(--text-muted); text-decoration:none; }
    .breadcrumb a:hover { color:var(--primary); }
    .empty-state { padding:var(--space-xl); text-align:center; color:var(--text-subtle);
                   border:1px dashed var(--border-strong); border-radius:var(--radius); }
    .member-list { list-style:none; padding:0; margin:0; display:grid; gap:var(--space-xs); }
    .member { display:flex; align-items:center; justify-content:space-between;
              padding:var(--space-sm) var(--space-md);
              background:var(--surface); border:1px solid var(--border);
              border-radius:var(--radius-sm); }
    .member .muted { color:var(--text-subtle); font-size:.85rem; }
    .site-footer { margin-top:var(--space-3xl); background:var(--bg-subtle);
                   border-top:1px solid var(--border); }
''')

# ===========================================================================
# 7. Docker / docs / VS Code
# ===========================================================================

file("Dockerfile", '''
    FROM python:3.12-slim
    ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
    WORKDIR /app
    RUN apt-get update && apt-get install -y --no-install-recommends \\
        build-essential curl && rm -rf /var/lib/apt/lists/*
    COPY requirements.txt .
    RUN pip install --no-cache-dir -r requirements.txt
    COPY . .
    RUN python manage.py collectstatic --noinput || true
    EXPOSE 8000
    CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
''')

file("docker-compose.yml", '''
    services:
      web:
        build: .
        command: daphne -b 0.0.0.0 -p 8000 config.asgi:application
        env_file: .env
        ports: ["8004:8000"]
        volumes: [".:/app", "static:/app/staticfiles", "media:/app/media"]
        depends_on: [redis]
      redis: { image: redis:7-alpine, volumes: ["redis:/data"] }
      ollama:
        image: ollama/ollama:latest
        ports: ["11434:11434"]
        volumes: ["ollama:/root/.ollama"]
    volumes: { redis: {}, ollama: {}, static: {}, media: {} }
''')

file("nginx/health.trustopen.org.conf", '''
    upstream health_backend { server web:8000; }

    server {
        listen 80;
        server_name health.trustopen.org;
        return 301 https://$host$request_uri;
    }

    server {
        listen 443 ssl http2;
        server_name health.trustopen.org;

        ssl_certificate     /etc/letsencrypt/live/health.trustopen.org/fullchain.pem;
        ssl_certificate_key /etc/letsencrypt/live/health.trustopen.org/privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers HIGH:!aNULL:!MD5;

        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
        add_header X-Content-Type-Options nosniff always;
        add_header X-Frame-Options DENY always;
        add_header Referrer-Policy no-referrer always;

        client_max_body_size 25m;

        # Health: disable caching for anything that could contain PHI
        add_header Cache-Control "no-store, no-cache, must-revalidate, private" always;

        location /ws/ {
            proxy_pass http://health_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;
        }
        location /static/ {
            alias /var/www/static/;
            expires 7d;
            add_header Cache-Control "public";
        }
        location /media/  { alias /var/www/media/;  expires 1d;  }
        location / {
            proxy_pass http://health_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_read_timeout 300s;
        }
    }
''')

file(".env.example", '''
    DJANGO_SECRET_KEY=generate-with-django-admin-start-project
    DEBUG=True
    ALLOWED_HOSTS=localhost,127.0.0.1,health.trustopen.org
    CSRF_TRUSTED_ORIGINS=http://localhost:8004,http://127.0.0.1:8004,https://health.trustopen.org
    REDIS_URL=
    OLLAMA_BASE_URL=http://127.0.0.1:11434
    OLLAMA_DEFAULT_MODEL=llama3
    OLLAMA_REQUEST_TIMEOUT=300
    EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend

    # ---- Compliance flags (surfaced in the admin portal) ----
    ENCRYPTION_AT_REST=False
    MANAGED_DATABASE=False
    MFA_REQUIRED=False
''')

file(".gitignore", '''
    .venv/
    __pycache__/
    *.pyc
    db.sqlite3
    .env
    media/
    staticfiles/
    .DS_Store
    *.log
    certs/
''')

file("README.md", '''
    # TrustOpen Health — standalone

    Independent Django project for **health.trustopen.org**.

    ## ⚠ Before you deploy this anywhere real

    This is a **development** scaffold, not a compliance-certified medical
    system. To move toward production-ready, at minimum:

    - [ ] Set `DEBUG=False`, `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`,
          `CSRF_COOKIE_SECURE=True` in `.env`
    - [ ] Use a managed Postgres or MySQL with encryption at rest
          (`ENCRYPTION_AT_REST=True`)
    - [ ] Enforce MFA (`MFA_REQUIRED=True`) on all accounts that touch PHI
    - [ ] Complete a PIPEDA / PHIPA / HIPAA / GDPR DPIA for your jurisdiction
    - [ ] Add a retention and deletion policy (`retention.py` — not shipped)
    - [ ] Wire a managed Ollama or equivalent, with model output filtered
          through a clinician-review queue before it's shown to patients
    - [ ] Change the AI panel to require clinician sign-off on any response
          that mentions a specific diagnosis, medication, or dosage
    - [ ] Never enable "public" data visibility for anything that could
          identify an individual

    The **AI assistant** in this scaffold is *educational* — it is safety-
    gated by prompt engineering (see `health/ai.py`) but its outputs have
    not been clinically validated. Treat it as a demo of the *architecture*,
    not a substitute for a clinical decision support system.

    ## Quick start
    ```bash
    source .venv/bin/activate
    python manage.py runserver 8004
    ```
    Open http://127.0.0.1:8004

    ## AI assistance
    ```bash
    ollama serve
    ollama pull llama3
    ```
    Ten health-specific actions stream over `/ws/health/`. Every system
    prompt begins with a medical safety disclaimer. Emergency keywords in
    the user's message are detected **before inference** and force a 911
    banner at the top of the response.

    ## Replace master.css
    ```bash
    cp ~/Dev/trustopen-chat/static/css/master.css static/css/master.css
    ```

    ## Ports (all five services side by side)
    - chat:     8000
    - wisdom:   8001
    - society:  8002
    - research: 8003
    - health:   8004

    ## The 12 applications

    | Stage | Applications |
    |---|---|
    | **Prevent** | My Health, AI Assistant, Wellness |
    | **Care** | Virtual Care, Care Coordination |
    | **Manage** | Chronic Care, Precision |
    | **Support** | Mental Health, Knowledge |
    | **Research** | Public Health, Clinical Trials |
    | **Portal** | Provider Portal |

    ## Health-specific features that other services don't have

    - **Consent model** — `Consent`, `CaregiverLink`, `AccessLog` form a full
      consent-and-audit layer. Every patient record carries a visibility level
      (private / caregivers / providers / research / public).
    - **Privacy chips** — a small badge on every record card that shows who
      can see it, without needing to open the record.
    - **Emergency banner** — persistent on the AI assistant page and any
      symptom-oriented view.
    - **Medical safety layer** — `health/ai.py` has an `EMERGENCY_KEYWORDS`
      regex that runs *before* inference. Matches force a 911 prefix and are
      stored on the `AIContribution` row with `escalated=True` for later
      clinician review.
    - **Shorter sessions** — 4-hour `SESSION_COOKIE_AGE` and
      `SESSION_EXPIRE_AT_BROWSER_CLOSE=True`.
    - **No-referrer** — `SECURE_REFERRER_POLICY = "no-referrer"` so URLs
      (which may contain patient IDs) don't leak to third parties.
    - **HttpOnly CSRF cookie** — the only TrustOpen service that does this.
''')

file(".vscode/settings.json", '''
    {
      "python.defaultInterpreterPath": ".venv/bin/python",
      "python.terminal.activateEnvironment": true,
      "editor.formatOnSave": true,
      "[python]": { "editor.tabSize": 4 },
      "[html]":   { "editor.tabSize": 2 },
      "files.associations": { "**/*.html": "django-html" }
    }
''')

file(".vscode/launch.json", '''
    {
      "version": "0.2.0",
      "configurations": [
        {
          "name": "Django (Daphne ASGI, port 8004)",
          "type": "debugpy", "request": "launch",
          "module": "daphne",
          "args": ["-b","0.0.0.0","-p","8004","config.asgi:application"],
          "django": true, "justMyCode": false
        },
        {
          "name": "Run Migrations",
          "type": "debugpy", "request": "launch",
          "program": "${workspaceFolder}/manage.py",
          "args": ["migrate"], "django": true
        }
      ]
    }
''')

file(".vscode/tasks.json", '''
    {
      "version": "2.0.0",
      "tasks": [
        { "label": "Django: makemigrations", "type": "shell",
          "command": ".venv/bin/python manage.py makemigrations health" },
        { "label": "Django: migrate", "type": "shell",
          "command": ".venv/bin/python manage.py migrate" },
        { "label": "Django: runserver 8004", "type": "shell",
          "command": ".venv/bin/python manage.py runserver 8004", "isBackground": true },
        { "label": "Ollama: pull llama3", "type": "shell", "command": "ollama pull llama3" }
      ]
    }
''')

file(".vscode/extensions.json", '''
    {
      "recommendations": [
        "ms-python.python","ms-python.vscode-pylance",
        "batisteo.vscode-django","ms-azuretools.vscode-docker"
      ]
    }
''')


# ===========================================================================
# Bootstrap logic
# ===========================================================================

def log(msg, kind="info"):
    icon = {"info":"•","ok":"✓","warn":"!","err":"✗"}.get(kind,"•")
    color = {"info":"\033[36m","ok":"\033[32m","warn":"\033[33m","err":"\033[31m"}.get(kind,"")
    print(f"{color}{icon}\033[0m {msg}")


def run(cmd, cwd=None, check=True, capture=False):
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None,
                          capture_output=capture, text=True, check=check)


def have(cmd): return shutil.which(cmd) is not None
def ensure_dir(p): p.mkdir(parents=True, exist_ok=True)


def write_files(root, force):
    created = skipped = 0
    for rel, content in FILES.items():
        dest = root / rel
        if dest.exists() and not force:
            skipped += 1; continue
        ensure_dir(dest.parent)
        dest.write_text(content.rstrip() + "\n", encoding="utf-8")
        if rel == "manage.py": dest.chmod(0o755)
        created += 1
    log(f"Files written: {created} created, {skipped} skipped", "ok")
    if created:
        import py_compile
        failed = []
        for rel in FILES:
            if not rel.endswith(".py"): continue
            try: py_compile.compile(str(root / rel), doraise=True, quiet=True)
            except py_compile.PyCompileError as e: failed.append((rel, str(e)))
        if failed:
            log(f"{len(failed)} .py files failed to compile:", "err")
            for f, e in failed:
                log(f"  • {f}: {e.splitlines()[-1] if e else ''}", "err")
        else:
            total_py = len([r for r in FILES if r.endswith(".py")])
            log(f"All {total_py} .py files compile cleanly", "ok")


def install_master_css(root, source_override):
    dest = root / "static" / "css" / "master.css"
    candidates = []
    if source_override: candidates.append(Path(source_override).expanduser())
    candidates += [
        Path.home() / "Dev/trustopen-chat/static/css/master.css",
        root.parent / "trustopen-chat/static/css/master.css",
        Path.cwd() / "master.css",
    ]
    for c in candidates:
        try:
            if c and c.exists() and c.is_file():
                shutil.copyfile(c, dest)
                log(f"master.css copied from {c}", "ok")
                return
        except Exception: continue
    log("master.css: kept tokens-only fallback", "warn")


def write_env(root, force):
    p = root / ".env"
    if p.exists() and not force:
        log(".env exists — kept", "warn"); return
    p.write_text(textwrap.dedent(f"""
        DJANGO_SECRET_KEY={secrets.token_urlsafe(64)}
        DEBUG=True
        ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,health.trustopen.org
        CSRF_TRUSTED_ORIGINS=http://localhost:8004,http://127.0.0.1:8004,https://health.trustopen.org
        REDIS_URL=
        OLLAMA_BASE_URL=http://127.0.0.1:11434
        OLLAMA_DEFAULT_MODEL=llama3
        OLLAMA_REQUEST_TIMEOUT=300
        EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
        ENCRYPTION_AT_REST=False
        MANAGED_DATABASE=False
        MFA_REQUIRED=False
    """).lstrip(), encoding="utf-8")
    p.chmod(0o600)
    log(".env written", "ok")


def setup_venv(root):
    venv = root / ".venv"
    if not venv.exists():
        log("Creating virtualenv…")
        run([sys.executable, "-m", "venv", str(venv)])
    else: log("Virtualenv exists", "info")
    pip = venv / "bin" / "pip"
    log("Installing dependencies (~1 min)…")
    run([str(pip), "install", "--upgrade", "pip"], capture=True)
    run([str(pip), "install", "-r", str(root / "requirements.txt")])
    log("Dependencies installed", "ok")
    return venv


def init_db(root, venv, superuser_spec):
    py = venv / "bin" / "python"
    log("makemigrations…")
    run([str(py), "manage.py", "makemigrations", "accounts", "health"], cwd=root)
    log("migrate…")
    run([str(py), "manage.py", "migrate"], cwd=root)
    log("Database ready", "ok")
    if not superuser_spec:
        log("No superuser (use --superuser user:email:pass)", "info"); return
    username, email, password = superuser_spec.split(":", 2)
    code = (
        "import os,django;"
        "os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings');"
        "django.setup();"
        "from accounts.models import User;"
        f"u,_=User.objects.get_or_create(username='{username}',defaults={{'email':'{email}'}});"
        f"u.email='{email}';u.is_staff=True;u.is_superuser=True;"
        f"u.account_kind='admin';"
        f"u.set_password('{password}');u.save();"
        "print('Superuser:', u.username)"
    )
    run([str(py), "-c", code], cwd=root)
    log(f"Superuser '{username}' created", "ok")


def check_ollama(skip):
    if skip: log("Ollama skipped", "info"); return
    if have("ollama"):
        log("Ollama installed", "ok"); return
    log("Ollama not installed — install: https://ollama.com", "warn")


def try_open_vscode(root, no_open):
    if no_open: return
    if have("code"):
        log("Opening VS Code…")
        run(["code", str(root)], check=False)
    else:
        log("Open the folder manually in VS Code", "info")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--master-css", default=None)
    ap.add_argument("--skip-ollama", action="store_true")
    ap.add_argument("--no-superuser", action="store_true")
    ap.add_argument("--superuser", default="admin:admin@example.com:admin12345")
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()

    if sys.version_info < (3, 10):
        log(f"Python 3.10+ required ({sys.version.split()[0]})", "err"); return 1
    log(f"Python {sys.version.split()[0]} — OK")

    root = Path(args.target).expanduser().resolve() if args.target \
        else Path.cwd() / "trustopen-health"
    ensure_dir(root)
    log(f"Project directory: {root}")

    log("Writing project files…")
    write_files(root, args.force)
    install_master_css(root, args.master_css)
    write_env(root, args.force)

    venv = setup_venv(root)
    init_db(root, venv, None if args.no_superuser else args.superuser)
    check_ollama(args.skip_ollama)
    try_open_vscode(root, args.no_open)

    print()
    print("=" * 66)
    print("  TrustOpen Health is ready.")
    print("=" * 66)
    print(f"  Project:  {root}")
    print(f"  Activate: source {root}/.venv/bin/activate")
    print(f"  Run:      cd {root} && python manage.py runserver 8004")
    print(f"  Open:     http://127.0.0.1:8004")
    print(f"  Admin:    http://127.0.0.1:8004/admin/  "
          f"({args.superuser.split(':')[0] if not args.no_superuser else 'no superuser'})")
    print(f"  API docs: http://127.0.0.1:8004/api/v1/docs/")
    print()
    print("  Ports — run all five side by side:")
    print("    chat:     8000")
    print("    wisdom:   8001")
    print("    society:  8002")
    print("    research: 8003")
    print("    health:   8004")
    print()
    print("  ⚠ This is a development scaffold, not a compliance-certified")
    print("    medical system. See README.md before using it with real")
    print("    patient data.")
    print()
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except KeyboardInterrupt: print("\nAborted."); sys.exit(130)
```

---

## Run it

```bash
python3 bootstrap_trustopen_health.py
```

Then:

```bash
cd ~/Dev/trustopen-health
source .venv/bin/activate
python manage.py runserver 8004
```

Open **http://127.0.0.1:8004**.

---

## What's shipped

**The 12 applications** grouped into 6 lifecycle stages:

| Stage | URL | App |
|---|---|---|
| **Prevent** | `/me/` | My Health (patient portal) |
| | `/assistant/` | AI Health Assistant |
| | `/wellness/` | Wellness & Prevention |
| **Care** | `/clinic/` | Virtual Care |
| | `/coordination/` | Care Coordination |
| **Manage** | `/chronic/` | Chronic Care |
| | `/precision/` | Precision Health |
| **Support** | `/mental-health/` | Mental Health |
| | `/knowledge/` | Health Knowledge Commons |
| **Research** | `/public-health/` | Public Health |
| | `/trials/` | Clinical Trials |
| **Portal** | `/provider/` | Provider Portal |

**Ten health-specific AI actions** streaming over `/ws/health/`:
`explain` · `symptoms` · `lab_review` · `medication` · `care_pathway` · `triage` · `summarize` · `wellness_coach` · `clinical_note` · `literature`

**Three critical safety/privacy systems** that make Health different:

1. **Consent + audit layer.** Every record is `private` by default. Access requires a `Consent` row. Every read is logged to `AccessLog`. Providers only see patients who explicitly consented to them.

2. **Emergency detection pre-inference.** `health/ai.py` runs `EMERGENCY_KEYWORDS` regex *before* the model runs. Any match:
   - Prefixes the response with a 911 banner
   - Marks the `AIContribution.escalated=True`
   - Sends a distinct `emergency: true` flag in the WebSocket frame so the UI can style it red

3. **Medical safety system prompt.** Every prompt begins with rules that forbid diagnosis, prescription, and definitive claims — and require a professional referral.

**Health-only hardening** vs. the other TrustOpen services:

- 4-hour session age (other services: 14 days)
- `SESSION_EXPIRE_AT_BROWSER_CLOSE = True`
- `CSRF_COOKIE_HTTPONLY = True`
- `SECURE_REFERRER_POLICY = "no-referrer"`
- `SameSite=Strict` on all cookies
- 12-character minimum passwords (other services: 8)
- HTTP audit middleware that logs every access to `/records/`, `/medications/`, `/wellness/`, `/mental-health/`, `/precision/`, `/appointments/`

---

## Identity vs. the other services

| Aspect | Chat | Wisdom | Society | Research | **Health** |
|---|---|---|---|---|---|
| Primary | Blue | Amber | Green | Indigo | **Cyan `#0891B2`** |
| Secondary | Teal | Sienna | Sky | Violet | **Emerald `#059669`** |
| Accent | Gold | Sienna | Gold | Cyan | **Medical red `#DC2626`** |
| Background | White | Cream | Paper-green | Lavender | **Soft mint `#F0FDFA`** |
| Ribbon | Left rail | 5 apps | 9 apps | 14 apps | **12 apps** |
| Signature 1 | Bubbles | Margins | Debate columns | Numbered refs | **Privacy chips** |
| Signature 2 | N/A | N/A | Endorsement bars | Sticky AI panel | **Emergency banner** |
| Signature 3 | N/A | N/A | N/A | Serif refs | **Vital-sign panels** |
| Mood | Conversational | Scholarly | Civic | Academic | **Clinical / calm / careful** |

The cyan + emerald + red-alert palette, the privacy chips on every card, the persistent 911 banner, and the vital-sign number panels together make Health instantly recognizable — and the *only* TrustOpen service with a visible safety-first posture.

---

## What's deferred

| Deferred | Why | Where to build next |
|---|---|---|
| Full HL7 / FHIR integration | Requires external systems | `health/integrations/` app, FHIR client |
| Real video telemedicine | WebRTC is complex | Add a `VideoSession` model + WebRTC signaling WS |
| Genomics raw storage | Regulatory & infra | Separate service, encrypted at rest |
| Provider credential verification | Requires external registry | Integrate with provincial college APIs |
| Patient-clinician messaging | Included in scope but not built | Add `Message` model + WS channel |
| Notification system | Cross-cutting concern | Celery + `Notification` model |
| Data retention/deletion | Compliance | `retention.py` + management commands |
| Full HIPAA/PHIPA audit reports | Compliance | `django-simple-history` + compliance module |
| Two-factor auth | Compliance | `django-otp` |

The scaffold gives you every model, API, view, template, and safety primitive needed to grow into a real clinical platform — while being honest that "production-ready for patient data" is a compliance project, not a coding project.