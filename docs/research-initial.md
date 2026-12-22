# TrustOpen Research — a standalone Django project

Same pattern as Wisdom and Society: independent project, shared brand, unique identity. This one uses **deep indigo** (`#4338CA`) to feel distinctly scholarly and distinct from Chat's blue, Wisdom's amber, and Society's green.

**Design axes**

| Layer | Value |
|---|---|
| **Identity color** | Deep indigo `#4338CA` — scholarly, prestigious |
| **Secondary** | Violet `#7C3AED` — creative / exploratory |
| **Accent** | Cyan `#0891B2` — precise / analytical |
| **Background** | Lavender-white `#F8F7FC` — very subtle purple tint |
| **Signature** | **14-app lifecycle ribbon** grouped by stage + **serif abstract blocks with left citation rule** + **reference-number markers** `[1]` on publications |
| **Domain model** | One `Proposal` per grant application, one `Project` per funded proposal (linked), `LiteratureItem` for papers/reviews/evidence maps, `Dataset` for data/methods/protocols/software, `Publication` for manuscripts/reports/briefs, `Review` for peer review *and* integrity checks, `ImpactMetric` for eight-category impact tracking |

**Port:** 8003 (Chat 8000, Wisdom 8001, Society 8002, Research 8003) — all four run in parallel.

---

## Save as `bootstrap_trustopen_research.py`

```python
#!/usr/bin/env python3
"""
bootstrap_trustopen_research.py
===============================

Scaffolds TrustOpen Research (research.trustopen.org) as a standalone Django
project on a local Linux machine, ready for VS Code development.

    python3 bootstrap_trustopen_research.py
    python3 bootstrap_trustopen_research.py --target ~/Dev/trustopen-research
    python3 bootstrap_trustopen_research.py --master-css ~/Dev/trustopen-chat/static/css/master.css
    python3 bootstrap_trustopen_research.py --skip-ollama --no-open

Fully independent of chat, wisdom, and society projects.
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
    # TrustOpen Research — Django settings. Standalone project.
    from pathlib import Path
    import environ

    BASE_DIR = Path(__file__).resolve().parent.parent
    env = environ.Env(DEBUG=(bool, True))
    environ.Env.read_env(BASE_DIR / ".env")

    SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-insecure-change-me")
    DEBUG = env("DEBUG")
    ALLOWED_HOSTS = env.list("ALLOWED_HOSTS",
        default=["localhost", "127.0.0.1", "research.trustopen.org"])
    CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS",
        default=["http://localhost:8003", "http://127.0.0.1:8003",
                 "https://research.trustopen.org"])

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
        "research",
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
            "research.context_processors.trustopen_context",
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
         "OPTIONS": {"min_length": 8}},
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

    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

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

    REST_FRAMEWORK = {
        "DEFAULT_AUTHENTICATION_CLASSES": [
            "rest_framework.authentication.SessionAuthentication",
            "rest_framework.authentication.TokenAuthentication",
        ],
        "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
        "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
        "PAGE_SIZE": 25,
        "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    }
    SPECTACULAR_SETTINGS = {
        "TITLE": "TrustOpen Research API",
        "DESCRIPTION": "AI-enabled research lifecycle platform.",
        "VERSION": "1.0.0",
    }

    OLLAMA_BASE_URL = env("OLLAMA_BASE_URL", default="http://127.0.0.1:11434")
    OLLAMA_DEFAULT_MODEL = env("OLLAMA_DEFAULT_MODEL", default="llama3")
    OLLAMA_REQUEST_TIMEOUT = env.int("OLLAMA_REQUEST_TIMEOUT", default=300)
    OLLAMA_CONTEXT_CHAR_BUDGET = env.int("OLLAMA_CONTEXT_CHAR_BUDGET", default=24_000)

    LOGGING = {
        "version": 1, "disable_existing_loggers": False,
        "handlers": {"console": {"class": "logging.StreamHandler"}},
        "loggers": {
            "django": {"handlers": ["console"], "level": "INFO"},
            "research": {"handlers": ["console"], "level": "DEBUG" if DEBUG else "INFO"},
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
        path("", include("research.urls")),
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
    from research.consumers import AIConsumer, NoOpConsumer

    websocket_urlpatterns = [
        re_path(r"^ws/research/$", AIConsumer.as_asgi()),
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
        identity_level = models.CharField(
            max_length=20,
            choices=[("unverified","Unverified"),("verified","Verified"),
                     ("expert","Expert")],
            default="unverified",
        )
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        @property
        def id(self): return self.pk

        @property
        def display_name(self): return self.get_full_name() or self.username

        def save(self, *args, **kwargs):
            if self.is_superuser: self.role = "admin"
            elif self.is_staff and self.role == "user": self.role = "staff"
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
        success_url = reverse_lazy("research-home")
        def form_valid(self, form):
            r = super().form_valid(form)
            login(self.request, self.object)
            messages.success(self.request, "Welcome to TrustOpen Research.")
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
        list_display = ("username","email","role","identity_level","is_active","created_at")
        list_filter = ("role","identity_level","is_active")
        fieldsets = UserAdmin.fieldsets + (
            ("TrustOpen Research", {"fields": ("email_verified","role","identity_level")}),
        )
''')

# ===========================================================================
# 3. research app — models
# ===========================================================================

file("research/__init__.py", "")

file("research/apps.py", '''
    from django.apps import AppConfig

    SEED_INSTITUTIONS = [
        ("university-of-toronto", "University of Toronto", "university",
         "Public research university, founded 1827.", "Canada", "Toronto"),
        ("mit", "Massachusetts Institute of Technology", "university",
         "Private research university.", "United States", "Cambridge, MA"),
        ("cihr", "Canadian Institutes of Health Research", "agency",
         "Federal health research funding agency.", "Canada", "Ottawa"),
        ("nserc", "Natural Sciences and Engineering Research Council", "agency",
         "Federal funder for natural sciences and engineering.", "Canada", "Ottawa"),
        ("vector-institute", "Vector Institute", "institute",
         "AI research institute.", "Canada", "Toronto"),
    ]

    SEED_DISCIPLINES = [
        ("computer-science", "Computer Science"),
        ("medicine", "Medicine"),
        ("physics", "Physics"),
        ("biology", "Biology"),
        ("engineering", "Engineering"),
        ("social-sciences", "Social Sciences"),
        ("humanities", "Humanities"),
        ("economics", "Economics"),
        ("environmental-sciences", "Environmental Sciences"),
        ("public-health", "Public Health"),
    ]

    class ResearchConfig(AppConfig):
        default_auto_field = "django.db.models.BigAutoField"
        name = "research"

        def ready(self):
            from django.db.models.signals import post_migrate
            post_migrate.connect(self._seed, sender=self)

        def _seed(self, **kw):
            from .models import Institution, Discipline
            for slug, name, kind, desc, country, city in SEED_INSTITUTIONS:
                Institution.objects.get_or_create(
                    slug=slug,
                    defaults={"name": name, "kind": kind,
                              "description": desc, "country": country, "city": city},
                )
            for slug, name in SEED_DISCIPLINES:
                Discipline.objects.get_or_create(slug=slug, defaults={"name": name})
''')

file("research/models.py", '''
    import uuid
    from django.conf import settings
    from django.core.validators import MinValueValidator, MaxValueValidator
    from django.db import models
    from django.utils import timezone
    from django.utils.text import slugify


    class TimeStampedModel(models.Model):
        id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)
        class Meta: abstract = True


    # ---- Enumerations ------------------------------------------------------
    class InstitutionKind(models.TextChoices):
        UNIVERSITY  = "university",  "University"
        INSTITUTE   = "institute",   "Research Institute"
        AGENCY      = "agency",      "Funding Agency"
        HOSPITAL    = "hospital",    "Hospital"
        INDUSTRY    = "industry",    "Industry Laboratory"
        GOVERNMENT  = "government",  "Government Agency"


    class OpportunityKind(models.TextChoices):
        GAP             = "gap",             "Research Gap"
        EMERGING_TOPIC  = "emerging_topic",  "Emerging Topic"
        SOCIETAL        = "societal",        "Societal Challenge"
        CONFLICT        = "conflict",        "Conflicting Findings"
        INTERDISCIPLINARY = "interdisciplinary", "Interdisciplinary Opportunity"


    class ProposalState(models.TextChoices):
        DRAFT        = "draft",        "Draft"
        SUBMITTED    = "submitted",    "Submitted"
        UNDER_REVIEW = "under_review", "Under Review"
        AWARDED      = "awarded",      "Awarded"
        REJECTED     = "rejected",     "Rejected"
        WITHDRAWN    = "withdrawn",    "Withdrawn"


    class ProjectState(models.TextChoices):
        ACTIVE      = "active",      "Active"
        COMPLETED   = "completed",   "Completed"
        SUSPENDED   = "suspended",   "Suspended"
        TERMINATED  = "terminated",  "Terminated"


    class LiteratureKind(models.TextChoices):
        PAPER         = "paper",         "Paper"
        REVIEW        = "review",        "Review"
        EVIDENCE_MAP  = "evidence_map",  "Evidence Map"
        PREPRINT      = "preprint",      "Preprint"


    class DatasetKind(models.TextChoices):
        DATASET    = "dataset",    "Dataset"
        INSTRUMENT = "instrument", "Instrument"
        SURVEY     = "survey",     "Survey"
        PROTOCOL   = "protocol",   "Protocol"
        MODEL      = "model",      "Model"
        SOFTWARE   = "software",   "Software"
        WORKFLOW   = "workflow",   "Workflow"


    class PublicationKind(models.TextChoices):
        JOURNAL_ARTICLE  = "journal_article",  "Journal Article"
        CONFERENCE_PAPER = "conference_paper", "Conference Paper"
        TECHNICAL_REPORT = "technical_report", "Technical Report"
        WHITE_PAPER      = "white_paper",      "White Paper"
        POLICY_BRIEF     = "policy_brief",     "Policy Brief"
        EDUCATIONAL      = "educational",      "Educational Material"


    class PublicationState(models.TextChoices):
        DRAFT        = "draft",        "Draft"
        UNDER_REVIEW = "under_review", "Under Review"
        PUBLISHED    = "published",    "Published"
        REJECTED     = "rejected",     "Rejected"


    class ReviewKind(models.TextChoices):
        PEER     = "peer_review",     "Peer Review"
        INTEGRITY = "integrity_check", "Integrity Check"


    class ImpactCategory(models.TextChoices):
        SCIENTIFIC    = "scientific",    "Scientific"
        EDUCATIONAL   = "educational",   "Educational"
        POLICY        = "policy",        "Policy"
        ECONOMIC      = "economic",      "Economic"
        TECHNOLOGICAL = "technological", "Technological"
        SOCIAL        = "social",        "Social"
        ENVIRONMENTAL = "environmental", "Environmental"
        HEALTH        = "health",        "Health"


    # ---- Institution -------------------------------------------------------
    class Institution(TimeStampedModel):
        slug = models.SlugField(unique=True)
        name = models.CharField(max_length=200)
        kind = models.CharField(max_length=20, choices=InstitutionKind.choices, db_index=True)
        description = models.TextField(blank=True)
        country = models.CharField(max_length=100, blank=True)
        city = models.CharField(max_length=100, blank=True)
        website = models.URLField(blank=True)
        verified = models.BooleanField(default=False)
        metadata = models.JSONField(default=dict, blank=True)

        class Meta: ordering = ["name"]
        def __str__(self): return self.name
        def save(self, *args, **kwargs):
            if not self.slug: self.slug = slugify(self.name)[:180]
            super().save(*args, **kwargs)


    class Discipline(TimeStampedModel):
        slug = models.SlugField(unique=True)
        name = models.CharField(max_length=100)
        parent = models.ForeignKey("self", on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name="children")
        class Meta:
            ordering = ["name"]
            verbose_name_plural = "Disciplines"
        def __str__(self): return self.name


    # ---- Researcher profile -----------------------------------------------
    class ResearcherProfile(TimeStampedModel):
        user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name="research_profile")
        headline = models.CharField(max_length=200, blank=True,
            help_text="One-line summary of research focus")
        affiliation = models.ForeignKey(Institution, on_delete=models.SET_NULL,
                                        null=True, blank=True,
                                        related_name="researchers")
        disciplines = models.ManyToManyField(Discipline, blank=True,
                                             related_name="researchers")
        expertise = models.JSONField(default=list, blank=True,
            help_text="list[str] — specific expertise areas")
        methods = models.JSONField(default=list, blank=True,
            help_text="list[str] — methodological skills")
        research_interests = models.JSONField(default=list, blank=True)
        datasets = models.JSONField(default=list, blank=True,
            help_text="list of dataset ids or descriptions")
        orcid = models.CharField(max_length=20, blank=True)
        homepage_url = models.URLField(blank=True)
        google_scholar_url = models.URLField(blank=True)
        is_accepting_collaborators = models.BooleanField(default=True)
        is_public = models.BooleanField(default=True)

        def __str__(self): return f"Profile: {self.user.display_name}"


    # ---- Research opportunity ---------------------------------------------
    class ResearchOpportunity(TimeStampedModel):
        kind = models.CharField(max_length=30, choices=OpportunityKind.choices, db_index=True)
        title = models.CharField(max_length=300)
        body = models.TextField(blank=True)
        discipline = models.ForeignKey(Discipline, on_delete=models.SET_NULL,
                                       null=True, blank=True,
                                       related_name="opportunities")
        discovered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                          null=True, blank=True,
                                          related_name="discovered_opportunities")
        is_ai_generated = models.BooleanField(default=False)
        ai_model = models.CharField(max_length=100, blank=True)
        confidence = models.SmallIntegerField(default=3,
            validators=[MinValueValidator(1), MaxValueValidator(5)])
        state = models.CharField(max_length=20, default="open",
            choices=[("open","Open"),("investigating","Under Investigation"),
                     ("addressed","Addressed"),("archived","Archived")])
        supporting_literature = models.JSONField(default=list, blank=True)
        tags = models.JSONField(default=list, blank=True)
        views_count = models.IntegerField(default=0)

        class Meta:
            ordering = ["-updated_at"]
            indexes = [models.Index(fields=["kind","state","-updated_at"]),
                       models.Index(fields=["discipline"])]

        def __str__(self): return f"{self.get_kind_display()}: {self.title[:60]}"


    # ---- Funding call ------------------------------------------------------
    class FundingCall(TimeStampedModel):
        title = models.CharField(max_length=300)
        description = models.TextField(blank=True)
        institution = models.ForeignKey(Institution, on_delete=models.PROTECT,
                                        related_name="funding_calls")
        amount_min = models.DecimalField(max_digits=15, decimal_places=2,
                                         null=True, blank=True)
        amount_max = models.DecimalField(max_digits=15, decimal_places=2,
                                         null=True, blank=True)
        currency = models.CharField(max_length=8, default="CAD")
        deadline = models.DateTimeField(null=True, blank=True)
        eligible_kinds = models.JSONField(default=list, blank=True,
            help_text="list[str] of InstitutionKind values")
        discipline_scope = models.JSONField(default=list, blank=True,
            help_text="list[str] of discipline slugs")
        state = models.CharField(max_length=20, default="open",
            choices=[("open","Open"),("closed","Closed"),("awarded","Awarded")])
        strategic_priorities = models.TextField(blank=True)
        tags = models.JSONField(default=list, blank=True)

        class Meta:
            ordering = ["-deadline", "-created_at"]

        def __str__(self): return self.title
        def is_open(self):
            if self.state != "open": return False
            if self.deadline and timezone.now() > self.deadline: return False
            return True


    # ---- Proposal and project ---------------------------------------------
    class Proposal(TimeStampedModel):
        title = models.CharField(max_length=300)
        abstract = models.TextField(blank=True)
        lead_researcher = models.ForeignKey(settings.AUTH_USER_MODEL,
                                             on_delete=models.PROTECT,
                                             related_name="research_proposals")
        institution = models.ForeignKey(Institution, on_delete=models.SET_NULL,
                                        null=True, blank=True,
                                        related_name="proposals")
        funding_call = models.ForeignKey(FundingCall, on_delete=models.SET_NULL,
                                         null=True, blank=True,
                                         related_name="proposals")
        state = models.CharField(max_length=20, choices=ProposalState.choices,
                                 default=ProposalState.DRAFT)
        budget = models.JSONField(default=dict, blank=True,
            help_text="{'total': number, 'currency': str, 'breakdown': [...]}")
        timeline = models.JSONField(default=dict, blank=True,
            help_text="{'start': ISO date, 'end': ISO date, 'phases': [...]}")
        work_packages = models.JSONField(default=list, blank=True,
            help_text="list of {name, description, months, lead}")
        edi_plan = models.TextField(blank=True)
        km_plan = models.TextField(blank=True,
            help_text="Knowledge mobilization plan")
        risk_plan = models.TextField(blank=True)
        body = models.TextField(blank=True,
            help_text="Full proposal narrative (Markdown)")
        version = models.IntegerField(default=1)
        is_ai_assisted = models.BooleanField(default=False)
        tags = models.JSONField(default=list, blank=True)

        class Meta:
            ordering = ["-updated_at"]
            indexes = [models.Index(fields=["state","-updated_at"]),
                       models.Index(fields=["lead_researcher"])]

        def __str__(self): return f"Proposal: {self.title[:60]}"


    class ProposalCollaborator(TimeStampedModel):
        ROLES = [("co_investigator","Co-Investigator"),
                 ("collaborator","Collaborator"),
                 ("partner","Partner"),
                 ("mentee","Mentee")]
        proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE,
                                     related_name="collaborators")
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="proposal_collaborations")
        role = models.CharField(max_length=20, choices=ROLES, default="collaborator")
        class Meta: unique_together = [("proposal","user")]


    class Project(TimeStampedModel):
        title = models.CharField(max_length=300)
        abstract = models.TextField(blank=True)
        proposal = models.ForeignKey(Proposal, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="projects")
        lead_researcher = models.ForeignKey(settings.AUTH_USER_MODEL,
                                             on_delete=models.PROTECT,
                                             related_name="research_projects")
        institution = models.ForeignKey(Institution, on_delete=models.SET_NULL,
                                        null=True, blank=True,
                                        related_name="projects")
        state = models.CharField(max_length=20, choices=ProjectState.choices,
                                 default=ProjectState.ACTIVE)
        start_date = models.DateField(null=True, blank=True)
        end_date = models.DateField(null=True, blank=True)
        total_budget = models.DecimalField(max_digits=15, decimal_places=2,
                                            null=True, blank=True)
        funded_by = models.ForeignKey(Institution, on_delete=models.SET_NULL,
                                      null=True, blank=True,
                                      related_name="funded_projects")
        metadata = models.JSONField(default=dict, blank=True)
        tags = models.JSONField(default=list, blank=True)

        class Meta:
            ordering = ["-updated_at"]
            indexes = [models.Index(fields=["state"]),
                       models.Index(fields=["lead_researcher"])]

        def __str__(self): return f"Project: {self.title[:60]}"


    class Milestone(TimeStampedModel):
        project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                    related_name="milestones")
        title = models.CharField(max_length=200)
        description = models.TextField(blank=True)
        due_date = models.DateField(null=True, blank=True)
        status = models.CharField(max_length=20, default="pending",
            choices=[("pending","Pending"),("in_progress","In Progress"),
                     ("completed","Completed"),("at_risk","At Risk")])
        completed_at = models.DateTimeField(null=True, blank=True)
        class Meta: ordering = ["due_date"]


    class Deliverable(TimeStampedModel):
        project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                    related_name="deliverables")
        title = models.CharField(max_length=200)
        description = models.TextField(blank=True)
        kind = models.CharField(max_length=30, default="other",
            choices=[("dataset","Dataset"),("software","Software"),
                     ("paper","Paper"),("report","Report"),
                     ("patent","Patent"),("other","Other")])
        due_date = models.DateField(null=True, blank=True)
        delivered = models.BooleanField(default=False)
        delivered_at = models.DateTimeField(null=True, blank=True)
        url = models.URLField(blank=True)
        class Meta: ordering = ["due_date"]


    # ---- Literature --------------------------------------------------------
    class LiteratureItem(TimeStampedModel):
        kind = models.CharField(max_length=20, choices=LiteratureKind.choices,
                                db_index=True)
        title = models.CharField(max_length=400)
        abstract = models.TextField(blank=True)
        authors = models.JSONField(default=list, blank=True)
        year = models.IntegerField(null=True, blank=True)
        venue = models.CharField(max_length=200, blank=True)
        doi = models.CharField(max_length=120, blank=True)
        url = models.URLField(blank=True)
        tags = models.JSONField(default=list, blank=True)
        added_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="added_literature")
        is_ai_generated = models.BooleanField(default=False)
        ai_model = models.CharField(max_length=100, blank=True)
        opportunity = models.ForeignKey(ResearchOpportunity, on_delete=models.SET_NULL,
                                        null=True, blank=True,
                                        related_name="literature")
        project = models.ForeignKey(Project, on_delete=models.SET_NULL,
                                    null=True, blank=True,
                                    related_name="literature")
        text_extracted = models.TextField(blank=True)
        class Meta:
            ordering = ["-created_at"]
            indexes = [models.Index(fields=["kind"])]

        def __str__(self): return self.title[:80]


    # ---- Data / methods ----------------------------------------------------
    class Dataset(TimeStampedModel):
        kind = models.CharField(max_length=20, choices=DatasetKind.choices, db_index=True)
        title = models.CharField(max_length=300)
        description = models.TextField(blank=True)
        owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                  related_name="datasets")
        institution = models.ForeignKey(Institution, on_delete=models.SET_NULL,
                                        null=True, blank=True,
                                        related_name="datasets")
        project = models.ForeignKey(Project, on_delete=models.SET_NULL,
                                    null=True, blank=True,
                                    related_name="datasets")
        doi = models.CharField(max_length=120, blank=True)
        url = models.URLField(blank=True)
        version = models.CharField(max_length=40, default="1.0")
        licence = models.CharField(max_length=80, blank=True)
        size_bytes = models.BigIntegerField(null=True, blank=True)
        access_level = models.CharField(max_length=20, default="public",
            choices=[("public","Public"),("institutional","Institutional"),
                     ("restricted","Restricted")])
        metadata = models.JSONField(default=dict, blank=True)
        tags = models.JSONField(default=list, blank=True)
        class Meta:
            ordering = ["-created_at"]
            indexes = [models.Index(fields=["kind"])]

        def __str__(self): return self.title[:80]


    # ---- Publication -------------------------------------------------------
    class Publication(TimeStampedModel):
        kind = models.CharField(max_length=30, choices=PublicationKind.choices,
                                db_index=True)
        title = models.CharField(max_length=400)
        abstract = models.TextField(blank=True)
        authors = models.JSONField(default=list, blank=True)
        lead_author = models.ForeignKey(settings.AUTH_USER_MODEL,
                                         on_delete=models.PROTECT,
                                         related_name="lead_publications")
        project = models.ForeignKey(Project, on_delete=models.SET_NULL,
                                    null=True, blank=True,
                                    related_name="publications")
        state = models.CharField(max_length=20, choices=PublicationState.choices,
                                 default=PublicationState.DRAFT)
        venue = models.CharField(max_length=200, blank=True)
        doi = models.CharField(max_length=120, blank=True)
        url = models.URLField(blank=True)
        year = models.IntegerField(null=True, blank=True)
        full_text = models.TextField(blank=True)
        tags = models.JSONField(default=list, blank=True)
        is_ai_assisted = models.BooleanField(default=False)
        class Meta:
            ordering = ["-created_at"]
            indexes = [models.Index(fields=["kind","state"]),
                       models.Index(fields=["lead_author"])]

        def __str__(self): return self.title[:80]


    # ---- Review ------------------------------------------------------------
    class Review(TimeStampedModel):
        kind = models.CharField(max_length=20, choices=ReviewKind.choices,
                                db_index=True)
        target_type = models.CharField(max_length=20, default="publication",
            choices=[("publication","Publication"),
                     ("proposal","Proposal"),
                     ("dataset","Dataset")])
        target_id = models.UUIDField()
        reviewer = models.ForeignKey(settings.AUTH_USER_MODEL,
                                      on_delete=models.PROTECT,
                                      related_name="research_reviews")
        criteria = models.JSONField(default=dict, blank=True,
            help_text="{'novelty': 1-5, 'rigour': 1-5, ...}")
        body = models.TextField(blank=True)
        recommendation = models.CharField(max_length=20, blank=True,
            choices=[("accept","Accept"),("minor","Minor Revision"),
                     ("major","Major Revision"),("reject","Reject")])
        is_ai_assisted = models.BooleanField(default=False)
        ai_model = models.CharField(max_length=100, blank=True)
        state = models.CharField(max_length=20, default="in_progress",
            choices=[("in_progress","In Progress"),("completed","Completed")])
        class Meta: ordering = ["-created_at"]

        def __str__(self):
            return f"{self.get_kind_display()} on {self.target_type}"


    # ---- Impact ------------------------------------------------------------
    class ImpactMetric(TimeStampedModel):
        target_type = models.CharField(max_length=20,
            choices=[("publication","Publication"),("project","Project"),
                     ("dataset","Dataset"),("proposal","Proposal")])
        target_id = models.UUIDField()
        category = models.CharField(max_length=20, choices=ImpactCategory.choices,
                                    db_index=True)
        value = models.FloatField()
        unit = models.CharField(max_length=40, default="count")
        source_url = models.URLField(blank=True)
        notes = models.TextField(blank=True)
        recorded_at = models.DateTimeField(default=timezone.now)
        class Meta:
            ordering = ["-recorded_at"]
            indexes = [models.Index(fields=["target_type","target_id"]),
                       models.Index(fields=["category"])]


    # ---- AI contributions --------------------------------------------------
    class AIContribution(TimeStampedModel):
        action = models.CharField(max_length=40,
            help_text="literature_review | methods | grant_draft | integrity_check | review_assist | summarize | compare | translate")
        model = models.CharField(max_length=100)
        provider = models.CharField(max_length=100, default="ollama")
        target_type = models.CharField(max_length=20, blank=True,
            choices=[("","—"),("proposal","Proposal"),("project","Project"),
                     ("publication","Publication"),("literature","Literature"),
                     ("opportunity","Opportunity"),("dataset","Dataset")])
        target_id = models.UUIDField(null=True, blank=True)
        body = models.TextField()
        invoked_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                        on_delete=models.SET_NULL, null=True,
                                        related_name="ai_research_invocations")
        generated_at = models.DateTimeField(default=timezone.now)
        metadata = models.JSONField(default=dict, blank=True)
        class Meta: ordering = ["-created_at"]


    # ---- Reputation --------------------------------------------------------
    class ReputationEvent(TimeStampedModel):
        DOMAINS = [
            ("research","Research"),("publication","Publication"),
            ("review","Peer Review"),("integrity","Research Integrity"),
            ("data_sharing","Data Sharing"),("mentoring","Mentoring"),
            ("translation","Knowledge Translation"),
        ]
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="research_reputation")
        delta = models.IntegerField()
        domain = models.CharField(max_length=20, choices=DOMAINS, default="research")
        reason = models.CharField(max_length=64)
        target_type = models.CharField(max_length=32, blank=True)
        target_id = models.UUIDField(null=True, blank=True)
        class Meta:
            ordering = ["-created_at"]
            indexes = [models.Index(fields=["user","-created_at"]),
                       models.Index(fields=["domain"])]


    # ---- Audit -------------------------------------------------------------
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

file("research/reputation.py", '''
    from django.db import transaction
    from django.db.models import Sum
    from .models import ReputationEvent

    DAILY_CAPS = {
        "proposal_create": 20, "project_create": 15,
        "publication_create": 15, "review_completed": 30,
        "dataset_publish": 15, "opportunity_create": 10,
    }

    POINTS = {
        "proposal_create": 3, "project_create": 3,
        "publication_create": 5, "review_completed": 4,
        "dataset_publish": 3, "opportunity_create": 2,
        "integrity_check_passed": 5, "impact_logged": 1,
    }

    def award(user, delta, reason, *, domain="research",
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

file("research/ollama_client.py", '''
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

file("research/ai.py", '''
    # Research-specialized AI actions and prompt construction.
    from __future__ import annotations
    import json

    from asgiref.sync import sync_to_async
    from django.utils import timezone

    from .ollama_client import OllamaClient, OllamaError
    from .models import (
        Proposal, Publication, LiteratureItem, Project, ResearchOpportunity,
        Dataset, AIContribution,
    )


    ACTIONS = {
        "literature_review": (
            "You are an expert research synthesis assistant in TrustOpen Research. "
            "Produce a structured literature review on the given topic. "
            "Include: (1) scope and key questions, (2) what is well-established, "
            "(3) areas of active debate, (4) methodological approaches used, "
            "(5) gaps and contradictions, (6) suggested next steps. "
            "Cite sources by [n] when the context provides them. Never fabricate "
            "citations — if you don't know, say so. Use Markdown."
        ),
        "methods": (
            "You are a research methods advisor in TrustOpen Research. "
            "Given a research question or proposal, suggest rigorous methodological "
            "approaches. Structure: (1) Recommended design, (2) Sampling / data "
            "collection, (3) Analysis plan, (4) Validity and threats, "
            "(5) Alternative designs, (6) Reproducibility considerations. "
            "Use Markdown with headers and bullet lists."
        ),
        "grant_draft": (
            "You are a grant-writing assistant in TrustOpen Research. "
            "Draft the requested section of a grant proposal. Sections follow "
            "standard agency conventions (summary, background, objectives, "
            "methodology, EDI, knowledge mobilization, risk). Be specific, "
            "evidence-based, and concrete. Mark [PLACEHOLDER] for facts only "
            "the applicant knows. Use Markdown."
        ),
        "integrity_check": (
            "You are a research integrity auditor in TrustOpen Research. "
            "Analyze the provided work for: (1) statistical consistency and "
            "appropriate tests, (2) missing or unsupported citations, "
            "(3) data transparency issues, (4) protocol compliance, "
            "(5) reproducibility concerns, (6) ethical considerations. "
            "Report findings by severity (critical / major / minor). "
            "Use Markdown."
        ),
        "review_assist": (
            "You are a peer-review assistant in TrustOpen Research. "
            "Help structure a rigorous review. Address: (1) Novelty and significance, "
            "(2) Methodological rigour, (3) Reproducibility, (4) Clarity and "
            "presentation, (5) Ethical and EDI considerations, (6) Specific issues "
            "by section. Provide a calibrated recommendation "
            "(accept / minor / major / reject) with justification. Use Markdown."
        ),
        "summarize": (
            "You are a research summarizer in TrustOpen Research. "
            "Summarize the provided work in three layers: (1) a one-sentence "
            "abstract, (2) a one-paragraph lay summary, (3) a technical summary "
            "of 3-5 sentences. Preserve the original's claims exactly; do not "
            "add interpretation. Use Markdown."
        ),
        "compare": (
            "You are a comparative research analyst in TrustOpen Research. "
            "Compare the provided items (methods, proposals, or publications). "
            "Produce a table of trade-offs across: approach, strengths, "
            "limitations, cost, time, reproducibility. Conclude with which is "
            "strongest under which conditions. Do not advocate. Use Markdown."
        ),
        "translate": (
            "You are a knowledge translation specialist in TrustOpen Research. "
            "Translate the provided research into plain language for a general "
            "audience: (1) What was studied, (2) What was found, (3) Why it "
            "matters, (4) What it does NOT tell us. Avoid jargon; define any "
            "unavoidable technical term. Use Markdown."
        ),
    }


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


    def _gather_context(*, proposal=None, publication=None, literature=None,
                        project=None, opportunity=None, dataset=None,
                        extra_prompt=""):
        parts = []
        if proposal:
            parts.append(f"# Proposal: {proposal.title}")
            parts.append(f"State: {proposal.get_state_display()}")
            if proposal.abstract: parts.append(f"\\n## Abstract\\n{proposal.abstract}")
            if proposal.body:     parts.append(f"\\n## Body\\n{proposal.body}")
            if proposal.budget:
                parts.append(f"\\n## Budget\\n```json\\n{json.dumps(proposal.budget, indent=2)}\\n```")
            if proposal.work_packages:
                parts.append(f"\\n## Work packages\\n```json\\n{json.dumps(proposal.work_packages, indent=2)}\\n```")
            if proposal.edi_plan: parts.append(f"\\n## EDI plan\\n{proposal.edi_plan}")
            if proposal.km_plan:  parts.append(f"\\n## KM plan\\n{proposal.km_plan}")
        if publication:
            parts.append(f"# Publication: {publication.title}")
            if publication.abstract: parts.append(f"\\n## Abstract\\n{publication.abstract}")
            if publication.full_text: parts.append(f"\\n## Full text\\n{publication.full_text}")
        if literature:
            parts.append(f"# Literature item: {literature.title}")
            if literature.abstract: parts.append(f"\\n## Abstract\\n{literature.abstract}")
            if literature.text_extracted: parts.append(f"\\n## Extracted\\n{literature.text_extracted}")
        if project:
            parts.append(f"# Project: {project.title}")
            if project.abstract: parts.append(f"\\n## Abstract\\n{project.abstract}")
            parts.append(f"\\nState: {project.get_state_display()}")
        if opportunity:
            parts.append(f"# Opportunity: {opportunity.title}")
            if opportunity.body: parts.append(f"\\n{opportunity.body}")
        if dataset:
            parts.append(f"# Dataset: {dataset.title}")
            if dataset.description: parts.append(f"\\n{dataset.description}")
            if dataset.metadata:
                parts.append(f"\\n## Metadata\\n```json\\n{json.dumps(dataset.metadata, indent=2)}\\n```")
        if extra_prompt:
            parts.append(f"\\n# Additional input from the researcher\\n{extra_prompt}")
        return "\\n\\n".join(parts)


    async def stream_ai_assist(*, action, model="llama3", provider="ollama",
                                proposal=None, publication=None, literature=None,
                                project=None, opportunity=None, dataset=None,
                                extra_prompt=""):
        if action not in ACTIONS:
            raise OllamaError(f"Unknown action: {action}")
        p = PROVIDERS.get(provider)
        if not p:
            raise OllamaError(f"Unknown provider: {provider}")

        context = await sync_to_async(_gather_context)(
            proposal=proposal, publication=publication, literature=literature,
            project=project, opportunity=opportunity, dataset=dataset,
            extra_prompt=extra_prompt,
        )

        messages = [
            {"role": "system", "content": ACTIONS[action]},
            {"role": "user",
             "content": f"Research context:\\n\\n{context}\\n\\nProduce the "
                        f"{action.replace('_', ' ')} response now."},
        ]
        async for delta in p.stream(model, messages):
            if delta:
                yield delta


    def save_ai_contribution(*, action, model, provider, text, invoked_by,
                              target_type="", target_id=None):
        return AIContribution.objects.create(
            action=action, model=model, provider=provider, body=text,
            invoked_by=invoked_by, generated_at=timezone.now(),
            target_type=target_type, target_id=target_id,
        )
''')

file("research/consumers.py", '''
    from __future__ import annotations
    import json
    from channels.db import database_sync_to_async
    from channels.generic.websocket import AsyncWebsocketConsumer
    from .ai import stream_ai_assist, save_ai_contribution
    from .models import (Proposal, Publication, LiteratureItem, Project,
                         ResearchOpportunity, Dataset)
    from .ollama_client import OllamaError


    TARGETS = {
        "proposal": Proposal, "publication": Publication,
        "literature": LiteratureItem, "project": Project,
        "opportunity": ResearchOpportunity, "dataset": Dataset,
    }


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

            assist_action = p.get("assist") or "summarize"
            model = (p.get("model") or "llama3").strip()
            provider = p.get("provider") or "ollama"
            target_type = p.get("target_type") or ""
            target_id = p.get("target_id")
            extra = p.get("extra") or ""

            target_obj = None
            if target_type and target_id:
                target_obj = await self._get_target(target_type, target_id)

            chunks = []
            try:
                await self.send(json.dumps({
                    "type": "start", "assist": assist_action,
                    "model": model, "provider": provider,
                    "target_type": target_type, "target_id": target_id,
                }))
                kwargs = {"action": assist_action, "model": model,
                          "provider": provider, "extra_prompt": extra}
                if target_obj and target_type:
                    kwargs[target_type] = target_obj
                async for delta in stream_ai_assist(**kwargs):
                    chunks.append(delta)
                    await self.send(json.dumps({"type": "chunk", "delta": delta}))
            except OllamaError as exc:
                return await self._err(f"LLM error: {exc}")
            except Exception as exc:
                return await self._err(f"Unexpected error: {exc}")

            contrib = await self._save(assist_action, model, provider,
                                        "".join(chunks), target_type, target_id)
            await self.send(json.dumps({
                "type": "end",
                "contribution_id": str(contrib.id),
            }))

        async def _err(self, msg):
            await self.send(json.dumps({"type": "error", "message": msg}))

        @database_sync_to_async
        def _get_target(self, ttype, tid):
            m = TARGETS.get(ttype)
            if not m: return None
            return m.objects.filter(id=tid).first()

        @database_sync_to_async
        def _save(self, action, model, provider, text, ttype, tid):
            return save_ai_contribution(
                action=action, model=model, provider=provider, text=text,
                invoked_by=self.user, target_type=ttype, target_id=tid,
            )


    class NoOpConsumer(AsyncWebsocketConsumer):
        async def connect(self):
            await self.accept()
            await self.close(code=4004)
''')

# ===========================================================================
# 4. research — serializers, api, views, urls, admin
# ===========================================================================

file("research/serializers.py", '''
    from rest_framework import serializers
    from .models import (
        Institution, Discipline, ResearcherProfile, ResearchOpportunity,
        FundingCall, Proposal, ProposalCollaborator, Project, Milestone,
        Deliverable, LiteratureItem, Dataset, Publication, Review, ImpactMetric,
        ReputationEvent, AIContribution,
    )


    class InstitutionSerializer(serializers.ModelSerializer):
        class Meta:
            model = Institution
            fields = ["id","slug","name","kind","description","country","city",
                      "website","verified","created_at"]
            read_only_fields = ["slug","verified","created_at"]


    class DisciplineSerializer(serializers.ModelSerializer):
        class Meta:
            model = Discipline
            fields = ["id","slug","name","parent"]


    class ResearcherProfileSerializer(serializers.ModelSerializer):
        display_name = serializers.CharField(source="user.display_name", read_only=True)
        class Meta:
            model = ResearcherProfile
            fields = ["id","user","display_name","headline","affiliation","disciplines",
                      "expertise","methods","research_interests","datasets","orcid",
                      "homepage_url","google_scholar_url",
                      "is_accepting_collaborators","is_public"]
            read_only_fields = ["user"]


    class OpportunitySerializer(serializers.ModelSerializer):
        discipline_name = serializers.CharField(source="discipline.name",
                                                 read_only=True, default="")
        class Meta:
            model = ResearchOpportunity
            fields = ["id","kind","title","body","discipline","discipline_name",
                      "discovered_by","is_ai_generated","ai_model","confidence",
                      "state","supporting_literature","tags","views_count",
                      "created_at","updated_at"]
            read_only_fields = ["discovered_by","is_ai_generated","ai_model",
                                "views_count","created_at","updated_at"]


    class FundingCallSerializer(serializers.ModelSerializer):
        institution_name = serializers.CharField(source="institution.name", read_only=True)
        class Meta:
            model = FundingCall
            fields = ["id","title","description","institution","institution_name",
                      "amount_min","amount_max","currency","deadline",
                      "eligible_kinds","discipline_scope","state",
                      "strategic_priorities","tags","created_at"]
            read_only_fields = ["created_at"]


    class ProposalSerializer(serializers.ModelSerializer):
        lead_name = serializers.CharField(source="lead_researcher.display_name",
                                          read_only=True)
        institution_name = serializers.CharField(source="institution.name",
                                                  read_only=True, default="")
        class Meta:
            model = Proposal
            fields = ["id","title","abstract","lead_researcher","lead_name",
                      "institution","institution_name","funding_call","state",
                      "budget","timeline","work_packages","edi_plan","km_plan",
                      "risk_plan","body","version","is_ai_assisted","tags",
                      "created_at","updated_at"]
            read_only_fields = ["lead_researcher","version","created_at","updated_at"]


    class ProjectSerializer(serializers.ModelSerializer):
        lead_name = serializers.CharField(source="lead_researcher.display_name",
                                          read_only=True)
        institution_name = serializers.CharField(source="institution.name",
                                                  read_only=True, default="")
        class Meta:
            model = Project
            fields = ["id","title","abstract","proposal","lead_researcher","lead_name",
                      "institution","institution_name","state","start_date","end_date",
                      "total_budget","funded_by","metadata","tags","created_at","updated_at"]
            read_only_fields = ["lead_researcher","created_at","updated_at"]


    class MilestoneSerializer(serializers.ModelSerializer):
        class Meta:
            model = Milestone
            fields = "__all__"


    class DeliverableSerializer(serializers.ModelSerializer):
        class Meta:
            model = Deliverable
            fields = "__all__"


    class LiteratureSerializer(serializers.ModelSerializer):
        class Meta:
            model = LiteratureItem
            fields = ["id","kind","title","abstract","authors","year","venue",
                      "doi","url","tags","added_by","is_ai_generated","ai_model",
                      "opportunity","project","created_at"]
            read_only_fields = ["added_by","is_ai_generated","ai_model","created_at"]


    class DatasetSerializer(serializers.ModelSerializer):
        owner_name = serializers.CharField(source="owner.display_name", read_only=True)
        class Meta:
            model = Dataset
            fields = ["id","kind","title","description","owner","owner_name",
                      "institution","project","doi","url","version","licence",
                      "size_bytes","access_level","metadata","tags","created_at"]
            read_only_fields = ["owner","created_at"]


    class PublicationSerializer(serializers.ModelSerializer):
        lead_name = serializers.CharField(source="lead_author.display_name",
                                          read_only=True)
        class Meta:
            model = Publication
            fields = ["id","kind","title","abstract","authors","lead_author",
                      "lead_name","project","state","venue","doi","url","year",
                      "full_text","tags","is_ai_assisted","created_at","updated_at"]
            read_only_fields = ["lead_author","created_at","updated_at"]


    class ReviewSerializer(serializers.ModelSerializer):
        reviewer_name = serializers.CharField(source="reviewer.display_name",
                                              read_only=True)
        class Meta:
            model = Review
            fields = ["id","kind","target_type","target_id","reviewer",
                      "reviewer_name","criteria","body","recommendation",
                      "is_ai_assisted","ai_model","state","created_at"]
            read_only_fields = ["reviewer","created_at"]


    class ImpactSerializer(serializers.ModelSerializer):
        class Meta:
            model = ImpactMetric
            fields = "__all__"


    class ReputationSerializer(serializers.ModelSerializer):
        class Meta:
            model = ReputationEvent
            fields = ["id","delta","domain","reason","target_type","created_at"]


    class AIContributionSerializer(serializers.ModelSerializer):
        class Meta:
            model = AIContribution
            fields = "__all__"
''')

file("research/api.py", '''
    from django.db.models import Q
    from rest_framework import viewsets, views, status
    from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
    from rest_framework.response import Response

    from .models import (
        Institution, Discipline, ResearcherProfile, ResearchOpportunity,
        FundingCall, Proposal, Project, Milestone, Deliverable,
        LiteratureItem, Dataset, Publication, Review, ImpactMetric,
    )
    from .reputation import award, total, POINTS
    from .serializers import (
        InstitutionSerializer, DisciplineSerializer, ResearcherProfileSerializer,
        OpportunitySerializer, FundingCallSerializer, ProposalSerializer,
        ProjectSerializer, MilestoneSerializer, DeliverableSerializer,
        LiteratureSerializer, DatasetSerializer, PublicationSerializer,
        ReviewSerializer, ImpactSerializer,
    )


    class InstitutionViewSet(viewsets.ModelViewSet):
        serializer_class = InstitutionSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Institution.objects.all()
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            if q := self.request.query_params.get("q"):
                qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
            return qs


    class DisciplineViewSet(viewsets.ModelViewSet):
        serializer_class = DisciplineSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        queryset = Discipline.objects.all()


    class ResearcherProfileViewSet(viewsets.ModelViewSet):
        serializer_class = ResearcherProfileSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = ResearcherProfile.objects.select_related("user","affiliation")
            if self.action == "list": qs = qs.filter(is_public=True)
            return qs


    class OpportunityViewSet(viewsets.ModelViewSet):
        serializer_class = OpportunitySerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = ResearchOpportunity.objects.all()
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
            if d := self.request.query_params.get("discipline"):
                qs = qs.filter(discipline__slug=d)
            if q := self.request.query_params.get("q"):
                qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
            return qs
        def perform_create(self, serializer):
            o = serializer.save(discovered_by=self.request.user)
            award(self.request.user, POINTS["opportunity_create"],
                  "opportunity_create", domain="research",
                  target_type="opportunity", target_id=o.id)


    class FundingCallViewSet(viewsets.ModelViewSet):
        serializer_class = FundingCallSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = FundingCall.objects.select_related("institution")
            if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
            if i := self.request.query_params.get("institution"):
                qs = qs.filter(institution_id=i)
            return qs


    class ProposalViewSet(viewsets.ModelViewSet):
        serializer_class = ProposalSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Proposal.objects.select_related("lead_researcher","institution","funding_call")
            if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
            if q := self.request.query_params.get("q"):
                qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
            if mine := self.request.query_params.get("mine"):
                if mine.lower() in ("1","true") and self.request.user.is_authenticated:
                    qs = qs.filter(lead_researcher=self.request.user)
            return qs
        def perform_create(self, serializer):
            p = serializer.save(lead_researcher=self.request.user)
            award(self.request.user, POINTS["proposal_create"],
                  "proposal_create", domain="research",
                  target_type="proposal", target_id=p.id)


    class ProjectViewSet(viewsets.ModelViewSet):
        serializer_class = ProjectSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Project.objects.select_related("lead_researcher","institution","funded_by")
            if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
            return qs
        def perform_create(self, serializer):
            p = serializer.save(lead_researcher=self.request.user)
            award(self.request.user, POINTS["project_create"],
                  "project_create", domain="research",
                  target_type="project", target_id=p.id)


    class MilestoneViewSet(viewsets.ModelViewSet):
        serializer_class = MilestoneSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Milestone.objects.all()
            if p := self.request.query_params.get("project"): qs = qs.filter(project_id=p)
            return qs


    class DeliverableViewSet(viewsets.ModelViewSet):
        serializer_class = DeliverableSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Deliverable.objects.all()
            if p := self.request.query_params.get("project"): qs = qs.filter(project_id=p)
            return qs


    class LiteratureViewSet(viewsets.ModelViewSet):
        serializer_class = LiteratureSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = LiteratureItem.objects.all()
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            if o := self.request.query_params.get("opportunity"):
                qs = qs.filter(opportunity_id=o)
            if p := self.request.query_params.get("project"):
                qs = qs.filter(project_id=p)
            if q := self.request.query_params.get("q"):
                qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
            return qs
        def perform_create(self, serializer):
            serializer.save(added_by=self.request.user)


    class DatasetViewSet(viewsets.ModelViewSet):
        serializer_class = DatasetSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Dataset.objects.select_related("owner","institution","project")
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            if a := self.request.query_params.get("access"): qs = qs.filter(access_level=a)
            return qs
        def perform_create(self, serializer):
            d = serializer.save(owner=self.request.user)
            award(self.request.user, POINTS["dataset_publish"],
                  "dataset_publish", domain="data_sharing",
                  target_type="dataset", target_id=d.id)


    class PublicationViewSet(viewsets.ModelViewSet):
        serializer_class = PublicationSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Publication.objects.select_related("lead_author","project")
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
            if q := self.request.query_params.get("q"):
                qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
            return qs
        def perform_create(self, serializer):
            p = serializer.save(lead_author=self.request.user)
            award(self.request.user, POINTS["publication_create"],
                  "publication_create", domain="publication",
                  target_type="publication", target_id=p.id)


    class ReviewViewSet(viewsets.ModelViewSet):
        serializer_class = ReviewSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self):
            qs = Review.objects.select_related("reviewer")
            if t := self.request.query_params.get("target_type"):
                qs = qs.filter(target_type=t)
            if tid := self.request.query_params.get("target_id"):
                qs = qs.filter(target_id=tid)
            return qs
        def perform_create(self, serializer):
            r = serializer.save(reviewer=self.request.user)
            award(self.request.user, POINTS["review_completed"],
                  "review_completed", domain="review",
                  target_type="review", target_id=r.id)


    class ImpactViewSet(viewsets.ModelViewSet):
        serializer_class = ImpactSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = ImpactMetric.objects.all()
            if c := self.request.query_params.get("category"):
                qs = qs.filter(category=c)
            if t := self.request.query_params.get("target_type"):
                qs = qs.filter(target_type=t)
            return qs


    class MeView(views.APIView):
        permission_classes = [IsAuthenticated]
        def get(self, request):
            profile = getattr(request.user, "research_profile", None)
            return Response({
                "uuid": str(request.user.pk),
                "username": request.user.username,
                "display_name": request.user.display_name,
                "identity_level": request.user.identity_level,
                "profile": ResearcherProfileSerializer(profile).data if profile else None,
                "reputation": {
                    "total": total(request.user),
                    "research": total(request.user, "research"),
                    "publication": total(request.user, "publication"),
                    "review": total(request.user, "review"),
                    "integrity": total(request.user, "integrity"),
                    "data_sharing": total(request.user, "data_sharing"),
                },
            })
''')

file("research/context_processors.py", '''
    def trustopen_context(request):
        return {"TO_SERVICE": "Research", "TO_VERSION": "1.0.0"}
''')

file("research/urls.py", '''
    from django.urls import path, include
    from rest_framework.routers import DefaultRouter
    from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
    from . import views, api

    router = DefaultRouter()
    router.register(r"institutions", api.InstitutionViewSet, basename="api-institution")
    router.register(r"disciplines",  api.DisciplineViewSet,  basename="api-discipline")
    router.register(r"researchers",  api.ResearcherProfileViewSet, basename="api-researcher")
    router.register(r"opportunities", api.OpportunityViewSet, basename="api-opportunity")
    router.register(r"funding-calls", api.FundingCallViewSet, basename="api-funding")
    router.register(r"proposals",    api.ProposalViewSet,     basename="api-proposal")
    router.register(r"projects",     api.ProjectViewSet,      basename="api-project")
    router.register(r"milestones",   api.MilestoneViewSet,    basename="api-milestone")
    router.register(r"deliverables", api.DeliverableViewSet,  basename="api-deliverable")
    router.register(r"literature",   api.LiteratureViewSet,   basename="api-literature")
    router.register(r"datasets",     api.DatasetViewSet,      basename="api-dataset")
    router.register(r"publications", api.PublicationViewSet,  basename="api-publication")
    router.register(r"reviews",      api.ReviewViewSet,       basename="api-review")
    router.register(r"impact",       api.ImpactViewSet,       basename="api-impact")

    urlpatterns = [
        path("", views.home, name="research-home"),
        path("analytics/", views.analytics, name="research-analytics"),

        path("opportunities/", views.opportunity_list, name="research-opportunity-list"),
        path("opportunities/new/", views.opportunity_create, name="research-opportunity-create"),
        path("opportunities/<uuid:pk>/", views.opportunity_detail, name="research-opportunity-detail"),

        path("literature/", views.literature_list, name="research-literature-list"),
        path("literature/new/", views.literature_create, name="research-literature-create"),
        path("literature/<uuid:pk>/", views.literature_detail, name="research-literature-detail"),

        path("funding/", views.funding_list, name="research-funding-list"),
        path("funding/<uuid:pk>/", views.funding_detail, name="research-funding-detail"),

        path("team/", views.team_list, name="research-team-list"),
        path("team/<str:username>/", views.researcher_detail, name="research-researcher-detail"),
        path("team/profile/edit/", views.profile_edit, name="research-profile-edit"),

        path("proposals/", views.proposal_list, name="research-proposal-list"),
        path("proposals/new/", views.proposal_create, name="research-proposal-create"),
        path("proposals/<uuid:pk>/", views.proposal_detail, name="research-proposal-detail"),

        path("projects/", views.project_list, name="research-project-list"),
        path("projects/new/", views.project_create, name="research-project-create"),
        path("projects/<uuid:pk>/", views.project_detail, name="research-project-detail"),

        path("data/", views.dataset_list, name="research-dataset-list"),
        path("data/new/", views.dataset_create, name="research-dataset-create"),
        path("data/<uuid:pk>/", views.dataset_detail, name="research-dataset-detail"),

        path("ai/", views.ai_workbench, name="research-ai-workbench"),

        path("integrity/", views.integrity_list, name="research-integrity-list"),
        path("integrity/new/", views.integrity_create, name="research-integrity-create"),

        path("publications/", views.publication_list, name="research-publication-list"),
        path("publications/new/", views.publication_create, name="research-publication-create"),
        path("publications/<uuid:pk>/", views.publication_detail, name="research-publication-detail"),

        path("review/", views.review_list, name="research-review-list"),
        path("review/new/", views.review_create, name="research-review-create"),
        path("review/<uuid:pk>/", views.review_detail, name="research-review-detail"),

        path("impact/", views.impact_list, name="research-impact-list"),

        path("portals/funding/", views.funding_portal, name="research-funding-portal"),
        path("portals/admin/", views.admin_portal, name="research-admin-portal"),

        path("api/v1/", include(router.urls)),
        path("api/v1/me/", api.MeView.as_view(), name="research-api-me"),
        path("api/v1/schema/", SpectacularAPIView.as_view(), name="research-schema"),
        path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="research-schema"), name="research-swagger"),
    ]
''')

file("research/views.py", '''
    import asyncio
    from django.contrib.auth.decorators import login_required
    from django.db.models import Count, Q, Sum
    from django.http import Http404
    from django.shortcuts import render, get_object_or_404, redirect
    from django.utils.dateparse import parse_datetime, parse_date

    from accounts.models import User
    from .models import (
        Institution, Discipline, ResearcherProfile, ResearchOpportunity,
        FundingCall, Proposal, Project, LiteratureItem, Dataset, Publication,
        Review, ImpactMetric, Milestone, Deliverable,
        OpportunityKind, ProposalState, ProjectState, LiteratureKind,
        DatasetKind, PublicationKind, PublicationState, ReviewKind, ImpactCategory,
    )
    from .ollama_client import OllamaClient
    from .reputation import award, POINTS


    RIBBON = [
        # (slug, label, url, stage)
        ("opportunities", "Opportunities", "/opportunities/", "discover"),
        ("literature",    "Literature",    "/literature/",    "discover"),
        ("funding",       "Funding",       "/funding/",       "discover"),
        ("team",          "Team",          "/team/",          "build"),
        ("proposals",     "Proposals",     "/proposals/",     "build"),
        ("projects",      "Projects",      "/projects/",      "build"),
        ("data",          "Data",          "/data/",          "do"),
        ("ai",            "AI Assistants", "/ai/",            "do"),
        ("integrity",     "Integrity",     "/integrity/",     "do"),
        ("publications",  "Publications",  "/publications/",  "share"),
        ("review",        "Peer Review",   "/review/",        "share"),
        ("impact",        "Impact",        "/impact/",        "share"),
        ("funding_portal","Funding Portal","/portals/funding/","portals"),
        ("admin_portal",  "Admin Portal",  "/portals/admin/", "portals"),
    ]


    def _models():
        try: return asyncio.run(OllamaClient().list_model_names())
        except Exception: return ["llama3"]


    def _ctx(request, active_slug):
        return {"ribbon": RIBBON, "active_slug": active_slug, "models": _models()}


    def home(request):
        stats = {
            "opportunities":   ResearchOpportunity.objects.count(),
            "proposals":       Proposal.objects.count(),
            "projects":        Project.objects.count(),
            "publications":    Publication.objects.count(),
            "datasets":        Dataset.objects.count(),
        }
        recent_pubs = Publication.objects.select_related("lead_author").order_by("-created_at")[:5]
        recent_opps = ResearchOpportunity.objects.order_by("-created_at")[:5]
        ctx = _ctx(request, "home")
        ctx.update({"stats": stats, "recent_pubs": recent_pubs, "recent_opps": recent_opps})
        return render(request, "research/home.html", ctx)


    def analytics(request):
        by_stage = {
            "opportunities": ResearchOpportunity.objects.count(),
            "literature":    LiteratureItem.objects.count(),
            "funding_calls": FundingCall.objects.count(),
            "proposals":     Proposal.objects.count(),
            "projects":      Project.objects.count(),
            "datasets":      Dataset.objects.count(),
            "publications":  Publication.objects.count(),
            "reviews":       Review.objects.count(),
            "impact_metrics":ImpactMetric.objects.count(),
        }
        by_kind = list(Proposal.objects.values("state").annotate(n=Count("id")).order_by("-n"))
        impact_by_cat = list(ImpactMetric.objects.values("category").annotate(
            total=Sum("value"), n=Count("id")).order_by("-total")[:10])
        top_researchers = list(
            User.objects.filter(research_proposals__isnull=False)
            .annotate(n=Count("research_proposals", distinct=True))
            .order_by("-n")[:10]
        )
        ctx = _ctx(request, "analytics")
        ctx.update({
            "by_stage": by_stage, "by_kind": by_kind,
            "impact_by_cat": impact_by_cat, "top_researchers": top_researchers,
        })
        return render(request, "research/analytics.html", ctx)


    # ---- Opportunities -----------------------------------------------------
    def opportunity_list(request):
        qs = ResearchOpportunity.objects.select_related("discipline","discovered_by")
        if k := request.GET.get("kind"): qs = qs.filter(kind=k)
        if s := request.GET.get("state"): qs = qs.filter(state=s)
        if d := request.GET.get("discipline"): qs = qs.filter(discipline__slug=d)
        if q := request.GET.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
        ctx = _ctx(request, "opportunities")
        ctx.update({
            "opportunities": qs, "filter_kind": k or "", "filter_state": s or "",
            "filter_q": q or "", "disciplines": Discipline.objects.all(),
        })
        return render(request, "research/opportunity_list.html", ctx)


    def opportunity_detail(request, pk):
        op = get_object_or_404(ResearchOpportunity, id=pk)
        ResearchOpportunity.objects.filter(pk=op.pk).update(views_count=op.views_count + 1)
        ctx = _ctx(request, "opportunities")
        ctx.update({"opportunity": op,
                    "literature": op.literature.all()[:20],
                    "ai_history": op.literature.filter(is_ai_generated=True)[:5]})
        return render(request, "research/opportunity_detail.html", ctx)


    @login_required
    def opportunity_create(request):
        if request.method == "POST":
            op = ResearchOpportunity.objects.create(
                kind=request.POST.get("kind", "gap"),
                title=request.POST.get("title", "").strip(),
                body=request.POST.get("body", "").strip(),
                discipline_id=request.POST.get("discipline") or None,
                discovered_by=request.user,
                state="open",
            )
            award(request.user, POINTS["opportunity_create"], "opportunity_create",
                  domain="research", target_type="opportunity", target_id=op.id)
            return redirect("research-opportunity-detail", pk=op.id)
        ctx = _ctx(request, "opportunities")
        ctx["disciplines"] = Discipline.objects.all()
        return render(request, "research/opportunity_form.html", ctx)


    # ---- Literature --------------------------------------------------------
    def literature_list(request):
        qs = LiteratureItem.objects.select_related("added_by","opportunity")
        if k := request.GET.get("kind"): qs = qs.filter(kind=k)
        if q := request.GET.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
        ctx = _ctx(request, "literature")
        ctx.update({"literature": qs, "filter_kind": k or "", "filter_q": q or ""})
        return render(request, "research/literature_list.html", ctx)


    def literature_detail(request, pk):
        lit = get_object_or_404(LiteratureItem, id=pk)
        ctx = _ctx(request, "literature")
        ctx.update({"item": lit})
        return render(request, "research/literature_detail.html", ctx)


    @login_required
    def literature_create(request):
        if request.method == "POST":
            lit = LiteratureItem.objects.create(
                kind=request.POST.get("kind", "paper"),
                title=request.POST.get("title", "").strip(),
                abstract=request.POST.get("abstract", "").strip(),
                authors=[a.strip() for a in (request.POST.get("authors") or "").split(",") if a.strip()],
                year=int(request.POST.get("year")) if request.POST.get("year") else None,
                venue=request.POST.get("venue", "").strip(),
                doi=request.POST.get("doi", "").strip(),
                url=request.POST.get("url", "").strip(),
                tags=[t.strip().lower() for t in (request.POST.get("tags") or "").split(",") if t.strip()],
                added_by=request.user,
            )
            return redirect("research-literature-detail", pk=lit.id)
        return render(request, "research/literature_form.html", _ctx(request, "literature"))


    # ---- Funding -----------------------------------------------------------
    def funding_list(request):
        qs = FundingCall.objects.select_related("institution")
        if s := request.GET.get("state"): qs = qs.filter(state=s)
        ctx = _ctx(request, "funding")
        ctx.update({"calls": qs, "filter_state": s or ""})
        return render(request, "research/funding_list.html", ctx)


    def funding_detail(request, pk):
        call = get_object_or_404(FundingCall, id=pk)
        ctx = _ctx(request, "funding")
        ctx.update({"call": call, "proposals": call.proposals.all()[:10]})
        return render(request, "research/funding_detail.html", ctx)


    # ---- Team / researchers ------------------------------------------------
    def team_list(request):
        qs = ResearcherProfile.objects.filter(is_public=True).select_related("user","affiliation")
        if d := request.GET.get("discipline"):
            qs = qs.filter(disciplines__slug=d)
        if q := request.GET.get("q"):
            qs = qs.filter(Q(user__username__icontains=q) | Q(headline__icontains=q))
        ctx = _ctx(request, "team")
        ctx.update({"researchers": qs, "disciplines": Discipline.objects.all(),
                    "filter_discipline": d or "", "filter_q": q or ""})
        return render(request, "research/team_list.html", ctx)


    def researcher_detail(request, username):
        user = get_object_or_404(User, username=username)
        profile, _ = ResearcherProfile.objects.get_or_create(user=user)
        ctx = _ctx(request, "team")
        ctx.update({
            "profile_user": user, "profile": profile,
            "publications": Publication.objects.filter(lead_author=user)[:20],
            "projects": Project.objects.filter(lead_researcher=user)[:20],
        })
        return render(request, "research/researcher_detail.html", ctx)


    @login_required
    def profile_edit(request):
        profile, _ = ResearcherProfile.objects.get_or_create(user=request.user)
        if request.method == "POST":
            profile.headline = request.POST.get("headline", "").strip()
            profile.affiliation_id = request.POST.get("affiliation") or None
            profile.expertise = [x.strip() for x in (request.POST.get("expertise") or "").split(",") if x.strip()]
            profile.methods = [x.strip() for x in (request.POST.get("methods") or "").split(",") if x.strip()]
            profile.research_interests = [x.strip() for x in (request.POST.get("interests") or "").split(",") if x.strip()]
            profile.orcid = request.POST.get("orcid", "").strip()
            profile.homepage_url = request.POST.get("homepage_url", "").strip()
            profile.google_scholar_url = request.POST.get("google_scholar_url", "").strip()
            profile.is_accepting_collaborators = request.POST.get("is_accepting_collaborators") == "on"
            profile.is_public = request.POST.get("is_public") == "on"
            profile.save()
            return redirect("research-researcher-detail", username=request.user.username)
        ctx = _ctx(request, "team")
        ctx.update({"profile": profile, "institutions": Institution.objects.all()})
        return render(request, "research/profile_form.html", ctx)


    # ---- Proposals ---------------------------------------------------------
    def proposal_list(request):
        qs = Proposal.objects.select_related("lead_researcher","institution","funding_call")
        if s := request.GET.get("state"): qs = qs.filter(state=s)
        if q := request.GET.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
        if request.GET.get("mine") == "1" and request.user.is_authenticated:
            qs = qs.filter(lead_researcher=request.user)
        ctx = _ctx(request, "proposals")
        ctx.update({"proposals": qs, "filter_state": s or "", "filter_q": q or ""})
        return render(request, "research/proposal_list.html", ctx)


    def proposal_detail(request, pk):
        prop = get_object_or_404(Proposal, id=pk)
        ctx = _ctx(request, "proposals")
        ctx.update({
            "proposal": prop,
            "collaborators": prop.collaborators.select_related("user"),
            "projects": prop.projects.all(),
            "ai_history": prop.ai_contributions.filter(target_type="proposal",
                target_id=prop.id)[:10] if hasattr(prop, "ai_contributions") else [],
        })
        return render(request, "research/proposal_detail.html", ctx)


    @login_required
    def proposal_create(request):
        if request.method == "POST":
            p = Proposal.objects.create(
                title=request.POST.get("title", "").strip(),
                abstract=request.POST.get("abstract", "").strip(),
                lead_researcher=request.user,
                institution_id=request.POST.get("institution") or None,
                funding_call_id=request.POST.get("funding_call") or None,
                body=request.POST.get("body", "").strip(),
                edi_plan=request.POST.get("edi_plan", "").strip(),
                km_plan=request.POST.get("km_plan", "").strip(),
                risk_plan=request.POST.get("risk_plan", "").strip(),
                state="draft",
            )
            award(request.user, POINTS["proposal_create"], "proposal_create",
                  domain="research", target_type="proposal", target_id=p.id)
            return redirect("research-proposal-detail", pk=p.id)
        ctx = _ctx(request, "proposals")
        ctx.update({"institutions": Institution.objects.all(),
                    "funding_calls": FundingCall.objects.filter(state="open")})
        return render(request, "research/proposal_form.html", ctx)


    # ---- Projects ----------------------------------------------------------
    def project_list(request):
        qs = Project.objects.select_related("lead_researcher","institution","funded_by")
        if s := request.GET.get("state"): qs = qs.filter(state=s)
        ctx = _ctx(request, "projects")
        ctx.update({"projects": qs, "filter_state": s or ""})
        return render(request, "research/project_list.html", ctx)


    def project_detail(request, pk):
        proj = get_object_or_404(Project, id=pk)
        ctx = _ctx(request, "projects")
        ctx.update({
            "project": proj,
            "milestones": proj.milestones.all(),
            "deliverables": proj.deliverables.all(),
            "publications": proj.publications.all()[:10],
            "datasets": proj.datasets.all()[:10],
        })
        return render(request, "research/project_detail.html", ctx)


    @login_required
    def project_create(request):
        if request.method == "POST":
            p = Project.objects.create(
                title=request.POST.get("title", "").strip(),
                abstract=request.POST.get("abstract", "").strip(),
                lead_researcher=request.user,
                institution_id=request.POST.get("institution") or None,
                proposal_id=request.POST.get("proposal") or None,
                start_date=parse_date(request.POST.get("start_date") or "") or None,
                end_date=parse_date(request.POST.get("end_date") or "") or None,
                state="active",
            )
            award(request.user, POINTS["project_create"], "project_create",
                  domain="research", target_type="project", target_id=p.id)
            return redirect("research-project-detail", pk=p.id)
        ctx = _ctx(request, "projects")
        ctx.update({"institutions": Institution.objects.all(),
                    "proposals": Proposal.objects.filter(lead_researcher=request.user)})
        return render(request, "research/project_form.html", ctx)


    # ---- Data --------------------------------------------------------------
    def dataset_list(request):
        qs = Dataset.objects.select_related("owner","institution","project")
        if k := request.GET.get("kind"): qs = qs.filter(kind=k)
        if a := request.GET.get("access"): qs = qs.filter(access_level=a)
        ctx = _ctx(request, "data")
        ctx.update({"datasets": qs, "filter_kind": k or "", "filter_access": a or ""})
        return render(request, "research/dataset_list.html", ctx)


    def dataset_detail(request, pk):
        ds = get_object_or_404(Dataset, id=pk)
        ctx = _ctx(request, "data")
        ctx.update({"dataset": ds})
        return render(request, "research/dataset_detail.html", ctx)


    @login_required
    def dataset_create(request):
        if request.method == "POST":
            ds = Dataset.objects.create(
                kind=request.POST.get("kind", "dataset"),
                title=request.POST.get("title", "").strip(),
                description=request.POST.get("description", "").strip(),
                owner=request.user,
                institution_id=request.POST.get("institution") or None,
                doi=request.POST.get("doi", "").strip(),
                url=request.POST.get("url", "").strip(),
                version=request.POST.get("version", "1.0"),
                licence=request.POST.get("licence", "").strip(),
                access_level=request.POST.get("access_level", "public"),
                tags=[t.strip().lower() for t in (request.POST.get("tags") or "").split(",") if t.strip()],
            )
            award(request.user, POINTS["dataset_publish"], "dataset_publish",
                  domain="data_sharing", target_type="dataset", target_id=ds.id)
            return redirect("research-dataset-detail", pk=ds.id)
        ctx = _ctx(request, "data")
        ctx["institutions"] = Institution.objects.all()
        return render(request, "research/dataset_form.html", ctx)


    # ---- AI workbench ------------------------------------------------------
    def ai_workbench(request):
        ctx = _ctx(request, "ai")
        ctx["ai_history"] = []
        return render(request, "research/ai_workbench.html", ctx)


    # ---- Integrity ---------------------------------------------------------
    def integrity_list(request):
        qs = Review.objects.filter(kind="integrity_check").select_related("reviewer")
        ctx = _ctx(request, "integrity")
        ctx.update({"checks": qs})
        return render(request, "research/integrity_list.html", ctx)


    @login_required
    def integrity_create(request):
        if request.method == "POST":
            Review.objects.create(
                kind="integrity_check",
                target_type=request.POST.get("target_type", "publication"),
                target_id=request.POST.get("target_id", ""),
                reviewer=request.user,
                criteria={},
                body=request.POST.get("body", "").strip(),
                recommendation="",
                state="in_progress",
            )
            return redirect("research-integrity-list")
        return render(request, "research/integrity_form.html", _ctx(request, "integrity"))


    # ---- Publications ------------------------------------------------------
    def publication_list(request):
        qs = Publication.objects.select_related("lead_author","project")
        if k := request.GET.get("kind"): qs = qs.filter(kind=k)
        if s := request.GET.get("state"): qs = qs.filter(state=s)
        if q := request.GET.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
        ctx = _ctx(request, "publications")
        ctx.update({"publications": qs, "filter_kind": k or "",
                    "filter_state": s or "", "filter_q": q or ""})
        return render(request, "research/publication_list.html", ctx)


    def publication_detail(request, pk):
        pub = get_object_or_404(Publication, id=pk)
        ctx = _ctx(request, "publications")
        ctx.update({
            "publication": pub,
            "reviews": Review.objects.filter(target_type="publication",
                target_id=str(pub.id)).select_related("reviewer"),
            "impact": ImpactMetric.objects.filter(target_type="publication",
                target_id=str(pub.id)),
            "ai_history": [],
        })
        return render(request, "research/publication_detail.html", ctx)


    @login_required
    def publication_create(request):
        if request.method == "POST":
            pub = Publication.objects.create(
                kind=request.POST.get("kind", "journal_article"),
                title=request.POST.get("title", "").strip(),
                abstract=request.POST.get("abstract", "").strip(),
                authors=[a.strip() for a in (request.POST.get("authors") or "").split(",") if a.strip()],
                lead_author=request.user,
                project_id=request.POST.get("project") or None,
                venue=request.POST.get("venue", "").strip(),
                doi=request.POST.get("doi", "").strip(),
                url=request.POST.get("url", "").strip(),
                year=int(request.POST.get("year")) if request.POST.get("year") else None,
                full_text=request.POST.get("full_text", "").strip(),
                tags=[t.strip().lower() for t in (request.POST.get("tags") or "").split(",") if t.strip()],
                state="draft",
            )
            award(request.user, POINTS["publication_create"], "publication_create",
                  domain="publication", target_type="publication", target_id=pub.id)
            return redirect("research-publication-detail", pk=pub.id)
        ctx = _ctx(request, "publications")
        ctx.update({"projects": Project.objects.filter(lead_researcher=request.user)})
        return render(request, "research/publication_form.html", ctx)


    # ---- Peer review -------------------------------------------------------
    def review_list(request):
        qs = Review.objects.filter(kind="peer_review").select_related("reviewer")
        ctx = _ctx(request, "review")
        ctx.update({"reviews": qs})
        return render(request, "research/review_list.html", ctx)


    def review_detail(request, pk):
        rev = get_object_or_404(Review, id=pk)
        ctx = _ctx(request, "review")
        ctx.update({"review": rev})
        return render(request, "research/review_detail.html", ctx)


    @login_required
    def review_create(request):
        if request.method == "POST":
            rev = Review.objects.create(
                kind="peer_review",
                target_type=request.POST.get("target_type", "publication"),
                target_id=request.POST.get("target_id", ""),
                reviewer=request.user,
                criteria={
                    "novelty": int(request.POST.get("c_novelty") or 3),
                    "rigour": int(request.POST.get("c_rigour") or 3),
                    "reproducibility": int(request.POST.get("c_reproducibility") or 3),
                    "significance": int(request.POST.get("c_significance") or 3),
                    "impact": int(request.POST.get("c_impact") or 3),
                },
                body=request.POST.get("body", "").strip(),
                recommendation=request.POST.get("recommendation", ""),
                state="completed" if request.POST.get("complete") else "in_progress",
            )
            if rev.state == "completed":
                award(request.user, POINTS["review_completed"], "review_completed",
                      domain="review", target_type="review", target_id=rev.id)
            return redirect("research-review-detail", pk=rev.id)
        return render(request, "research/review_form.html", _ctx(request, "review"))


    # ---- Impact ------------------------------------------------------------
    def impact_list(request):
        qs = ImpactMetric.objects.all()
        if c := request.GET.get("category"): qs = qs.filter(category=c)
        by_cat = list(ImpactMetric.objects.values("category").annotate(
            total=Sum("value"), n=Count("id")).order_by("-total"))
        ctx = _ctx(request, "impact")
        ctx.update({"metrics": qs[:100], "by_category": by_cat,
                    "filter_category": c or ""})
        return render(request, "research/impact_list.html", ctx)


    # ---- Portals -----------------------------------------------------------
    def funding_portal(request):
        ctx = _ctx(request, "funding_portal")
        ctx.update({
            "calls": FundingCall.objects.select_related("institution"),
            "proposals_pending": Proposal.objects.filter(state__in=("submitted","under_review")),
            "funded": Proposal.objects.filter(state="awarded"),
        })
        return render(request, "research/funding_portal.html", ctx)


    def admin_portal(request):
        ctx = _ctx(request, "admin_portal")
        ctx.update({
            "institutions": Institution.objects.annotate(
                n_researchers=Count("researchers", distinct=True),
                n_projects=Count("projects", distinct=True)),
            "integrity_open": Review.objects.filter(kind="integrity_check", state="in_progress"),
            "milestones_at_risk": Milestone.objects.filter(status="at_risk"),
        })
        return render(request, "research/admin_portal.html", ctx)
''')

file("research/admin.py", '''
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
      <meta name="description" content="TrustOpen Research — AI-enabled research lifecycle platform.">
      <title>{% block title %}TrustOpen Research{% endblock %}</title>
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
      <link rel="stylesheet" href="{% static 'css/research.css' %}">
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
              <circle cx="20" cy="20" r="7" stroke="var(--secondary)" stroke-width="3" fill="none"/>
              <circle cx="20" cy="14" r="2.5" fill="var(--secondary)"/>
            </svg>
            <span class="brand__text">
              <span class="brand__name">TrustOpen <span class="brand__accent">Research</span></span>
              <span class="brand__tagline">AI-enabled research lifecycle</span>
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
              <a class="btn btn--ghost btn--sm" href="/analytics/">Analytics</a>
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
          &copy; {% now "Y" %} TrustOpen Research &middot; AGPL-3.0 &middot;
          <a href="https://trustopen.org">trustopen.org</a>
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

# The 14-app ribbon partial
file("templates/research/partials/ribbon.html", '''
    {% comment %}
    14-app ribbon for TrustOpen Research.
    Grouped by lifecycle stage: Discover | Build | Do | Share | Portals.
    The `active_slug` context var controls the highlight.
    {% endcomment %}
    <nav class="research-ribbon" aria-label="Research applications">
      {% with stage="discover" %}
      <span class="research-ribbon__label">Discover</span>
      <a href="/opportunities/" class="research-app {% if active_slug == 'opportunities' %}is-current{% endif %}" data-stage="{{ stage }}" style="--app-accent:#4338CA">Opportunities</a>
      <a href="/literature/"    class="research-app {% if active_slug == 'literature' %}is-current{% endif %}"    data-stage="{{ stage }}" style="--app-accent:#0891B2">Literature</a>
      <a href="/funding/"       class="research-app {% if active_slug == 'funding' %}is-current{% endif %}"       data-stage="{{ stage }}" style="--app-accent:#7C3AED">Funding</a>
      {% endwith %}

      <span class="research-ribbon__sep"></span>

      {% with stage="build" %}
      <span class="research-ribbon__label">Build</span>
      <a href="/team/"          class="research-app {% if active_slug == 'team' %}is-current{% endif %}"          data-stage="{{ stage }}" style="--app-accent:#4338CA">Team</a>
      <a href="/proposals/"     class="research-app {% if active_slug == 'proposals' %}is-current{% endif %}"     data-stage="{{ stage }}" style="--app-accent:#7C3AED">Proposals</a>
      <a href="/projects/"      class="research-app {% if active_slug == 'projects' %}is-current{% endif %}"      data-stage="{{ stage }}" style="--app-accent:#0891B2">Projects</a>
      {% endwith %}

      <span class="research-ribbon__sep"></span>

      {% with stage="do" %}
      <span class="research-ribbon__label">Do</span>
      <a href="/data/"          class="research-app {% if active_slug == 'data' %}is-current{% endif %}"          data-stage="{{ stage }}" style="--app-accent:#0891B2">Data</a>
      <a href="/ai/"            class="research-app {% if active_slug == 'ai' %}is-current{% endif %}"            data-stage="{{ stage }}" style="--app-accent:#7C3AED">AI Assistants</a>
      <a href="/integrity/"     class="research-app {% if active_slug == 'integrity' %}is-current{% endif %}"     data-stage="{{ stage }}" style="--app-accent:#4338CA">Integrity</a>
      {% endwith %}

      <span class="research-ribbon__sep"></span>

      {% with stage="share" %}
      <span class="research-ribbon__label">Share</span>
      <a href="/publications/"  class="research-app {% if active_slug == 'publications' %}is-current{% endif %}"  data-stage="{{ stage }}" style="--app-accent:#7C3AED">Publications</a>
      <a href="/review/"        class="research-app {% if active_slug == 'review' %}is-current{% endif %}"        data-stage="{{ stage }}" style="--app-accent:#4338CA">Peer Review</a>
      <a href="/impact/"        class="research-app {% if active_slug == 'impact' %}is-current{% endif %}"        data-stage="{{ stage }}" style="--app-accent:#0891B2">Impact</a>
      {% endwith %}

      <span class="research-ribbon__sep"></span>

      {% with stage="portals" %}
      <span class="research-ribbon__label">Portals</span>
      <a href="/portals/funding/" class="research-app {% if active_slug == 'funding_portal' %}is-current{% endif %}" data-stage="{{ stage }}" style="--app-accent:#CA8A04">Funding Portal</a>
      <a href="/portals/admin/"   class="research-app {% if active_slug == 'admin_portal' %}is-current{% endif %}"   data-stage="{{ stage }}" style="--app-accent:#B91C1C">Admin Portal</a>
      {% endwith %}
    </nav>
''')

file("templates/accounts/login.html", '''
    {% extends "base.html" %}
    {% block title %}Sign in · TrustOpen Research{% endblock %}
    {% block content %}
    <section class="section">
      <div class="container container--narrow">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Welcome back</p>
          <h1 class="section__title">Sign in</h1>
          <p class="section__lead">Access the research lifecycle platform.</p>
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
    {% block title %}Create account · TrustOpen Research{% endblock %}
    {% block content %}
    <section class="section">
      <div class="container container--narrow">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Get started</p>
          <h1 class="section__title">Create your research account</h1>
        </div>
        <form method="post" class="form-stack">
          {% csrf_token %}
          {% if form.non_field_errors %}<div class="alert alert--error">{{ form.non_field_errors }}</div>{% endif %}
          <div class="form-field"><label>Username</label>{{ form.username }}{% if form.username.errors %}<p class="form-error">{{ form.username.errors.0 }}</p>{% endif %}</div>
          <div class="form-field"><label>Email</label>{{ form.email }}{% if form.email.errors %}<p class="form-error">{{ form.email.errors.0 }}</p>{% endif %}</div>
          <div class="form-field"><label>Password</label>{{ form.password1 }}</div>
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
    You requested a password reset for your TrustOpen Research account.
    Visit: {{ protocol }}://{{ domain }}{% url 'password_reset_confirm' uidb64=uid token=token %}
''')

file("templates/research/home.html", '''
    {% extends "base.html" %}
    {% load static %}
    {% block title %}TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}

    <section class="hero">
      <div class="hero__bg"></div>
      <div class="container hero__inner" style="grid-template-columns:1fr">
        <div>
          <span class="hero__eyebrow"><span class="dot"></span>TrustOpen Research</span>
          <h1 class="hero__title">The research <span class="hero__title-accent">lifecycle</span>, human + AI</h1>
          <p class="hero__sub">Discover opportunities, form teams, secure funding, run projects, publish findings, and measure impact — all in one open, auditable platform.</p>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="section__head">
          <p class="section__eyebrow">Five stages</p>
          <h2 class="section__title">Discover → Build → Do → Share</h2>
          <p class="section__lead">Twelve applications plus two dedicated portals — organized around how research actually happens.</p>
        </div>

        <div class="module-grid">
          <article class="module-card" style="--module-accent:#4338CA">
            <div class="module-card__body">
              <h3 class="module-card__title">Discover</h3>
              <p class="module-card__desc">Find gaps, scan literature, and match funding. AI continuously scans for emerging opportunities.</p>
              <div style="display:flex;gap:.35rem;flex-wrap:wrap;margin-top:var(--space-sm)">
                <a class="btn btn--outline btn--sm" href="/opportunities/">Opportunities</a>
                <a class="btn btn--outline btn--sm" href="/literature/">Literature</a>
                <a class="btn btn--outline btn--sm" href="/funding/">Funding</a>
              </div>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#7C3AED">
            <div class="module-card__body">
              <h3 class="module-card__title">Build</h3>
              <p class="module-card__desc">Form teams, draft proposals, launch projects. AI drafts sections, finds collaborators, screens budgets.</p>
              <div style="display:flex;gap:.35rem;flex-wrap:wrap;margin-top:var(--space-sm)">
                <a class="btn btn--outline btn--sm" href="/team/">Team</a>
                <a class="btn btn--outline btn--sm" href="/proposals/">Proposals</a>
                <a class="btn btn--outline btn--sm" href="/projects/">Projects</a>
              </div>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#0891B2">
            <div class="module-card__body">
              <h3 class="module-card__title">Do</h3>
              <p class="module-card__desc">Store data and methods with DOIs. Run AI research assistants. Automate integrity checks.</p>
              <div style="display:flex;gap:.35rem;flex-wrap:wrap;margin-top:var(--space-sm)">
                <a class="btn btn--outline btn--sm" href="/data/">Data</a>
                <a class="btn btn--outline btn--sm" href="/ai/">AI Assistants</a>
                <a class="btn btn--outline btn--sm" href="/integrity/">Integrity</a>
              </div>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#CA8A04">
            <div class="module-card__body">
              <h3 class="module-card__title">Share</h3>
              <p class="module-card__desc">Publish, review, measure impact. Open peer review; multi-category impact tracking.</p>
              <div style="display:flex;gap:.35rem;flex-wrap:wrap;margin-top:var(--space-sm)">
                <a class="btn btn--outline btn--sm" href="/publications/">Publications</a>
                <a class="btn btn--outline btn--sm" href="/review/">Peer Review</a>
                <a class="btn btn--outline btn--sm" href="/impact/">Impact</a>
              </div>
            </div>
          </article>
        </div>
      </div>
    </section>

    <section class="section section--stats">
      <div class="container">
        <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(140px,1fr))">
          <div class="stat"><p class="stat__value">{{ stats.opportunities }}</p><p class="stat__label">Opportunities</p></div>
          <div class="stat"><p class="stat__value">{{ stats.proposals }}</p><p class="stat__label">Proposals</p></div>
          <div class="stat"><p class="stat__value">{{ stats.projects }}</p><p class="stat__label">Projects</p></div>
          <div class="stat"><p class="stat__value">{{ stats.publications }}</p><p class="stat__label">Publications</p></div>
          <div class="stat"><p class="stat__value">{{ stats.datasets }}</p><p class="stat__label">Datasets</p></div>
        </div>
      </div>
    </section>

    {% if recent_pubs or recent_opps %}
    <section class="section">
      <div class="container">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-xl)" class="research-dashboard">
          <div>
            <h2 style="font-size:var(--step-2)">Recent publications</h2>
            {% if recent_pubs %}
              <ul class="reference-list">
                {% for p in recent_pubs %}
                <li class="reference-item">
                  <span class="reference-item__num">[{{ forloop.counter }}]</span>
                  <div class="reference-item__body">
                    <a href="/publications/{{ p.id }}/">{{ p.title }}</a>
                    <p class="reference-item__meta">{{ p.lead_author.display_name }}{% if p.year %} · {{ p.year }}{% endif %}{% if p.venue %} · <em>{{ p.venue }}</em>{% endif %}</p>
                  </div>
                </li>
                {% endfor %}
              </ul>
            {% else %}<p style="color:var(--text-subtle)">No publications yet.</p>{% endif %}
          </div>
          <div>
            <h2 style="font-size:var(--step-2)">Recent opportunities</h2>
            {% if recent_opps %}
              <ul class="reference-list">
                {% for o in recent_opps %}
                <li class="reference-item">
                  <span class="reference-item__num">[{{ forloop.counter }}]</span>
                  <div class="reference-item__body">
                    <a href="/opportunities/{{ o.id }}/">{{ o.title }}</a>
                    <p class="reference-item__meta">{{ o.get_kind_display }} · {{ o.created_at|timesince }} ago</p>
                  </div>
                </li>
                {% endfor %}
              </ul>
            {% else %}<p style="color:var(--text-subtle)">No opportunities yet.</p>{% endif %}
          </div>
        </div>
      </div>
    </section>
    {% endif %}
    {% endblock %}
''')

file("templates/research/opportunity_list.html", '''
    {% extends "base.html" %}
    {% block title %}Opportunities · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block: var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Opportunities</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Discover</p>
        <h1 class="section__title">Research Opportunities</h1>
        <p class="section__lead">Gaps, emerging topics, societal challenges, and interdisciplinary openings.</p>
      </div>
      <div class="research-filters">
        <a class="research-filter {% if not filter_kind %}is-active{% endif %}" href="?">All</a>
        <a class="research-filter {% if filter_kind == 'gap' %}is-active{% endif %}" href="?kind=gap">Gaps</a>
        <a class="research-filter {% if filter_kind == 'emerging_topic' %}is-active{% endif %}" href="?kind=emerging_topic">Emerging</a>
        <a class="research-filter {% if filter_kind == 'societal' %}is-active{% endif %}" href="?kind=societal">Societal</a>
        <a class="research-filter {% if filter_kind == 'conflict' %}is-active{% endif %}" href="?kind=conflict">Conflicts</a>
      </div>
      <form method="get" class="filter-bar">
        <input type="search" name="q" value="{{ filter_q }}" placeholder="Search…">
        <select name="discipline">
          <option value="">All disciplines</option>
          {% for d in disciplines %}<option value="{{ d.slug }}">{{ d.name }}</option>{% endfor %}
        </select>
        <button class="btn btn--primary btn--sm" type="submit">Filter</button>
        {% if user.is_authenticated %}<a class="btn btn--outline btn--sm" href="/opportunities/new/" style="margin-left:auto">+ New</a>{% endif %}
      </form>
      <ul class="card-list">
        {% for o in opportunities %}
        <li class="card">
          <h3 class="card__title"><a href="/opportunities/{{ o.id }}/">{{ o.title }}</a></h3>
          <p class="card__meta">
            {{ o.get_kind_display }}{% if o.discipline %} · {{ o.discipline.name }}{% endif %}
            · Confidence {{ o.confidence }}/5 · {{ o.get_state_display }}
            {% if o.is_ai_generated %}· <span class="badge badge--ai">AI · {{ o.ai_model }}</span>{% endif %}
          </p>
          {% if o.body %}<p style="font-size:.92rem;color:var(--text-muted)">{{ o.body|truncatechars:240 }}</p>{% endif %}
          {% if o.tags %}<div class="tags">{% for t in o.tags %}<span class="tag">{{ t }}</span>{% endfor %}</div>{% endif %}
        </li>
        {% empty %}
        <li class="empty-state">No opportunities yet.{% if user.is_authenticated %} <a href="/opportunities/new/">Create the first one.</a>{% endif %}</li>
        {% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/opportunity_form.html", '''
    {% extends "base.html" %}
    {% block title %}New opportunity · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/opportunities/">Opportunities</a> › New</nav>
      <h1 class="section__title">New research opportunity</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="kind">Kind</label>
          <select id="kind" name="kind">
            <option value="gap">Research Gap</option>
            <option value="emerging_topic">Emerging Topic</option>
            <option value="societal">Societal Challenge</option>
            <option value="conflict">Conflicting Findings</option>
            <option value="interdisciplinary">Interdisciplinary Opportunity</option>
          </select>
        </div>
        <div class="form-field"><label for="title">Title</label><input id="title" name="title" required maxlength="300"></div>
        <div class="form-field"><label for="body">Description</label>
          <textarea id="body" name="body" rows="8" placeholder="Markdown supported"></textarea></div>
        <div class="form-field"><label for="discipline">Discipline</label>
          <select id="discipline" name="discipline">
            <option value="">—</option>
            {% for d in disciplines %}<option value="{{ d.id }}">{{ d.name }}</option>{% endfor %}
          </select>
        </div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Create</button>
          <a class="btn btn--ghost" href="/opportunities/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/research/opportunity_detail.html", '''
    {% extends "base.html" %}
    {% load static %}
    {% block title %}{{ opportunity.title }} · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}

    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/opportunities/">Opportunities</a> › {{ opportunity.title|truncatechars:60 }}</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{{ opportunity.get_kind_display }}{% if opportunity.discipline %} · {{ opportunity.discipline.name }}{% endif %}</p>
        <h1 class="section__title">{{ opportunity.title }}</h1>
        <p class="card__meta">
          {% if opportunity.is_ai_generated %}<span class="badge badge--ai">AI · {{ opportunity.ai_model }}</span> · {% endif %}
          Confidence {{ opportunity.confidence }}/5 · {{ opportunity.get_state_display }} · {{ opportunity.views_count }} views
        </p>
      </div>

      <div class="research-two-col">
        <main>
          {% if opportunity.body %}
          <section class="wisdom-prose">
            <script type="text/plain" class="bubble__source">{{ opportunity.body }}</script>
            <div class="bubble__content"></div>
          </section>
          {% endif %}

          {% if literature %}
          <section>
            <h2>Related literature</h2>
            <ul class="reference-list">
              {% for l in literature %}
              <li class="reference-item">
                <span class="reference-item__num">[{{ forloop.counter }}]</span>
                <div class="reference-item__body">
                  <a href="/literature/{{ l.id }}/">{{ l.title }}</a>
                  <p class="reference-item__meta">{{ l.authors|join:", " }}{% if l.year %} ({{ l.year }}){% endif %}{% if l.venue %} · <em>{{ l.venue }}</em>{% endif %}</p>
                </div>
              </li>
              {% endfor %}
            </ul>
          </section>
          {% endif %}
        </main>

        <aside class="research-aside">
          <div class="aside-panel">
            <h3>AI assistance</h3>
            <p style="font-size:.85rem;color:var(--text-subtle)">Get AI help exploring this opportunity.</p>
            <label for="ai-model" class="visually-hidden">Model</label>
            <select id="ai-model">
              {% for m in models %}<option value="{{ m }}">{{ m }}</option>{% endfor %}
            </select>
            <div class="ai-actions">
              <button class="btn btn--outline btn--sm" data-ai="literature_review">Literature review</button>
              <button class="btn btn--outline btn--sm" data-ai="methods">Methods</button>
              <button class="btn btn--outline btn--sm" data-ai="summarize">Summarize</button>
            </div>
            <div id="ai-output" class="ai-output" aria-live="polite"></div>
          </div>
        </aside>
      </div>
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

      const aiOutput = document.getElementById("ai-output");
      const aiModel = document.getElementById("ai-model");
      let socket = null, currentBuf = "", currentTarget = null;

      function connect() {
        const proto = location.protocol === "https:" ? "wss" : "ws";
        socket = new WebSocket(`${proto}://${location.host}/ws/research/`);
        socket.addEventListener("message", (ev) => {
          const m = JSON.parse(ev.data);
          if (m.type === "start") {
            currentBuf = "";
            aiOutput.innerHTML = '<div class="ai-output__head">'
              + '<span class="badge">' + m.assist + '</span> '
              + '<span class="badge">' + m.model + '</span></div>'
              + '<div class="ai-output__body bubble__content"><em>…</em></div>';
            currentTarget = aiOutput.querySelector(".ai-output__body");
          } else if (m.type === "chunk") {
            currentBuf += m.delta;
            if (window.TOMarkdown) TOMarkdown.render(currentTarget, currentBuf, { highlight: false });
            else currentTarget.textContent = currentBuf;
          } else if (m.type === "end") {
            if (window.TOMarkdown) TOMarkdown.render(currentTarget, currentBuf, { highlight: true, copyButtons: true });
            currentTarget = null;
          } else if (m.type === "error") {
            aiOutput.innerHTML = '<div class="alert alert--error">' + m.message + '</div>';
          }
        });
        socket.addEventListener("close", () => setTimeout(connect, 2000));
      }
      connect();

      document.querySelectorAll("[data-ai]").forEach((btn) => {
        btn.addEventListener("click", () => {
          if (!socket || socket.readyState !== WebSocket.OPEN) { alert("Not connected"); return; }
          aiOutput.innerHTML = '<em>Asking AI…</em>';
          socket.send(JSON.stringify({
            action: "ai_assist",
            assist: btn.dataset.ai,
            model: aiModel.value,
            target_type: "opportunity",
            target_id: "{{ opportunity.id }}",
          }));
        });
      });
    })();
    </script>
    {% endblock %}
''')

file("templates/research/literature_list.html", '''
    {% extends "base.html" %}
    {% block title %}Literature · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Literature</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Discover</p>
        <h1 class="section__title">Literature Intelligence</h1>
        <p class="section__lead">Papers, reviews, evidence maps, and preprints — searchable, with AI-assisted synthesis.</p>
      </div>
      <div class="research-filters">
        <a class="research-filter {% if not filter_kind %}is-active{% endif %}" href="?">All</a>
        <a class="research-filter {% if filter_kind == 'paper' %}is-active{% endif %}" href="?kind=paper">Papers</a>
        <a class="research-filter {% if filter_kind == 'review' %}is-active{% endif %}" href="?kind=review">Reviews</a>
        <a class="research-filter {% if filter_kind == 'evidence_map' %}is-active{% endif %}" href="?kind=evidence_map">Evidence maps</a>
        <a class="research-filter {% if filter_kind == 'preprint' %}is-active{% endif %}" href="?kind=preprint">Preprints</a>
      </div>
      <form method="get" class="filter-bar">
        <input type="search" name="q" value="{{ filter_q }}" placeholder="Search…" style="flex:1">
        <button class="btn btn--primary btn--sm" type="submit">Search</button>
        {% if user.is_authenticated %}<a class="btn btn--outline btn--sm" href="/literature/new/" style="margin-left:auto">+ Add</a>{% endif %}
      </form>
      <ul class="reference-list">
        {% for l in literature %}
        <li class="reference-item">
          <span class="reference-item__num">[{{ forloop.counter }}]</span>
          <div class="reference-item__body">
            <a href="/literature/{{ l.id }}/">{{ l.title }}</a>
            <p class="reference-item__meta">
              {{ l.get_kind_display }} · {{ l.authors|join:", "|truncatechars:80 }}{% if l.year %} ({{ l.year }}){% endif %}{% if l.venue %} · <em>{{ l.venue }}</em>{% endif %}
              {% if l.is_ai_generated %}· <span class="badge badge--ai">AI</span>{% endif %}
            </p>
            {% if l.abstract %}<p style="font-size:.9rem;color:var(--text-muted)">{{ l.abstract|truncatechars:240 }}</p>{% endif %}
          </div>
        </li>
        {% empty %}
        <li class="empty-state">No literature yet.{% if user.is_authenticated %} <a href="/literature/new/">Add the first entry.</a>{% endif %}</li>
        {% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/literature_form.html", '''
    {% extends "base.html" %}
    {% block title %}Add literature · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/literature/">Literature</a> › Add</nav>
      <h1 class="section__title">Add literature item</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="kind">Kind</label>
          <select id="kind" name="kind">
            <option value="paper">Paper</option>
            <option value="review">Review</option>
            <option value="evidence_map">Evidence Map</option>
            <option value="preprint">Preprint</option>
          </select></div>
        <div class="form-field"><label for="title">Title</label><input id="title" name="title" required maxlength="400"></div>
        <div class="form-field"><label for="abstract">Abstract</label><textarea id="abstract" name="abstract" rows="5"></textarea></div>
        <div class="form-field"><label for="authors">Authors (comma separated)</label><input id="authors" name="authors"></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label for="year">Year</label><input id="year" name="year" type="number"></div>
          <div class="form-field"><label for="venue">Venue</label><input id="venue" name="venue"></div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label for="doi">DOI</label><input id="doi" name="doi"></div>
          <div class="form-field"><label for="url">URL</label><input id="url" name="url" type="url"></div>
        </div>
        <div class="form-field"><label for="tags">Tags</label><input id="tags" name="tags"></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Add</button>
          <a class="btn btn--ghost" href="/literature/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/research/literature_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ item.title }} · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:860px">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/literature/">Literature</a> › {{ item.title|truncatechars:60 }}</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{{ item.get_kind_display }}{% if item.year %} · {{ item.year }}{% endif %}</p>
        <h1 class="section__title">{{ item.title }}</h1>
        <p class="card__meta">
          {{ item.authors|join:", " }}{% if item.venue %} · <em>{{ item.venue }}</em>{% endif %}
          {% if item.doi %} · DOI <code>{{ item.doi }}</code>{% endif %}
        </p>
      </div>
      {% if item.abstract %}
      <section class="wisdom-prose">
        <h2>Abstract</h2>
        <script type="text/plain" class="bubble__source">{{ item.abstract }}</script>
        <div class="bubble__content"></div>
      </section>
      {% endif %}
      {% if item.url %}<p><a class="btn btn--outline btn--sm" href="{{ item.url }}" target="_blank" rel="noopener">View source ↗</a></p>{% endif %}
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

file("templates/research/funding_list.html", '''
    {% extends "base.html" %}
    {% block title %}Funding · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Funding</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Discover</p>
        <h1 class="section__title">Funding Opportunities</h1>
        <p class="section__lead">Calls for proposals from funders across sectors.</p>
      </div>
      <ul class="card-list">
        {% for c in calls %}
        <li class="card">
          <h3 class="card__title"><a href="/funding/{{ c.id }}/">{{ c.title }}</a></h3>
          <p class="card__meta">
            {{ c.institution.name }}
            {% if c.amount_max %} · up to {{ c.amount_max }} {{ c.currency }}{% endif %}
            {% if c.deadline %} · Deadline {{ c.deadline|date:"Y-m-d" }}{% endif %}
            · <span class="badge">{{ c.get_state_display }}</span>
          </p>
          {% if c.description %}<p style="font-size:.92rem;color:var(--text-muted)">{{ c.description|truncatechars:200 }}</p>{% endif %}
        </li>
        {% empty %}<li class="empty-state">No funding calls yet.</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/funding_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ call.title }} · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:860px">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/funding/">Funding</a> › {{ call.title|truncatechars:60 }}</nav>
      <h1 class="section__title">{{ call.title }}</h1>
      <p class="card__meta">
        {{ call.institution.name }}
        {% if call.amount_max %} · up to {{ call.amount_max }} {{ call.currency }}{% endif %}
        {% if call.deadline %} · Deadline {{ call.deadline|date:"Y-m-d" }}{% endif %}
        · <span class="badge">{{ call.get_state_display }}</span>
      </p>
      {% if call.description %}
      <section class="wisdom-prose">
        <script type="text/plain" class="bubble__source">{{ call.description }}</script>
        <div class="bubble__content"></div>
      </section>
      {% endif %}
      {% if call.strategic_priorities %}
      <section style="margin-top:var(--space-lg)">
        <h2>Strategic priorities</h2>
        <p>{{ call.strategic_priorities|linebreaksbr }}</p>
      </section>
      {% endif %}
      {% if proposals %}
      <section style="margin-top:var(--space-lg)">
        <h2>Related proposals</h2>
        <ul class="reference-list">
          {% for p in proposals %}
          <li class="reference-item">
            <span class="reference-item__num">[{{ forloop.counter }}]</span>
            <div class="reference-item__body">
              <a href="/proposals/{{ p.id }}/">{{ p.title }}</a>
              <p class="reference-item__meta">{{ p.get_state_display }}</p>
            </div>
          </li>
          {% endfor %}
        </ul>
      </section>
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/research/team_list.html", '''
    {% extends "base.html" %}
    {% block title %}Team · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Team</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Build</p>
        <h1 class="section__title">Research Team Formation</h1>
        <p class="section__lead">Researcher profiles with expertise, methods, and openness to collaboration.</p>
      </div>
      <form method="get" class="filter-bar">
        <input type="search" name="q" value="{{ filter_q }}" placeholder="Search by name or headline…" style="flex:1">
        <select name="discipline">
          <option value="">All disciplines</option>
          {% for d in disciplines %}<option value="{{ d.slug }}" {% if filter_discipline == d.slug %}selected{% endif %}>{{ d.name }}</option>{% endfor %}
        </select>
        <button class="btn btn--primary btn--sm" type="submit">Filter</button>
        {% if user.is_authenticated %}<a class="btn btn--outline btn--sm" href="/team/profile/edit/" style="margin-left:auto">Edit my profile</a>{% endif %}
      </form>
      <div class="researcher-grid">
        {% for r in researchers %}
        <article class="researcher-card">
          <h3 class="card__title"><a href="/team/{{ r.user.username }}/">{{ r.user.display_name }}</a></h3>
          <p class="card__meta">
            {% if r.affiliation %}{{ r.affiliation.name }}{% endif %}
            {% if r.is_accepting_collaborators %} · <span class="badge badge--accepted">Open to collaboration</span>{% endif %}
          </p>
          {% if r.headline %}<p style="font-size:.92rem;color:var(--text-muted)">{{ r.headline }}</p>{% endif %}
          {% if r.expertise %}<div class="tags">{% for e in r.expertise|slice:":4" %}<span class="tag">{{ e }}</span>{% endfor %}</div>{% endif %}
        </article>
        {% empty %}
        <div class="empty-state" style="grid-column:1/-1">No public researcher profiles yet.</div>
        {% endfor %}
      </div>
    </div>
    {% endblock %}
''')

file("templates/research/researcher_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ profile_user.display_name }} · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/team/">Team</a> › {{ profile_user.display_name }}</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{% if profile.affiliation %}{{ profile.affiliation.name }}{% else %}Researcher{% endif %}</p>
        <h1 class="section__title">{{ profile_user.display_name }}</h1>
        {% if profile.headline %}<p class="section__lead">{{ profile.headline }}</p>{% endif %}
      </div>

      <div class="research-two-col">
        <main>
          {% if profile.expertise %}
          <section>
            <h2>Expertise</h2>
            <div class="tags">{% for e in profile.expertise %}<span class="tag">{{ e }}</span>{% endfor %}</div>
          </section>
          {% endif %}
          {% if profile.methods %}
          <section>
            <h2>Methods</h2>
            <div class="tags">{% for m in profile.methods %}<span class="tag">{{ m }}</span>{% endfor %}</div>
          </section>
          {% endif %}
          {% if profile.research_interests %}
          <section>
            <h2>Research interests</h2>
            <div class="tags">{% for i in profile.research_interests %}<span class="tag">{{ i }}</span>{% endfor %}</div>
          </section>
          {% endif %}

          {% if publications %}
          <section>
            <h2>Publications</h2>
            <ul class="reference-list">
              {% for p in publications %}
              <li class="reference-item">
                <span class="reference-item__num">[{{ forloop.counter }}]</span>
                <div class="reference-item__body">
                  <a href="/publications/{{ p.id }}/">{{ p.title }}</a>
                  <p class="reference-item__meta">{{ p.get_kind_display }}{% if p.year %} · {{ p.year }}{% endif %}{% if p.venue %} · <em>{{ p.venue }}</em>{% endif %}</p>
                </div>
              </li>
              {% endfor %}
            </ul>
          </section>
          {% endif %}

          {% if projects %}
          <section>
            <h2>Projects</h2>
            <ul class="reference-list">
              {% for p in projects %}
              <li class="reference-item">
                <span class="reference-item__num">[{{ forloop.counter }}]</span>
                <div class="reference-item__body">
                  <a href="/projects/{{ p.id }}/">{{ p.title }}</a>
                  <p class="reference-item__meta">{{ p.get_state_display }}{% if p.start_date %} · Started {{ p.start_date|date:"Y-m-d" }}{% endif %}</p>
                </div>
              </li>
              {% endfor %}
            </ul>
          </section>
          {% endif %}
        </main>
        <aside class="research-aside">
          <div class="aside-panel">
            <h3>Links</h3>
            {% if profile.orcid %}<p><a href="https://orcid.org/{{ profile.orcid }}" target="_blank" rel="noopener">ORCID ↗</a></p>{% endif %}
            {% if profile.homepage_url %}<p><a href="{{ profile.homepage_url }}" target="_blank" rel="noopener">Homepage ↗</a></p>{% endif %}
            {% if profile.google_scholar_url %}<p><a href="{{ profile.google_scholar_url }}" target="_blank" rel="noopener">Google Scholar ↗</a></p>{% endif %}
          </div>
        </aside>
      </div>
    </div>
    {% endblock %}
''')

file("templates/research/profile_form.html", '''
    {% extends "base.html" %}
    {% block title %}Edit profile · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Edit your research profile</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="headline">Headline</label>
          <input id="headline" name="headline" value="{{ profile.headline }}" placeholder="One-line summary of your research focus"></div>
        <div class="form-field"><label for="affiliation">Affiliation</label>
          <select id="affiliation" name="affiliation">
            <option value="">—</option>
            {% for inst in institutions %}<option value="{{ inst.id }}" {% if profile.affiliation_id == inst.id %}selected{% endif %}>{{ inst.name }}</option>{% endfor %}
          </select></div>
        <div class="form-field"><label for="expertise">Expertise (comma-separated)</label>
          <input id="expertise" name="expertise" value="{{ profile.expertise|join:', ' }}"></div>
        <div class="form-field"><label for="methods">Methods (comma-separated)</label>
          <input id="methods" name="methods" value="{{ profile.methods|join:', ' }}"></div>
        <div class="form-field"><label for="interests">Research interests (comma-separated)</label>
          <input id="interests" name="interests" value="{{ profile.research_interests|join:', ' }}"></div>
        <div class="form-field"><label for="orcid">ORCID</label><input id="orcid" name="orcid" value="{{ profile.orcid }}"></div>
        <div class="form-field"><label for="homepage_url">Homepage URL</label><input id="homepage_url" name="homepage_url" type="url" value="{{ profile.homepage_url }}"></div>
        <div class="form-field"><label for="google_scholar_url">Google Scholar URL</label><input id="google_scholar_url" name="google_scholar_url" type="url" value="{{ profile.google_scholar_url }}"></div>
        <div class="form-field" style="flex-direction:row;align-items:center;gap:.5rem">
          <input type="checkbox" id="is_accepting_collaborators" name="is_accepting_collaborators" {% if profile.is_accepting_collaborators %}checked{% endif %} style="width:auto">
          <label for="is_accepting_collaborators" style="margin:0">Open to collaboration</label>
        </div>
        <div class="form-field" style="flex-direction:row;align-items:center;gap:.5rem">
          <input type="checkbox" id="is_public" name="is_public" {% if profile.is_public %}checked{% endif %} style="width:auto">
          <label for="is_public" style="margin:0">Public profile</label>
        </div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save</button>
          <a class="btn btn--ghost" href="/team/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/research/proposal_list.html", '''
    {% extends "base.html" %}
    {% block title %}Proposals · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Proposals</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Build</p>
        <h1 class="section__title">Grant Proposals</h1>
        <p class="section__lead">Draft, collaborate, submit — with AI-assisted literature review, methods, and budget justification.</p>
      </div>
      <div class="research-filters">
        <a class="research-filter {% if not filter_state %}is-active{% endif %}" href="?">All</a>
        <a class="research-filter {% if filter_state == 'draft' %}is-active{% endif %}" href="?state=draft">Drafts</a>
        <a class="research-filter {% if filter_state == 'submitted' %}is-active{% endif %}" href="?state=submitted">Submitted</a>
        <a class="research-filter {% if filter_state == 'under_review' %}is-active{% endif %}" href="?state=under_review">Under Review</a>
        <a class="research-filter {% if filter_state == 'awarded' %}is-active{% endif %}" href="?state=awarded">Awarded</a>
      </div>
      <form method="get" class="filter-bar">
        <input type="search" name="q" value="{{ filter_q }}" placeholder="Search…" style="flex:1">
        <button class="btn btn--primary btn--sm" type="submit">Search</button>
        {% if user.is_authenticated %}<a class="btn btn--outline btn--sm" href="/proposals/new/" style="margin-left:auto">+ New proposal</a>{% endif %}
      </form>
      <ul class="card-list">
        {% for p in proposals %}
        <li class="card">
          <h3 class="card__title"><a href="/proposals/{{ p.id }}/">{{ p.title }}</a></h3>
          <p class="card__meta">
            {{ p.lead_researcher.display_name }}{% if p.institution %} · {{ p.institution.name }}{% endif %}
            · <span class="badge">{{ p.get_state_display }}</span>
            {% if p.is_ai_assisted %}· <span class="badge badge--ai">AI assisted</span>{% endif %}
          </p>
          {% if p.abstract %}<p style="font-size:.92rem;color:var(--text-muted)">{{ p.abstract|truncatechars:240 }}</p>{% endif %}
        </li>
        {% empty %}<li class="empty-state">No proposals yet.{% if user.is_authenticated %} <a href="/proposals/new/">Start the first one.</a>{% endif %}</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/proposal_form.html", '''
    {% extends "base.html" %}
    {% block title %}New proposal · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:900px">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/proposals/">Proposals</a> › New</nav>
      <h1 class="section__title">New grant proposal</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="title">Title</label><input id="title" name="title" required maxlength="300"></div>
        <div class="form-field"><label for="abstract">Abstract</label><textarea id="abstract" name="abstract" rows="5"></textarea></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label for="institution">Institution</label>
            <select id="institution" name="institution">
              <option value="">—</option>
              {% for inst in institutions %}<option value="{{ inst.id }}">{{ inst.name }}</option>{% endfor %}
            </select></div>
          <div class="form-field"><label for="funding_call">Funding call</label>
            <select id="funding_call" name="funding_call">
              <option value="">—</option>
              {% for c in funding_calls %}<option value="{{ c.id }}">{{ c.title }}</option>{% endfor %}
            </select></div>
        </div>
        <div class="form-field"><label for="body">Full narrative (Markdown)</label>
          <textarea id="body" name="body" rows="12"></textarea></div>
        <div class="form-field"><label for="edi_plan">EDI plan</label>
          <textarea id="edi_plan" name="edi_plan" rows="4" placeholder="Equity, diversity, and inclusion considerations"></textarea></div>
        <div class="form-field"><label for="km_plan">Knowledge mobilization plan</label>
          <textarea id="km_plan" name="km_plan" rows="4"></textarea></div>
        <div class="form-field"><label for="risk_plan">Risk management plan</label>
          <textarea id="risk_plan" name="risk_plan" rows="4"></textarea></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Create draft</button>
          <a class="btn btn--ghost" href="/proposals/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/research/proposal_detail.html", '''
    {% extends "base.html" %}
    {% load static %}
    {% block title %}{{ proposal.title }} · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/proposals/">Proposals</a> › {{ proposal.title|truncatechars:60 }}</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{{ proposal.get_state_display }}</p>
        <h1 class="section__title">{{ proposal.title }}</h1>
        <p class="card__meta">
          {{ proposal.lead_researcher.display_name }}{% if proposal.institution %} · {{ proposal.institution.name }}{% endif %}
          {% if proposal.is_ai_assisted %}· <span class="badge badge--ai">AI assisted</span>{% endif %}
          · v{{ proposal.version }}
        </p>
      </div>

      <div class="research-two-col">
        <main>
          {% if proposal.abstract %}
          <section class="wisdom-prose">
            <h2>Abstract</h2>
            <script type="text/plain" class="bubble__source">{{ proposal.abstract }}</script>
            <div class="bubble__content"></div>
          </section>
          {% endif %}
          {% if proposal.body %}
          <section class="wisdom-prose">
            <h2>Narrative</h2>
            <script type="text/plain" class="bubble__source">{{ proposal.body }}</script>
            <div class="bubble__content"></div>
          </section>
          {% endif %}
          {% if proposal.edi_plan %}
          <section><h2>EDI plan</h2><p>{{ proposal.edi_plan|linebreaksbr }}</p></section>
          {% endif %}
          {% if proposal.km_plan %}
          <section><h2>Knowledge mobilization</h2><p>{{ proposal.km_plan|linebreaksbr }}</p></section>
          {% endif %}
          {% if proposal.risk_plan %}
          <section><h2>Risk management</h2><p>{{ proposal.risk_plan|linebreaksbr }}</p></section>
          {% endif %}
        </main>

        <aside class="research-aside">
          <div class="aside-panel">
            <h3>AI drafting help</h3>
            <p style="font-size:.85rem;color:var(--text-subtle)">Stream AI suggestions for this proposal.</p>
            <select id="ai-model">
              {% for m in models %}<option value="{{ m }}">{{ m }}</option>{% endfor %}
            </select>
            <div class="ai-actions">
              <button class="btn btn--outline btn--sm" data-ai="grant_draft">Draft section</button>
              <button class="btn btn--outline btn--sm" data-ai="methods">Methods advice</button>
              <button class="btn btn--outline btn--sm" data-ai="literature_review">Literature review</button>
              <button class="btn btn--outline btn--sm" data-ai="integrity_check">Integrity check</button>
              <button class="btn btn--outline btn--sm" data-ai="review_assist">Mock review</button>
            </div>
            <div id="ai-output" class="ai-output" aria-live="polite"></div>
          </div>
        </aside>
      </div>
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

      const aiOutput = document.getElementById("ai-output");
      const aiModel = document.getElementById("ai-model");
      let socket = null, currentBuf = "", currentTarget = null;
      function connect() {
        const proto = location.protocol === "https:" ? "wss" : "ws";
        socket = new WebSocket(`${proto}://${location.host}/ws/research/`);
        socket.addEventListener("message", (ev) => {
          const m = JSON.parse(ev.data);
          if (m.type === "start") {
            currentBuf = "";
            aiOutput.innerHTML = '<div class="ai-output__head"><span class="badge">' + m.assist + '</span> <span class="badge">' + m.model + '</span></div><div class="ai-output__body bubble__content"><em>…</em></div>';
            currentTarget = aiOutput.querySelector(".ai-output__body");
          } else if (m.type === "chunk") {
            currentBuf += m.delta;
            if (window.TOMarkdown) TOMarkdown.render(currentTarget, currentBuf, { highlight: false });
            else currentTarget.textContent = currentBuf;
          } else if (m.type === "end") {
            if (window.TOMarkdown) TOMarkdown.render(currentTarget, currentBuf, { highlight: true, copyButtons: true });
            currentTarget = null;
          } else if (m.type === "error") {
            aiOutput.innerHTML = '<div class="alert alert--error">' + m.message + '</div>';
          }
        });
        socket.addEventListener("close", () => setTimeout(connect, 2000));
      }
      connect();
      document.querySelectorAll("[data-ai]").forEach((btn) => {
        btn.addEventListener("click", () => {
          if (!socket || socket.readyState !== WebSocket.OPEN) { alert("Not connected"); return; }
          aiOutput.innerHTML = '<em>Asking AI…</em>';
          socket.send(JSON.stringify({
            action: "ai_assist", assist: btn.dataset.ai, model: aiModel.value,
            target_type: "proposal", target_id: "{{ proposal.id }}",
          }));
        });
      });
    })();
    </script>
    {% endblock %}
''')

file("templates/research/project_list.html", '''
    {% extends "base.html" %}
    {% block title %}Projects · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Projects</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Build</p>
        <h1 class="section__title">Research Projects</h1>
        <p class="section__lead">Funded projects, milestones, deliverables.</p>
      </div>
      <ul class="card-list">
        {% for p in projects %}
        <li class="card">
          <h3 class="card__title"><a href="/projects/{{ p.id }}/">{{ p.title }}</a></h3>
          <p class="card__meta">
            {{ p.lead_researcher.display_name }}
            {% if p.institution %} · {{ p.institution.name }}{% endif %}
            · <span class="badge">{{ p.get_state_display }}</span>
            {% if p.start_date %} · {{ p.start_date|date:"Y-m" }}{% endif %}
          </p>
          {% if p.abstract %}<p style="font-size:.92rem;color:var(--text-muted)">{{ p.abstract|truncatechars:240 }}</p>{% endif %}
        </li>
        {% empty %}<li class="empty-state">No projects yet.{% if user.is_authenticated %} <a href="/projects/new/">Create one.</a>{% endif %}</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/project_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ project.title }} · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/projects/">Projects</a> › {{ project.title|truncatechars:60 }}</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{{ project.get_state_display }}</p>
        <h1 class="section__title">{{ project.title }}</h1>
        <p class="card__meta">
          {{ project.lead_researcher.display_name }}
          {% if project.institution %} · {{ project.institution.name }}{% endif %}
          {% if project.funded_by %} · Funded by {{ project.funded_by.name }}{% endif %}
        </p>
      </div>

      {% if project.abstract %}
      <section class="wisdom-prose">
        <script type="text/plain" class="bubble__source">{{ project.abstract }}</script>
        <div class="bubble__content"></div>
      </section>
      {% endif %}

      {% if milestones %}
      <section style="margin-top:var(--space-lg)">
        <h2>Milestones</h2>
        <ul class="milestone-list">
          {% for m in milestones %}
          <li class="milestone milestone--{{ m.status }}">
            <strong>{{ m.title }}</strong>
            <span class="milestone__meta">{{ m.get_status_display }}{% if m.due_date %} · {{ m.due_date|date:"Y-m-d" }}{% endif %}</span>
          </li>
          {% endfor %}
        </ul>
      </section>
      {% endif %}

      {% if deliverables %}
      <section style="margin-top:var(--space-lg)">
        <h2>Deliverables</h2>
        <ul class="reference-list">
          {% for d in deliverables %}
          <li class="reference-item">
            <span class="reference-item__num">[{{ forloop.counter }}]</span>
            <div class="reference-item__body">
              <strong>{{ d.title }}</strong>
              <p class="reference-item__meta">{{ d.get_kind_display }}{% if d.due_date %} · Due {{ d.due_date|date:"Y-m-d" }}{% endif %} · {% if d.delivered %}Delivered{% else %}Pending{% endif %}</p>
            </div>
          </li>
          {% endfor %}
        </ul>
      </section>
      {% endif %}

      {% if publications %}
      <section style="margin-top:var(--space-lg)">
        <h2>Publications</h2>
        <ul class="reference-list">
          {% for p in publications %}
          <li class="reference-item">
            <span class="reference-item__num">[{{ forloop.counter }}]</span>
            <div class="reference-item__body">
              <a href="/publications/{{ p.id }}/">{{ p.title }}</a>
              <p class="reference-item__meta">{{ p.get_kind_display }}{% if p.year %} · {{ p.year }}{% endif %}</p>
            </div>
          </li>
          {% endfor %}
        </ul>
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

file("templates/research/project_form.html", '''
    {% extends "base.html" %}
    {% block title %}New project · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">New research project</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="title">Title</label><input id="title" name="title" required maxlength="300"></div>
        <div class="form-field"><label for="abstract">Abstract</label><textarea id="abstract" name="abstract" rows="5"></textarea></div>
        <div class="form-field"><label for="institution">Institution</label>
          <select id="institution" name="institution">
            <option value="">—</option>
            {% for inst in institutions %}<option value="{{ inst.id }}">{{ inst.name }}</option>{% endfor %}
          </select></div>
        <div class="form-field"><label for="proposal">Linked proposal</label>
          <select id="proposal" name="proposal">
            <option value="">—</option>
            {% for p in proposals %}<option value="{{ p.id }}">{{ p.title }}</option>{% endfor %}
          </select></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label for="start_date">Start date</label><input id="start_date" name="start_date" type="date"></div>
          <div class="form-field"><label for="end_date">End date</label><input id="end_date" name="end_date" type="date"></div>
        </div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Create project</button>
          <a class="btn btn--ghost" href="/projects/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/research/dataset_list.html", '''
    {% extends "base.html" %}
    {% block title %}Data · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Data</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Do</p>
        <h1 class="section__title">Data &amp; Methods Repository</h1>
        <p class="section__lead">Datasets, instruments, protocols, models, software — versioned, DOI-ready.</p>
      </div>
      <div class="research-filters">
        <a class="research-filter {% if not filter_kind %}is-active{% endif %}" href="?">All</a>
        <a class="research-filter {% if filter_kind == 'dataset' %}is-active{% endif %}" href="?kind=dataset">Datasets</a>
        <a class="research-filter {% if filter_kind == 'protocol' %}is-active{% endif %}" href="?kind=protocol">Protocols</a>
        <a class="research-filter {% if filter_kind == 'software' %}is-active{% endif %}" href="?kind=software">Software</a>
        <a class="research-filter {% if filter_kind == 'model' %}is-active{% endif %}" href="?kind=model">Models</a>
      </div>
      <form method="get" class="filter-bar">
        <select name="access">
          <option value="">All access levels</option>
          <option value="public" {% if filter_access == 'public' %}selected{% endif %}>Public</option>
          <option value="institutional" {% if filter_access == 'institutional' %}selected{% endif %}>Institutional</option>
          <option value="restricted" {% if filter_access == 'restricted' %}selected{% endif %}>Restricted</option>
        </select>
        <button class="btn btn--primary btn--sm" type="submit">Filter</button>
        {% if user.is_authenticated %}<a class="btn btn--outline btn--sm" href="/data/new/" style="margin-left:auto">+ Publish dataset</a>{% endif %}
      </form>
      <ul class="card-list">
        {% for d in datasets %}
        <li class="card">
          <h3 class="card__title"><a href="/data/{{ d.id }}/">{{ d.title }}</a></h3>
          <p class="card__meta">
            {{ d.get_kind_display }} · {{ d.owner.display_name }} · v{{ d.version }}
            · <span class="badge">{{ d.get_access_level_display }}</span>
            {% if d.doi %} · DOI <code>{{ d.doi }}</code>{% endif %}
          </p>
          {% if d.description %}<p style="font-size:.92rem;color:var(--text-muted)">{{ d.description|truncatechars:240 }}</p>{% endif %}
        </li>
        {% empty %}<li class="empty-state">No datasets yet.{% if user.is_authenticated %} <a href="/data/new/">Publish the first one.</a>{% endif %}</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/dataset_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ dataset.title }} · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:860px">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/data/">Data</a> › {{ dataset.title|truncatechars:60 }}</nav>
      <h1 class="section__title">{{ dataset.title }}</h1>
      <p class="card__meta">
        {{ dataset.get_kind_display }} · {{ dataset.owner.display_name }} · v{{ dataset.version }}
        · <span class="badge">{{ dataset.get_access_level_display }}</span>
        {% if dataset.doi %} · DOI <code>{{ dataset.doi }}</code>{% endif %}
      </p>
      {% if dataset.description %}
      <section class="wisdom-prose">
        <script type="text/plain" class="bubble__source">{{ dataset.description }}</script>
        <div class="bubble__content"></div>
      </section>
      {% endif %}
      {% if dataset.tags %}<div class="tags">{% for t in dataset.tags %}<span class="tag">{{ t }}</span>{% endfor %}</div>{% endif %}
      {% if dataset.url %}<p style="margin-top:var(--space-lg)"><a class="btn btn--outline btn--sm" href="{{ dataset.url }}" target="_blank" rel="noopener">Open dataset ↗</a></p>{% endif %}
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

file("templates/research/dataset_form.html", '''
    {% extends "base.html" %}
    {% block title %}Publish dataset · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">Publish dataset / method</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="kind">Kind</label>
          <select id="kind" name="kind">
            <option value="dataset">Dataset</option>
            <option value="instrument">Instrument</option>
            <option value="survey">Survey</option>
            <option value="protocol">Protocol</option>
            <option value="model">Model</option>
            <option value="software">Software</option>
            <option value="workflow">Workflow</option>
          </select></div>
        <div class="form-field"><label for="title">Title</label><input id="title" name="title" required maxlength="300"></div>
        <div class="form-field"><label for="description">Description</label><textarea id="description" name="description" rows="5"></textarea></div>
        <div class="form-field"><label for="institution">Institution</label>
          <select id="institution" name="institution">
            <option value="">—</option>
            {% for inst in institutions %}<option value="{{ inst.id }}">{{ inst.name }}</option>{% endfor %}
          </select></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label for="doi">DOI</label><input id="doi" name="doi"></div>
          <div class="form-field"><label for="url">URL</label><input id="url" name="url" type="url"></div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label for="version">Version</label><input id="version" name="version" value="1.0"></div>
          <div class="form-field"><label for="licence">Licence</label><input id="licence" name="licence" placeholder="e.g. CC-BY-4.0"></div>
        </div>
        <div class="form-field"><label for="access_level">Access level</label>
          <select id="access_level" name="access_level">
            <option value="public">Public</option>
            <option value="institutional">Institutional</option>
            <option value="restricted">Restricted</option>
          </select></div>
        <div class="form-field"><label for="tags">Tags (comma separated)</label><input id="tags" name="tags"></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Publish</button>
          <a class="btn btn--ghost" href="/data/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/research/ai_workbench.html", '''
    {% extends "base.html" %}
    {% block title %}AI Assistants · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:900px">
      <nav class="breadcrumb"><a href="/">Research</a> › AI Assistants</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Do</p>
        <h1 class="section__title">AI Research Assistants</h1>
        <p class="section__lead">Free-form research workbench. For target-specific assistance, use the AI panel on any proposal, publication, or opportunity page.</p>
      </div>

      <div class="ai-panel">
        <div class="ai-panel__controls">
          <div>
            <label for="ai-action">Action</label>
            <select id="ai-action">
              <option value="literature_review">Literature review</option>
              <option value="methods">Methods advisor</option>
              <option value="grant_draft">Grant drafting</option>
              <option value="integrity_check">Integrity check</option>
              <option value="review_assist">Peer review assist</option>
              <option value="summarize">Summarize</option>
              <option value="compare">Compare</option>
              <option value="translate">Plain-language translation</option>
            </select>
          </div>
          <div>
            <label for="ai-model">Model</label>
            <select id="ai-model">{% for m in models %}<option value="{{ m }}">{{ m }}</option>{% endfor %}</select>
          </div>
        </div>
        <div class="form-field" style="margin-top:var(--space-md)">
          <label for="ai-prompt">Input (optional — you can paste a research question or an abstract here)</label>
          <textarea id="ai-prompt" rows="5" placeholder="e.g. What methods are most appropriate for longitudinal cohort studies of adolescent mental health?"></textarea>
        </div>
        <div class="form-actions" style="margin-top:var(--space-md)">
          <button class="btn btn--primary" id="ai-run">Run AI assistant</button>
        </div>
      </div>

      <div id="ai-output" class="ai-output" aria-live="polite" style="margin-top:var(--space-lg)"></div>
    </div>
    {% endblock %}

    {% block extra_js %}
    <script>
    (function(){
      const aiOutput = document.getElementById("ai-output");
      const aiAction = document.getElementById("ai-action");
      const aiModel = document.getElementById("ai-model");
      const aiPrompt = document.getElementById("ai-prompt");
      const runBtn = document.getElementById("ai-run");
      let socket = null, currentBuf = "", currentTarget = null;

      function connect() {
        const proto = location.protocol === "https:" ? "wss" : "ws";
        socket = new WebSocket(`${proto}://${location.host}/ws/research/`);
        socket.addEventListener("message", (ev) => {
          const m = JSON.parse(ev.data);
          if (m.type === "start") {
            currentBuf = "";
            aiOutput.innerHTML = '<div class="ai-output__head"><span class="badge">' + m.assist + '</span> <span class="badge">' + m.model + '</span></div><div class="ai-output__body bubble__content"><em>…</em></div>';
            currentTarget = aiOutput.querySelector(".ai-output__body");
          } else if (m.type === "chunk") {
            currentBuf += m.delta;
            if (window.TOMarkdown) TOMarkdown.render(currentTarget, currentBuf, { highlight: false });
            else currentTarget.textContent = currentBuf;
          } else if (m.type === "end") {
            if (window.TOMarkdown) TOMarkdown.render(currentTarget, currentBuf, { highlight: true, copyButtons: true });
            currentTarget = null;
          } else if (m.type === "error") {
            aiOutput.innerHTML = '<div class="alert alert--error">' + m.message + '</div>';
          }
        });
        socket.addEventListener("close", () => setTimeout(connect, 2000));
      }
      connect();

      runBtn.addEventListener("click", () => {
        if (!socket || socket.readyState !== WebSocket.OPEN) { alert("Not connected"); return; }
        aiOutput.innerHTML = '<em>Asking AI…</em>';
        socket.send(JSON.stringify({
          action: "ai_assist",
          assist: aiAction.value,
          model: aiModel.value,
          extra: aiPrompt.value,
        }));
      });
    })();
    </script>
    {% endblock %}
''')

file("templates/research/integrity_list.html", '''
    {% extends "base.html" %}
    {% block title %}Integrity · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Integrity</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Do</p>
        <h1 class="section__title">Research Integrity</h1>
        <p class="section__lead">Automated checks for statistical consistency, missing citations, reproducibility indicators.</p>
      </div>
      {% if user.is_authenticated %}
      <p><a class="btn btn--primary btn--sm" href="/integrity/new/">+ New integrity check</a></p>
      {% endif %}
      <ul class="card-list">
        {% for c in checks %}
        <li class="card">
          <h3 class="card__title">{{ c.get_kind_display }} · {{ c.target_type|capfirst }}</h3>
          <p class="card__meta">{{ c.reviewer.display_name }} · {{ c.created_at|timesince }} ago · <span class="badge">{{ c.get_state_display }}</span></p>
          {% if c.body %}<p style="font-size:.9rem;color:var(--text-muted)">{{ c.body|truncatechars:300 }}</p>{% endif %}
        </li>
        {% empty %}<li class="empty-state">No integrity checks recorded yet.</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/integrity_form.html", '''
    {% extends "base.html" %}
    {% block title %}New integrity check · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">New integrity check</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="target_type">Target type</label>
          <select id="target_type" name="target_type">
            <option value="publication">Publication</option>
            <option value="proposal">Proposal</option>
            <option value="dataset">Dataset</option>
          </select></div>
        <div class="form-field"><label for="target_id">Target UUID</label><input id="target_id" name="target_id" required></div>
        <div class="form-field"><label for="body">Findings</label><textarea id="body" name="body" rows="8"></textarea></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Record check</button>
          <a class="btn btn--ghost" href="/integrity/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/research/publication_list.html", '''
    {% extends "base.html" %}
    {% block title %}Publications · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Publications</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Share</p>
        <h1 class="section__title">Publications</h1>
        <p class="section__lead">Journal articles, conference papers, reports, white papers, policy briefs, educational materials.</p>
      </div>
      <div class="research-filters">
        <a class="research-filter {% if not filter_kind %}is-active{% endif %}" href="?">All</a>
        <a class="research-filter {% if filter_kind == 'journal_article' %}is-active{% endif %}" href="?kind=journal_article">Journal</a>
        <a class="research-filter {% if filter_kind == 'conference_paper' %}is-active{% endif %}" href="?kind=conference_paper">Conference</a>
        <a class="research-filter {% if filter_kind == 'technical_report' %}is-active{% endif %}" href="?kind=technical_report">Reports</a>
        <a class="research-filter {% if filter_kind == 'policy_brief' %}is-active{% endif %}" href="?kind=policy_brief">Policy briefs</a>
      </div>
      <form method="get" class="filter-bar">
        <input type="search" name="q" value="{{ filter_q }}" placeholder="Search…" style="flex:1">
        <button class="btn btn--primary btn--sm" type="submit">Search</button>
        {% if user.is_authenticated %}<a class="btn btn--outline btn--sm" href="/publications/new/" style="margin-left:auto">+ New publication</a>{% endif %}
      </form>
      <ul class="reference-list">
        {% for p in publications %}
        <li class="reference-item">
          <span class="reference-item__num">[{{ forloop.counter }}]</span>
          <div class="reference-item__body">
            <a href="/publications/{{ p.id }}/">{{ p.title }}</a>
            <p class="reference-item__meta">
              {{ p.authors|join:", "|truncatechars:80 }}{% if p.year %} ({{ p.year }}){% endif %}
              · {{ p.get_kind_display }}
              {% if p.venue %} · <em>{{ p.venue }}</em>{% endif %}
              · <span class="badge">{{ p.get_state_display }}</span>
            </p>
            {% if p.abstract %}<p style="font-size:.9rem;color:var(--text-muted);margin-top:.25rem">{{ p.abstract|truncatechars:240 }}</p>{% endif %}
          </div>
        </li>
        {% empty %}<li class="empty-state">No publications yet.{% if user.is_authenticated %} <a href="/publications/new/">Add the first one.</a>{% endif %}</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/publication_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ publication.title }} · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:920px">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/publications/">Publications</a> › {{ publication.title|truncatechars:60 }}</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{{ publication.get_kind_display }}{% if publication.year %} · {{ publication.year }}{% endif %} · {{ publication.get_state_display }}</p>
        <h1 class="section__title">{{ publication.title }}</h1>
        <p class="card__meta">
          {{ publication.authors|join:", " }}
          {% if publication.venue %} · <em>{{ publication.venue }}</em>{% endif %}
          {% if publication.doi %} · DOI <code>{{ publication.doi }}</code>{% endif %}
        </p>
      </div>
      {% if publication.abstract %}
      <section class="wisdom-prose">
        <h2>Abstract</h2>
        <script type="text/plain" class="bubble__source">{{ publication.abstract }}</script>
        <div class="bubble__content"></div>
      </section>
      {% endif %}
      {% if publication.full_text %}
      <section class="wisdom-prose">
        <h2>Full text</h2>
        <script type="text/plain" class="bubble__source">{{ publication.full_text }}</script>
        <div class="bubble__content"></div>
      </section>
      {% endif %}

      <section style="margin-top:var(--space-xl)">
        <h2>AI assistance</h2>
        <select id="ai-model">{% for m in models %}<option value="{{ m }}">{{ m }}</option>{% endfor %}</select>
        <div class="ai-actions" style="margin-top:var(--space-sm)">
          <button class="btn btn--outline btn--sm" data-ai="summarize">Summarize</button>
          <button class="btn btn--outline btn--sm" data-ai="integrity_check">Integrity check</button>
          <button class="btn btn--outline btn--sm" data-ai="translate">Plain-language</button>
          <button class="btn btn--outline btn--sm" data-ai="review_assist">Draft review</button>
        </div>
        <div id="ai-output" class="ai-output" aria-live="polite" style="margin-top:var(--space-md)"></div>
      </section>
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
      const aiOutput = document.getElementById("ai-output");
      const aiModel = document.getElementById("ai-model");
      let socket = null, currentBuf = "", currentTarget = null;
      function connect() {
        const proto = location.protocol === "https:" ? "wss" : "ws";
        socket = new WebSocket(`${proto}://${location.host}/ws/research/`);
        socket.addEventListener("message", (ev) => {
          const m = JSON.parse(ev.data);
          if (m.type === "start") {
            currentBuf = "";
            aiOutput.innerHTML = '<div class="ai-output__head"><span class="badge">' + m.assist + '</span> <span class="badge">' + m.model + '</span></div><div class="ai-output__body bubble__content"><em>…</em></div>';
            currentTarget = aiOutput.querySelector(".ai-output__body");
          } else if (m.type === "chunk") {
            currentBuf += m.delta;
            if (window.TOMarkdown) TOMarkdown.render(currentTarget, currentBuf, { highlight: false });
            else currentTarget.textContent = currentBuf;
          } else if (m.type === "end") {
            if (window.TOMarkdown) TOMarkdown.render(currentTarget, currentBuf, { highlight: true, copyButtons: true });
            currentTarget = null;
          } else if (m.type === "error") {
            aiOutput.innerHTML = '<div class="alert alert--error">' + m.message + '</div>';
          }
        });
        socket.addEventListener("close", () => setTimeout(connect, 2000));
      }
      connect();
      document.querySelectorAll("[data-ai]").forEach((btn) => {
        btn.addEventListener("click", () => {
          if (!socket || socket.readyState !== WebSocket.OPEN) { alert("Not connected"); return; }
          aiOutput.innerHTML = '<em>Asking AI…</em>';
          socket.send(JSON.stringify({
            action: "ai_assist", assist: btn.dataset.ai, model: aiModel.value,
            target_type: "publication", target_id: "{{ publication.id }}",
          }));
        });
      });
    })();
    </script>
    {% endblock %}
''')

file("templates/research/publication_form.html", '''
    {% extends "base.html" %}
    {% block title %}New publication · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">New publication</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="kind">Kind</label>
          <select id="kind" name="kind">
            <option value="journal_article">Journal Article</option>
            <option value="conference_paper">Conference Paper</option>
            <option value="technical_report">Technical Report</option>
            <option value="white_paper">White Paper</option>
            <option value="policy_brief">Policy Brief</option>
            <option value="educational">Educational Material</option>
          </select></div>
        <div class="form-field"><label for="title">Title</label><input id="title" name="title" required maxlength="400"></div>
        <div class="form-field"><label for="abstract">Abstract</label><textarea id="abstract" name="abstract" rows="5"></textarea></div>
        <div class="form-field"><label for="authors">Authors (comma separated)</label><input id="authors" name="authors"></div>
        <div class="form-field"><label for="project">Linked project</label>
          <select id="project" name="project">
            <option value="">—</option>
            {% for p in projects %}<option value="{{ p.id }}">{{ p.title }}</option>{% endfor %}
          </select></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label for="venue">Venue</label><input id="venue" name="venue"></div>
          <div class="form-field"><label for="year">Year</label><input id="year" name="year" type="number"></div>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label for="doi">DOI</label><input id="doi" name="doi"></div>
          <div class="form-field"><label for="url">URL</label><input id="url" name="url" type="url"></div>
        </div>
        <div class="form-field"><label for="full_text">Full text (Markdown)</label><textarea id="full_text" name="full_text" rows="10"></textarea></div>
        <div class="form-field"><label for="tags">Tags</label><input id="tags" name="tags"></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Create draft</button>
          <a class="btn btn--ghost" href="/publications/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/research/review_list.html", '''
    {% extends "base.html" %}
    {% block title %}Peer Review · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Peer Review</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Share</p>
        <h1 class="section__title">Peer Review</h1>
        <p class="section__lead">Traditional, open, community, and AI-assisted review — with a calibration scorecard.</p>
      </div>
      {% if user.is_authenticated %}
      <p><a class="btn btn--primary btn--sm" href="/review/new/">+ New review</a></p>
      {% endif %}
      <ul class="card-list">
        {% for r in reviews %}
        <li class="card">
          <h3 class="card__title"><a href="/review/{{ r.id }}/">Review of {{ r.target_type }} {{ r.target_id|truncatechars:8 }}</a></h3>
          <p class="card__meta">
            {{ r.reviewer.display_name }} · {{ r.created_at|timesince }} ago
            {% if r.recommendation %} · <span class="badge">{{ r.get_recommendation_display }}</span>{% endif %}
            · {{ r.get_state_display }}
          </p>
        </li>
        {% empty %}<li class="empty-state">No reviews yet.</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/review_detail.html", '''
    {% extends "base.html" %}
    {% block title %}Review · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:860px">
      <nav class="breadcrumb"><a href="/">Research</a> › <a href="/review/">Peer Review</a> › Review</nav>
      <h1 class="section__title">Review</h1>
      <p class="card__meta">{{ review.reviewer.display_name }} · {{ review.created_at|timesince }} ago</p>
      {% if review.criteria %}
      <table class="review-criteria">
        <thead><tr><th>Criterion</th><th>Score</th></tr></thead>
        <tbody>
          {% for k, v in review.criteria.items %}
          <tr><td>{{ k|capfirst }}</td><td>{{ v }}/5</td></tr>
          {% endfor %}
        </tbody>
      </table>
      {% endif %}
      {% if review.body %}
      <section class="wisdom-prose">
        <script type="text/plain" class="bubble__source">{{ review.body }}</script>
        <div class="bubble__content"></div>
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

file("templates/research/review_form.html", '''
    {% extends "base.html" %}
    {% block title %}New review · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container container--narrow" style="padding-block:var(--space-xl)">
      <h1 class="section__title">New peer review</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label for="target_type">Target type</label>
          <select id="target_type" name="target_type">
            <option value="publication">Publication</option>
            <option value="proposal">Proposal</option>
          </select></div>
        <div class="form-field"><label for="target_id">Target UUID</label><input id="target_id" name="target_id" required></div>
        <fieldset class="form-fieldset">
          <legend>Scorecard (1–5)</legend>
          <div class="form-field"><label for="c_novelty">Novelty</label><input id="c_novelty" name="c_novelty" type="number" min="1" max="5" value="3"></div>
          <div class="form-field"><label for="c_rigour">Methodological rigour</label><input id="c_rigour" name="c_rigour" type="number" min="1" max="5" value="3"></div>
          <div class="form-field"><label for="c_reproducibility">Reproducibility</label><input id="c_reproducibility" name="c_reproducibility" type="number" min="1" max="5" value="3"></div>
          <div class="form-field"><label for="c_significance">Significance</label><input id="c_significance" name="c_significance" type="number" min="1" max="5" value="3"></div>
          <div class="form-field"><label for="c_impact">Impact</label><input id="c_impact" name="c_impact" type="number" min="1" max="5" value="3"></div>
        </fieldset>
        <div class="form-field"><label for="body">Review text</label><textarea id="body" name="body" rows="8"></textarea></div>
        <div class="form-field"><label for="recommendation">Recommendation</label>
          <select id="recommendation" name="recommendation">
            <option value="">—</option>
            <option value="accept">Accept</option>
            <option value="minor">Minor Revision</option>
            <option value="major">Major Revision</option>
            <option value="reject">Reject</option>
          </select></div>
        <div class="form-field" style="flex-direction:row;align-items:center;gap:.5rem">
          <input type="checkbox" id="complete" name="complete" style="width:auto">
          <label for="complete" style="margin:0">Mark as complete</label>
        </div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save review</button>
          <a class="btn btn--ghost" href="/review/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/research/impact_list.html", '''
    {% extends "base.html" %}
    {% block title %}Impact · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Impact</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Share</p>
        <h1 class="section__title">Research Impact</h1>
        <p class="section__lead">Scientific, educational, policy, economic, technological, social, environmental, health.</p>
      </div>
      <div class="impact-grid">
        {% for row in by_category %}
        <div class="impact-card">
          <p class="impact-card__cat">{{ row.category|capfirst }}</p>
          <p class="impact-card__value">{{ row.total|floatformat:0 }}</p>
          <p class="impact-card__meta">{{ row.n }} metric{{ row.n|pluralize }}</p>
        </div>
        {% empty %}
        <p class="empty-state" style="grid-column:1/-1">No impact metrics recorded yet.</p>
        {% endfor %}
      </div>

      {% if metrics %}
      <h2 style="margin-top:var(--space-xl)">Recent metrics</h2>
      <ul class="card-list">
        {% for m in metrics %}
        <li class="card">
          <p class="card__meta">{{ m.get_category_display }} · {{ m.target_type|capfirst }} · {{ m.recorded_at|timesince }} ago</p>
          <p><strong>{{ m.value }}</strong> {{ m.unit }}</p>
          {% if m.notes %}<p style="font-size:.9rem;color:var(--text-muted)">{{ m.notes }}</p>{% endif %}
        </li>
        {% endfor %}
      </ul>
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/research/funding_portal.html", '''
    {% extends "base.html" %}
    {% block title %}Funding Portal · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Funding Portal</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">For funding agencies</p>
        <h1 class="section__title">Funding Portal</h1>
        <p class="section__lead">Manage calls, review proposals, track funding decisions.</p>
      </div>

      <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(180px,1fr))">
        <div class="stat"><p class="stat__value">{{ calls|length }}</p><p class="stat__label">Calls</p></div>
        <div class="stat"><p class="stat__value">{{ proposals_pending|length }}</p><p class="stat__label">Pending proposals</p></div>
        <div class="stat"><p class="stat__value">{{ funded|length }}</p><p class="stat__label">Funded</p></div>
      </div>

      <h2 style="margin-top:var(--space-xl)">Open calls</h2>
      <ul class="card-list">
        {% for c in calls %}
        <li class="card">
          <h3 class="card__title"><a href="/funding/{{ c.id }}/">{{ c.title }}</a></h3>
          <p class="card__meta">{{ c.institution.name }}{% if c.deadline %} · Deadline {{ c.deadline|date:"Y-m-d" }}{% endif %} · <span class="badge">{{ c.get_state_display }}</span></p>
        </li>
        {% empty %}<li class="empty-state">No calls yet.</li>{% endfor %}
      </ul>

      <h2 style="margin-top:var(--space-xl)">Pending proposals</h2>
      <ul class="reference-list">
        {% for p in proposals_pending %}
        <li class="reference-item">
          <span class="reference-item__num">[{{ forloop.counter }}]</span>
          <div class="reference-item__body">
            <a href="/proposals/{{ p.id }}/">{{ p.title }}</a>
            <p class="reference-item__meta">{{ p.lead_researcher.display_name }} · {{ p.get_state_display }}</p>
          </div>
        </li>
        {% empty %}<li class="empty-state">No pending proposals.</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/admin_portal.html", '''
    {% extends "base.html" %}
    {% block title %}Admin Portal · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Admin Portal</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">For institutional research offices</p>
        <h1 class="section__title">Research Administration</h1>
        <p class="section__lead">Ethics, grants, contracts, compliance, and performance — across all institutions.</p>
      </div>

      <h2>Institutions</h2>
      <table class="review-criteria">
        <thead><tr><th>Institution</th><th>Kind</th><th>Researchers</th><th>Projects</th></tr></thead>
        <tbody>
          {% for inst in institutions %}
          <tr><td>{{ inst.name }}</td><td>{{ inst.get_kind_display }}</td><td>{{ inst.n_researchers }}</td><td>{{ inst.n_projects }}</td></tr>
          {% endfor %}
        </tbody>
      </table>

      <h2 style="margin-top:var(--space-xl)">Open integrity checks</h2>
      <ul class="reference-list">
        {% for c in integrity_open %}
        <li class="reference-item">
          <span class="reference-item__num">[{{ forloop.counter }}]</span>
          <div class="reference-item__body">
            <strong>{{ c.target_type|capfirst }}</strong> · {{ c.created_at|timesince }} ago
            {% if c.body %}<p class="reference-item__meta">{{ c.body|truncatechars:200 }}</p>{% endif %}
          </div>
        </li>
        {% empty %}<li class="empty-state">No open integrity checks.</li>{% endfor %}
      </ul>

      <h2 style="margin-top:var(--space-xl)">Milestones at risk</h2>
      <ul class="reference-list">
        {% for m in milestones_at_risk %}
        <li class="reference-item">
          <span class="reference-item__num">[{{ forloop.counter }}]</span>
          <div class="reference-item__body">
            <strong>{{ m.title }}</strong>
            <p class="reference-item__meta">{{ m.project.title }}{% if m.due_date %} · Due {{ m.due_date|date:"Y-m-d" }}{% endif %}</p>
          </div>
        </li>
        {% empty %}<li class="empty-state">No milestones at risk.</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/research/analytics.html", '''
    {% extends "base.html" %}
    {% block title %}Analytics · TrustOpen Research{% endblock %}
    {% block content %}
    {% include "research/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Research</a> › Analytics</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Research analytics</h1>
      </div>

      <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(140px,1fr))">
        {% for k, v in by_stage.items %}
        <div class="stat"><p class="stat__value">{{ v }}</p><p class="stat__label">{{ k|title }}</p></div>
        {% endfor %}
      </div>

      <h2 style="margin-top:var(--space-xl)">Proposals by state</h2>
      <ul class="card-list">
        {% for row in by_kind %}
        <li class="card"><strong>{{ row.state|title }}</strong><span style="float:right">{{ row.n }}</span></li>
        {% endfor %}
      </ul>

      <h2 style="margin-top:var(--space-xl)">Impact by category</h2>
      <ul class="card-list">
        {% for row in impact_by_cat %}
        <li class="card"><strong>{{ row.category|title }}</strong><span style="float:right">{{ row.total|floatformat:0 }}</span></li>
        {% empty %}<li class="empty-state">No impact metrics yet.</li>{% endfor %}
      </ul>

      <h2 style="margin-top:var(--space-xl)">Most active researchers</h2>
      <ul class="member-list">
        {% for u in top_researchers %}
        <li class="member"><strong>{{ u.display_name }}</strong><span class="muted">{{ u.n }} proposal{{ u.n|pluralize }}</span></li>
        {% empty %}<li class="empty-state">No researchers yet.</li>{% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

# ===========================================================================
# 6. Static: research.css + markdown.js + master.css fallback
# ===========================================================================

file("static/css/research.css", '''
    /* ==========================================================================
       TrustOpen Research — zone stylesheet
       Deep indigo identity + reference-style typography (numbered citations,
       serif abstracts, manuscript-style left rule).
       ========================================================================== */

    :root {
      --primary:        #4338CA;
      --primary-hover:  #3730A3;
      --secondary:      #7C3AED;
      --accent:         #0891B2;
      --to-blue:        #4338CA;
      --to-teal:        #7C3AED;
      --to-gold:        #0891B2;

      --bg:             #F8F7FC;
      --bg-subtle:      #EEECF8;
      --surface:        #FFFFFF;
      --surface-alt:    #F2F0FA;
      --border:         #DDD9EE;
      --border-strong:  #BDB6E0;

      --focus-ring:     0 0 0 3px rgba(67, 56, 202, .35);

      --radius-sm:      8px;
      --radius:         14px;
      --radius-lg:      22px;
      --shadow-sm:      0 1px 4px rgba(30, 25, 90, .06);
      --shadow-md:      0 6px 20px rgba(30, 25, 90, .09);
      --header-h:       72px;
    }

    [data-theme="dark"] {
      --primary:        #A5B4FC;
      --primary-hover:  #C7D2FE;
      --secondary:      #C4B5FD;
      --accent:         #67E8F9;
      --to-blue:        #A5B4FC;
      --to-teal:        #C4B5FD;
      --to-gold:        #67E8F9;
      --bg:             #0E0D1A;
      --bg-subtle:      #16142A;
      --surface:        #181630;
      --surface-alt:    #1E1B38;
      --border:         #2B2750;
      --border-strong:  #3F3A6E;
      --text:           #E5E3F5;
      --text-muted:     #B1ADD3;
      --text-subtle:    #8681A8;
      --focus-ring:     0 0 0 3px rgba(165, 180, 252, .45);
    }

    [data-theme="contrast"] {
      --primary: #FFD400;
      --secondary: #00E5FF;
      --accent: #FFD400;
    }

    /* ---------- Ribbon ---------- */
    .research-ribbon {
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
    .research-ribbon::-webkit-scrollbar { display: none; }

    .research-ribbon__label {
      font-size: .68rem;
      font-weight: 800;
      letter-spacing: .1em;
      text-transform: uppercase;
      color: var(--text-subtle);
      padding-inline: .5rem .15rem;
      flex: none;
      opacity: .75;
    }
    .research-ribbon__sep {
      display: inline-block;
      width: 1px;
      height: 22px;
      background: var(--border);
      margin: 0 .35rem;
      flex: none;
    }

    .research-app {
      display: inline-flex;
      align-items: center;
      gap: .35rem;
      padding: .7rem .65rem;
      font-size: .85rem;
      font-weight: 600;
      text-decoration: none;
      color: var(--text-muted);
      border-bottom: 3px solid transparent;
      flex: none;
      transition: color var(--transition), border-color var(--transition),
                  background var(--transition);
    }
    .research-app:hover { color: var(--text); background: var(--surface-alt); }
    .research-app.is-current {
      color: var(--app-accent, var(--primary));
      border-bottom-color: var(--app-accent, var(--primary));
      background: color-mix(in srgb, var(--app-accent, var(--primary)) 6%, var(--surface));
    }

    /* ---------- Reference lists (numbered [1], [2], ...) ---------- */
    .reference-list {
      list-style: none;
      padding: 0;
      margin: var(--space-md) 0;
      display: grid;
      gap: var(--space-sm);
    }
    .reference-item {
      display: flex;
      align-items: flex-start;
      gap: var(--space-sm);
      padding: var(--space-sm) 0;
      border-bottom: 1px dotted var(--border);
    }
    .reference-item:last-child { border-bottom: 0; }
    .reference-item__num {
      flex: none;
      font-family: var(--font-mono);
      font-size: .8rem;
      font-weight: 700;
      color: var(--primary);
      padding-top: .15rem;
    }
    .reference-item__body { flex: 1; min-width: 0; }
    .reference-item__body a {
      font-family: var(--font-serif);
      font-size: 1.02em;
      font-weight: 600;
      color: var(--text);
      text-decoration: none;
    }
    .reference-item__body a:hover { color: var(--primary); text-decoration: underline; }
    .reference-item__meta {
      font-size: .82rem;
      color: var(--text-subtle);
      margin: .15rem 0 0;
    }

    /* ---------- Two-column research layout ---------- */
    .research-two-col {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 360px;
      gap: var(--space-xl);
      align-items: start;
    }
    @media (max-width: 1100px) { .research-two-col { grid-template-columns: 1fr; } }

    .research-aside { display: grid; gap: var(--space-md); position: sticky;
                      top: calc(var(--header-h) + var(--space-lg) + 40px); }
    @media (max-width: 1100px) { .research-aside { position: static; } }

    .aside-panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: var(--space-md);
    }
    .aside-panel h3 {
      font-size: .82rem;
      text-transform: uppercase;
      letter-spacing: .08em;
      color: var(--text-subtle);
      margin: 0 0 var(--space-sm);
    }

    /* ---------- Researcher cards ---------- */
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
    .researcher-card .card__title { font-family: var(--font-serif); }

    /* ---------- Milestones ---------- */
    .milestone-list { list-style: none; padding: 0; display: grid; gap: var(--space-sm); }
    .milestone {
      padding: var(--space-sm) var(--space-md);
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 3px solid var(--border-strong);
      border-radius: var(--radius-sm);
      display: flex;
      justify-content: space-between;
      align-items: baseline;
    }
    .milestone--completed { border-left-color: #10B981; }
    .milestone--in_progress { border-left-color: #0891B2; }
    .milestone--at_risk { border-left-color: #DC2626; }
    .milestone__meta { font-size: .82rem; color: var(--text-subtle); }

    /* ---------- Impact cards ---------- */
    .impact-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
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
      font-size: .78rem;
      font-weight: 750;
      letter-spacing: .08em;
      text-transform: uppercase;
      color: var(--text-subtle);
      margin: 0;
    }
    .impact-card__value {
      font-size: var(--step-3);
      font-weight: 800;
      color: var(--primary);
      margin: .25rem 0 0;
      letter-spacing: -.03em;
    }
    .impact-card__meta { font-size: .82rem; color: var(--text-subtle); margin: .25rem 0 0; }

    /* ---------- Filter pills ---------- */
    .research-filters { display: flex; gap: .35rem; flex-wrap: wrap; margin-block: var(--space-md); }
    .research-filter {
      padding: .4rem .85rem; font-size: .86rem; font-weight: 600;
      color: var(--text-muted); background: var(--surface-alt);
      border: 1px solid var(--border); border-radius: var(--radius-pill);
      text-decoration: none; transition: all var(--transition);
    }
    .research-filter:hover { color: var(--text); border-color: var(--border-strong); }
    .research-filter.is-active { color: #fff; background: var(--primary); border-color: var(--primary); }
    [data-theme="dark"] .research-filter.is-active { color: #0E0D1A; }

    /* ---------- Review criteria table ---------- */
    .review-criteria { width: 100%; border-collapse: collapse; margin-block: var(--space-md); font-size: .92rem; }
    .review-criteria th, .review-criteria td {
      padding: .5rem .75rem; border: 1px solid var(--border); text-align: left;
    }
    .review-criteria th { background: var(--surface-alt); font-weight: 700; }

    /* ---------- AI panel ---------- */
    .ai-actions { display: flex; gap: .35rem; flex-wrap: wrap; margin-top: var(--space-sm); }
    .ai-output { margin-top: var(--space-md); }
    .ai-output__head { display: flex; gap: .35rem; margin-bottom: var(--space-xs); }
    .ai-output__body { font-size: var(--step-0); }
    .ai-panel {
      padding: var(--space-lg);
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      border-radius: var(--radius);
    }
    .ai-panel__controls { display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-md); }
    @media (max-width: 700px) { .ai-panel__controls { grid-template-columns: 1fr; } }

    /* ---------- Serif prose & Markdown ---------- */
    .wisdom-prose, .wisdom-prose p, .wisdom-prose li,
    .bubble__content p {
      font-family: var(--font-serif);
      font-size: 1.02em;
      line-height: 1.72;
    }
    .wisdom-prose h1, .wisdom-prose h2, .wisdom-prose h3 { font-family: var(--font-serif); }

    .bubble__content { font-size: var(--step-0); line-height: 1.7;
                       word-wrap: break-word; overflow-wrap: break-word; }
    .bubble__content p { margin: 0 0 .75em; }
    .bubble__content h1 { font-size: 1.5em; margin: 1em 0 .5em; }
    .bubble__content h2 { font-size: 1.3em; margin: 1em 0 .5em; }
    .bubble__content h3 { font-size: 1.15em; margin: 1em 0 .5em; }
    .bubble__content ul, .bubble__content ol { margin: 0 0 .75em; padding-left: 1.5em; }
    .bubble__content blockquote { margin: .75em 0; padding: .35em 1em;
        border-left: 3px solid var(--border-strong); color: var(--text-muted); }
    .bubble__content table { border-collapse: collapse; margin: .75em 0; font-size: .92em;
        display: block; max-width: 100%; overflow-x: auto; }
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

    /* ---------- Buttons & misc ---------- */
    .btn--xs { padding: .15rem .45rem; font-size: .72rem; border-radius: 4px; }

    @media (max-width: 900px) {
      .research-ribbon { top: var(--header-h); }
      :root { --header-h: 64px; }
      .research-ribbon__label { display: none; }
      .research-dashboard { grid-template-columns: 1fr !important; }
    }
''')

file("static/js/markdown.js", '''
    /* TrustOpen Research — markdown + math + code renderer. */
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
                background:radial-gradient(58ch 40ch at 12% 8%, rgba(67,56,202,.11), transparent 70%),
                           radial-gradient(46ch 34ch at 88% 14%, rgba(124,58,237,.11), transparent 70%),
                           radial-gradient(38ch 30ch at 70% 92%, rgba(8,145,178,.08), transparent 70%); }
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
    .module-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr)); gap:var(--space-lg); }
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
    .form-fieldset { border:1px solid var(--border); border-radius:var(--radius);
                     padding:var(--space-md); background:var(--surface-alt); }
    .form-fieldset legend { font-weight:700; padding-inline:.35rem; }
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
    .badge--ai { color:#7C2D12; background:#FEF3C7; border-color:#FCD34D; }
    .badge--accent { color:#92400E; background:#FEF3C7; border-color:#FCD34D; }
    [data-theme="dark"] .badge--ai, [data-theme="dark"] .badge--accent {
      color:#FCD34D; background:rgba(252,211,77,.12); border-color:rgba(252,211,77,.35); }
    [data-theme="dark"] .badge--accepted { color:#6EE7B7; background:rgba(110,231,183,.12);
                                           border-color:rgba(110,231,183,.35); }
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
        ports: ["8003:8000"]
        volumes: [".:/app", "static:/app/staticfiles", "media:/app/media"]
        depends_on: [redis]
      redis: { image: redis:7-alpine, volumes: ["redis:/data"] }
      ollama:
        image: ollama/ollama:latest
        ports: ["11434:11434"]
        volumes: ["ollama:/root/.ollama"]
    volumes: { redis: {}, ollama: {}, static: {}, media: {} }
''')

file("nginx/research.trustopen.org.conf", '''
    upstream research_backend { server web:8000; }

    server {
        listen 80;
        server_name research.trustopen.org;
        return 301 https://$host$request_uri;
    }

    server {
        listen 443 ssl http2;
        server_name research.trustopen.org;
        ssl_certificate     /etc/letsencrypt/live/research.trustopen.org/fullchain.pem;
        ssl_certificate_key /etc/letsencrypt/live/research.trustopen.org/privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
        add_header X-Content-Type-Options nosniff always;
        add_header X-Frame-Options DENY always;
        client_max_body_size 25m;

        location /ws/ {
            proxy_pass http://research_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;
        }
        location /static/ { alias /var/www/static/; expires 30d; }
        location /media/  { alias /var/www/media/;  expires 7d;  }
        location / {
            proxy_pass http://research_backend;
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
    ALLOWED_HOSTS=localhost,127.0.0.1,research.trustopen.org
    CSRF_TRUSTED_ORIGINS=http://localhost:8003,http://127.0.0.1:8003,https://research.trustopen.org
    REDIS_URL=
    OLLAMA_BASE_URL=http://127.0.0.1:11434
    OLLAMA_DEFAULT_MODEL=llama3
    OLLAMA_REQUEST_TIMEOUT=300
    EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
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
    # TrustOpen Research — standalone

    Independent Django project for **research.trustopen.org**.

    ## Quick start
    ```bash
    source .venv/bin/activate
    python manage.py runserver 8003
    ```
    Open http://127.0.0.1:8003 — the 5 seed institutions (UofT, MIT, CIHR,
    NSERC, Vector Institute) and 10 seed disciplines are created on first
    migrate.

    ## AI assistance
    ```bash
    ollama serve
    ollama pull llama3
    ```

    Eight research-specialized AI actions stream over `/ws/research/`:
    literature review, methods advisor, grant drafting, integrity check,
    peer review assist, summarize, compare, plain-language translation.

    ## Replace master.css
    ```bash
    cp ~/Dev/trustopen-chat/static/css/master.css static/css/master.css
    ```

    ## Ports (run all four side by side)
    - chat:     8000
    - wisdom:   8001
    - society:  8002
    - research: 8003

    ## The 12 applications + 2 portals

    | Stage | Applications |
    |---|---|
    | **Discover** | Opportunities, Literature, Funding |
    | **Build** | Team, Proposals, Projects |
    | **Do** | Data, AI Assistants, Integrity |
    | **Share** | Publications, Peer Review, Impact |
    | **Portals** | Funding Portal, Admin Portal |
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
          "name": "Django (Daphne ASGI, port 8003)",
          "type": "debugpy", "request": "launch",
          "module": "daphne",
          "args": ["-b","0.0.0.0","-p","8003","config.asgi:application"],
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
          "command": ".venv/bin/python manage.py makemigrations research" },
        { "label": "Django: migrate", "type": "shell",
          "command": ".venv/bin/python manage.py migrate" },
        { "label": "Django: runserver 8003", "type": "shell",
          "command": ".venv/bin/python manage.py runserver 8003", "isBackground": true },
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
        ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,research.trustopen.org
        CSRF_TRUSTED_ORIGINS=http://localhost:8003,http://127.0.0.1:8003,https://research.trustopen.org
        REDIS_URL=
        OLLAMA_BASE_URL=http://127.0.0.1:11434
        OLLAMA_DEFAULT_MODEL=llama3
        OLLAMA_REQUEST_TIMEOUT=300
        EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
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
    run([str(py), "manage.py", "makemigrations", "accounts", "research"], cwd=root)
    log("migrate…")
    run([str(py), "manage.py", "migrate"], cwd=root)
    log("Database ready (5 institutions + 10 disciplines seeded)", "ok")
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
        f"u.identity_level='verified';"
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
        else Path.cwd() / "trustopen-research"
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
    print("  TrustOpen Research is ready.")
    print("=" * 66)
    print(f"  Project:  {root}")
    print(f"  Activate: source {root}/.venv/bin/activate")
    print(f"  Run:      cd {root} && python manage.py runserver 8003")
    print(f"  Open:     http://127.0.0.1:8003")
    print(f"  Admin:    http://127.0.0.1:8003/admin/  "
          f"({args.superuser.split(':')[0] if not args.no_superuser else 'no superuser'})")
    print(f"  API docs: http://127.0.0.1:8003/api/v1/docs/")
    print()
    print("  Ports — run all four side by side:")
    print("    chat:     8000")
    print("    wisdom:   8001")
    print("    society:  8002")
    print("    research: 8003")
    print()
    print("  Next steps:")
    print("    1. cp ~/Dev/trustopen-chat/static/css/master.css static/css/master.css")
    print("    2. ollama serve    (in another terminal)")
    print("    3. ollama pull llama3")
    print()
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except KeyboardInterrupt: print("\nAborted."); sys.exit(130)
```

---

## Run it

```bash
python3 bootstrap_trustopen_research.py
```

Then:

```bash
cd ~/Dev/trustopen-research
source .venv/bin/activate
python manage.py runserver 8003
```

Open **http://127.0.0.1:8003**.

---

## What's shipped

**The 14 distinct entry points** are reachable from one scrollable ribbon, grouped visually by lifecycle stage:

| URL | Stage | App |
|---|---|---|
| `/opportunities/` | Discover | Research gaps, emerging topics, societal challenges |
| `/literature/` | Discover | Papers, reviews, evidence maps, preprints |
| `/funding/` | Discover | Calls for proposals |
| `/team/` | Build | Researcher profiles |
| `/proposals/` | Build | Grant applications |
| `/projects/` | Build | Funded projects + milestones |
| `/data/` | Do | Datasets, protocols, software |
| `/ai/` | Do | Free-form AI workbench |
| `/integrity/` | Do | Automated integrity checks |
| `/publications/` | Share | Manuscripts, reports, briefs |
| `/review/` | Share | Peer review with calibration scorecard |
| `/impact/` | Share | 8-category impact tracking |
| `/portals/funding/` | Portals | Agency view |
| `/portals/admin/` | Portals | Institutional research office view |

**Eight AI actions** streaming over `/ws/research/`:
- `literature_review` — structured synthesis with gaps and contradictions
- `methods` — rigorous methodological recommendations
- `grant_draft` — section-level proposal drafting
- `integrity_check` — statistical, citation, reproducibility audit
- `review_assist` — structured peer review
- `summarize` — three-layer summary (one-line, lay, technical)
- `compare` — trade-off analysis
- `translate` — plain-language knowledge translation

Each action works against any target (`proposal`, `publication`, `literature`, `project`, `opportunity`, `dataset`) via the `target_type` + `target_id` fields in the WebSocket payload.

**Seed data** (post-migrate): University of Toronto, MIT, CIHR, NSERC, Vector Institute + 10 disciplines.

---

## Identity vs. the other TrustOpen services

| Aspect | Chat | Wisdom | Society | **Research** |
|---|---|---|---|---|
| Primary | Blue | Amber | Green | **Indigo `#4338CA`** |
| Secondary | Teal | Sienna | Sky blue | **Violet `#7C3AED`** |
| Background | White | Cream | Paper-green | **Lavender `#F8F7FC`** |
| Ribbon | Left rail | 5 apps | 9 apps | **14 apps grouped by stage** |
| Signature | Chat bubbles | Annotated margins | Debate columns | **Numbered references `[n]` + serif abstracts** |
| Typography | Sans | Serif prose | Serif prose | **Serif prose + serif titles for references** |
| Layout | Left rail | 3-column | 2-column | **2-column with sticky AI panel** |
| Domain metaphor | Conversation | Book | Civic chamber | **Research paper / manuscript** |

The indigo palette, numbered reference lists, serif bibliography-style typography, and stage-grouped ribbon all evoke the academic paper — while sharing the same TrustOpen master.css, header, footer, theme toggle, buttons, and cards. Drop `master.css` from `trustopen-chat` into `static/css/master.css` for full visual parity with the other services.

---

## Distinguishing touches

1. **Numbered references everywhere** — publications, literature, datasets, opportunities, reviews, deliverables all render as `[1]`, `[2]`, … in a "reference list" layout with a monospaced citation marker and a serif title. This is Research's visual signature — instantly recognisable as an academic-style app.

2. **Stage-grouped ribbon** — labels (Discover · Build · Do · Share · Portals) sit between groups, separated by hairline vertical rules. The ribbon is wider than the others but stays one scrollable line.

3. **Serif titles** — `card__title`, `reference-item__body a`, and all `bubble__content p` use the serif font stack. Abstracts, publication titles, and AI responses all look like an academic paper, not a chat.

4. **Sticky AI panel** — on any detail page, the AI assistance panel sticks below the ribbon as you scroll, so you can invoke AI at any point in a long proposal or publication.

5. **Reputation domains match the plan** — `research`, `publication`, `review`, `integrity`, `data_sharing`, `mentoring`, `translation` — seven domains instead of Society's governance/law split or Wisdom's topic-agnostic total.

---

## Notes on the bootstrap

This bootstrap uses `'''` **single-quote-triple** outer delimiters throughout — so any `"""` docstrings inside the file contents are safe with zero escaping. The `write_files` step also runs `py_compile` on every generated `.py` file after writing and prints a clear error if any fails — so if the bootstrap ever has a hidden syntax issue, you'll know immediately (with the file name) instead of at `runserver` time.

The generated templates all use `{% block %}` inheritance from a single `templates/base.html` + a `templates/research/partials/ribbon.html` partial included at the top of every page's `{% block content %}` — the same flat structure as Wisdom and Society, no extra base layers.