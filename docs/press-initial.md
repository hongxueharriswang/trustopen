# TrustOpen Press — a standalone Django project

Same delivery pattern as Chat, Wisdom, Society, Research, and Health. Press carries the **editorial identity** most strongly — it must feel like a publication, not an app. That drives every design decision below.

**Design axes**

| Layer | Value | Rationale |
|---|---|---|
| **Primary** | Editorial ink `#111827` | Newspaper masthead, headers, links |
| **Secondary** | Deep crimson `#991B1B` | Editorial authority, section labels |
| **Accent** | Journalistic gold `#CA8A04` | Bylines, pull quotes, DOI links |
| **Background** | Warm off-white paper `#FAFAF7` | Long-form reading surface |
| **Signature element 1** | **Newspaper-style typography** — serif headlines + drop-cap first paragraph + hairline rule |
| **Signature element 2** | **Trust indicator chips** — 🟢 Peer-reviewed · ✓ Verified · 🤖 AI-assisted · 🔓 Open Access · ⚠ Retracted |
| **Signature element 3** | **Colophon panel** on every publication — DOI, ISBN, license, versions, revisions |
| **Signature element 4** | **9-app ribbon** grouped by publication type |
| **Domain model** | `Journal`, `Conference`, `Publication`, `PublicationVersion`, `Format`, `TrustIndicator`, `EditorialDecision`, `ReviewAssignment`, `ReviewReport`, `Reviewer`, `Citation`, `ImpactMetric`, `AIContribution` |
| **Port** | **8005** | All six services can run side by side (8000–8005) |

---

## Save as `bootstrap_trustopen_press.py`

```python
#!/usr/bin/env python3
"""
bootstrap_trustopen_press.py
============================

Scaffolds TrustOpen Press (press.trustopen.org) as a standalone Django
project on a local Linux machine, ready for VS Code development.

    python3 bootstrap_trustopen_press.py
    python3 bootstrap_trustopen_press.py --target ~/Dev/trustopen-press
    python3 bootstrap_trustopen_press.py --master-css ~/Dev/trustopen-chat/static/css/master.css
    python3 bootstrap_trustopen_press.py --skip-ollama --no-open

Fully independent of chat, wisdom, society, research, and health projects.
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
    # TrustOpen Press — Django settings. Standalone project.
    from pathlib import Path
    import environ

    BASE_DIR = Path(__file__).resolve().parent.parent
    env = environ.Env(DEBUG=(bool, True))
    environ.Env.read_env(BASE_DIR / ".env")

    SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-insecure-change-me")
    DEBUG = env("DEBUG")
    ALLOWED_HOSTS = env.list("ALLOWED_HOSTS",
        default=["localhost", "127.0.0.1", "press.trustopen.org"])
    CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS",
        default=["http://localhost:8005", "http://127.0.0.1:8005",
                 "https://press.trustopen.org"])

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
        "press",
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
            "press.context_processors.trustopen_context",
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
         "OPTIONS": {"min_length": 10}},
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
        "TITLE": "TrustOpen Press API",
        "DESCRIPTION": "AI-enabled publishing, dissemination, peer review, and knowledge mobilization.",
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
            "press": {"handlers": ["console"], "level": "DEBUG" if DEBUG else "INFO"},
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
        path("", include("press.urls")),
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
    from press.consumers import AIConsumer, NoOpConsumer

    websocket_urlpatterns = [
        re_path(r"^ws/press/$", AIConsumer.as_asgi()),
        re_path(r"^ws/.*$", NoOpConsumer.as_asgi()),
    ]
''')

# ===========================================================================
# 2. accounts app (same pattern as other TrustOpen services)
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
        # Press-specific role
        press_role = models.CharField(
            max_length=20,
            choices=[("reader","Reader"), ("author","Author"),
                     ("reviewer","Reviewer"), ("editor","Editor"),
                     ("publisher","Publisher")],
            default="reader",
        )
        display_affiliation = models.CharField(max_length=200, blank=True)
        orcid = models.CharField(max_length=20, blank=True)
        bio = models.TextField(blank=True)
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        @property
        def id(self): return self.pk

        @property
        def display_name(self): return self.get_full_name() or self.username

        def save(self, *args, **kwargs):
            if self.is_superuser:
                self.role = "admin"
                self.press_role = "publisher"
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
        success_url = reverse_lazy("press-home")
        def form_valid(self, form):
            r = super().form_valid(form)
            login(self.request, self.object)
            messages.success(self.request, "Welcome to TrustOpen Press.")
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
        list_display = ("username","email","press_role","role","is_active","created_at")
        list_filter = ("press_role","role","is_active")
        fieldsets = UserAdmin.fieldsets + (
            ("TrustOpen Press", {"fields": ("email_verified","role","press_role",
                                            "display_affiliation","orcid","bio")}),
        )
''')

# ===========================================================================
# 3. press app — models
# ===========================================================================

file("press/__init__.py", "")

file("press/apps.py", '''
    from django.apps import AppConfig

    SEED_JOURNALS = [
        ("trustopen-open-science", "TrustOpen Open Science",
         "A multidisciplinary open-access journal for reproducible, transparent research."),
        ("journal-civic-innovation", "Journal of Civic Innovation",
         "Peer-reviewed research on governance, policy, and civic technology."),
        ("health-evidence-quarterly", "Health Evidence Quarterly",
         "Evidence syntheses and clinical reviews in health and medicine."),
    ]

    class PressConfig(AppConfig):
        default_auto_field = "django.db.models.BigAutoField"
        name = "press"

        def ready(self):
            from django.db.models.signals import post_migrate
            post_migrate.connect(self._seed, sender=self)

        def _seed(self, **kw):
            from .models import Journal
            for slug, name, desc in SEED_JOURNALS:
                Journal.objects.get_or_create(
                    slug=slug,
                    defaults={"name": name, "description": desc},
                )
''')

file("press/models.py", '''
    import uuid
    from django.conf import settings
    from django.db import models
    from django.utils import timezone
    from django.utils.text import slugify


    class TimeStampedModel(models.Model):
        id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)
        class Meta: abstract = True


    # ---- Enumerations ------------------------------------------------------
    class PublicationKind(models.TextChoices):
        JOURNAL_ARTICLE  = "journal_article", "Journal Article"
        CONFERENCE_PAPER = "conference_paper","Conference Paper"
        NEWS             = "news",            "News Story"
        BOOK             = "book",            "Book"
        MAGAZINE         = "magazine",        "Magazine Article"
        RESEARCH_DISSEM  = "research_dissem", "Research Dissemination"
        OER              = "oer",             "Open Educational Resource"
        CREATIVE         = "creative",        "Creative Work"
        COMMUNITY        = "community",       "Community Publication"

    class PublicationState(models.TextChoices):
        DRAFT      = "draft",      "Draft"
        SUBMITTED  = "submitted",  "Submitted"
        UNDER_REVIEW = "under_review", "Under Review"
        REVISIONS  = "revisions",  "Revisions Requested"
        ACCEPTED   = "accepted",   "Accepted"
        PUBLISHED  = "published",  "Published"
        RETRACTED  = "retracted",  "Retracted"
        WITHDRAWN  = "withdrawn",  "Withdrawn"

    class ReviewModel(models.TextChoices):
        SINGLE_BLIND = "single_blind", "Single-blind"
        DOUBLE_BLIND = "double_blind", "Double-blind"
        OPEN         = "open",         "Open Review"
        COMMUNITY    = "community",    "Community Review"
        AI_ASSISTED  = "ai_assisted",  "AI-assisted Review"

    class TrustKind(models.TextChoices):
        PEER_REVIEWED = "peer_reviewed", "Peer Reviewed"
        VERIFIED      = "verified",      "Verified"
        OPEN_ACCESS   = "open_access",   "Open Access"
        AI_ASSISTED   = "ai_assisted",   "AI-assisted"
        RETRACTED     = "retracted",     "Retracted"
        CORRECTION    = "correction",    "Correction"
        PREPRINT      = "preprint",      "Preprint"

    class FormatKind(models.TextChoices):
        HTML = "html", "HTML"
        PDF  = "pdf",  "PDF"
        EPUB = "epub", "EPUB"
        MOBI = "mobi", "MOBI"
        DOCX = "docx", "DOCX"
        AUDIO = "audio", "Audio"
        VIDEO = "video", "Video Summary"

    class DecisionKind(models.TextChoices):
        ACCEPT        = "accept",        "Accept"
        MINOR         = "minor_revision","Minor Revision"
        MAJOR         = "major_revision","Major Revision"
        REJECT        = "reject",        "Reject"
        DESK_REJECT   = "desk_reject",   "Desk Reject"

    class ImpactCategory(models.TextChoices):
        READERSHIP   = "readership",   "Readership"
        CITATIONS    = "citations",    "Citations"
        DOWNLOADS    = "downloads",    "Downloads"
        SHARES       = "shares",       "Shares"
        POLICY       = "policy",       "Policy Impact"
        EDUCATION    = "education",    "Educational Impact"
        PUBLIC       = "public",       "Public Engagement"


    # ---- Containers --------------------------------------------------------
    class Journal(TimeStampedModel):
        slug = models.SlugField(unique=True)
        name = models.CharField(max_length=200)
        description = models.TextField(blank=True)
        issn = models.CharField(max_length=20, blank=True)
        editor_in_chief = models.ForeignKey(settings.AUTH_USER_MODEL,
                                             on_delete=models.SET_NULL,
                                             null=True, blank=True,
                                             related_name="journals_edited")
        review_model = models.CharField(max_length=20, choices=ReviewModel.choices,
                                         default=ReviewModel.DOUBLE_BLIND)
        open_access = models.BooleanField(default=True)
        founded_year = models.IntegerField(null=True, blank=True)
        scope = models.TextField(blank=True)
        class Meta: ordering = ["name"]
        def __str__(self): return self.name
        def save(self, *args, **kwargs):
            if not self.slug: self.slug = slugify(self.name)[:180]
            super().save(*args, **kwargs)


    class Conference(TimeStampedModel):
        slug = models.SlugField(unique=True)
        name = models.CharField(max_length=300)
        description = models.TextField(blank=True)
        year = models.IntegerField()
        location = models.CharField(max_length=200, blank=True)
        program_chair = models.ForeignKey(settings.AUTH_USER_MODEL,
                                           on_delete=models.SET_NULL,
                                           null=True, blank=True,
                                           related_name="conferences_chaired")
        call_for_papers = models.TextField(blank=True)
        submission_deadline = models.DateTimeField(null=True, blank=True)
        review_model = models.CharField(max_length=20, choices=ReviewModel.choices,
                                         default=ReviewModel.DOUBLE_BLIND)
        proceedings_published = models.BooleanField(default=False)
        class Meta:
            ordering = ["-year", "name"]
            unique_together = [("slug", "year")]
        def __str__(self): return f"{self.name} ({self.year})"
        def save(self, *args, **kwargs):
            if not self.slug: self.slug = slugify(self.name)[:180]
            super().save(*args, **kwargs)


    # ---- Publication -------------------------------------------------------
    class Publication(TimeStampedModel):
        kind = models.CharField(max_length=30, choices=PublicationKind.choices, db_index=True)
        state = models.CharField(max_length=20, choices=PublicationState.choices,
                                  default=PublicationState.DRAFT, db_index=True)
        title = models.CharField(max_length=500)
        subtitle = models.CharField(max_length=500, blank=True)
        abstract = models.TextField(blank=True)
        body = models.TextField(blank=True, help_text="Markdown — full text")
        slug = models.SlugField(max_length=400, blank=True, db_index=True)

        # Authors (ordered)
        authors = models.JSONField(default=list, blank=True,
            help_text="list of {user_uuid?, name, affiliation, email, orcid, order}")
        corresponding_author = models.ForeignKey(settings.AUTH_USER_MODEL,
                                                   on_delete=models.SET_NULL,
                                                   null=True, blank=True,
                                                   related_name="corresponding_publications")

        # Container (journal, conference, or none for standalone)
        journal = models.ForeignKey(Journal, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="publications")
        conference = models.ForeignKey(Conference, on_delete=models.SET_NULL,
                                        null=True, blank=True,
                                        related_name="publications")

        # Identifiers
        doi = models.CharField(max_length=120, blank=True, db_index=True)
        isbn = models.CharField(max_length=20, blank=True)
        issn = models.CharField(max_length=20, blank=True)

        # Metadata
        publication_date = models.DateField(null=True, blank=True)
        language = models.CharField(max_length=8, default="en")
        license = models.CharField(max_length=40, blank=True,
            help_text="e.g. CC-BY-4.0, CC-BY-NC-4.0, proprietary")
        keywords = models.JSONField(default=list, blank=True)
        category = models.CharField(max_length=100, blank=True)
        metadata = models.JSONField(default=dict, blank=True)

        # Versioning
        version = models.CharField(max_length=20, default="1.0")
        retracted = models.BooleanField(default=False)
        retraction_note = models.TextField(blank=True)

        # AI disclosure
        is_ai_assisted = models.BooleanField(default=False)
        ai_disclosure = models.TextField(blank=True,
            help_text="Required disclosure of AI use during authoring")

        # Access
        visibility = models.CharField(max_length=20, default="public",
            choices=[("private","Private"),("embargoed","Embargoed"),("public","Public")])
        embargo_until = models.DateTimeField(null=True, blank=True)

        # Counters
        view_count = models.IntegerField(default=0)
        download_count = models.IntegerField(default=0)

        class Meta:
            ordering = ["-publication_date", "-updated_at"]
            indexes = [
                models.Index(fields=["kind","state","-publication_date"]),
                models.Index(fields=["journal"]),
                models.Index(fields=["conference"]),
                models.Index(fields=["slug"]),
            ]

        def __str__(self): return self.title[:80]

        def save(self, *args, **kwargs):
            if not self.slug:
                base = slugify(self.title)[:280] or str(self.id)[:8]
                self.slug = base
                n, original = 1, base
                while Publication.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                    n += 1
                    self.slug = f"{original}-{n}"
            super().save(*args, **kwargs)

        @property
        def is_public(self):
            if self.visibility == "private": return False
            if self.visibility == "embargoed":
                return self.embargo_until is None or timezone.now() >= self.embargo_until
            return self.state == PublicationState.PUBLISHED

        def trust_chips(self):
            chips = []
            for t in self.trust_indicators.all():
                chips.append(t.get_kind_display())
            if self.is_ai_assisted:
                chips.append("AI-assisted")
            if self.license.startswith("CC-"):
                chips.append("Open Access")
            if self.retracted:
                chips.append("Retracted")
            return chips


    class PublicationVersion(TimeStampedModel):
        publication = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                         related_name="versions")
        version = models.CharField(max_length=20)
        notes = models.TextField(blank=True)
        body_snapshot = models.TextField(blank=True,
            help_text="Markdown snapshot of the publication at this version")
        published_at = models.DateTimeField(default=timezone.now)
        created_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                        on_delete=models.SET_NULL, null=True)
        class Meta:
            ordering = ["-published_at"]
            unique_together = [("publication", "version")]


    class Format(TimeStampedModel):
        publication = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                         related_name="formats")
        kind = models.CharField(max_length=20, choices=FormatKind.choices)
        file_url = models.URLField(blank=True, help_text="Where the generated file lives")
        generated_at = models.DateTimeField(null=True, blank=True)
        size_bytes = models.BigIntegerField(null=True, blank=True)
        notes = models.CharField(max_length=200, blank=True)
        class Meta: ordering = ["kind"]


    class TrustIndicator(TimeStampedModel):
        publication = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                         related_name="trust_indicators")
        kind = models.CharField(max_length=20, choices=TrustKind.choices)
        note = models.CharField(max_length=300, blank=True)
        verified_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                         on_delete=models.SET_NULL,
                                         null=True, blank=True)
        verified_at = models.DateTimeField(null=True, blank=True)
        class Meta:
            unique_together = [("publication", "kind")]
            ordering = ["kind"]


    # ---- Peer review -------------------------------------------------------
    class ReviewAssignment(TimeStampedModel):
        STATE_CHOICES = [
            ("invited","Invited"),("accepted","Accepted"),
            ("declined","Declined"),("completed","Completed"),
            ("withdrawn","Withdrawn"),
        ]
        publication = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                         related_name="review_assignments")
        reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                      related_name="review_assignments")
        state = models.CharField(max_length=20, choices=STATE_CHOICES, default="invited")
        due_date = models.DateTimeField(null=True, blank=True)
        invited_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                        on_delete=models.SET_NULL, null=True,
                                        related_name="review_invitations")
        class Meta:
            unique_together = [("publication", "reviewer")]
            ordering = ["-created_at"]


    class ReviewReport(TimeStampedModel):
        assignment = models.OneToOneField(ReviewAssignment, on_delete=models.CASCADE,
                                            related_name="report")
        summary = models.TextField(blank=True)
        strengths = models.TextField(blank=True)
        weaknesses = models.TextField(blank=True)
        major_concerns = models.TextField(blank=True)
        minor_concerns = models.TextField(blank=True)
        recommendation = models.CharField(max_length=20, choices=DecisionKind.choices,
                                           blank=True)
        criteria = models.JSONField(default=dict, blank=True,
            help_text="{'novelty': 1-5, 'rigour': 1-5, ...}")
        is_ai_assisted = models.BooleanField(default=False)
        ai_disclosure = models.TextField(blank=True)
        submitted_at = models.DateTimeField(null=True, blank=True)


    class EditorialDecision(TimeStampedModel):
        publication = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                         related_name="editorial_decisions")
        editor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name="editorial_decisions")
        decision = models.CharField(max_length=20, choices=DecisionKind.choices)
        rationale = models.TextField(blank=True)
        letter_to_authors = models.TextField(blank=True)
        decided_at = models.DateTimeField(default=timezone.now)
        class Meta:
            ordering = ["-decided_at"]


    # ---- Impact & citations ----------------------------------------------
    class Citation(TimeStampedModel):
        citing = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                    related_name="citations_out")
        cited = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                    null=True, blank=True,
                                    related_name="citations_in")
        external = models.CharField(max_length=400, blank=True,
            help_text="External citation string when `cited` is null")
        context = models.TextField(blank=True, help_text="Where and how it is cited")
        class Meta:
            ordering = ["-created_at"]


    class ImpactMetric(TimeStampedModel):
        publication = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                         related_name="impact_metrics")
        category = models.CharField(max_length=20, choices=ImpactCategory.choices)
        value = models.FloatField()
        unit = models.CharField(max_length=40, default="count")
        source_url = models.URLField(blank=True)
        notes = models.TextField(blank=True)
        recorded_at = models.DateTimeField(default=timezone.now)
        class Meta:
            ordering = ["-recorded_at"]
            indexes = [models.Index(fields=["category"])]


    # ---- AI contributions --------------------------------------------------
    class AIContribution(TimeStampedModel):
        ACTIONS = [
            ("copy_edit","Copy Edit"),
            ("fact_check","Fact Check"),
            ("summarize","Summarize"),
            ("lay_summary","Lay Summary"),
            ("translate","Translate"),
            ("review_assist","Review Assist"),
            ("metadata","Generate Metadata"),
            ("social_post","Social Post"),
            ("outline","Outline"),
        ]
        publication = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                         null=True, blank=True,
                                         related_name="ai_contributions")
        invoked_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                        on_delete=models.SET_NULL, null=True,
                                        related_name="ai_press_invocations")
        action = models.CharField(max_length=30, choices=ACTIONS)
        model = models.CharField(max_length=100)
        provider = models.CharField(max_length=100, default="ollama")
        prompt = models.TextField(blank=True)
        body = models.TextField()
        language = models.CharField(max_length=8, blank=True,
            help_text="Target language for translate")
        accepted = models.BooleanField(default=False,
            help_text="User accepted this AI suggestion")
        class Meta: ordering = ["-created_at"]


    # ---- Reputation --------------------------------------------------------
    class ReputationEvent(TimeStampedModel):
        DOMAINS = [
            ("authoring","Authoring"),("reviewing","Peer Review"),
            ("editing","Editing"),("publishing","Publishing"),
            ("fact_checking","Fact Checking"),("translation","Translation"),
        ]
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="press_reputation")
        delta = models.IntegerField()
        domain = models.CharField(max_length=20, choices=DOMAINS, default="authoring")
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

file("press/reputation.py", '''
    from django.db import transaction
    from django.db.models import Sum
    from .models import ReputationEvent

    DAILY_CAPS = {
        "publish": 40, "review_complete": 30, "edit_complete": 20,
        "fact_check_pass": 20, "translate_complete": 20,
    }

    POINTS = {
        "publish": 5, "review_complete": 4, "edit_complete": 3,
        "fact_check_pass": 3, "translate_complete": 3, "cite_received": 1,
    }

    def award(user, delta, reason, *, domain="authoring",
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

file("press/ollama_client.py", '''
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

file("press/ai.py", '''
    """Publishing AI — copy editing, fact checking, review assistance, and
    knowledge translation. Every prompt is publication-focused and takes the
    manuscript as primary context."""
    from __future__ import annotations
    import json

    from asgiref.sync import sync_to_async
    from django.utils import timezone

    from .ollama_client import OllamaClient, OllamaError
    from .models import AIContribution


    ACTIONS = {
        "copy_edit": (
            "You are a meticulous copy editor at TrustOpen Press. "
            "Correct grammar, punctuation, spelling, and awkward phrasing in "
            "the provided text. Preserve the author's voice and meaning. "
            "Output the corrected text only, followed by a bullet list of the "
            "changes you made. Use Markdown."
        ),
        "fact_check": (
            "You are a fact-checking assistant at TrustOpen Press. "
            "Analyze the provided text for factual claims. "
            "Structure your response: (1) List the specific verifiable claims "
            "identified, (2) For each, state whether it is verifiable, "
            "uncertain, or unsupported by the text, (3) Flag any claims that "
            "require citation, (4) Suggest types of sources that would verify "
            "each. Never fabricate citations. Use Markdown."
        ),
        "summarize": (
            "You are a summarization assistant at TrustOpen Press. "
            "Produce a three-layer summary of the provided text: "
            "(1) A one-sentence abstract, (2) A one-paragraph summary suitable "
            "for a general reader, (3) A longer technical summary (3–5 "
            "sentences) for a specialist. Preserve the author's claims exactly; "
            "add nothing. Use Markdown."
        ),
        "lay_summary": (
            "You are a knowledge mobilization specialist at TrustOpen Press. "
            "Produce a plain-language summary of the provided work for an "
            "audience of non-specialists. Structure: (1) What was asked, "
            "(2) What was found, (3) Why it matters, (4) What it does not "
            "claim. Avoid jargon; define unavoidable terms. Aim for grade-9 "
            "reading level. Use Markdown."
        ),
        "translate": (
            "You are a translator at TrustOpen Press. Translate the provided "
            "text faithfully into the target language specified by the user. "
            "Preserve meaning, register, and structure. Do not summarize. "
            "Flag any passages that require human review. "
            "If no target language is provided, ask for one."
        ),
        "review_assist": (
            "You are a peer-review assistant at TrustOpen Press. Help the "
            "reviewer structure a rigorous review of the provided manuscript. "
            "Address: (1) Novelty and significance, (2) Methodology and "
            "rigour, (3) Reproducibility, (4) Clarity and presentation, "
            "(5) Ethical and EDI considerations, (6) Specific issues by "
            "section, (7) Suggested recommendation (accept / minor / major / "
            "reject) with justification. Use Markdown."
        ),
        "metadata": (
            "You are a metadata specialist at TrustOpen Press. Generate "
            "publishing metadata for the provided work. Output in JSON with "
            "these keys: 'keywords' (list of 5–10), 'abstract' (2–3 sentences), "
            "'categories' (list), 'suggested_title' (concise alternative), "
            "'audience' (who it is for), 'language' (ISO code). "
            "Output JSON only — no prose."
        ),
        "social_post": (
            "You are a social-media editor at TrustOpen Press. "
            "Create three posts about the provided publication: "
            "(1) A short post for X/Twitter (280 chars), "
            "(2) A longer post for LinkedIn (500 chars), "
            "(3) A short post for Mastodon (500 chars). "
            "Each should be factual, non-sensational, and include a call to "
            "read. Use Markdown with clear section breaks."
        ),
        "outline": (
            "You are a structural editor at TrustOpen Press. Given the "
            "provided work-in-progress or abstract, propose an outline. "
            "Return: (1) Suggested structure (sections with one-line purpose "
            "each), (2) What should be expanded, (3) What is missing, "
            "(4) Where to add citations. Use Markdown."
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


    def _gather_context(*, publication=None, extra=""):
        parts = []
        if publication:
            parts.append(f"# Publication: {publication.title}")
            if publication.subtitle:
                parts.append(f"*{publication.subtitle}*")
            parts.append(f"Kind: {publication.get_kind_display()}")
            parts.append(f"State: {publication.get_state_display()}")
            authors = publication.authors or []
            if authors:
                names = ", ".join(a.get("name", "?") for a in authors)
                parts.append(f"Authors: {names}")
            if publication.abstract:
                parts.append(f"\\n## Abstract\\n{publication.abstract}")
            if publication.body:
                parts.append(f"\\n## Body\\n{publication.body}")
            if publication.keywords:
                parts.append(f"\\nKeywords: {', '.join(publication.keywords)}")
        if extra:
            parts.append(f"\\n# Additional instructions from editor\\n{extra}")
        return "\\n\\n".join(parts)


    async def stream_ai_assist(*, action, model="llama3", provider="ollama",
                                publication=None, extra="", language=""):
        if action not in ACTIONS:
            raise OllamaError(f"Unknown action: {action}")
        p = PROVIDERS.get(provider)
        if not p:
            raise OllamaError(f"Unknown provider: {provider}")

        context = await sync_to_async(_gather_context)(
            publication=publication, extra=extra,
        )
        if language:
            context = f"Target language: {language}\\n\\n{context}"

        messages = [
            {"role": "system", "content": ACTIONS[action]},
            {"role": "user", "content": context},
        ]
        async for delta in p.stream(model, messages):
            if delta:
                yield delta


    def save_ai_contribution(*, action, model, provider, prompt, text,
                             invoked_by, publication=None, language=""):
        return AIContribution.objects.create(
            action=action, model=model, provider=provider,
            prompt=prompt or "", body=text,
            invoked_by=invoked_by, publication=publication,
            language=language,
        )
''')

file("press/consumers.py", '''
    from __future__ import annotations
    import json
    from channels.db import database_sync_to_async
    from channels.generic.websocket import AsyncWebsocketConsumer
    from .ai import stream_ai_assist, save_ai_contribution
    from .models import Publication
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
            if p.get("action") != "ai_assist":
                return await self._err("Unknown action")

            assist = p.get("assist") or "summarize"
            model = (p.get("model") or "llama3").strip()
            provider = p.get("provider") or "ollama"
            pub_id = p.get("publication_id")
            extra = (p.get("extra") or "").strip()
            language = (p.get("language") or "").strip()

            pub = await self._get_publication(pub_id) if pub_id else None

            chunks = []
            try:
                await self.send(json.dumps({
                    "type": "start",
                    "assist": assist, "model": model, "provider": provider,
                }))
                async for delta in stream_ai_assist(
                    action=assist, model=model, provider=provider,
                    publication=pub, extra=extra, language=language,
                ):
                    chunks.append(delta)
                    await self.send(json.dumps({"type": "chunk", "delta": delta}))
            except OllamaError as exc:
                return await self._err(f"LLM error: {exc}")
            except Exception as exc:
                return await self._err(f"Unexpected error: {exc}")

            contrib = await self._save(assist, model, provider, extra,
                                        "".join(chunks), pub, language)
            await self.send(json.dumps({
                "type": "end", "contribution_id": str(contrib.id),
            }))

        async def _err(self, msg):
            await self.send(json.dumps({"type": "error", "message": msg}))

        @database_sync_to_async
        def _get_publication(self, pid):
            if not pid: return None
            return Publication.objects.filter(id=pid).first()

        @database_sync_to_async
        def _save(self, action, model, provider, prompt, text, pub, language):
            return save_ai_contribution(
                action=action, model=model, provider=provider,
                prompt=prompt, text=text, invoked_by=self.user,
                publication=pub, language=language,
            )


    class NoOpConsumer(AsyncWebsocketConsumer):
        async def connect(self):
            await self.accept()
            await self.close(code=4004)
''')

file("press/context_processors.py", '''
    def trustopen_context(request):
        return {"TO_SERVICE": "Press", "TO_VERSION": "1.0.0"}
''')

# ===========================================================================
# 4. press — serializers, api, views, urls, admin
# ===========================================================================

file("press/serializers.py", '''
    from rest_framework import serializers
    from .models import (
        Journal, Conference, Publication, PublicationVersion, Format,
        TrustIndicator, ReviewAssignment, ReviewReport, EditorialDecision,
        Citation, ImpactMetric, AIContribution, ReputationEvent,
    )


    class JournalSerializer(serializers.ModelSerializer):
        editor_name = serializers.CharField(source="editor_in_chief.display_name",
                                             read_only=True, default="")
        class Meta:
            model = Journal
            fields = "__all__"
            read_only_fields = ["slug"]


    class ConferenceSerializer(serializers.ModelSerializer):
        chair_name = serializers.CharField(source="program_chair.display_name",
                                            read_only=True, default="")
        class Meta:
            model = Conference
            fields = "__all__"
            read_only_fields = ["slug"]


    class TrustIndicatorSerializer(serializers.ModelSerializer):
        class Meta:
            model = TrustIndicator
            fields = "__all__"


    class FormatSerializer(serializers.ModelSerializer):
        class Meta:
            model = Format
            fields = "__all__"


    class PublicationVersionSerializer(serializers.ModelSerializer):
        class Meta:
            model = PublicationVersion
            fields = "__all__"
            read_only_fields = ["created_by"]


    class PublicationSerializer(serializers.ModelSerializer):
        trust_chips = serializers.SerializerMethodField()
        trust_indicators = TrustIndicatorSerializer(many=True, read_only=True)
        formats = FormatSerializer(many=True, read_only=True)
        journal_name = serializers.CharField(source="journal.name",
                                              read_only=True, default="")
        conference_name = serializers.CharField(source="conference.name",
                                                 read_only=True, default="")
        class Meta:
            model = Publication
            fields = ["id","kind","state","title","subtitle","abstract","slug",
                      "authors","corresponding_author","journal","journal_name",
                      "conference","conference_name","doi","isbn","issn",
                      "publication_date","language","license","keywords",
                      "category","metadata","version","retracted",
                      "retraction_note","is_ai_assisted","ai_disclosure",
                      "visibility","embargo_until","view_count","download_count",
                      "created_at","updated_at",
                      "trust_chips","trust_indicators","formats"]
            read_only_fields = ["slug","view_count","download_count",
                                "created_at","updated_at"]
        def get_trust_chips(self, obj): return obj.trust_chips()


    class PublicationDetailSerializer(PublicationSerializer):
        versions = PublicationVersionSerializer(many=True, read_only=True)
        class Meta(PublicationSerializer.Meta):
            fields = PublicationSerializer.Meta.fields + ["body","versions"]


    class ReviewAssignmentSerializer(serializers.ModelSerializer):
        reviewer_name = serializers.CharField(source="reviewer.display_name",
                                               read_only=True)
        class Meta:
            model = ReviewAssignment
            fields = "__all__"
            read_only_fields = ["invited_by"]


    class ReviewReportSerializer(serializers.ModelSerializer):
        class Meta:
            model = ReviewReport
            fields = "__all__"


    class DecisionSerializer(serializers.ModelSerializer):
        editor_name = serializers.CharField(source="editor.display_name",
                                             read_only=True)
        class Meta:
            model = EditorialDecision
            fields = "__all__"
            read_only_fields = ["editor"]


    class CitationSerializer(serializers.ModelSerializer):
        class Meta:
            model = Citation
            fields = "__all__"


    class ImpactSerializer(serializers.ModelSerializer):
        class Meta:
            model = ImpactMetric
            fields = "__all__"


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

file("press/api.py", '''
    from django.db.models import Q, Count
    from django.utils import timezone
    from rest_framework import viewsets, views, status
    from rest_framework.decorators import action
    from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
    from rest_framework.response import Response

    from .models import (
        Journal, Conference, Publication, PublicationVersion, Format,
        TrustIndicator, ReviewAssignment, ReviewReport, EditorialDecision,
        Citation, ImpactMetric, AIContribution, PublicationState,
    )
    from .reputation import award, total, POINTS
    from .serializers import (
        JournalSerializer, ConferenceSerializer, PublicationSerializer,
        PublicationDetailSerializer, TrustIndicatorSerializer, FormatSerializer,
        PublicationVersionSerializer, ReviewAssignmentSerializer,
        ReviewReportSerializer, DecisionSerializer, CitationSerializer,
        ImpactSerializer, AIContributionSerializer, ReputationSerializer,
    )


    class JournalViewSet(viewsets.ModelViewSet):
        serializer_class = JournalSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        queryset = Journal.objects.all()


    class ConferenceViewSet(viewsets.ModelViewSet):
        serializer_class = ConferenceSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        queryset = Conference.objects.all()


    class PublicationViewSet(viewsets.ModelViewSet):
        serializer_class = PublicationSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Publication.objects.select_related("journal","conference")
            # Only show published / public to non-owners
            if not self.request.user.is_authenticated:
                qs = qs.filter(state=PublicationState.PUBLISHED, visibility="public")
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
            if j := self.request.query_params.get("journal"): qs = qs.filter(journal_id=j)
            if c := self.request.query_params.get("conference"): qs = qs.filter(conference_id=c)
            if q := self.request.query_params.get("q"):
                qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q) | Q(body__icontains=q))
            return qs
        def get_serializer_class(self):
            if self.action == "retrieve": return PublicationDetailSerializer
            return PublicationSerializer
        def perform_create(self, serializer):
            p = serializer.save(corresponding_author=self.request.user)
            award(self.request.user, POINTS["publish"], "publish",
                  domain="authoring", target_type="publication", target_id=p.id)
        @action(detail=True, methods=["post"])
        def publish(self, request, pk=None):
            p = self.get_object()
            if request.user != p.corresponding_author and request.user.role not in ("staff","admin"):
                return Response({"error":"Not allowed"}, status=403)
            # Snapshot current version
            PublicationVersion.objects.create(
                publication=p, version=p.version, notes="Published",
                body_snapshot=p.body, created_by=request.user,
            )
            p.state = PublicationState.PUBLISHED
            if not p.publication_date: p.publication_date = timezone.localdate()
            p.save(update_fields=["state","publication_date","updated_at"])
            return Response(PublicationSerializer(p).data)


    class ReviewAssignmentViewSet(viewsets.ModelViewSet):
        serializer_class = ReviewAssignmentSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self):
            return ReviewAssignment.objects.filter(reviewer=self.request.user) | \\
                   ReviewAssignment.objects.filter(publication__corresponding_author=self.request.user)
        def perform_create(self, serializer):
            serializer.save(invited_by=self.request.user)


    class ReviewReportViewSet(viewsets.ModelViewSet):
        serializer_class = ReviewReportSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self):
            return ReviewReport.objects.filter(assignment__reviewer=self.request.user)
        def perform_create(self, serializer):
            r = serializer.save(submitted_at=timezone.now())
            award(self.request.user, POINTS["review_complete"], "review_complete",
                  domain="reviewing", target_type="review_report", target_id=r.id)


    class DecisionViewSet(viewsets.ModelViewSet):
        serializer_class = DecisionSerializer
        permission_classes = [IsAuthenticated]
        queryset = EditorialDecision.objects.all()
        def perform_create(self, serializer):
            serializer.save(editor=self.request.user)


    class CitationViewSet(viewsets.ModelViewSet):
        serializer_class = CitationSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        queryset = Citation.objects.all()


    class ImpactViewSet(viewsets.ModelViewSet):
        serializer_class = ImpactSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = ImpactMetric.objects.all()
            if c := self.request.query_params.get("category"): qs = qs.filter(category=c)
            return qs


    class TrustIndicatorViewSet(viewsets.ModelViewSet):
        serializer_class = TrustIndicatorSerializer
        permission_classes = [IsAuthenticated]
        queryset = TrustIndicator.objects.all()


    class AIContributionViewSet(viewsets.ReadOnlyModelViewSet):
        serializer_class = AIContributionSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self):
            return AIContribution.objects.filter(invoked_by=self.request.user)


    class MeView(views.APIView):
        permission_classes = [IsAuthenticated]
        def get(self, request):
            return Response({
                "uuid": str(request.user.pk),
                "username": request.user.username,
                "display_name": request.user.display_name,
                "press_role": request.user.press_role,
                "orcid": request.user.orcid,
                "reputation": {
                    "total": total(request.user),
                    "authoring": total(request.user, "authoring"),
                    "reviewing": total(request.user, "reviewing"),
                    "editing": total(request.user, "editing"),
                    "publishing": total(request.user, "publishing"),
                },
            })
''')

file("press/views.py", '''
    import asyncio
    from django.contrib.auth.decorators import login_required
    from django.db.models import Count, Sum, Q
    from django.http import Http404
    from django.shortcuts import render, get_object_or_404, redirect
    from django.utils import timezone

    from accounts.models import User
    from .models import (
        Journal, Conference, Publication, PublicationVersion, Format,
        TrustIndicator, ReviewAssignment, ReviewReport, EditorialDecision,
        Citation, ImpactMetric, PublicationKind, PublicationState, TrustKind,
        ImpactCategory, ReviewModel,
    )
    from .ollama_client import OllamaClient
    from .reputation import award, POINTS


    RIBBON = [
        # (slug, label, url, accent)
        ("journals",     "Journals",     "/journals/",     "#111827"),
        ("conferences",  "Conferences",  "/conferences/",  "#991B1B"),
        ("news",         "News",         "/news/",         "#111827"),
        ("books",        "Books",        "/books/",        "#991B1B"),
        ("magazines",    "Magazines",    "/magazines/",    "#111827"),
        ("research",     "Research→Public","/dissemination/","#CA8A04"),
        ("education",    "Education",    "/education/",    "#111827"),
        ("creative",     "Creative",     "/creative/",     "#991B1B"),
        ("community",    "Community",    "/community/",    "#111827"),
    ]

    KIND_MAP = {
        "journals":     PublicationKind.JOURNAL_ARTICLE,
        "conferences":  PublicationKind.CONFERENCE_PAPER,
        "news":         PublicationKind.NEWS,
        "books":        PublicationKind.BOOK,
        "magazines":    PublicationKind.MAGAZINE,
        "research":     PublicationKind.RESEARCH_DISSEM,
        "education":    PublicationKind.OER,
        "creative":     PublicationKind.CREATIVE,
        "community":    PublicationKind.COMMUNITY,
    }

    LABELS = {
        "journals":     "Journals",
        "conferences":  "Conferences",
        "news":         "News &amp; Journalism",
        "books":        "Books",
        "magazines":    "Magazines",
        "research":     "Research Dissemination",
        "education":    "Educational Publishing",
        "creative":     "Creative Writing",
        "community":    "Community Publishing",
    }


    def _models():
        try: return asyncio.run(OllamaClient().list_model_names())
        except Exception: return ["llama3"]


    def _ctx(request, active_slug):
        return {"ribbon": RIBBON, "active_slug": active_slug,
                "models": _models(), "labels": LABELS}


    def home(request):
        stats = {
            "publications":  Publication.objects.filter(state="published").count(),
            "journals":      Journal.objects.count(),
            "conferences":   Conference.objects.count(),
            "authors":       User.objects.filter(press_role="author").count(),
        }
        recent = Publication.objects.filter(
            state="published", visibility="public"
        ).select_related("journal").order_by("-publication_date")[:9]
        return render(request, "press/home.html", {
            **_ctx(request, "home"),
            "stats": stats, "recent": recent,
        })


    # ---- App landing (per kind) ------------------------------------------
    def app_view(request, kind_slug):
        if kind_slug not in KIND_MAP:
            raise Http404
        kind = KIND_MAP[kind_slug]
        qs = Publication.objects.filter(kind=kind, state="published",
                                         visibility="public").select_related("journal","conference")
        if q := request.GET.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
        if l := request.GET.get("language"):
            qs = qs.filter(language=l)
        return render(request, "press/app_list.html", {
            **_ctx(request, kind_slug),
            "kind_slug": kind_slug, "kind": kind,
            "label": LABELS[kind_slug], "publications": qs,
            "filter_q": q or "", "filter_language": l or "",
        })


    def journal_list(request):
        journals = Journal.objects.annotate(
            n_publications=Count("publications", distinct=True)).order_by("name")
        return render(request, "press/journal_list.html", {
            **_ctx(request, "journals"), "journals": journals,
        })


    def journal_detail(request, slug):
        journal = get_object_or_404(Journal, slug=slug)
        pubs = journal.publications.filter(state="published", visibility="public")
        return render(request, "press/journal_detail.html", {
            **_ctx(request, "journals"), "journal": journal, "publications": pubs,
        })


    def conference_list(request):
        conferences = Conference.objects.all()
        return render(request, "press/conference_list.html", {
            **_ctx(request, "conferences"), "conferences": conferences,
        })


    def conference_detail(request, slug, year):
        conf = get_object_or_404(Conference, slug=slug, year=year)
        pubs = conf.publications.filter(state="published", visibility="public")
        return render(request, "press/conference_detail.html", {
            **_ctx(request, "conferences"), "conference": conf, "publications": pubs,
        })


    # ---- Publication detail --------------------------------------------
    def publication_detail(request, slug):
        pub = get_object_or_404(Publication, slug=slug)
        if not pub.is_public and (
            not request.user.is_authenticated or
            (request.user != pub.corresponding_author and request.user.role not in ("staff","admin"))
        ):
            raise Http404
        Publication.objects.filter(pk=pub.pk).update(view_count=pub.view_count + 1)

        citations_out = pub.citations_out.select_related("cited")
        citations_in  = pub.citations_in.select_related("citing")
        reviews = []
        if request.user.is_authenticated and (
            request.user == pub.corresponding_author or request.user.role in ("staff","admin")
        ):
            reviews = pub.review_assignments.select_related("reviewer","report")
        decisions = pub.editorial_decisions.select_related("editor")
        impact = pub.impact_metrics.all()
        ai_history = pub.ai_contributions.select_related("invoked_by")[:10]

        return render(request, "press/publication_detail.html", {
            **_ctx(request, "detail"),
            "publication": pub,
            "citations_out": citations_out,
            "citations_in": citations_in,
            "reviews": reviews,
            "decisions": decisions,
            "impact": impact,
            "ai_history": ai_history,
        })


    # ---- Authoring ------------------------------------------------------
    @login_required
    def publication_create(request, kind_slug):
        if kind_slug not in KIND_MAP:
            raise Http404
        kind = KIND_MAP[kind_slug]
        if request.method == "POST":
            authors = [{"name": request.user.display_name,
                        "affiliation": request.user.display_affiliation,
                        "orcid": request.user.orcid, "order": 1}]
            extra_authors = (request.POST.get("co_authors") or "").strip()
            if extra_authors:
                for i, name in enumerate(extra_authors.split(","), start=2):
                    name = name.strip()
                    if name:
                        authors.append({"name": name, "order": i})
            pub = Publication.objects.create(
                kind=kind,
                title=request.POST.get("title", "").strip(),
                subtitle=request.POST.get("subtitle", "").strip(),
                abstract=request.POST.get("abstract", "").strip(),
                body=request.POST.get("body", "").strip(),
                authors=authors,
                corresponding_author=request.user,
                journal_id=request.POST.get("journal") or None,
                conference_id=request.POST.get("conference") or None,
                language=request.POST.get("language", "en"),
                license=request.POST.get("license", "CC-BY-4.0"),
                keywords=[k.strip().lower() for k in
                          (request.POST.get("keywords") or "").split(",") if k.strip()],
                is_ai_assisted=request.POST.get("is_ai_assisted") == "on",
                ai_disclosure=request.POST.get("ai_disclosure", "").strip(),
                state=PublicationState.DRAFT,
            )
            award(request.user, POINTS["publish"], "publish",
                  domain="authoring", target_type="publication", target_id=pub.id)
            return redirect("press-publication-detail", slug=pub.slug)
        return render(request, "press/publication_form.html", {
            **_ctx(request, kind_slug),
            "kind_slug": kind_slug, "kind": kind,
            "label": LABELS[kind_slug],
            "journals": Journal.objects.all(),
            "conferences": Conference.objects.all(),
        })


    @login_required
    def publication_edit(request, slug):
        pub = get_object_or_404(Publication, slug=slug)
        if request.user != pub.corresponding_author and request.user.role not in ("staff","admin"):
            raise Http404
        if request.method == "POST":
            # Snapshot old version
            if pub.version and pub.body:
                PublicationVersion.objects.get_or_create(
                    publication=pub, version=pub.version,
                    defaults={"body_snapshot": pub.body, "notes": "Auto-snapshot before edit"},
                )
            pub.title = request.POST.get("title", pub.title).strip()
            pub.subtitle = request.POST.get("subtitle", pub.subtitle).strip()
            pub.abstract = request.POST.get("abstract", pub.abstract).strip()
            pub.body = request.POST.get("body", pub.body).strip()
            pub.language = request.POST.get("language", pub.language)
            pub.license = request.POST.get("license", pub.license)
            pub.keywords = [k.strip().lower() for k in
                            (request.POST.get("keywords") or "").split(",") if k.strip()]
            pub.is_ai_assisted = request.POST.get("is_ai_assisted") == "on"
            pub.ai_disclosure = request.POST.get("ai_disclosure", "").strip()
            # Bump version
            major, _, minor = (pub.version or "1.0").partition(".")
            try: new_minor = int(minor or "0") + 1
            except ValueError: new_minor = 1
            pub.version = f"{major or '1'}.{new_minor}"
            pub.save()
            return redirect("press-publication-detail", slug=pub.slug)
        return render(request, "press/publication_edit.html", {
            **_ctx(request, "detail"), "publication": pub,
        })


    # ---- Peer review ----------------------------------------------------
    @login_required
    def my_reviews(request):
        assigns = ReviewAssignment.objects.filter(reviewer=request.user
            ).select_related("publication")
        return render(request, "press/my_reviews.html", {
            **_ctx(request, "detail"), "assignments": assigns,
        })


    @login_required
    def review_workspace(request, assignment_id):
        assignment = get_object_or_404(ReviewAssignment, id=assignment_id,
                                         reviewer=request.user)
        if request.method == "POST":
            report, _ = ReviewReport.objects.get_or_create(assignment=assignment)
            report.summary = request.POST.get("summary", "").strip()
            report.strengths = request.POST.get("strengths", "").strip()
            report.weaknesses = request.POST.get("weaknesses", "").strip()
            report.major_concerns = request.POST.get("major_concerns", "").strip()
            report.minor_concerns = request.POST.get("minor_concerns", "").strip()
            report.recommendation = request.POST.get("recommendation", "")
            report.criteria = {
                "novelty": int(request.POST.get("c_novelty") or 3),
                "rigour": int(request.POST.get("c_rigour") or 3),
                "clarity": int(request.POST.get("c_clarity") or 3),
                "significance": int(request.POST.get("c_significance") or 3),
            }
            report.is_ai_assisted = request.POST.get("is_ai_assisted") == "on"
            report.ai_disclosure = request.POST.get("ai_disclosure", "").strip()
            report.submitted_at = timezone.now()
            report.save()
            assignment.state = "completed"
            assignment.save(update_fields=["state","updated_at"])
            award(request.user, POINTS["review_complete"], "review_complete",
                  domain="reviewing", target_type="review_report", target_id=report.id)
            return redirect("press-my-reviews")
        report = getattr(assignment, "report", None)
        return render(request, "press/review_workspace.html", {
            **_ctx(request, "detail"),
            "assignment": assignment, "report": report,
        })


    # ---- Editorial ------------------------------------------------------
    @login_required
    def editorial_queue(request):
        if request.user.role not in ("staff","admin") and request.user.press_role != "editor":
            raise Http404
        queue = Publication.objects.filter(
            state__in=[PublicationState.SUBMITTED, PublicationState.UNDER_REVIEW,
                        PublicationState.REVISIONS, PublicationState.ACCEPTED]
        ).select_related("journal","conference")
        return render(request, "press/editorial_queue.html", {
            **_ctx(request, "detail"), "queue": queue,
        })


    # ---- AI workbench ---------------------------------------------------
    @login_required
    def ai_workbench(request):
        recent = AIContribution.objects.filter(
            invoked_by=request.user).order_by("-created_at")[:15]
        return render(request, "press/ai_workbench.html", {
            **_ctx(request, "detail"), "history": recent,
        })


    # ---- Impact & analytics --------------------------------------------
    def impact_dashboard(request):
        by_cat = list(ImpactMetric.objects.values("category").annotate(
            total=Sum("value"), n=Count("id")).order_by("-total"))
        recent = ImpactMetric.objects.select_related("publication").order_by("-recorded_at")[:20]
        return render(request, "press/impact.html", {
            **_ctx(request, "detail"), "by_category": by_cat, "recent": recent,
        })


    def analytics(request):
        stats = {
            "publications":  Publication.objects.filter(state="published").count(),
            "journals":      Journal.objects.count(),
            "conferences":   Conference.objects.count(),
            "authors":       User.objects.filter(press_role="author").count(),
            "reviewers":     User.objects.filter(press_role="reviewer").count(),
            "citations":     Citation.objects.count(),
        }
        by_kind = list(Publication.objects.filter(state="published")
                       .values("kind").annotate(n=Count("id")).order_by("-n"))
        top_publications = Publication.objects.filter(state="published"
            ).order_by("-view_count")[:10]
        return render(request, "press/analytics.html", {
            **_ctx(request, "detail"),
            "stats": stats, "by_kind": by_kind, "top_publications": top_publications,
        })
''')

file("press/urls.py", '''
    from django.urls import path, include
    from rest_framework.routers import DefaultRouter
    from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
    from . import views, api

    router = DefaultRouter()
    router.register(r"journals",       api.JournalViewSet,       basename="api-journal")
    router.register(r"conferences",    api.ConferenceViewSet,    basename="api-conference")
    router.register(r"publications",   api.PublicationViewSet,   basename="api-publication")
    router.register(r"reviews",        api.ReviewAssignmentViewSet, basename="api-review")
    router.register(r"review-reports", api.ReviewReportViewSet,  basename="api-review-report")
    router.register(r"decisions",      api.DecisionViewSet,      basename="api-decision")
    router.register(r"citations",      api.CitationViewSet,      basename="api-citation")
    router.register(r"impact",         api.ImpactViewSet,        basename="api-impact")
    router.register(r"trust",          api.TrustIndicatorViewSet,basename="api-trust")
    router.register(r"ai-history",     api.AIContributionViewSet,basename="api-ai-history")

    urlpatterns = [
        path("", views.home, name="press-home"),
        path("analytics/", views.analytics, name="press-analytics"),
        path("impact/", views.impact_dashboard, name="press-impact"),

        # Per-kind listings
        path("journals/", views.journal_list, name="press-journal-list"),
        path("journals/<slug:slug>/", views.journal_detail, name="press-journal-detail"),
        path("conferences/", views.conference_list, name="press-conference-list"),
        path("conferences/<slug:slug>/<int:year>/", views.conference_detail, name="press-conference-detail"),

        path("news/", views.app_view, {"kind_slug": "news"}, name="press-news"),
        path("books/", views.app_view, {"kind_slug": "books"}, name="press-books"),
        path("magazines/", views.app_view, {"kind_slug": "magazines"}, name="press-magazines"),
        path("dissemination/", views.app_view, {"kind_slug": "research"}, name="press-dissem"),
        path("education/", views.app_view, {"kind_slug": "education"}, name="press-education"),
        path("creative/", views.app_view, {"kind_slug": "creative"}, name="press-creative"),
        path("community/", views.app_view, {"kind_slug": "community"}, name="press-community"),

        # Publication detail (shared across kinds)
        path("p/<slug:slug>/", views.publication_detail, name="press-publication-detail"),
        path("p/<slug:slug>/edit/", views.publication_edit, name="press-publication-edit"),
        path("publish/<slug:kind_slug>/new/", views.publication_create, name="press-publication-create"),

        # Review & editorial
        path("my-reviews/", views.my_reviews, name="press-my-reviews"),
        path("my-reviews/<uuid:assignment_id>/", views.review_workspace, name="press-review-workspace"),
        path("editorial/", views.editorial_queue, name="press-editorial"),

        # AI
        path("ai/", views.ai_workbench, name="press-ai-workbench"),

        # API
        path("api/v1/", include(router.urls)),
        path("api/v1/me/", api.MeView.as_view(), name="press-api-me"),
        path("api/v1/schema/", SpectacularAPIView.as_view(), name="press-schema"),
        path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="press-schema"), name="press-swagger"),
    ]
''')

file("press/admin.py", '''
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
''')

# ===========================================================================
# 5. Templates (newspaper-style)
# ===========================================================================

file("templates/base.html", '''
    <!DOCTYPE html>
    <html lang="en" data-theme="light">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <meta name="csrf-token" content="{{ csrf_token }}">
      <meta name="description" content="TrustOpen Press — AI-enabled publishing, dissemination, peer review, and knowledge mobilization.">
      <title>{% block title %}TrustOpen Press{% endblock %}</title>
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
      <link rel="stylesheet" href="{% static 'css/press.css' %}">
      <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.css">
      <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.9.0/build/styles/github-dark.min.css">
      {% block extra_head %}{% endblock %}
    </head>
    <body>
      <a class="skip-link" href="#main">Skip to main content</a>

      <header class="site-header">
        <div class="container site-header__inner">
          <a class="brand" href="/" aria-label="TrustOpen Press home">
            <svg class="brand__mark" viewBox="0 0 40 40" aria-hidden="true">
              <rect width="40" height="40" rx="4" fill="var(--primary)"/>
              <path d="M8 12h24M8 20h24M8 28h16" stroke="var(--secondary)" stroke-width="2.5" stroke-linecap="round"/>
            </svg>
            <span class="brand__text">
              <span class="brand__name">TrustOpen <span class="brand__accent">Press</span></span>
              <span class="brand__tagline">Open publishing for a wider public</span>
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
              <a class="btn btn--ghost btn--sm" href="{% url 'press-my-reviews' %}">Reviews</a>
              <a class="btn btn--ghost btn--sm" href="{% url 'press-ai-workbench' %}">AI</a>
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
          &copy; {% now "Y" %} TrustOpen Press &middot; AGPL-3.0 &middot;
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

file("templates/press/partials/ribbon.html", '''
    {% comment %}
    9-app ribbon for TrustOpen Press — editorial sections.
    {% endcomment %}
    <nav class="press-ribbon" aria-label="Press sections">
      {% for slug, label, url, accent in ribbon %}
      <a href="{{ url }}"
         class="press-app {% if active_slug == slug %}is-current{% endif %}"
         style="--app-accent:{{ accent }}">{{ label }}</a>
      {% endfor %}
    </nav>
''')

file("templates/press/partials/trust_chips.html", '''
    {% comment %}
    Renders the trust chips for a publication.
    Usage: {% include "press/partials/trust_chips.html" with pub=publication %}
    {% endcomment %}
    {% if pub.retracted %}
      <span class="trust-chip trust-chip--retracted" title="Retracted publication">⚠ Retracted</span>
    {% else %}
      {% if pub.state == "published" %}<span class="trust-chip trust-chip--published" title="Published">✓ Published</span>{% endif %}
      {% for t in pub.trust_indicators.all %}
        {% if t.kind == "peer_reviewed" %}<span class="trust-chip trust-chip--peer-reviewed" title="Peer reviewed">🟢 Peer-reviewed</span>
        {% elif t.kind == "verified" %}<span class="trust-chip trust-chip--verified" title="Verified">✓ Verified</span>
        {% elif t.kind == "open_access" %}<span class="trust-chip trust-chip--open-access" title="Open access">🔓 Open Access</span>
        {% elif t.kind == "preprint" %}<span class="trust-chip trust-chip--preprint" title="Preprint">📄 Preprint</span>
        {% elif t.kind == "correction" %}<span class="trust-chip trust-chip--correction" title="Correction issued">⚠ Correction</span>
        {% endif %}
      {% endfor %}
      {% if pub.is_ai_assisted %}<span class="trust-chip trust-chip--ai" title="AI-assisted content">🤖 AI-assisted</span>{% endif %}
      {% if pub.license and pub.license|slice:":3" == "CC-" %}<span class="trust-chip trust-chip--open-access" title="{{ pub.license }}">🔓 {{ pub.license }}</span>{% endif %}
    {% endif %}
''')

file("templates/press/partials/byline.html", '''
    <div class="byline">
      {% with authors=pub.authors %}
        {% if authors %}
          {% for a in authors %}
            {% if not forloop.first %}<span class="byline__sep">·</span>{% endif %}
            <span class="byline__author">{{ a.name }}{% if a.affiliation %}<span class="byline__affil">{{ a.affiliation }}</span>{% endif %}</span>
          {% endfor %}
        {% endif %}
      {% endwith %}
      {% if pub.publication_date %}<span class="byline__date">{{ pub.publication_date|date:"F j, Y" }}</span>{% endif %}
    </div>
''')

file("templates/accounts/login.html", '''
    {% extends "base.html" %}
    {% block title %}Sign in · TrustOpen Press{% endblock %}
    {% block content %}
    <section class="section">
      <div class="container container--narrow">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Welcome back</p>
          <h1 class="section__title">Sign in</h1>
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
    {% block title %}Create account · TrustOpen Press{% endblock %}
    {% block content %}
    <section class="section">
      <div class="container container--narrow">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Get started</p>
          <h1 class="section__title">Create your press account</h1>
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
    You requested a password reset for your TrustOpen Press account.
    Visit: {{ protocol }}://{{ domain }}{% url 'password_reset_confirm' uidb64=uid token=token %}
''')

file("templates/press/home.html", '''
    {% extends "base.html" %}
    {% load static %}
    {% block title %}TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}

    <section class="press-masthead">
      <div class="container">
        <p class="press-masthead__kicker">TrustOpen · Est. MMXXV</p>
        <h1 class="press-masthead__title">The Public Record</h1>
        <p class="press-masthead__sub">An AI-enabled publishing ecosystem for open knowledge.</p>
        <div class="press-masthead__rule"></div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Sections</p>
          <h2 class="section__title">Nine forms of publishing</h2>
        </div>
        <div class="press-sections">
          <a class="press-section" href="/journals/" style="--sec:#111827">
            <span class="press-section__label">I</span>
            <h3>Journals</h3>
            <p>Peer-reviewed scholarship across every discipline.</p>
          </a>
          <a class="press-section" href="/conferences/" style="--sec:#991B1B">
            <span class="press-section__label">II</span>
            <h3>Conferences</h3>
            <p>Proceedings, workshops, and best-paper selections.</p>
          </a>
          <a class="press-section" href="/news/" style="--sec:#111827">
            <span class="press-section__label">III</span>
            <h3>News</h3>
            <p>Responsible journalism with source transparency.</p>
          </a>
          <a class="press-section" href="/books/" style="--sec:#991B1B">
            <span class="press-section__label">IV</span>
            <h3>Books</h3>
            <p>Academic, trade, and technical books.</p>
          </a>
          <a class="press-section" href="/magazines/" style="--sec:#111827">
            <span class="press-section__label">V</span>
            <h3>Magazines</h3>
            <p>Periodicals, thematic issues, and reader communities.</p>
          </a>
          <a class="press-section" href="/dissemination/" style="--sec:#CA8A04">
            <span class="press-section__label">VI</span>
            <h3>Research → Public</h3>
            <p>Lay summaries, policy briefs, executive summaries.</p>
          </a>
          <a class="press-section" href="/education/" style="--sec:#111827">
            <span class="press-section__label">VII</span>
            <h3>Education</h3>
            <p>Open educational resources, textbooks, course materials.</p>
          </a>
          <a class="press-section" href="/creative/" style="--sec:#991B1B">
            <span class="press-section__label">VIII</span>
            <h3>Creative</h3>
            <p>Novels, short stories, poetry, scripts.</p>
          </a>
          <a class="press-section" href="/community/" style="--sec:#111827">
            <span class="press-section__label">IX</span>
            <h3>Community</h3>
            <p>Municipal newsletters, association updates, citizen journalism.</p>
          </a>
        </div>
      </div>
    </section>

    {% if recent %}
    <section class="section section--rule">
      <div class="container">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Recently published</p>
          <h2 class="section__title">From the wire</h2>
        </div>
        <div class="press-feed">
          {% for p in recent %}
          <article class="press-feed__item">
            <a href="{% url 'press-publication-detail' p.slug %}" class="press-feed__link">
              <p class="press-feed__kicker">{{ p.get_kind_display }}{% if p.journal %} · {{ p.journal.name }}{% endif %}</p>
              <h3 class="press-feed__headline">{{ p.title }}</h3>
              {% if p.abstract %}<p class="press-feed__lede">{{ p.abstract|truncatechars:200 }}</p>{% endif %}
              <div class="press-feed__byline">
                {% with authors=p.authors|slice:":2" %}
                  {% for a in authors %}{{ a.name }}{% if not forloop.last %}, {% endif %}{% endfor %}
                  {% if p.authors|length > 2 %} et al.{% endif %}
                {% endwith %}
                {% if p.publication_date %} · {{ p.publication_date|date:"M j, Y" }}{% endif %}
              </div>
              <div class="press-feed__chips">{% include "press/partials/trust_chips.html" with pub=p %}</div>
            </a>
          </article>
          {% endfor %}
        </div>
      </div>
    </section>
    {% endif %}

    <section class="section section--stats">
      <div class="container">
        <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(140px,1fr))">
          <div class="stat"><p class="stat__value">{{ stats.publications }}</p><p class="stat__label">Publications</p></div>
          <div class="stat"><p class="stat__value">{{ stats.journals }}</p><p class="stat__label">Journals</p></div>
          <div class="stat"><p class="stat__value">{{ stats.conferences }}</p><p class="stat__label">Conferences</p></div>
          <div class="stat"><p class="stat__value">{{ stats.authors }}</p><p class="stat__label">Authors</p></div>
        </div>
      </div>
    </section>
    {% endblock %}
''')

file("templates/press/app_list.html", '''
    {% extends "base.html" %}
    {% block title %}{{ label }} · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}

    <section class="press-section-head">
      <div class="container">
        <nav class="breadcrumb"><a href="/">Press</a> › {{ label }}</nav>
        <h1 class="press-section-title">{{ label }}</h1>
      </div>
    </section>

    <div class="container" style="padding-block:var(--space-lg) var(--space-2xl)">
      <form method="get" class="filter-bar">
        <input type="search" name="q" value="{{ filter_q }}" placeholder="Search title or abstract…" style="flex:1">
        <button class="btn btn--primary btn--sm" type="submit">Search</button>
        {% if user.is_authenticated %}
        <a class="btn btn--outline btn--sm" href="{% url 'press-publication-create' kind_slug %}" style="margin-left:auto">+ New</a>
        {% endif %}
      </form>

      <div class="press-feed">
        {% for p in publications %}
        <article class="press-feed__item">
          <a href="{% url 'press-publication-detail' p.slug %}" class="press-feed__link">
            <p class="press-feed__kicker">
              {% if p.journal %}{{ p.journal.name }}{% elif p.conference %}{{ p.conference.name }}{% endif %}
            </p>
            <h3 class="press-feed__headline">{{ p.title }}</h3>
            {% if p.abstract %}<p class="press-feed__lede">{{ p.abstract|truncatechars:240 }}</p>{% endif %}
            <div class="press-feed__byline">
              {% with authors=p.authors|slice:":2" %}
                {% for a in authors %}{{ a.name }}{% if not forloop.last %}, {% endif %}{% endfor %}
                {% if p.authors|length > 2 %} et al.{% endif %}
              {% endwith %}
              {% if p.publication_date %} · {{ p.publication_date|date:"M j, Y" }}{% endif %}
            </div>
            <div class="press-feed__chips">{% include "press/partials/trust_chips.html" with pub=p %}</div>
          </a>
        </article>
        {% empty %}
        <p class="empty-state">No publications yet.{% if user.is_authenticated %} <a href="{% url 'press-publication-create' kind_slug %}">Publish the first one.</a>{% endif %}</p>
        {% endfor %}
      </div>
    </div>
    {% endblock %}
''')

file("templates/press/journal_list.html", '''
    {% extends "base.html" %}
    {% block title %}Journals · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Press</a> › Journals</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Section I</p>
        <h1 class="section__title">Journals</h1>
        <p class="section__lead">Peer-reviewed scholarly journals across every discipline.</p>
      </div>
      <div class="press-feed">
        {% for j in journals %}
        <article class="press-feed__item">
          <a href="{% url 'press-journal-detail' j.slug %}" class="press-feed__link">
            <p class="press-feed__kicker">{{ j.review_model|title }} · {% if j.open_access %}Open Access{% else %}Subscription{% endif %}</p>
            <h3 class="press-feed__headline">{{ j.name }}</h3>
            {% if j.description %}<p class="press-feed__lede">{{ j.description|truncatechars:200 }}</p>{% endif %}
            <div class="press-feed__byline">{{ j.n_publications }} publication{{ j.n_publications|pluralize }}{% if j.editor_in_chief %} · Edited by {{ j.editor_in_chief.display_name }}{% endif %}</div>
          </a>
        </article>
        {% empty %}
        <p class="empty-state">No journals yet.</p>
        {% endfor %}
      </div>
    </div>
    {% endblock %}
''')

file("templates/press/journal_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ journal.name }} · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <section class="press-section-head">
      <div class="container">
        <nav class="breadcrumb"><a href="/">Press</a> › <a href="/journals/">Journals</a> › {{ journal.name }}</nav>
        <h1 class="press-section-title">{{ journal.name }}</h1>
        <p class="press-section-sub">
          {{ journal.review_model|title }} review
          {% if journal.open_access %}· Open Access{% endif %}
          {% if journal.issn %}· ISSN {{ journal.issn }}{% endif %}
          {% if journal.founded_year %}· Founded {{ journal.founded_year }}{% endif %}
        </p>
      </div>
    </section>
    <div class="container" style="padding-block:var(--space-lg) var(--space-2xl)">
      {% if journal.description %}
      <div class="publication-prose">
        <p>{{ journal.description }}</p>
      </div>
      {% endif %}

      <h2 style="margin-top:var(--space-xl)">Publications</h2>
      <div class="press-feed">
        {% for p in publications %}
        <article class="press-feed__item">
          <a href="{% url 'press-publication-detail' p.slug %}" class="press-feed__link">
            <p class="press-feed__kicker">{{ p.get_kind_display }}</p>
            <h3 class="press-feed__headline">{{ p.title }}</h3>
            {% if p.abstract %}<p class="press-feed__lede">{{ p.abstract|truncatechars:200 }}</p>{% endif %}
            <div class="press-feed__chips">{% include "press/partials/trust_chips.html" with pub=p %}</div>
          </a>
        </article>
        {% empty %}
        <p class="empty-state">No publications yet.</p>
        {% endfor %}
      </div>
    </div>
    {% endblock %}
''')

file("templates/press/conference_list.html", '''
    {% extends "base.html" %}
    {% block title %}Conferences · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Press</a> › Conferences</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Section II</p>
        <h1 class="section__title">Conferences</h1>
        <p class="section__lead">Proceedings, workshops, and best-paper selections.</p>
      </div>
      <div class="press-feed">
        {% for c in conferences %}
        <article class="press-feed__item">
          <a href="{% url 'press-conference-detail' c.slug c.year %}" class="press-feed__link">
            <p class="press-feed__kicker">{{ c.year }}{% if c.location %} · {{ c.location }}{% endif %}</p>
            <h3 class="press-feed__headline">{{ c.name }}</h3>
            {% if c.description %}<p class="press-feed__lede">{{ c.description|truncatechars:200 }}</p>{% endif %}
            <div class="press-feed__byline">
              {% if c.program_chair %}Chair: {{ c.program_chair.display_name }} · {% endif %}
              {% if c.proceedings_published %}Proceedings published{% else %}Proceedings pending{% endif %}
            </div>
          </a>
        </article>
        {% empty %}
        <p class="empty-state">No conferences yet.</p>
        {% endfor %}
      </div>
    </div>
    {% endblock %}
''')

file("templates/press/conference_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ conference.name }} · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <section class="press-section-head">
      <div class="container">
        <nav class="breadcrumb"><a href="/">Press</a> › <a href="/conferences/">Conferences</a> › {{ conference.name }}</nav>
        <h1 class="press-section-title">{{ conference.name }} ({{ conference.year }})</h1>
        {% if conference.location %}<p class="press-section-sub">{{ conference.location }}</p>{% endif %}
      </div>
    </section>
    <div class="container" style="padding-block:var(--space-lg) var(--space-2xl)">
      {% if conference.call_for_papers %}
      <section>
        <h2>Call for papers</h2>
        <div class="publication-prose">
          <script type="text/plain" class="bubble__source">{{ conference.call_for_papers }}</script>
          <div class="bubble__content"></div>
        </div>
      </section>
      {% endif %}

      <h2 style="margin-top:var(--space-xl)">Proceedings</h2>
      <div class="press-feed">
        {% for p in publications %}
        <article class="press-feed__item">
          <a href="{% url 'press-publication-detail' p.slug %}" class="press-feed__link">
            <h3 class="press-feed__headline">{{ p.title }}</h3>
            {% if p.abstract %}<p class="press-feed__lede">{{ p.abstract|truncatechars:200 }}</p>{% endif %}
            <div class="press-feed__chips">{% include "press/partials/trust_chips.html" with pub=p %}</div>
          </a>
        </article>
        {% empty %}
        <p class="empty-state">No papers published yet.</p>
        {% endfor %}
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
    })();
    </script>
    {% endblock %}
''')

file("templates/press/publication_detail.html", '''
    {% extends "base.html" %}
    {% load static %}
    {% block title %}{{ publication.title }} · TrustOpen Press{% endblock %}

    {% block extra_head %}
    <style>
      .pub-grid { display: grid; grid-template-columns: minmax(0, 1fr) 340px;
                  gap: var(--space-2xl); padding-block: var(--space-lg) var(--space-2xl); }
      @media (max-width: 1100px) { .pub-grid { grid-template-columns: 1fr; } }
    </style>
    {% endblock %}

    {% block content %}
    {% include "press/partials/ribbon.html" %}

    <div class="container pub-grid">
      <main>
        <article class="publication-header">
          <p class="publication-kicker">
            {{ publication.get_kind_display }}
            {% if publication.journal %} · <a href="{% url 'press-journal-detail' publication.journal.slug %}">{{ publication.journal.name }}</a>{% endif %}
            {% if publication.conference %} · {{ publication.conference.name }}{% endif %}
          </p>
          <h1 class="publication-title">{{ publication.title }}</h1>
          {% if publication.subtitle %}<p class="publication-subtitle">{{ publication.subtitle }}</p>{% endif %}
          {% include "press/partials/byline.html" with pub=publication %}
          <div class="press-feed__chips">{% include "press/partials/trust_chips.html" with pub=publication %}</div>
        </article>

        {% if publication.abstract %}
        <section class="publication-section">
          <h2 class="publication-section__head">Abstract</h2>
          <div class="publication-prose publication-prose--abstract">
            <script type="text/plain" class="bubble__source">{{ publication.abstract }}</script>
            <div class="bubble__content"></div>
          </div>
        </section>
        {% endif %}

        {% if publication.body %}
        <section class="publication-section">
          <div class="publication-prose publication-prose--drop-cap">
            <script type="text/plain" class="bubble__source">{{ publication.body }}</script>
            <div class="bubble__content"></div>
          </div>
        </section>
        {% endif %}

        {% if publication.keywords %}
        <section class="publication-section">
          <h2 class="publication-section__head">Keywords</h2>
          <div class="tags">{% for k in publication.keywords %}<span class="tag">{{ k }}</span>{% endfor %}</div>
        </section>
        {% endif %}

        {% if publication.is_ai_assisted and publication.ai_disclosure %}
        <section class="publication-section publication-disclosure">
          <h2 class="publication-section__head">AI disclosure</h2>
          <p>{{ publication.ai_disclosure|linebreaksbr }}</p>
        </section>
        {% endif %}

        {% if reviews %}
        <section class="publication-section">
          <h2 class="publication-section__head">Peer review reports</h2>
          {% for a in reviews %}
          <article class="review-report">
            <header>
              <strong>Reviewer {{ forloop.counter }}</strong>
              <span class="muted"> · {{ a.get_state_display }}{% if a.report and a.report.recommendation %} · Recommendation: {{ a.report.get_recommendation_display }}{% endif %}</span>
            </header>
            {% if a.report %}
              {% if a.report.summary %}<p><strong>Summary:</strong> {{ a.report.summary }}</p>{% endif %}
              {% if a.report.strengths %}<p><strong>Strengths:</strong> {{ a.report.strengths }}</p>{% endif %}
              {% if a.report.weaknesses %}<p><strong>Weaknesses:</strong> {{ a.report.weaknesses }}</p>{% endif %}
            {% endif %}
          </article>
          {% endfor %}
        </section>
        {% endif %}

        {% if citations_out %}
        <section class="publication-section">
          <h2 class="publication-section__head">References</h2>
          <ol class="references">
            {% for c in citations_out %}
            <li>
              {% if c.cited %}<a href="{% url 'press-publication-detail' c.cited.slug %}">{{ c.cited.title }}</a>{% else %}{{ c.external }}{% endif %}
            </li>
            {% endfor %}
          </ol>
        </section>
        {% endif %}
      </main>

      <aside class="publication-aside">
        <div class="colophon">
          <h3 class="colophon__head">Colophon</h3>
          <dl class="colophon__list">
            {% if publication.doi %}<dt>DOI</dt><dd><code>{{ publication.doi }}</code></dd>{% endif %}
            {% if publication.isbn %}<dt>ISBN</dt><dd><code>{{ publication.isbn }}</code></dd>{% endif %}
            {% if publication.issn %}<dt>ISSN</dt><dd><code>{{ publication.issn }}</code></dd>{% endif %}
            {% if publication.license %}<dt>License</dt><dd>{{ publication.license }}</dd>{% endif %}
            {% if publication.publication_date %}<dt>Published</dt><dd>{{ publication.publication_date|date:"F j, Y" }}</dd>{% endif %}
            <dt>Version</dt><dd>{{ publication.version }}</dd>
            <dt>Language</dt><dd>{{ publication.language|upper }}</dd>
            <dt>Views</dt><dd>{{ publication.view_count }}</dd>
            <dt>Downloads</dt><dd>{{ publication.download_count }}</dd>
          </dl>
        </div>

        {% if publication.formats.all %}
        <div class="colophon">
          <h3 class="colophon__head">Available formats</h3>
          <ul class="format-list">
            {% for f in publication.formats.all %}
            <li>
              <span class="format-list__label">{{ f.get_kind_display }}</span>
              {% if f.file_url %}<a href="{{ f.file_url }}" target="_blank" rel="noopener">Open ↗</a>{% endif %}
            </li>
            {% endfor %}
          </ul>
        </div>
        {% endif %}

        {% if ai_history %}
        <div class="colophon">
          <h3 class="colophon__head">Recent AI assistance</h3>
          <ul class="format-list">
            {% for a in ai_history %}
            <li>
              <span class="format-list__label">{{ a.get_action_display }}</span>
              <span class="muted">{{ a.created_at|timesince }} ago</span>
            </li>
            {% endfor %}
          </ul>
        </div>
        {% endif %}

        {% if user.is_authenticated and user == publication.corresponding_author %}
        <div class="colophon">
          <h3 class="colophon__head">Author tools</h3>
          <a class="btn btn--outline btn--sm" href="{% url 'press-publication-edit' publication.slug %}" style="width:100%">Edit manuscript</a>
        </div>
        {% endif %}

        <div class="colophon">
          <h3 class="colophon__head">AI assistance</h3>
          <label for="ai-model" class="visually-hidden">Model</label>
          <select id="ai-model">{% for m in models %}<option value="{{ m }}">{{ m }}</option>{% endfor %}</select>
          <div class="ai-actions" style="margin-top:var(--space-sm)">
            <button class="btn btn--outline btn--sm" data-ai="summarize">Summarize</button>
            <button class="btn btn--outline btn--sm" data-ai="lay_summary">Lay summary</button>
            <button class="btn btn--outline btn--sm" data-ai="copy_edit">Copy edit</button>
            <button class="btn btn--outline btn--sm" data-ai="fact_check">Fact check</button>
            <button class="btn btn--outline btn--sm" data-ai="metadata">Metadata</button>
            <button class="btn btn--outline btn--sm" data-ai="social_post">Social posts</button>
            <button class="btn btn--outline btn--sm" data-ai="outline">Outline</button>
          </div>
          <div id="ai-output" class="ai-output" aria-live="polite" style="margin-top:var(--space-md)"></div>
        </div>
      </aside>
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
        socket = new WebSocket(`${proto}://${location.host}/ws/press/`);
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
            action: "ai_assist",
            assist: btn.dataset.ai,
            model: aiModel.value,
            publication_id: "{{ publication.id }}",
          }));
        });
      });
    })();
    </script>
    {% endblock %}
''')

file("templates/press/publication_form.html", '''
    {% extends "base.html" %}
    {% block title %}New {{ label }} · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:900px">
      <nav class="breadcrumb"><a href="/">Press</a> › <a href="/{{ kind_slug }}/">{{ label }}</a> › New</nav>
      <h1 class="section__title">New {{ label|lower }}</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label>Title</label><input name="title" required maxlength="500"></div>
        <div class="form-field"><label>Subtitle (optional)</label><input name="subtitle"></div>
        <div class="form-field"><label>Abstract / Summary</label><textarea name="abstract" rows="4"></textarea></div>
        <div class="form-field"><label>Body (Markdown)</label><textarea name="body" rows="15" placeholder="Full text. Markdown supported."></textarea></div>
        <div class="form-field"><label>Co-authors (comma-separated)</label><input name="co_authors" placeholder="Jane Doe, John Smith"></div>

        {% if journals or conferences %}
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          {% if journals %}
          <div class="form-field"><label>Journal (optional)</label>
            <select name="journal">
              <option value="">—</option>
              {% for j in journals %}<option value="{{ j.id }}">{{ j.name }}</option>{% endfor %}
            </select></div>
          {% endif %}
          {% if conferences %}
          <div class="form-field"><label>Conference (optional)</label>
            <select name="conference">
              <option value="">—</option>
              {% for c in conferences %}<option value="{{ c.id }}">{{ c.name }} ({{ c.year }})</option>{% endfor %}
            </select></div>
          {% endif %}
        </div>
        {% endif %}

        <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label>Language</label>
            <select name="language">
              <option value="en">English</option>
              <option value="fr">French</option>
              <option value="es">Spanish</option>
              <option value="de">German</option>
              <option value="pt">Portuguese</option>
              <option value="zh">Chinese</option>
              <option value="ar">Arabic</option>
            </select></div>
          <div class="form-field"><label>License</label>
            <select name="license">
              <option value="CC-BY-4.0">CC BY 4.0</option>
              <option value="CC-BY-SA-4.0">CC BY-SA 4.0</option>
              <option value="CC-BY-NC-4.0">CC BY-NC 4.0</option>
              <option value="CC0-1.0">CC0</option>
              <option value="all-rights-reserved">All Rights Reserved</option>
            </select></div>
        </div>

        <div class="form-field"><label>Keywords (comma-separated)</label><input name="keywords"></div>

        <div class="form-field" style="flex-direction:row;align-items:center;gap:.5rem">
          <input type="checkbox" id="is_ai_assisted" name="is_ai_assisted" style="width:auto">
          <label for="is_ai_assisted" style="margin:0">AI was used in authoring this work</label>
        </div>
        <div class="form-field"><label>If yes, describe how AI was used (required by our disclosure policy)</label>
          <textarea name="ai_disclosure" rows="3" placeholder="e.g. Used Claude to suggest structural edits; all content reviewed and rewritten by author."></textarea></div>

        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save draft</button>
          <a class="btn btn--ghost" href="/{{ kind_slug }}/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/press/publication_edit.html", '''
    {% extends "base.html" %}
    {% block title %}Edit {{ publication.title|truncatechars:60 }}{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:900px">
      <h1 class="section__title">Edit manuscript</h1>
      <p class="card__meta">Current version <strong>{{ publication.version }}</strong>. Editing will bump to the next minor version and preserve a snapshot.</p>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label>Title</label><input name="title" value="{{ publication.title }}" required></div>
        <div class="form-field"><label>Subtitle</label><input name="subtitle" value="{{ publication.subtitle }}"></div>
        <div class="form-field"><label>Abstract</label><textarea name="abstract" rows="4">{{ publication.abstract }}</textarea></div>
        <div class="form-field"><label>Body (Markdown)</label><textarea name="body" rows="18">{{ publication.body }}</textarea></div>
        <div class="form-field"><label>Keywords</label><input name="keywords" value="{{ publication.keywords|join:', ' }}"></div>
        <div class="form-field" style="flex-direction:row;align-items:center;gap:.5rem">
          <input type="checkbox" id="is_ai_assisted" name="is_ai_assisted" {% if publication.is_ai_assisted %}checked{% endif %} style="width:auto">
          <label for="is_ai_assisted" style="margin:0">AI was used in authoring this work</label>
        </div>
        <div class="form-field"><label>AI disclosure</label><textarea name="ai_disclosure" rows="3">{{ publication.ai_disclosure }}</textarea></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Save revision</button>
          <a class="btn btn--ghost" href="{% url 'press-publication-detail' publication.slug %}">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
''')

file("templates/press/my_reviews.html", '''
    {% extends "base.html" %}
    {% block title %}My Reviews · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <div class="section__head section__head--left">
        <h1 class="section__title">My Reviews</h1>
        <p class="section__lead">Peer review assignments assigned to you.</p>
      </div>
      {% if assignments %}
      <ul class="review-list">
        {% for a in assignments %}
        <li class="review-item">
          <div>
            <p class="press-feed__kicker">{{ a.get_state_display }}</p>
            <h3 class="press-feed__headline" style="font-size:var(--step-1)">{{ a.publication.title }}</h3>
            {% if a.due_date %}<p class="muted">Due {{ a.due_date|date:"F j, Y" }}</p>{% endif %}
          </div>
          {% if a.state != "completed" %}
          <a class="btn btn--primary btn--sm" href="{% url 'press-review-workspace' a.id %}">Write review</a>
          {% else %}
          <a class="btn btn--outline btn--sm" href="{% url 'press-review-workspace' a.id %}">View</a>
          {% endif %}
        </li>
        {% endfor %}
      </ul>
      {% else %}
      <p class="empty-state">No review assignments yet.</p>
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/press/review_workspace.html", '''
    {% extends "base.html" %}
    {% block title %}Review · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:900px">
      <nav class="breadcrumb"><a href="{% url 'press-my-reviews' %}">My Reviews</a> › Review</nav>
      <h1 class="section__title">{{ assignment.publication.title }}</h1>
      {% if assignment.publication.abstract %}
      <div class="publication-prose publication-prose--abstract" style="margin-block:var(--space-lg)">
        <script type="text/plain" class="bubble__source">{{ assignment.publication.abstract }}</script>
        <div class="bubble__content"></div>
      </div>
      {% endif %}

      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field"><label>Summary</label><textarea name="summary" rows="3">{{ report.summary|default:'' }}</textarea></div>
        <div class="form-field"><label>Strengths</label><textarea name="strengths" rows="3">{{ report.strengths|default:'' }}</textarea></div>
        <div class="form-field"><label>Weaknesses</label><textarea name="weaknesses" rows="3">{{ report.weaknesses|default:'' }}</textarea></div>
        <div class="form-field"><label>Major concerns</label><textarea name="major_concerns" rows="3">{{ report.major_concerns|default:'' }}</textarea></div>
        <div class="form-field"><label>Minor concerns</label><textarea name="minor_concerns" rows="3">{{ report.minor_concerns|default:'' }}</textarea></div>

        <fieldset style="border:1px solid var(--border);border-radius:var(--radius);padding:var(--space-md);background:var(--surface-alt)">
          <legend style="font-weight:700;padding-inline:.35rem">Scorecard (1–5)</legend>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-sm)">
            <div class="form-field"><label>Novelty</label><input type="number" min="1" max="5" name="c_novelty" value="3"></div>
            <div class="form-field"><label>Rigour</label><input type="number" min="1" max="5" name="c_rigour" value="3"></div>
            <div class="form-field"><label>Clarity</label><input type="number" min="1" max="5" name="c_clarity" value="3"></div>
            <div class="form-field"><label>Significance</label><input type="number" min="1" max="5" name="c_significance" value="3"></div>
          </div>
        </fieldset>

        <div class="form-field"><label>Recommendation</label>
          <select name="recommendation">
            <option value="">—</option>
            <option value="accept" {% if report.recommendation == 'accept' %}selected{% endif %}>Accept</option>
            <option value="minor_revision" {% if report.recommendation == 'minor_revision' %}selected{% endif %}>Minor Revision</option>
            <option value="major_revision" {% if report.recommendation == 'major_revision' %}selected{% endif %}>Major Revision</option>
            <option value="reject" {% if report.recommendation == 'reject' %}selected{% endif %}>Reject</option>
          </select></div>

        <div class="form-field" style="flex-direction:row;align-items:center;gap:.5rem">
          <input type="checkbox" id="is_ai_assisted" name="is_ai_assisted" {% if report and report.is_ai_assisted %}checked{% endif %} style="width:auto">
          <label for="is_ai_assisted" style="margin:0">I used AI to assist with this review</label>
        </div>
        <div class="form-field"><label>AI disclosure</label><textarea name="ai_disclosure" rows="3">{{ report.ai_disclosure|default:'' }}</textarea></div>

        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Submit review</button>
          <a class="btn btn--ghost" href="{% url 'press-my-reviews' %}">Cancel</a>
        </div>
      </form>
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

file("templates/press/editorial_queue.html", '''
    {% extends "base.html" %}
    {% block title %}Editorial Queue · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <div class="section__head section__head--left">
        <h1 class="section__title">Editorial Queue</h1>
        <p class="section__lead">Manuscripts that need an editorial decision.</p>
      </div>
      {% if queue %}
      <ul class="review-list">
        {% for p in queue %}
        <li class="review-item">
          <div>
            <p class="press-feed__kicker">{{ p.get_state_display }}{% if p.journal %} · {{ p.journal.name }}{% endif %}</p>
            <h3 class="press-feed__headline" style="font-size:var(--step-1)">
              <a href="{% url 'press-publication-detail' p.slug %}">{{ p.title }}</a>
            </h3>
            <p class="muted">
              {% with authors=p.authors|slice:":2" %}
                {% for a in authors %}{{ a.name }}{% if not forloop.last %}, {% endif %}{% endfor %}
              {% endwith %}
              {% if p.publication_date %} · {{ p.publication_date }}{% endif %}
            </p>
          </div>
          <span class="badge">{{ p.review_assignments.count }} review{{ p.review_assignments.count|pluralize }}</span>
        </li>
        {% endfor %}
      </ul>
      {% else %}
      <p class="empty-state">No manuscripts in the queue.</p>
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/press/ai_workbench.html", '''
    {% extends "base.html" %}
    {% block title %}AI Workbench · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl);max-width:900px">
      <div class="section__head section__head--left">
        <h1 class="section__title">AI Workbench</h1>
        <p class="section__lead">Free-form AI assistance for your writing, editing, and review work.</p>
      </div>
      <div class="ai-panel">
        <div class="ai-panel__controls">
          <div>
            <label for="ai-action">Action</label>
            <select id="ai-action">
              <option value="copy_edit">Copy edit</option>
              <option value="fact_check">Fact check</option>
              <option value="summarize">Summarize</option>
              <option value="lay_summary">Lay summary</option>
              <option value="review_assist">Review assist</option>
              <option value="metadata">Generate metadata</option>
              <option value="social_post">Social posts</option>
              <option value="outline">Outline</option>
              <option value="translate">Translate</option>
            </select>
          </div>
          <div>
            <label for="ai-model">Model</label>
            <select id="ai-model">{% for m in models %}<option value="{{ m }}">{{ m }}</option>{% endfor %}</select>
          </div>
          <div id="lang-wrap" style="display:none">
            <label for="ai-language">Target language</label>
            <input id="ai-language" placeholder="e.g. French">
          </div>
        </div>
        <div class="form-field" style="margin-top:var(--space-md)">
          <label for="ai-prompt">Your input (paste text here, or describe what you want)</label>
          <textarea id="ai-prompt" rows="8"></textarea>
        </div>
        <div class="form-actions" style="margin-top:var(--space-md)">
          <button class="btn btn--primary" id="ai-run">Run AI</button>
        </div>
      </div>
      <div id="ai-output" class="ai-output" aria-live="polite" style="margin-top:var(--space-lg)"></div>

      {% if history %}
      <h2 style="margin-top:var(--space-xl)">Recent AI work</h2>
      <ul class="review-list">
        {% for h in history %}
        <li class="review-item">
          <div>
            <p class="press-feed__kicker">{{ h.get_action_display }} · {{ h.created_at|timesince }} ago</p>
            <p class="muted">{{ h.body|truncatechars:200 }}</p>
          </div>
        </li>
        {% endfor %}
      </ul>
      {% endif %}
    </div>
    {% endblock %}

    {% block extra_js %}
    <script>
    (function(){
      const aiOutput = document.getElementById("ai-output");
      const aiAction = document.getElementById("ai-action");
      const aiModel = document.getElementById("ai-model");
      const aiLanguage = document.getElementById("ai-language");
      const aiPrompt = document.getElementById("ai-prompt");
      const runBtn = document.getElementById("ai-run");
      const langWrap = document.getElementById("lang-wrap");
      let socket = null, currentBuf = "", currentTarget = null;

      aiAction.addEventListener("change", () => {
        langWrap.style.display = (aiAction.value === "translate") ? "block" : "none";
      });

      function connect() {
        const proto = location.protocol === "https:" ? "wss" : "ws";
        socket = new WebSocket(`${proto}://${location.host}/ws/press/`);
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
          language: aiAction.value === "translate" ? aiLanguage.value : "",
        }));
      });
    })();
    </script>
    {% endblock %}
''')

file("templates/press/impact.html", '''
    {% extends "base.html" %}
    {% block title %}Impact · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <div class="section__head section__head--left">
        <h1 class="section__title">Impact</h1>
        <p class="section__lead">Readership, citations, downloads, shares, and public engagement.</p>
      </div>
      <div class="impact-grid">
        {% for row in by_category %}
        <div class="impact-card">
          <p class="impact-card__cat">{{ row.category|title }}</p>
          <p class="impact-card__value">{{ row.total|floatformat:0 }}</p>
          <p class="impact-card__meta">{{ row.n }} metric{{ row.n|pluralize }}</p>
        </div>
        {% empty %}
        <p class="empty-state" style="grid-column:1/-1">No impact metrics recorded yet.</p>
        {% endfor %}
      </div>

      {% if recent %}
      <h2 style="margin-top:var(--space-xl)">Recent metrics</h2>
      <ul class="review-list">
        {% for m in recent %}
        <li class="review-item">
          <div>
            <p class="press-feed__kicker">{{ m.get_category_display }} · {{ m.publication.title|truncatechars:60 }}</p>
            <p><strong>{{ m.value }}</strong> {{ m.unit }} · {{ m.recorded_at|timesince }} ago</p>
          </div>
        </li>
        {% endfor %}
      </ul>
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/press/analytics.html", '''
    {% extends "base.html" %}
    {% block title %}Analytics · TrustOpen Press{% endblock %}
    {% block content %}
    {% include "press/partials/ribbon.html" %}
    <div class="container" style="padding-block:var(--space-xl)">
      <div class="section__head section__head--left">
        <h1 class="section__title">Analytics</h1>
      </div>
      <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(140px,1fr))">
        <div class="stat"><p class="stat__value">{{ stats.publications }}</p><p class="stat__label">Publications</p></div>
        <div class="stat"><p class="stat__value">{{ stats.authors }}</p><p class="stat__label">Authors</p></div>
        <div class="stat"><p class="stat__value">{{ stats.reviewers }}</p><p class="stat__label">Reviewers</p></div>
        <div class="stat"><p class="stat__value">{{ stats.citations }}</p><p class="stat__label">Citations</p></div>
      </div>

      <h2 style="margin-top:var(--space-xl)">By kind</h2>
      <ul class="review-list">
        {% for row in by_kind %}
        <li class="review-item">
          <div>
            <p class="press-feed__kicker">{{ row.kind|title }}</p>
            <p><strong>{{ row.n }}</strong></p>
          </div>
        </li>
        {% endfor %}
      </ul>

      <h2 style="margin-top:var(--space-xl)">Top publications by views</h2>
      <ul class="review-list">
        {% for p in top_publications %}
        <li class="review-item">
          <div>
            <h3 class="press-feed__headline" style="font-size:var(--step-1)">
              <a href="{% url 'press-publication-detail' p.slug %}">{{ p.title }}</a>
            </h3>
            <p class="muted">{{ p.view_count }} view{{ p.view_count|pluralize }}</p>
          </div>
        </li>
        {% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

# ===========================================================================
# 6. Static: press.css + markdown.js + master.css fallback
# ===========================================================================

file("static/css/press.css", '''
    /* ==========================================================================
       TrustOpen Press — zone stylesheet
       Newspaper aesthetic: serif headlines, drop caps, hairline rules,
       trust chips, colophon panel.
       ========================================================================== */

    :root {
      --primary:        #111827;   /* ink */
      --primary-hover:  #000000;
      --secondary:      #991B1B;   /* editorial crimson */
      --accent:         #CA8A04;   /* gold */
      --to-blue:        #111827;
      --to-teal:        #991B1B;
      --to-gold:        #CA8A04;

      --bg:             #FAFAF7;
      --bg-subtle:      #F0F0EA;
      --surface:        #FFFFFF;
      --surface-alt:    #F5F5F0;
      --border:         #DCDCD3;
      --border-strong:  #B8B8AC;

      --focus-ring:     0 0 0 3px rgba(17, 24, 39, .35);

      --radius-sm:      2px;      /* newspapers are square */
      --radius:         4px;
      --radius-lg:      6px;
      --shadow-sm:      0 1px 2px rgba(0, 0, 0, .04);
      --shadow-md:      0 2px 8px rgba(0, 0, 0, .06);
      --shadow-lg:      0 4px 16px rgba(0, 0, 0, .08);

      --header-h:       72px;

      /* Press uses the serif stack for headlines */
      --press-serif:    "Source Serif 4", "Iowan Old Style", Georgia, "Times New Roman", serif;
    }

    [data-theme="dark"] {
      --primary:        #F5F5F0;
      --primary-hover:  #FFFFFF;
      --secondary:      #FCA5A5;
      --accent:         #FCD34D;
      --to-blue:        #F5F5F0;
      --to-teal:        #FCA5A5;
      --to-gold:        #FCD34D;
      --bg:             #14120E;
      --bg-subtle:      #1C1A15;
      --surface:        #1E1C17;
      --surface-alt:    #24221C;
      --border:         #35322B;
      --border-strong:  #4D4A41;
      --text:           #F2EFE6;
      --text-muted:     #C7C1B3;
      --text-subtle:    #968E7F;
      --focus-ring:     0 0 0 3px rgba(245, 245, 240, .45);
    }

    [data-theme="contrast"] {
      --primary: #FFD400;
      --secondary: #00E5FF;
      --accent: #FFD400;
    }

    /* ---------- Ribbon ---------- */
    .press-ribbon {
      position: sticky;
      top: calc(var(--header-h) + 1px);
      z-index: 90;
      display: flex;
      align-items: center;
      gap: .1rem;
      background: var(--surface);
      border-bottom: 2px solid var(--primary);
      padding-inline: max(var(--space-md), calc((100% - var(--container)) / 2));
      overflow-x: auto;
      scrollbar-width: none;
      white-space: nowrap;
    }
    .press-ribbon::-webkit-scrollbar { display: none; }

    .press-app {
      display: inline-flex;
      align-items: center;
      padding: .75rem .85rem;
      font-family: var(--font-sans);
      font-size: .78rem;
      font-weight: 700;
      letter-spacing: .08em;
      text-transform: uppercase;
      text-decoration: none;
      color: var(--text-muted);
      border-bottom: 3px solid transparent;
      flex: none;
      transition: all var(--transition);
    }
    .press-app:hover { color: var(--text); background: var(--surface-alt); }
    .press-app.is-current {
      color: var(--app-accent, var(--primary));
      border-bottom-color: var(--app-accent, var(--primary));
    }

    /* ---------- Masthead (home page) ---------- */
    .press-masthead {
      padding-block: var(--space-2xl) var(--space-xl);
      background: var(--bg);
      text-align: center;
    }
    .press-masthead__kicker {
      font-family: var(--font-sans);
      font-size: .72rem;
      font-weight: 800;
      letter-spacing: .2em;
      text-transform: uppercase;
      color: var(--secondary);
      margin: 0 0 var(--space-sm);
    }
    .press-masthead__title {
      font-family: var(--press-serif);
      font-size: clamp(2.5rem, 6vw, 4.5rem);
      font-weight: 900;
      letter-spacing: -.03em;
      line-height: .95;
      margin: 0 0 var(--space-sm);
      color: var(--primary);
    }
    .press-masthead__sub {
      font-family: var(--press-serif);
      font-style: italic;
      font-size: var(--step-1);
      color: var(--text-muted);
      margin: 0;
    }
    .press-masthead__rule {
      height: 3px;
      background: var(--primary);
      margin: var(--space-lg) auto 0;
      max-width: 640px;
      border-radius: 2px;
    }

    /* ---------- Section grid (home) ---------- */
    .press-sections {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 0;
      border-top: 1px solid var(--border-strong);
      border-left: 1px solid var(--border-strong);
    }
    .press-section {
      padding: var(--space-lg);
      border-right: 1px solid var(--border-strong);
      border-bottom: 1px solid var(--border-strong);
      background: var(--surface);
      text-decoration: none;
      color: inherit;
      display: flex;
      flex-direction: column;
      gap: var(--space-xs);
      transition: background var(--transition);
    }
    .press-section:hover { background: var(--surface-alt); }
    .press-section__label {
      font-family: var(--press-serif);
      font-style: italic;
      font-size: 1.4rem;
      color: var(--sec, var(--primary));
      line-height: 1;
    }
    .press-section h3 {
      font-family: var(--press-serif);
      font-size: 1.15rem;
      font-weight: 800;
      margin: .15rem 0 0;
      letter-spacing: -.01em;
    }
    .press-section p {
      font-family: var(--font-sans);
      font-size: .88rem;
      color: var(--text-muted);
      margin: 0;
      line-height: 1.5;
    }

    /* ---------- Section header (list pages) ---------- */
    .press-section-head {
      padding-block: var(--space-xl) var(--space-md);
      border-bottom: 3px double var(--primary);
    }
    .press-section-title {
      font-family: var(--press-serif);
      font-size: clamp(2rem, 4vw, 3.2rem);
      font-weight: 900;
      letter-spacing: -.02em;
      line-height: 1;
      margin: var(--space-sm) 0 0;
      color: var(--primary);
    }
    .press-section-sub {
      font-family: var(--press-serif);
      font-style: italic;
      color: var(--text-muted);
      margin: var(--space-sm) 0 0;
      font-size: var(--step-0);
    }

    /* ---------- Feed (list of articles) ---------- */
    .press-feed {
      display: grid;
      gap: 0;
      border-top: 1px solid var(--border-strong);
    }
    .press-feed__item { border-bottom: 1px solid var(--border); }
    .press-feed__item:last-child { border-bottom: 0; }
    .press-feed__link {
      display: block;
      padding-block: var(--space-lg);
      text-decoration: none;
      color: inherit;
    }
    .press-feed__kicker {
      font-family: var(--font-sans);
      font-size: .7rem;
      font-weight: 800;
      letter-spacing: .14em;
      text-transform: uppercase;
      color: var(--secondary);
      margin: 0 0 var(--space-xs);
    }
    .press-feed__headline {
      font-family: var(--press-serif);
      font-size: clamp(1.4rem, 2.5vw, 2rem);
      font-weight: 800;
      letter-spacing: -.02em;
      line-height: 1.15;
      margin: 0 0 var(--space-sm);
      color: var(--primary);
    }
    .press-feed__link:hover .press-feed__headline { color: var(--secondary); }
    .press-feed__lede {
      font-family: var(--press-serif);
      font-size: var(--step-0);
      color: var(--text-muted);
      line-height: 1.55;
      margin: 0 0 var(--space-sm);
      max-width: 65ch;
    }
    .press-feed__byline {
      font-family: var(--font-sans);
      font-size: .78rem;
      color: var(--text-subtle);
      margin: 0 0 var(--space-sm);
    }
    .press-feed__chips { display: flex; flex-wrap: wrap; gap: .35rem; }

    /* ---------- Publication detail ---------- */
    .publication-header {
      padding-bottom: var(--space-lg);
      border-bottom: 3px double var(--primary);
      margin-bottom: var(--space-xl);
    }
    .publication-kicker {
      font-family: var(--font-sans);
      font-size: .72rem;
      font-weight: 800;
      letter-spacing: .14em;
      text-transform: uppercase;
      color: var(--secondary);
      margin: 0 0 var(--space-sm);
    }
    .publication-kicker a { color: var(--secondary); text-decoration: none; }
    .publication-kicker a:hover { text-decoration: underline; }
    .publication-title {
      font-family: var(--press-serif);
      font-size: clamp(1.9rem, 4vw, 3.2rem);
      font-weight: 900;
      letter-spacing: -.03em;
      line-height: 1.05;
      margin: 0 0 var(--space-sm);
      color: var(--primary);
      text-wrap: balance;
    }
    .publication-subtitle {
      font-family: var(--press-serif);
      font-style: italic;
      font-size: var(--step-2);
      color: var(--text-muted);
      margin: 0 0 var(--space-md);
      line-height: 1.3;
    }
    .byline {
      font-family: var(--font-sans);
      font-size: .82rem;
      color: var(--text-muted);
      margin: 0 0 var(--space-md);
      line-height: 1.8;
    }
    .byline__author { font-weight: 600; color: var(--text); }
    .byline__affil {
      display: block;
      font-size: .72rem;
      color: var(--text-subtle);
      font-weight: 400;
    }
    .byline__sep { margin: 0 .35rem; color: var(--text-subtle); }
    .byline__date {
      display: block;
      margin-top: .35rem;
      font-style: italic;
    }

    .publication-section {
      margin-block: var(--space-xl);
    }
    .publication-section__head {
      font-family: var(--font-sans);
      font-size: .78rem;
      font-weight: 800;
      letter-spacing: .14em;
      text-transform: uppercase;
      color: var(--secondary);
      border-bottom: 1px solid var(--border-strong);
      padding-bottom: .35rem;
      margin: 0 0 var(--space-md);
    }
    .publication-prose {
      font-family: var(--press-serif);
      font-size: 1.08rem;
      line-height: 1.75;
      color: var(--text);
    }
    .publication-prose p { margin: 0 0 1em; }
    .publication-prose > *:first-child { margin-top: 0; }
    .publication-prose--abstract {
      font-size: 1.02rem;
      padding: var(--space-md) var(--space-lg);
      border-left: 4px solid var(--secondary);
      background: var(--surface-alt);
      color: var(--text);
    }
    .publication-prose--drop-cap .bubble__content > p:first-of-type::first-letter {
      font-family: var(--press-serif);
      font-size: 4.4em;
      font-weight: 900;
      line-height: .9;
      float: left;
      margin: .05em .1em 0 0;
      color: var(--secondary);
    }

    .publication-disclosure {
      padding: var(--space-md) var(--space-lg);
      background: var(--surface-alt);
      border-left: 4px solid var(--accent);
    }

    .references {
      font-family: var(--press-serif);
      padding-left: 2em;
      line-height: 1.7;
    }
    .references li { margin-bottom: .5em; }
    .references a { color: var(--text); text-decoration: none; }
    .references a:hover { text-decoration: underline; color: var(--secondary); }

    /* ---------- Colophon (right sidebar) ---------- */
    .publication-aside {
      display: grid;
      gap: var(--space-lg);
      align-content: start;
      position: sticky;
      top: calc(var(--header-h) + var(--space-lg));
    }
    @media (max-width: 1100px) {
      .publication-aside { position: static; }
    }
    .colophon {
      padding: var(--space-lg);
      background: var(--surface);
      border: 1px solid var(--border-strong);
      border-top: 3px solid var(--primary);
    }
    .colophon__head {
      font-family: var(--font-sans);
      font-size: .72rem;
      font-weight: 800;
      letter-spacing: .16em;
      text-transform: uppercase;
      color: var(--secondary);
      margin: 0 0 var(--space-md);
    }
    .colophon__list {
      display: grid;
      grid-template-columns: 90px 1fr;
      gap: .35rem .75rem;
      margin: 0;
      font-size: .85rem;
    }
    .colophon__list dt {
      font-family: var(--font-sans);
      font-weight: 700;
      color: var(--text-subtle);
      letter-spacing: .04em;
      text-transform: uppercase;
      font-size: .72rem;
    }
    .colophon__list dd { margin: 0; font-family: var(--press-serif); }
    .colophon__list code {
      font-family: var(--font-mono);
      font-size: .82em;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 2px;
      padding: .1em .35em;
    }

    .format-list {
      list-style: none;
      padding: 0;
      margin: 0;
      display: grid;
      gap: .35rem;
    }
    .format-list li {
      display: flex;
      justify-content: space-between;
      padding: .35rem 0;
      font-size: .88rem;
      border-bottom: 1px dashed var(--border);
    }
    .format-list li:last-child { border-bottom: 0; }
    .format-list__label { font-weight: 600; }
    .format-list a { color: var(--secondary); text-decoration: none; }
    .format-list a:hover { text-decoration: underline; }

    /* ---------- Trust chips ---------- */
    .trust-chip {
      display: inline-flex;
      align-items: center;
      gap: .25rem;
      padding: .18rem .55rem;
      font-family: var(--font-sans);
      font-size: .7rem;
      font-weight: 700;
      letter-spacing: .03em;
      border-radius: 2px;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text-muted);
      white-space: nowrap;
    }
    .trust-chip--peer-reviewed { border-color: #15803D; color: #15803D; background: #F0FDF4; }
    .trust-chip--verified      { border-color: #0891B2; color: #0E7490; background: #F0FDFA; }
    .trust-chip--open-access   { border-color: #CA8A04; color: #92400E; background: #FEFCE8; }
    .trust-chip--preprint      { border-color: #7C3AED; color: #5B21B6; background: #F5F3FF; }
    .trust-chip--ai            { border-color: #0369A1; color: #075985; background: #F0F9FF; }
    .trust-chip--published     { border-color: #111827; color: #111827; background: #F3F4F6; }
    .trust-chip--retracted     { border-color: #991B1B; color: #FFFFFF; background: #991B1B; }
    .trust-chip--correction    { border-color: #CA8A04; color: #92400E; background: #FEF3C7; }

    [data-theme="dark"] .trust-chip--peer-reviewed { color: #86EFAC; background: rgba(21,128,61,.15); border-color: #15803D; }
    [data-theme="dark"] .trust-chip--verified      { color: #67E8F9; background: rgba(8,145,178,.15); border-color: #0891B2; }
    [data-theme="dark"] .trust-chip--open-access   { color: #FCD34D; background: rgba(202,138,4,.15); border-color: #CA8A04; }
    [data-theme="dark"] .trust-chip--preprint      { color: #C4B5FD; background: rgba(124,58,237,.15); border-color: #7C3AED; }
    [data-theme="dark"] .trust-chip--ai            { color: #7DD3FC; background: rgba(3,105,161,.15); border-color: #0369A1; }
    [data-theme="dark"] .trust-chip--published     { color: #D1D5DB; background: rgba(255,255,255,.08); border-color: #4B5563; }

    /* ---------- Review list (shared pattern) ---------- */
    .review-list {
      list-style: none;
      padding: 0;
      margin: var(--space-md) 0;
      border-top: 1px solid var(--border);
    }
    .review-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--space-md);
      padding: var(--space-md) 0;
      border-bottom: 1px solid var(--border);
    }

    /* ---------- AI panel ---------- */
    .ai-actions { display: flex; flex-wrap: wrap; gap: .35rem; }
    .ai-panel {
      padding: var(--space-lg);
      background: var(--surface);
      border: 1px solid var(--border-strong);
      border-left: 4px solid var(--accent);
    }
    .ai-panel__controls {
      display: grid;
      grid-template-columns: 1fr 1fr auto;
      gap: var(--space-sm) var(--space-md);
      align-items: end;
    }
    @media (max-width: 700px) { .ai-panel__controls { grid-template-columns: 1fr; } }
    .ai-output { margin-top: var(--space-md); }
    .ai-output__head { display: flex; gap: .35rem; margin-bottom: var(--space-xs); }
    .ai-output__body { font-size: var(--step-0); }

    /* ---------- Markdown body ---------- */
    .bubble__content { font-family: var(--press-serif); font-size: 1.02rem;
                       line-height: 1.75; word-wrap: break-word; overflow-wrap: break-word; }
    .bubble__content p { margin: 0 0 1em; }
    .bubble__content h1, .bubble__content h2, .bubble__content h3 {
      font-family: var(--press-serif);
      letter-spacing: -.01em;
      margin: 1.2em 0 .5em;
    }
    .bubble__content h1 { font-size: 1.7em; }
    .bubble__content h2 { font-size: 1.4em; }
    .bubble__content h3 { font-size: 1.15em; }
    .bubble__content ul, .bubble__content ol { margin: 0 0 1em; padding-left: 1.5em; }
    .bubble__content blockquote {
      margin: 1.2em 0;
      padding: .5em 1em;
      border-left: 4px solid var(--secondary);
      color: var(--text-muted);
      font-style: italic;
    }
    .bubble__content table { border-collapse: collapse; margin: 1em 0; font-size: .92em;
        display: block; max-width: 100%; overflow-x: auto; }
    .bubble__content th, .bubble__content td {
        border: 1px solid var(--border); padding: .35em .65em; text-align: left; }
    .bubble__content code { font-family: var(--font-mono); font-size: .88em;
        padding: .1em .35em; background: var(--surface-alt);
        border: 1px solid var(--border); border-radius: 2px; }
    .bubble__content pre { position: relative; margin: 1em 0; padding: 1em;
        background: #0d1117; color: #e6edf3; border-radius: 2px;
        border: 1px solid var(--border); overflow-x: auto; font-size: .85em;
        font-family: var(--font-mono); }
    .bubble__content pre code { border: 0; padding: 0; background: transparent; color: inherit; }
    .bubble__content .copy-btn { position: absolute; top: .5em; right: .5em;
        padding: .2em .6em; font-size: .72rem; font-weight: 600; color: #c9d1d9;
        background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.15);
        border-radius: 2px; cursor: pointer; opacity: 0; transition: opacity 120ms; }
    .bubble__content pre:hover .copy-btn { opacity: 1; }
    .bubble__content img { max-width: 100%; height: auto;
        border-radius: 2px; margin: .5em 0; border: 1px solid var(--border); }
    .bubble__content .katex-display { margin: .75em 0; overflow-x: auto; }

    [data-theme="contrast"] .bubble__content pre { background: #000; color: #FFD400; border: 2px solid #FFF; }
    [data-theme="contrast"] .bubble__content code { background: #1F1F1F; color: #FFD400; border: 1px solid #FFF; }

    .btn--xs { padding: .15rem .45rem; font-size: .72rem; border-radius: 2px; }

    /* Utility */
    .muted { color: var(--text-subtle); font-size: .88rem; font-family: var(--font-sans); }

    @media (max-width: 900px) {
      .press-ribbon { top: var(--header-h); }
      :root { --header-h: 64px; }
      .press-sections { grid-template-columns: 1fr; }
    }
''')

file("static/js/markdown.js", '''
    /* TrustOpen Press — markdown + math + code renderer. */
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
      --font-serif:"Source Serif 4","Iowan Old Style",Georgia,"Times New Roman",serif;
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
    .section--rule { border-top:1px solid var(--border); }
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
                   background:color-mix(in srgb,var(--bg) 92%,transparent);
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
    .stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:var(--space-md); }
    .stat { text-align:center; padding:var(--space-sm); }
    .stat__value { margin:0; font-size:var(--step-3); font-weight:800;
                   letter-spacing:-.03em; color:var(--primary); }
    .stat__label { font-size:.82rem; font-weight:650; letter-spacing:.1em;
                   text-transform:uppercase; color:var(--text-subtle); }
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
    .alert { padding:var(--space-sm) var(--space-md); border-radius:var(--radius-sm);
             border-left:4px solid var(--primary); background:var(--surface-alt);
             margin-block:var(--space-md); }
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
        ports: ["8005:8000"]
        volumes: [".:/app", "static:/app/staticfiles", "media:/app/media"]
        depends_on: [redis]
      redis: { image: redis:7-alpine, volumes: ["redis:/data"] }
      ollama:
        image: ollama/ollama:latest
        ports: ["11434:11434"]
        volumes: ["ollama:/root/.ollama"]
    volumes: { redis: {}, ollama: {}, static: {}, media: {} }
''')

file("nginx/press.trustopen.org.conf", '''
    upstream press_backend { server web:8000; }

    server {
        listen 80;
        server_name press.trustopen.org;
        return 301 https://$host$request_uri;
    }

    server {
        listen 443 ssl http2;
        server_name press.trustopen.org;
        ssl_certificate     /etc/letsencrypt/live/press.trustopen.org/fullchain.pem;
        ssl_certificate_key /etc/letsencrypt/live/press.trustopen.org/privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
        add_header X-Content-Type-Options nosniff always;
        add_header X-Frame-Options DENY always;
        client_max_body_size 25m;

        location /ws/ {
            proxy_pass http://press_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;
        }
        location /static/ { alias /var/www/static/; expires 30d; }
        location /media/  { alias /var/www/media/;  expires 7d;  }
        location / {
            proxy_pass http://press_backend;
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
    ALLOWED_HOSTS=localhost,127.0.0.1,press.trustopen.org
    CSRF_TRUSTED_ORIGINS=http://localhost:8005,http://127.0.0.1:8005,https://press.trustopen.org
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
    # TrustOpen Press — standalone

    Independent Django project for **press.trustopen.org**.

    ## Quick start
    ```bash
    source .venv/bin/activate
    python manage.py runserver 8005
    ```
    Open http://127.0.0.1:8005 — three sample journals are seeded on first
    migrate.

    ## AI assistance
    ```bash
    ollama serve
    ollama pull llama3
    ```
    Nine publishing-specific actions stream over `/ws/press/`:
    copy_edit · fact_check · summarize · lay_summary · translate ·
    review_assist · metadata · social_post · outline.

    ## Replace master.css
    ```bash
    cp ~/Dev/trustopen-chat/static/css/master.css static/css/master.css
    ```

    ## Ports (all six services side by side)
    - chat:     8000
    - wisdom:   8001
    - society:  8002
    - research: 8003
    - health:   8004
    - press:    8005

    ## The 9 sections + editoral tools

    | Section | URL |
    |---|---|
    | Journals | `/journals/` |
    | Conferences | `/conferences/` |
    | News | `/news/` |
    | Books | `/books/` |
    | Magazines | `/magazines/` |
    | Research → Public | `/dissemination/` |
    | Education | `/education/` |
    | Creative | `/creative/` |
    | Community | `/community/` |

    Plus: `/my-reviews/`, `/editorial/`, `/ai/`, `/impact/`, `/analytics/`.

    ## What makes Press *Press*

    - **Newspaper typography** — serif headlines, drop caps, hairline rules,
      double-rule section dividers, masthead on the home page.
    - **Trust chips** — 🟢 Peer-reviewed · ✓ Verified · 🔓 Open Access ·
      📄 Preprint · 🤖 AI-assisted · ⚠ Retracted. Every publication shows
      its provenance at a glance.
    - **Colophon panel** — DOI, ISBN, ISSN, license, version, language,
      views, downloads — a scholarly sidebar on every publication.
    - **AI disclosure is mandatory** — publications with AI involvement must
      carry a disclosure field, and reviewers too.
    - **Versioning** — editing a manuscript auto-snapshots the previous
      version and bumps the minor version number.
    - **Review transparency** — when the author is logged in, they can see
      the peer review reports attached to their publication (reviewers stay
      anonymous unless the journal is Open Review).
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
          "name": "Django (Daphne ASGI, port 8005)",
          "type": "debugpy", "request": "launch",
          "module": "daphne",
          "args": ["-b","0.0.0.0","-p","8005","config.asgi:application"],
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
          "command": ".venv/bin/python manage.py makemigrations press" },
        { "label": "Django: migrate", "type": "shell",
          "command": ".venv/bin/python manage.py migrate" },
        { "label": "Django: runserver 8005", "type": "shell",
          "command": ".venv/bin/python manage.py runserver 8005", "isBackground": true },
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
        ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,press.trustopen.org
        CSRF_TRUSTED_ORIGINS=http://localhost:8005,http://127.0.0.1:8005,https://press.trustopen.org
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
    run([str(py), "manage.py", "makemigrations", "accounts", "press"], cwd=root)
    log("migrate…")
    run([str(py), "manage.py", "migrate"], cwd=root)
    log("Database ready (3 sample journals seeded)", "ok")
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
        f"u.press_role='publisher';"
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
        else Path.cwd() / "trustopen-press"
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
    print("  TrustOpen Press is ready.")
    print("=" * 66)
    print(f"  Project:  {root}")
    print(f"  Activate: source {root}/.venv/bin/activate")
    print(f"  Run:      cd {root} && python manage.py runserver 8005")
    print(f"  Open:     http://127.0.0.1:8005")
    print(f"  Admin:    http://127.0.0.1:8005/admin/  "
          f"({args.superuser.split(':')[0] if not args.no_superuser else 'no superuser'})")
    print(f"  API docs: http://127.0.0.1:8005/api/v1/docs/")
    print()
    print("  Ports — run all six side by side:")
    print("    chat:     8000")
    print("    wisdom:   8001")
    print("    society:  8002")
    print("    research: 8003")
    print("    health:   8004")
    print("    press:    8005")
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
python3 bootstrap_trustopen_press.py
```

Then:

```bash
cd ~/Dev/trustopen-press
source .venv/bin/activate
python manage.py runserver 8005
```

Open **http://127.0.0.1:8005**.

---

## What's shipped

**The 9 sections** are grouped by publication type and reachable from one ribbon:

| Section | URL | Content |
|---|---|---|
| I · Journals | `/journals/` | Peer-reviewed scholarly journals |
| II · Conferences | `/conferences/` | Proceedings, workshops, best papers |
| III · News | `/news/` | Responsible journalism with trust chips |
| IV · Books | `/books/` | Academic, trade, technical |
| V · Magazines | `/magazines/` | Periodicals, thematic issues |
| VI · Research → Public | `/dissemination/` | Lay summaries, policy briefs |
| VII · Education | `/education/` | OER, textbooks, course materials |
| VIII · Creative | `/creative/` | Novels, short stories, poetry |
| IX · Community | `/community/` | Newsletters, association updates |

Plus **editorial tooling**: `/my-reviews/`, `/editorial/`, `/ai/`, `/impact/`, `/analytics/`.

**Nine AI actions** streaming over `/ws/press/`:
`copy_edit` · `fact_check` · `summarize` · `lay_summary` · `translate` · `review_assist` · `metadata` · `social_post` · `outline`

**Press-specific data model** — seven pieces missing from every other service:

1. **`Journal` and `Conference`** as first-class containers with editorial boards and review models (single-blind / double-blind / open / community / AI-assisted).
2. **`PublicationVersion`** — every edit snapshots the previous version, so the publication has a real revision history.
3. **`TrustIndicator`** — structured rows for `peer_reviewed`, `verified`, `open_access`, `preprint`, `retracted`, `correction`. Visible as colored chips on every card.
4. **`ReviewAssignment` → `ReviewReport` → `EditorialDecision`** — the full peer-review workflow.
5. **`Citation`** — outgoing and incoming citation graph.
6. **`ImpactMetric`** — 7 categories (readership, citations, downloads, shares, policy, education, public).
7. **AI disclosure fields** on both `Publication` (`is_ai_assisted`, `ai_disclosure`) and `ReviewReport` (`is_ai_assisted`, `ai_disclosure`) — required for TrustOpen's transparency mandate.

**Seed data**: three journals created on first migrate (TrustOpen Open Science, Journal of Civic Innovation, Health Evidence Quarterly).

---

## Identity vs. the other services

| Aspect | Chat | Wisdom | Society | Research | Health | **Press** |
|---|---|---|---|---|---|---|
| Primary | Blue | Amber | Green | Indigo | Cyan | **Ink black `#111827`** |
| Secondary | Teal | Sienna | Sky | Violet | Emerald | **Crimson `#991B1B`** |
| Accent | Gold | Sienna | Gold | Cyan | Red | **Journalistic gold `#CA8A04`** |
| Background | White | Cream | Paper-green | Lavender | Mint | **Warm paper `#FAFAF7`** |
| Ribbon | Left rail | 5 apps | 9 apps | 14 apps | 12 apps | **9 sections** |
| Body type | Sans | Serif prose | Serif prose | Serif prose | Sans | **Serif throughout** |
| Signature 1 | Bubbles | Margins | Debate columns | Numbered refs | Privacy chips | **Drop caps + masthead** |
| Signature 2 | N/A | N/A | Endorsement bars | Sticky AI panel | Emergency banner | **Trust chips** |
| Signature 3 | N/A | N/A | N/A | N/A | Vital signs | **Colophon panel** |
| Mood | Conversational | Scholarly | Civic | Academic | Clinical | **Editorial** |

The masthead on the home page, drop caps in the body text, hairline rules between articles, the colophon sidebar, and the trust chips turn Press from "an app" into *a publication* — while every shared component (header, footer, buttons, forms, AI panel, WebSocket pattern, Ollama integration) is identical to the rest of TrustOpen.

---

## What's deferred

| Deferred | Where to build next |
|---|---|
| DOI registration | Integrate with Crossref / DataCite APIs |
| ISBN management | Integrate with national ISBN agencies |
| PDF / EPUB / audiobook generation | `press/production.py` — LibreOffice / WeasyPrint / TTS pipelines |
| Plagiarism detection | Third-party API + `ReviewReport` enrichment |
| Real translation human-review workflow | Add `TranslationReview` model |
| Knowledge graph / citation networks | Reuse `Citation` model + graph DB |
| Subscription / payment system | `press/monetization.py` + Stripe |
| Mobile / social distribution | RSS, JSON Feed, ActivityPub |
| Long-term preservation | Content-addressed storage + hash chain |
| Thematic magazine issues | Add `Issue` model as a container |

The scaffold gives every model, API, view, and safety primitive needed to grow into a real publishing platform — while the newspaper aesthetic makes it instantly recognizable as TrustOpen Press.