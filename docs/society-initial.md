# TrustOpen Society — architecture & standalone project

Same three-layer principle as Wisdom: shared `master.css` brand, per-service identity via tokens + one signature element, one bootstrap script that drops a fully independent Django project on your machine.

**Design axes**

| Layer | Value |
|---|---|
| **Identity color** | Civic green (`#15803D`) — governance, growth, public space |
| **Secondary** | Institutional blue (`#0369A1`) — trust, institutions |
| **Accent** | Gold (`#CA8A04`) — calls to civic action |
| **Signature** | **9-app ribbon** + **argument-tree deliberation panel** (two-column at ≥1200px, stacked below) |
| **Domain model** | One `Proposal` row per governance item; `kind` discriminator (consultation / policy / legislation / budget / innovation). Organizational / university governance are *views of organizations* publishing any kind. Law & Justice and Oversight are separate models because their workflow differs. |

**Data model** — `Organization`, `Membership`, `Proposal`, `Deliberation`, `Argument`, `Evidence`, `Endorsement`, `Amendment`, `Ballot`, `BallotOption`, `BallotVote`, `Dispute`, `Mediation`, `OversightRequest`, `AIContribution`, `ReputationEvent`, `AuditLog`. Voting is a JSON-payload schema per system (majority / ranked / approval / quadratic / consensus / delegated) so adding a system is one prompt template, not a schema change.

---

## Save as `bootstrap_trustopen_society.py`

```python
#!/usr/bin/env python3
"""
bootstrap_trustopen_society.py
==============================

Scaffolds TrustOpen Society (society.trustopen.org) as a standalone Django
project on a local Linux machine, ready for VS Code development.

    python3 bootstrap_trustopen_society.py
    python3 bootstrap_trustopen_society.py --target ~/Dev/trustopen-society
    python3 bootstrap_trustopen_society.py --master-css ~/Dev/trustopen-chat/static/css/master.css
    python3 bootstrap_trustopen_society.py --skip-ollama --no-open

Fully independent of trustopen-chat and trustopen-wisdom.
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
    """Register a file. Same robust dedent as the Wisdom bootstrap."""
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

file("requirements.txt", """
    Django==5.0.6
    djangorestframework==3.15.1
    django-environ==0.11.2
    channels==4.1.0
    channels-redis==4.2.0
    daphne==4.1.2
    httpx==0.27.0
    whitenoise==6.6.0
    drf-spectacular==0.27.2
""")

file("manage.py", """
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
""")

file("config/__init__.py", "")

file("config/settings.py", """
    \"\"\"TrustOpen Society — Django settings. Standalone project.\"\"\"
    from pathlib import Path
    import environ

    BASE_DIR = Path(__file__).resolve().parent.parent
    env = environ.Env(DEBUG=(bool, True))
    environ.Env.read_env(BASE_DIR / ".env")

    SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-insecure-change-me")
    DEBUG = env("DEBUG")
    ALLOWED_HOSTS = env.list("ALLOWED_HOSTS",
        default=["localhost", "127.0.0.1", "society.trustopen.org"])
    CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS",
        default=["http://localhost:8000", "http://127.0.0.1:8000",
                 "https://society.trustopen.org"])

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
        "society",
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
            "society.context_processors.trustopen_context",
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
        "TITLE": "TrustOpen Society API",
        "DESCRIPTION": "Civic participation and governance platform.",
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
            "society": {"handlers": ["console"], "level": "DEBUG" if DEBUG else "INFO"},
        },
    }
""")

file("config/urls.py", """
    from django.contrib import admin
    from django.urls import path, include
    from django.conf import settings
    from django.conf.urls.static import static

    urlpatterns = [
        path("admin/", admin.site.urls),
        path("accounts/", include("accounts.urls")),
        path("", include("society.urls")),
    ] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
""")

file("config/asgi.py", """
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
""")

file("config/wsgi.py", """
    import os
    from django.core.wsgi import get_wsgi_application
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    application = get_wsgi_application()
""")

file("config/routing.py", """
    from django.urls import re_path
    from society.consumers import AIConsumer, NoOpConsumer

    websocket_urlpatterns = [
        re_path(r"^ws/society/$", AIConsumer.as_asgi()),
        re_path(r"^ws/.*$", NoOpConsumer.as_asgi()),
    ]
""")

# ===========================================================================
# 2. accounts app (same pattern as Wisdom)
# ===========================================================================

file("accounts/__init__.py", "")
file("accounts/apps.py", """
    from django.apps import AppConfig
    class AccountsConfig(AppConfig):
        default_auto_field = "django.db.models.BigAutoField"
        name = "accounts"
""")

file("accounts/models.py", """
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
        # Society-specific identity levels
        identity_level = models.CharField(
            max_length=20,
            choices=[("unverified","Unverified"),("verified","Verified"),
                     ("expert","Expert"),("organizational","Organizational")],
            default="unverified",
        )
        pseudonym = models.CharField(max_length=80, blank=True)
        jurisdiction = models.CharField(max_length=120, blank=True,
            help_text="e.g. Toronto, ON — used for eligibility scoping")
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        @property
        def id(self):
            return self.pk

        @property
        def display_name(self):
            if self.pseudonym and self.identity_level == "unverified":
                return self.pseudonym
            return self.get_full_name() or self.username

        def save(self, *args, **kwargs):
            if self.is_superuser: self.role = "admin"
            elif self.is_staff and self.role == "user": self.role = "staff"
            super().save(*args, **kwargs)
""")

file("accounts/forms.py", """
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
""")

file("accounts/views.py", """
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
        success_url = reverse_lazy("society-home")
        def form_valid(self, form):
            r = super().form_valid(form)
            login(self.request, self.object)
            messages.success(self.request, "Welcome to TrustOpen Society.")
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
""")

file("accounts/urls.py", """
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
""")

file("accounts/admin.py", """
    from django.contrib import admin
    from django.contrib.auth.admin import UserAdmin
    from .models import User

    @admin.register(User)
    class TrustOpenUserAdmin(UserAdmin):
        list_display = ("username","email","role","identity_level","is_active","created_at")
        list_filter = ("role","identity_level","is_active")
        fieldsets = UserAdmin.fieldsets + (
            ("TrustOpen Society", {"fields": ("email_verified","role","identity_level","pseudonym","jurisdiction")}),
        )
""")

# ===========================================================================
# 3. society app — models
# ===========================================================================

file("society/__init__.py", "")

file("society/apps.py", """
    from django.apps import AppConfig

    SEED_ORGS = [
        ("city-of-toronto", "City of Toronto", "municipal",
         "Municipal government serving 2.9M residents.", "Toronto, ON"),
        ("university-of-toronto", "University of Toronto", "university",
         "Public research university founded 1827.", "Toronto, ON"),
        ("parkdale-community", "Parkdale Community Association", "community",
         "Residents' association serving the Parkdale neighbourhood.", "Toronto, ON"),
        ("ontario-public-service", "Government of Ontario", "provincial",
         "Provincial government of Ontario.", "Ontario"),
    ]

    class SocietyConfig(AppConfig):
        default_auto_field = "django.db.models.BigAutoField"
        name = "society"

        def ready(self):
            from django.db.models.signals import post_migrate
            post_migrate.connect(self._seed, sender=self)

        def _seed(self, **kw):
            from .models import Organization
            for slug, name, kind, desc, juris in SEED_ORGS:
                Organization.objects.get_or_create(
                    slug=slug,
                    defaults={"name": name, "kind": kind,
                              "description": desc, "jurisdiction": juris},
                )
""")

file("society/models.py", """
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
    class OrgKind(models.TextChoices):
        COMMUNITY    = "community",     "Community"
        MUNICIPAL    = "municipal",     "Municipal"
        INDIGENOUS   = "indigenous",    "Indigenous"
        SCHOOL_BOARD = "school_board",  "School Board"
        UNIVERSITY   = "university",    "University"
        PROFESSIONAL = "professional",  "Professional Association"
        NON_PROFIT   = "non_profit",    "Non-Profit"
        CORPORATION  = "corporation",   "Corporation"
        PROVINCIAL   = "provincial",    "Provincial"
        FEDERAL      = "federal",       "Federal"
        INTERNATIONAL = "international", "International"


    class ProposalKind(models.TextChoices):
        CONSULTATION = "consultation", "Public Consultation"
        POLICY       = "policy",       "Policy"
        LEGISLATION  = "legislation",  "Legislation"
        BUDGET       = "budget",       "Budget Item"
        INNOVATION   = "innovation",   "Civic Innovation"


    class ProposalState(models.TextChoices):
        DRAFT    = "draft",    "Draft"
        OPEN     = "open",     "Open"
        REVIEW   = "review",   "Under Review"
        ADOPTED  = "adopted",  "Adopted"
        REJECTED = "rejected", "Rejected"
        ARCHIVED = "archived", "Archived"
        DELETED  = "deleted",  "Deleted"


    class Stance(models.TextChoices):
        FOR     = "for",     "For"
        AGAINST = "against", "Against"
        EVIDENCE = "evidence", "Evidence"
        QUESTION = "question", "Question"


    class VotingSystem(models.TextChoices):
        MAJORITY = "majority", "Majority"
        RANKED   = "ranked",   "Ranked Choice"
        APPROVAL = "approval", "Approval"
        QUADRATIC = "quadratic", "Quadratic"
        CONSENSUS = "consensus", "Consensus"
        DELEGATED = "delegated", "Delegated"


    # ---- Organization + membership ----------------------------------------
    class Organization(TimeStampedModel):
        slug = models.SlugField(unique=True)
        name = models.CharField(max_length=200)
        kind = models.CharField(max_length=20, choices=OrgKind.choices, db_index=True)
        description = models.TextField(blank=True)
        jurisdiction = models.CharField(max_length=200, blank=True)
        parent = models.ForeignKey("self", on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name="children")
        verified = models.BooleanField(default=False)
        metadata = models.JSONField(default=dict, blank=True)

        class Meta:
            ordering = ["name"]

        def __str__(self):
            return self.name

        def save(self, *args, **kwargs):
            if not self.slug:
                self.slug = slugify(self.name)[:180]
            super().save(*args, **kwargs)


    class Membership(TimeStampedModel):
        ROLE_CHOICES = [
            ("observer", "Observer"),
            ("member",   "Member"),
            ("staff",    "Staff"),
            ("admin",    "Administrator"),
        ]
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="society_memberships")
        organization = models.ForeignKey(Organization, on_delete=models.CASCADE,
                                         related_name="memberships")
        role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="member")
        verified = models.BooleanField(default=False,
            help_text="Confirmed as an eligible participant for this organization")
        joined_at = models.DateTimeField(auto_now_add=True)
        class Meta:
            unique_together = [("user", "organization")]
            ordering = ["-joined_at"]


    # ---- Proposals and deliberation ---------------------------------------
    class Proposal(TimeStampedModel):
        kind = models.CharField(max_length=20, choices=ProposalKind.choices, db_index=True)
        state = models.CharField(max_length=20, choices=ProposalState.choices,
                                 default=ProposalState.OPEN)
        title = models.CharField(max_length=300)
        body = models.TextField(blank=True)
        author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                   related_name="society_proposals")
        organization = models.ForeignKey(Organization, on_delete=models.PROTECT,
                                         null=True, blank=True, related_name="proposals")
        slug = models.SlugField(max_length=300, blank=True, db_index=True)
        metadata = models.JSONField(default=dict, blank=True)
        tags = models.JSONField(default=list, blank=True)
        deadline = models.DateTimeField(null=True, blank=True)
        views_count = models.IntegerField(default=0)
        deleted_at = models.DateTimeField(null=True, blank=True)

        class Meta:
            ordering = ["-updated_at"]
            indexes = [
                models.Index(fields=["kind", "state", "-updated_at"]),
                models.Index(fields=["organization", "kind"]),
                models.Index(fields=["author"]),
            ]

        def __str__(self):
            return f"{self.get_kind_display()}: {self.title[:60]}"

        def save(self, *args, **kwargs):
            if not self.slug:
                base = slugify(self.title)[:180] or str(self.id)[:8]
                self.slug = base
                n, original = 1, base
                while Proposal.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                    n += 1
                    self.slug = f"{original}-{n}"
            super().save(*args, **kwargs)

        @property
        def is_open(self):
            if self.deadline and timezone.now() > self.deadline:
                return False
            return self.state == ProposalState.OPEN

        @property
        def endorsement_tally(self):
            tally = {"support": 0, "oppose": 0, "critical": 0}
            for e in self.endorsements.values("stance").annotate(n=models.Count("id")):
                tally[e["stance"]] = e["n"]
            return tally


    class Deliberation(TimeStampedModel):
        """A threaded discussion anchored to a proposal."""
        proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE,
                                     related_name="deliberations")
        title = models.CharField(max_length=200, blank=True)
        body = models.TextField(blank=True)
        author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
        parent = models.ForeignKey("self", on_delete=models.CASCADE,
                                   null=True, blank=True, related_name="replies")
        is_ai = models.BooleanField(default=False)
        ai_model = models.CharField(max_length=100, blank=True)
        class Meta:
            ordering = ["created_at"]

        def __str__(self):
            return f"Deliberation on {self.proposal.title[:40]}"


    class Argument(TimeStampedModel):
        """A structured argument (for/against/evidence) attached to a
        deliberation thread. Threading via `parent` gives us a debate tree."""
        proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE,
                                     related_name="arguments")
        deliberation = models.ForeignKey(Deliberation, on_delete=models.CASCADE,
                                         null=True, blank=True,
                                         related_name="arguments")
        author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                   related_name="society_arguments")
        parent = models.ForeignKey("self", on_delete=models.CASCADE,
                                   null=True, blank=True, related_name="replies")
        stance = models.CharField(max_length=20, choices=Stance.choices)
        body = models.TextField()
        is_ai = models.BooleanField(default=False)
        ai_model = models.CharField(max_length=100, blank=True)
        ai_provider = models.CharField(max_length=100, blank=True)
        invoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                       null=True, blank=True,
                                       related_name="society_ai_invocations")
        generated_at = models.DateTimeField(null=True, blank=True)
        class Meta:
            ordering = ["created_at"]

        def score(self):
            from django.db.models import Sum
            return self.votes.aggregate(s=Sum("value"))["s"] or 0


    class ArgumentVote(TimeStampedModel):
        argument = models.ForeignKey(Argument, on_delete=models.CASCADE,
                                     related_name="votes")
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
        value = models.SmallIntegerField(
            validators=[MinValueValidator(-1), MaxValueValidator(1)])
        class Meta:
            unique_together = [("argument", "user")]


    class Evidence(TimeStampedModel):
        proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE,
                                     related_name="evidence")
        argument = models.ForeignKey(Argument, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name="evidence")
        author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
        title = models.CharField(max_length=300)
        url = models.URLField(blank=True)
        body = models.TextField(blank=True)
        credibility = models.SmallIntegerField(default=3,
            validators=[MinValueValidator(1), MaxValueValidator(5)])
        class Meta:
            ordering = ["-created_at"]
            verbose_name_plural = "Evidence"


    class Endorsement(TimeStampedModel):
        proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE,
                                     related_name="endorsements")
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
        stance = models.CharField(max_length=20,
            choices=[("support","Support"),("oppose","Oppose"),("critical","Critical")])
        note = models.CharField(max_length=200, blank=True)
        class Meta:
            unique_together = [("proposal", "user")]


    # ---- Amendments -------------------------------------------------------
    class Amendment(TimeStampedModel):
        proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE,
                                     related_name="amendments")
        author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
        title = models.CharField(max_length=300)
        body = models.TextField(help_text="Markdown diff or full proposed text")
        rationale = models.TextField(blank=True)
        status = models.CharField(max_length=20, default="proposed",
            choices=[("proposed","Proposed"),("accepted","Accepted"),
                     ("rejected","Rejected"),("withdrawn","Withdrawn")])
        class Meta:
            ordering = ["created_at"]


    # ---- Ballots and votes ------------------------------------------------
    class Ballot(TimeStampedModel):
        proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE,
                                     related_name="ballots")
        title = models.CharField(max_length=200)
        description = models.TextField(blank=True)
        voting_system = models.CharField(max_length=20, choices=VotingSystem.choices,
                                         default=VotingSystem.MAJORITY)
        opens_at = models.DateTimeField(default=timezone.now)
        closes_at = models.DateTimeField(null=True, blank=True)
        state = models.CharField(max_length=20, default="open",
            choices=[("draft","Draft"),("open","Open"),("closed","Closed")])
        created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
        metadata = models.JSONField(default=dict, blank=True,
            help_text="Voting-system specific config: e.g. ranked_choices, point_budget")
        class Meta:
            ordering = ["-opens_at"]

        def is_open(self):
            if self.state != "open": return False
            if self.closes_at and timezone.now() > self.closes_at: return False
            return True


    class BallotOption(TimeStampedModel):
        ballot = models.ForeignKey(Ballot, on_delete=models.CASCADE, related_name="options")
        label = models.CharField(max_length=200)
        description = models.TextField(blank=True)
        order = models.IntegerField(default=0)
        class Meta:
            ordering = ["order", "label"]


    class BallotVote(TimeStampedModel):
        ballot = models.ForeignKey(Ballot, on_delete=models.CASCADE,
                                   related_name="votes")
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
        payload = models.JSONField(default=dict,
            help_text="Choice schema depends on ballot.voting_system")
        class Meta:
            unique_together = [("ballot", "user")]
            ordering = ["-created_at"]


    # ---- Law & Justice ----------------------------------------------------
    class Dispute(TimeStampedModel):
        STATE_CHOICES = [
            ("open","Open"),("mediation","In Mediation"),
            ("resolved","Resolved"),("withdrawn","Withdrawn"),("escalated","Escalated"),
        ]
        kind = models.CharField(max_length=30, default="community",
            choices=[("community","Community"),("contractual","Contractual"),
                     ("restorative","Restorative Justice"),
                     ("landlord_tenant","Landlord-Tenant")])
        title = models.CharField(max_length=300)
        body = models.TextField()
        claimant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                     related_name="disputes_claimant")
        respondent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                       null=True, blank=True,
                                       related_name="disputes_respondent")
        state = models.CharField(max_length=20, choices=STATE_CHOICES, default="open")
        jurisdiction = models.CharField(max_length=200, blank=True)
        class Meta:
            ordering = ["-created_at"]


    class Mediation(TimeStampedModel):
        dispute = models.ForeignKey(Dispute, on_delete=models.CASCADE,
                                    related_name="mediations")
        mediator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                     related_name="mediations")
        body = models.TextField()
        proposed_resolution = models.TextField(blank=True)
        resolved = models.BooleanField(default=False)
        class Meta:
            ordering = ["-created_at"]


    # ---- Oversight --------------------------------------------------------
    class OversightRequest(TimeStampedModel):
        KIND_CHOICES = [
            ("explanation","Request for Explanation"),
            ("commitment","Commitment Tracking"),
            ("report","Accountability Report"),
            ("outcome","Outcome Measurement"),
        ]
        STATE_CHOICES = [
            ("open","Open"),("acknowledged","Acknowledged"),
            ("responded","Responded"),("closed","Closed"),
        ]
        kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="explanation")
        title = models.CharField(max_length=300)
        body = models.TextField()
        author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
        organization = models.ForeignKey(Organization, on_delete=models.PROTECT,
                                         related_name="oversight_requests")
        state = models.CharField(max_length=20, choices=STATE_CHOICES, default="open")
        response = models.TextField(blank=True)
        responded_at = models.DateTimeField(null=True, blank=True)
        class Meta:
            ordering = ["-created_at"]


    # ---- Reputation -------------------------------------------------------
    class ReputationEvent(TimeStampedModel):
        DOMAINS = [
            ("governance","Governance"),("policy","Policy"),
            ("law","Law"),("justice","Justice"),
            ("research","Research"),("public_admin","Public Administration"),
        ]
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="society_reputation")
        delta = models.IntegerField()
        domain = models.CharField(max_length=20, choices=DOMAINS, default="governance")
        reason = models.CharField(max_length=64)
        target_type = models.CharField(max_length=32, blank=True)
        target_id = models.UUIDField(null=True, blank=True)
        class Meta:
            ordering = ["-created_at"]


    # ---- AI contributions -------------------------------------------------
    class AIContribution(TimeStampedModel):
        proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE,
                                     related_name="ai_contributions",
                                     null=True, blank=True)
        dispute = models.ForeignKey(Dispute, on_delete=models.CASCADE,
                                    related_name="ai_contributions",
                                    null=True, blank=True)
        action = models.CharField(max_length=40,
            help_text="summarize | impact | consensus | explain | draft | compare")
        model = models.CharField(max_length=100)
        provider = models.CharField(max_length=100, default="ollama")
        body = models.TextField()
        invoked_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                       on_delete=models.SET_NULL, null=True)
        generated_at = models.DateTimeField(default=timezone.now)
        metadata = models.JSONField(default=dict, blank=True)
        class Meta:
            ordering = ["-created_at"]


    # ---- Audit ------------------------------------------------------------
    class AuditLog(TimeStampedModel):
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                 null=True, blank=True)
        action = models.CharField(max_length=64)
        target_type = models.CharField(max_length=64, blank=True)
        target_id = models.UUIDField(null=True, blank=True)
        original_value = models.JSONField(default=dict, blank=True)
        modified_value = models.JSONField(default=dict, blank=True)
        ip_address = models.GenericIPAddressField(null=True, blank=True)
        class Meta:
            ordering = ["-created_at"]
""")

file("society/reputation.py", """
    \"\"\"Append-only reputation ledger, scoped by governance domain.\"\"\"
    from django.db import transaction
    from django.db.models import Sum
    from .models import ReputationEvent

    DAILY_CAPS = {
        "proposal_create": 20, "argument_create": 30,
        "upvote_received": 40, "amendment_accepted": 30,
        "evidence_submitted": 15,
    }

    POINTS = {
        "proposal_create": 3, "argument_create": 2,
        "upvote_received": 1, "downvote_received": -1,
        "amendment_accepted": 10, "evidence_submitted": 2,
        "oversight_response": 15, "mediation_completed": 20,
    }

    def award(user, delta, reason, *, domain="governance",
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
""")

file("society/ollama_client.py", """
    \"\"\"Standalone Ollama client — identical interface to chat/wisdom.\"\"\"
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
""")

file("society/ai.py", """
    \"\"\"AI provider registry and prompt construction for governance tasks.\"\"\"
    from __future__ import annotations
    import json
    from asgiref.sync import sync_to_async
    from django.utils import timezone
    from .ollama_client import OllamaClient, OllamaError
    from .models import AIContribution


    ACTIONS = {
        "summarize": (
            "You are an AI deliberation facilitator in TrustOpen Society. "
            "Summarize the following governance discussion clearly and neutrally. "
            "Include: (1) the proposal's core question, (2) the main arguments "
            "for, (3) the main arguments against, (4) areas of emerging consensus, "
            "(5) unresolved concerns. Use Markdown with headers and bullet lists. "
            "Do not take sides. If the discussion contains weak or unsupported "
            "claims, note them factually."
        ),
        "impact": (
            "You are an AI policy analyst in TrustOpen Society. "
            "Produce an evidence-grounded impact analysis of the following proposal. "
            "Structure: (1) Summary of the proposal, (2) Who benefits and how, "
            "(3) Who bears costs and how, (4) Short-term vs long-term effects, "
            "(5) Equity and distributional considerations, (6) Implementation risks, "
            "(7) Open questions that require more evidence. "
            "Never fabricate data; mark unknowns explicitly. Use Markdown."
        ),
        "consensus": (
            "You are an AI consensus analyst in TrustOpen Society. "
            "Analyze the following deliberation and identify: "
            "(1) Points where most participants agree, (2) Points of genuine "
            "disagreement, (3) The strongest unresolved concern, (4) A proposed "
            "way forward for the community to reach resolution. "
            "Be explicit about confidence. Use Markdown."
        ),
        "explain": (
            "You are an AI plain-language explainer in TrustOpen Society. "
            "Explain the following legislative or policy text in plain language "
            "for a general audience: (1) What it does, (2) Who it affects, "
            "(3) What changes from the status quo, (4) Key terms defined simply, "
            "(5) Questions citizens should ask their representatives. "
            "Do NOT give legal advice. Use Markdown."
        ),
        "draft": (
            "You are an AI drafting assistant in TrustOpen Society. "
            "Help draft the following governance document (policy, bill, budget "
            "line, or civic innovation). Produce a clear, well-structured draft "
            "with: (1) Purpose, (2) Scope, (3) Key provisions, (4) Implementation "
            "considerations, (5) Evaluation mechanisms. This is a *starting point* "
            "for human deliberation, not a final document. Use Markdown."
        ),
        "compare": (
            "You are an AI comparative analyst in TrustOpen Society. "
            "Compare the following alternatives (amendments, competing proposals, "
            "or design options). Produce a table of trade-offs across: scope, "
            "cost, equity, feasibility, risks, and long-term effects. "
            "Conclude with which alternatives seem strongest under which "
            "conditions. Do not recommend one over another. Use Markdown."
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


    def _gather_context(proposal=None, dispute=None):
        \"\"\"Build a text blob of the governance item's current state.
        Synchronous because it queries the ORM; caller wraps in
        sync_to_async (see stream_ai_assist below).\"\"\"
        parts = []
        if proposal:
            parts.append(f"# Proposal: {proposal.title}")
            parts.append(f"Kind: {proposal.get_kind_display()}")
            parts.append(f"State: {proposal.get_state_display()}")
            if proposal.organization:
                parts.append(f"Published by: {proposal.organization.name}")
            if proposal.body:
                parts.append(f"\\n## Body\\n{proposal.body}")
            if proposal.metadata:
                parts.append(f"\\n## Metadata\\n```json\\n"
                             f"{json.dumps(proposal.metadata, indent=2)}\\n```")
            # Arguments
            args = list(proposal.arguments.all()[:20])
            if args:
                parts.append("\\n## Arguments")
                for a in args:
                    parts.append(f"\\n### [{a.stance.upper()}] by "
                                 f"{a.author.display_name}\\n{a.body}")
            # Amendments
            amd = list(proposal.amendments.filter(status="proposed")[:10])
            if amd:
                parts.append("\\n## Proposed amendments")
                for m in amd:
                    parts.append(f"\\n### {m.title}\\n{m.body}\\n"
                                 f"Rationale: {m.rationale}")
            # Endorsements
            t = {"support": 0, "oppose": 0, "critical": 0}
            for e in proposal.endorsements.values("stance").annotate(
                    n=__import__("django.db.models", fromlist=["Count"]).Count("id")):
                t[e["stance"]] = e["n"]
            parts.append(f"\\n## Endorsements: {t['support']} support, "
                         f"{t['oppose']} oppose, {t['critical']} critical")
        if dispute:
            parts.append(f"# Dispute: {dispute.title}")
            parts.append(f"Kind: {dispute.get_kind_display()}")
            parts.append(f"\\n## Claim\\n{dispute.body}")
            for m in dispute.mediations.all()[:5]:
                parts.append(f"\\n### Mediation by {m.mediator.display_name}\\n{m.body}")
        return "\\n\\n".join(parts)


    async def stream_ai_assist(proposal=None, dispute=None, action="summarize",
                               model="llama3", provider="ollama"):
        if action not in ACTIONS:
            raise OllamaError(f"Unknown action: {action}")
        p = PROVIDERS.get(provider)
        if not p:
            raise OllamaError(f"Unknown provider: {provider}")

        context = await sync_to_async(_gather_context)(proposal, dispute)

        messages = [
            {"role": "system", "content": ACTIONS[action]},
            {"role": "user",
             "content": f"Here is the governance context:\\n\\n{context}\\n\\n"
                        f"Produce the {action} response now."},
        ]
        async for delta in p.stream(model, messages):
            if delta:
                yield delta


    def save_ai_contribution(*, proposal=None, dispute=None, action,
                             model, provider, text, invoked_by):
        return AIContribution.objects.create(
            proposal=proposal, dispute=dispute, action=action,
            model=model, provider=provider, body=text,
            invoked_by=invoked_by, generated_at=timezone.now(),
        )
""")

file("society/consumers.py", """
    \"\"\"WebSocket consumer for streaming AI governance assistance.\"\"\"
    from __future__ import annotations
    import json
    from channels.db import database_sync_to_async
    from channels.generic.websocket import AsyncWebsocketConsumer
    from .ai import stream_ai_assist, save_ai_contribution
    from .models import Proposal, Dispute
    from .ollama_client import OllamaError
    from .reputation import award, POINTS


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
            proposal_id = p.get("proposal_id")
            dispute_id = p.get("dispute_id")

            proposal = await self._get_proposal(proposal_id) if proposal_id else None
            dispute = await self._get_dispute(dispute_id) if dispute_id else None
            if not (proposal or dispute):
                return await self._err("Target not found")

            chunks = []
            try:
                await self.send(json.dumps({
                    "type": "start", "assist": assist_action,
                    "model": model, "provider": provider,
                    "proposal_id": str(proposal.id) if proposal else None,
                    "dispute_id": str(dispute.id) if dispute else None,
                }))
                async for delta in stream_ai_assist(
                    proposal=proposal, dispute=dispute, action=assist_action,
                    model=model, provider=provider,
                ):
                    chunks.append(delta)
                    await self.send(json.dumps({"type": "chunk", "delta": delta}))
            except OllamaError as exc:
                return await self._err(f"LLM error: {exc}")
            except Exception as exc:
                return await self._err(f"Unexpected error: {exc}")

            contrib = await self._save(proposal, dispute, assist_action,
                                       model, provider, "".join(chunks))
            await self.send(json.dumps({
                "type": "end",
                "contribution_id": str(contrib.id),
            }))

        async def _err(self, msg):
            await self.send(json.dumps({"type": "error", "message": msg}))

        @database_sync_to_async
        def _get_proposal(self, pid):
            if not pid: return None
            return Proposal.objects.filter(id=pid).exclude(state="deleted").first()

        @database_sync_to_async
        def _get_dispute(self, did):
            if not did: return None
            return Dispute.objects.filter(id=did).first()

        @database_sync_to_async
        def _save(self, proposal, dispute, action, model, provider, text):
            return save_ai_contribution(
                proposal=proposal, dispute=dispute, action=action,
                model=model, provider=provider, text=text,
                invoked_by=self.user,
            )


    class NoOpConsumer(AsyncWebsocketConsumer):
        \"\"\"Swallows any other /ws/ path so stale cross-service tabs stop
        producing 'No route found' tracebacks.\"\"\"
        async def connect(self):
            await self.accept()
            await self.close(code=4004)
""")

# ===========================================================================
# 4. society — serializers, API, views, urls, admin
# ===========================================================================

file("society/serializers.py", """
    from rest_framework import serializers
    from .models import (
        Organization, Membership, Proposal, Deliberation, Argument, ArgumentVote,
        Evidence, Endorsement, Amendment, Ballot, BallotOption, BallotVote,
        Dispute, Mediation, OversightRequest, ReputationEvent, AIContribution,
    )


    class OrganizationSerializer(serializers.ModelSerializer):
        class Meta:
            model = Organization
            fields = ["id","slug","name","kind","description","jurisdiction",
                      "parent","verified","metadata","created_at"]
            read_only_fields = ["slug","verified","created_at"]


    class MembershipSerializer(serializers.ModelSerializer):
        class Meta:
            model = Membership
            fields = ["id","user","organization","role","verified","joined_at"]
            read_only_fields = ["user","joined_at"]


    class ArgumentSerializer(serializers.ModelSerializer):
        author_name = serializers.CharField(source="author.display_name", read_only=True)
        score = serializers.SerializerMethodField()
        class Meta:
            model = Argument
            fields = ["id","proposal","deliberation","author","author_name",
                      "parent","stance","body","is_ai","ai_model","ai_provider",
                      "generated_at","created_at","score"]
            read_only_fields = ["author","is_ai","ai_model","ai_provider","generated_at","created_at"]
        def get_score(self, obj): return obj.score()


    class DeliberationSerializer(serializers.ModelSerializer):
        author_name = serializers.CharField(source="author.display_name", read_only=True)
        class Meta:
            model = Deliberation
            fields = ["id","proposal","title","body","author","author_name",
                      "parent","is_ai","ai_model","created_at"]
            read_only_fields = ["author","is_ai","created_at"]


    class EvidenceSerializer(serializers.ModelSerializer):
        author_name = serializers.CharField(source="author.display_name", read_only=True)
        class Meta:
            model = Evidence
            fields = ["id","proposal","argument","author","author_name",
                      "title","url","body","credibility","created_at"]
            read_only_fields = ["author","created_at"]


    class EndorsementSerializer(serializers.ModelSerializer):
        class Meta:
            model = Endorsement
            fields = ["id","proposal","user","stance","note","created_at"]
            read_only_fields = ["user","created_at"]


    class AmendmentSerializer(serializers.ModelSerializer):
        author_name = serializers.CharField(source="author.display_name", read_only=True)
        class Meta:
            model = Amendment
            fields = ["id","proposal","author","author_name","title","body",
                      "rationale","status","created_at"]
            read_only_fields = ["author","status","created_at"]


    class BallotOptionSerializer(serializers.ModelSerializer):
        class Meta:
            model = BallotOption
            fields = ["id","ballot","label","description","order"]


    class BallotSerializer(serializers.ModelSerializer):
        options = BallotOptionSerializer(many=True, read_only=True)
        class Meta:
            model = Ballot
            fields = ["id","proposal","title","description","voting_system",
                      "opens_at","closes_at","state","created_by","metadata",
                      "options","created_at"]
            read_only_fields = ["created_by","created_at"]


    class BallotVoteSerializer(serializers.ModelSerializer):
        class Meta:
            model = BallotVote
            fields = ["id","ballot","user","payload","created_at"]
            read_only_fields = ["user","created_at"]


    class ProposalSerializer(serializers.ModelSerializer):
        author_name = serializers.CharField(source="author.display_name", read_only=True)
        organization_name = serializers.CharField(source="organization.name",
                                                  read_only=True, default="")
        endorsement_tally = serializers.SerializerMethodField()
        class Meta:
            model = Proposal
            fields = ["id","kind","state","title","body","author","author_name",
                      "organization","organization_name","slug","metadata","tags",
                      "deadline","views_count","created_at","updated_at",
                      "endorsement_tally"]
            read_only_fields = ["author","slug","views_count","created_at","updated_at"]
        def get_endorsement_tally(self, obj): return obj.endorsement_tally


    class ProposalDetailSerializer(ProposalSerializer):
        arguments = ArgumentSerializer(many=True, read_only=True)
        amendments = AmendmentSerializer(many=True, read_only=True)
        ballots = BallotSerializer(many=True, read_only=True)
        class Meta(ProposalSerializer.Meta):
            fields = ProposalSerializer.Meta.fields + [
                "arguments","amendments","ballots"
            ]


    class DisputeSerializer(serializers.ModelSerializer):
        class Meta:
            model = Dispute
            fields = ["id","kind","title","body","claimant","respondent",
                      "state","jurisdiction","created_at"]
            read_only_fields = ["claimant","state","created_at"]


    class MediationSerializer(serializers.ModelSerializer):
        class Meta:
            model = Mediation
            fields = ["id","dispute","mediator","body","proposed_resolution",
                      "resolved","created_at"]
            read_only_fields = ["mediator","resolved","created_at"]


    class OversightSerializer(serializers.ModelSerializer):
        class Meta:
            model = OversightRequest
            fields = ["id","kind","title","body","author","organization",
                      "state","response","responded_at","created_at"]
            read_only_fields = ["author","state","response","responded_at","created_at"]


    class ReputationSerializer(serializers.ModelSerializer):
        class Meta:
            model = ReputationEvent
            fields = ["id","delta","domain","reason","target_type","created_at"]


    class AIContributionSerializer(serializers.ModelSerializer):
        class Meta:
            model = AIContribution
            fields = "__all__"
""")

file("society/api.py", """
    from django.db.models import Q
    from rest_framework import viewsets, views, status
    from rest_framework.decorators import action
    from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
    from rest_framework.response import Response

    from .models import (
        Organization, Membership, Proposal, Argument, Deliberation, Evidence,
        Endorsement, Amendment, Ballot, BallotOption, BallotVote,
        Dispute, Mediation, OversightRequest,
    )
    from .reputation import award, total, POINTS
    from .serializers import (
        OrganizationSerializer, MembershipSerializer, ProposalSerializer,
        ProposalDetailSerializer, ArgumentSerializer, DeliberationSerializer,
        EvidenceSerializer, EndorsementSerializer, AmendmentSerializer,
        BallotSerializer, BallotVoteSerializer, DisputeSerializer,
        MediationSerializer, OversightSerializer,
    )


    class OrganizationViewSet(viewsets.ModelViewSet):
        serializer_class = OrganizationSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Organization.objects.all()
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            if q := self.request.query_params.get("q"):
                qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
            return qs
        def perform_create(self, serializer):
            if self.request.user.role not in ("staff","admin"):
                raise PermissionError("Only staff can create organizations")
            serializer.save()


    class ProposalViewSet(viewsets.ModelViewSet):
        serializer_class = ProposalSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Proposal.objects.exclude(state="deleted").select_related("author","organization")
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
            if o := self.request.query_params.get("organization"): qs = qs.filter(organization_id=o)
            if org_kind := self.request.query_params.get("org_kind"):
                qs = qs.filter(organization__kind=org_kind)
            if a := self.request.query_params.get("author"):
                qs = qs.filter(author__username=a)
            if q := self.request.query_params.get("q"):
                qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
            return qs
        def get_serializer_class(self):
            if self.action == "retrieve": return ProposalDetailSerializer
            return ProposalSerializer
        def perform_create(self, serializer):
            prop = serializer.save(author=self.request.user)
            award(self.request.user, POINTS["proposal_create"], "proposal_create",
                  domain="governance", target_type="proposal", target_id=prop.id)
        def perform_destroy(self, instance):
            instance.state = "deleted"
            instance.save(update_fields=["state"])


    class ArgumentViewSet(viewsets.ModelViewSet):
        serializer_class = ArgumentSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Argument.objects.all().select_related("author","proposal")
            if pid := self.request.query_params.get("proposal"):
                qs = qs.filter(proposal_id=pid)
            if s := self.request.query_params.get("stance"):
                qs = qs.filter(stance=s)
            return qs
        def perform_create(self, serializer):
            a = serializer.save(author=self.request.user)
            award(self.request.user, POINTS["argument_create"], "argument_create",
                  domain="governance", target_type="argument", target_id=a.id)


    class DeliberationViewSet(viewsets.ModelViewSet):
        serializer_class = DeliberationSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Deliberation.objects.all()
            if pid := self.request.query_params.get("proposal"):
                qs = qs.filter(proposal_id=pid)
            return qs
        def perform_create(self, serializer):
            serializer.save(author=self.request.user)


    class EvidenceViewSet(viewsets.ModelViewSet):
        serializer_class = EvidenceSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Evidence.objects.all()
            if pid := self.request.query_params.get("proposal"):
                qs = qs.filter(proposal_id=pid)
            return qs
        def perform_create(self, serializer):
            e = serializer.save(author=self.request.user)
            award(self.request.user, POINTS["evidence_submitted"], "evidence_submitted",
                  domain="governance", target_type="evidence", target_id=e.id)


    class EndorsementViewSet(viewsets.ModelViewSet):
        serializer_class = EndorsementSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self): return Endorsement.objects.none()
        def create(self, request):
            pid = request.data.get("proposal")
            stance = request.data.get("stance")
            if stance not in ("support","oppose","critical"):
                return Response({"error":"invalid stance"}, status=400)
            e, created = Endorsement.objects.update_or_create(
                proposal_id=pid, user=request.user,
                defaults={"stance": stance, "note": request.data.get("note","")},
            )
            return Response(EndorsementSerializer(e).data,
                            status=201 if created else 200)


    class AmendmentViewSet(viewsets.ModelViewSet):
        serializer_class = AmendmentSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Amendment.objects.all()
            if pid := self.request.query_params.get("proposal"):
                qs = qs.filter(proposal_id=pid)
            return qs
        def perform_create(self, serializer):
            serializer.save(author=self.request.user)


    class BallotViewSet(viewsets.ModelViewSet):
        serializer_class = BallotSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Ballot.objects.all().prefetch_related("options")
            if pid := self.request.query_params.get("proposal"):
                qs = qs.filter(proposal_id=pid)
            return qs


    class BallotVoteViewSet(viewsets.ModelViewSet):
        serializer_class = BallotVoteSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self): return BallotVote.objects.none()
        def create(self, request):
            ballot = Ballot.objects.filter(id=request.data.get("ballot")).first()
            if not ballot:
                return Response({"error":"ballot not found"}, status=404)
            if not ballot.is_open():
                return Response({"error":"ballot is closed"}, status=400)
            payload = request.data.get("payload") or {}
            vote, created = BallotVote.objects.update_or_create(
                ballot=ballot, user=request.user, defaults={"payload": payload})
            return Response(BallotVoteSerializer(vote).data, status=201 if created else 200)


    class DisputeViewSet(viewsets.ModelViewSet):
        serializer_class = DisputeSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Dispute.objects.all()
            if s := self.request.query_params.get("state"): qs = qs.filter(state=s)
            return qs
        def perform_create(self, serializer):
            serializer.save(claimant=self.request.user)


    class MediationViewSet(viewsets.ModelViewSet):
        serializer_class = MediationSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self):
            return Mediation.objects.filter(dispute__claimant=self.request.user) | \\
                   Mediation.objects.filter(dispute__respondent=self.request.user)
        def perform_create(self, serializer):
            serializer.save(mediator=self.request.user)


    class OversightViewSet(viewsets.ModelViewSet):
        serializer_class = OversightSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = OversightRequest.objects.all()
            if o := self.request.query_params.get("organization"):
                qs = qs.filter(organization_id=o)
            return qs
        def perform_create(self, serializer):
            serializer.save(author=self.request.user)


    class MeView(views.APIView):
        permission_classes = [IsAuthenticated]
        def get(self, request):
            return Response({
                "uuid": str(request.user.pk),
                "username": request.user.username,
                "display_name": request.user.display_name,
                "identity_level": request.user.identity_level,
                "reputation": {
                    "total": total(request.user),
                    "governance": total(request.user, "governance"),
                    "policy":     total(request.user, "policy"),
                    "law":        total(request.user, "law"),
                    "justice":    total(request.user, "justice"),
                },
                "memberships": list(
                    Membership.objects.filter(user=request.user)
                    .values("organization__name", "role", "verified")
                ),
            })
""")

file("society/views.py", """
    import asyncio
    from django.contrib.auth.decorators import login_required
    from django.db.models import Count, Q
    from django.http import Http404
    from django.shortcuts import render, get_object_or_404, redirect

    from .models import (
        Organization, Proposal, ProposalKind, ProposalState, Deliberation,
        Argument, Evidence, Endorsement, Amendment, Ballot, BallotOption,
        Dispute, OversightRequest, OrgKind,
    )
    from .ollama_client import OllamaClient
    from .reputation import award, POINTS


    # URL slug → human label + backing kind (or None for special apps)
    APP_MAP = {
        "consultations": {"label": "Public Consultations",
                          "kind": ProposalKind.CONSULTATION,
                          "accent": "#15803D"},
        "policies":      {"label": "Policy Development",
                          "kind": ProposalKind.POLICY,
                          "accent": "#0369A1"},
        "legislation":   {"label": "Legislative Participation",
                          "kind": ProposalKind.LEGISLATION,
                          "accent": "#7C3AED"},
        "budgets":       {"label": "Participatory Budgeting",
                          "kind": ProposalKind.BUDGET,
                          "accent": "#CA8A04"},
        "universities":  {"label": "University Governance",
                          "kind": None, "org_kind": OrgKind.UNIVERSITY,
                          "accent": "#0891B2"},
        "organizations": {"label": "Organizational Governance",
                          "kind": None, "org_kind": None,
                          "accent": "#15803D"},
        "justice":       {"label": "Law & Justice",
                          "kind": None, "special": "dispute",
                          "accent": "#B91C1C"},
        "oversight":     {"label": "Public Oversight",
                          "kind": None, "special": "oversight",
                          "accent": "#0F766E"},
        "innovation":    {"label": "Civic Innovation Lab",
                          "kind": ProposalKind.INNOVATION,
                          "accent": "#7C3AED"},
    }


    def _models():
        try: return asyncio.run(OllamaClient().list_model_names())
        except Exception: return ["llama3"]


    def home(request):
        stats = {
            "organizations": Organization.objects.count(),
            "proposals": Proposal.objects.exclude(state="deleted").count(),
            "arguments": Argument.objects.count(),
            "disputes": Dispute.objects.filter(state="open").count(),
        }
        return render(request, "society/home.html", {
            "stats": stats, "apps": APP_MAP,
        })


    def app_view(request, kind_slug):
        if kind_slug not in APP_MAP:
            raise Http404
        app = APP_MAP[kind_slug]
        if app.get("special") == "dispute":
            return _dispute_list(request, app, kind_slug)
        if app.get("special") == "oversight":
            return _oversight_list(request, app, kind_slug)
        if app.get("org_kind") is not None or (app.get("kind") is None and not app.get("org_kind")):
            return _org_or_proposal_list(request, app, kind_slug)
        return _proposal_list(request, app, kind_slug)


    def _proposal_list(request, app, kind_slug):
        qs = Proposal.objects.filter(kind=app["kind"]).exclude(state="deleted")
        if q := request.GET.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
        if s := request.GET.get("state"):
            qs = qs.filter(state=s)
        if o := request.GET.get("org"):
            qs = qs.filter(organization__slug=o)
        qs = qs.select_related("author","organization").annotate(
            n_args=Count("arguments"),
            n_amd=Count("amendments", distinct=True),
        )
        return render(request, "society/proposal_list.html", {
            "kind_slug": kind_slug, "app": app,
            "proposals": qs, "filter_q": q or "", "filter_state": s or "",
            "orgs": Organization.objects.all(),
        })


    def _org_or_proposal_list(request, app, kind_slug):
        org_kind = app.get("org_kind")
        qs = Organization.objects.all()
        if org_kind:
            qs = qs.filter(kind=org_kind)
        if q := request.GET.get("q"):
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
        orgs = list(qs)
        proposals = Proposal.objects.filter(
            organization__in=orgs
        ).exclude(state="deleted").select_related("author","organization")[:50] \\
            if orgs else Proposal.objects.none()
        return render(request, "society/organization_list.html", {
            "kind_slug": kind_slug, "app": app,
            "organizations": orgs, "proposals": proposals,
            "filter_q": q or "",
        })


    def _dispute_list(request, app, kind_slug):
        qs = Dispute.objects.all()
        if s := request.GET.get("state"):
            qs = qs.filter(state=s)
        return render(request, "society/dispute_list.html", {
            "kind_slug": kind_slug, "app": app,
            "disputes": qs, "filter_state": s or "",
        })


    def _oversight_list(request, app, kind_slug):
        qs = OversightRequest.objects.select_related("organization","author")
        if s := request.GET.get("state"):
            qs = qs.filter(state=s)
        return render(request, "society/oversight_list.html", {
            "kind_slug": kind_slug, "app": app,
            "requests": qs, "filter_state": s or "",
        })


    def organization_detail(request, slug):
        org = get_object_or_404(Organization, slug=slug)
        proposals = org.proposals.exclude(state="deleted").select_related("author")
        return render(request, "society/organization_detail.html", {
            "org": org, "proposals": proposals,
            "members": org.memberships.select_related("user")[:20],
            "is_member": request.user.is_authenticated and
                         org.memberships.filter(user=request.user).exists(),
        })


    def proposal_detail(request, pk):
        proposal = get_object_or_404(Proposal, id=pk)
        if proposal.state == "deleted":
            raise Http404
        Proposal.objects.filter(pk=proposal.pk).update(
            views_count=proposal.views_count + 1)
        arguments = proposal.arguments.select_related("author").prefetch_related("votes")
        by_stance = {"for": [], "against": [], "evidence": [], "question": []}
        for a in arguments:
            by_stance[a.stance].append(a)
        ballots = proposal.ballots.prefetch_related("options","votes")
        amds = proposal.amendments.select_related("author")
        evidence = proposal.evidence.select_related("author")[:20]
        endorsements = proposal.endorsements.select_related("user")
        my_endorsement = None
        if request.user.is_authenticated:
            my_endorsement = endorsements.filter(user=request.user).first()
        ai_history = proposal.ai_contributions.select_related("invoked_by")[:10]
        return render(request, "society/proposal_detail.html", {
            "proposal": proposal,
            "arguments_by_stance": by_stance,
            "ballots": ballots,
            "amendments": amds,
            "evidence": evidence,
            "endorsements": endorsements,
            "my_endorsement": my_endorsement,
            "tally": proposal.endorsement_tally,
            "ai_history": ai_history,
            "models": _models(),
            "app": APP_MAP.get(_kind_to_slug(proposal.kind), {}),
            "kind_slug": _kind_to_slug(proposal.kind),
        })


    def _kind_to_slug(kind):
        rev = {
            ProposalKind.CONSULTATION: "consultations",
            ProposalKind.POLICY: "policies",
            ProposalKind.LEGISLATION: "legislation",
            ProposalKind.BUDGET: "budgets",
            ProposalKind.INNOVATION: "innovation",
        }
        return rev.get(kind, "consultations")


    @login_required
    def proposal_create(request, kind_slug):
        if kind_slug not in APP_MAP or not APP_MAP[kind_slug].get("kind"):
            raise Http404
        app = APP_MAP[kind_slug]
        kind = app["kind"]
        if request.method == "POST":
            title = (request.POST.get("title") or "").strip()
            body = (request.POST.get("body") or "").strip()
            if not title:
                return render(request, "society/proposal_form.html", {
                    "error": "Title is required.", "kind_slug": kind_slug,
                    "app": app, "form_data": request.POST,
                    "orgs": Organization.objects.all(),
                })
            org_id = request.POST.get("organization") or None
            deadline = request.POST.get("deadline") or None
            metadata = {}
            if kind == ProposalKind.BUDGET:
                metadata["amount"] = request.POST.get("amount", "").strip()
                metadata["currency"] = request.POST.get("currency", "CAD").strip()
            if kind == ProposalKind.CONSULTATION:
                metadata["consultation_type"] = request.POST.get("consultation_type", "regulation")
            if kind == ProposalKind.LEGISLATION:
                metadata["bill_number"] = request.POST.get("bill_number", "").strip()
            tags = [t.strip().lower() for t in (request.POST.get("tags") or "").split(",") if t.strip()]
            from django.utils.dateparse import parse_datetime
            prop = Proposal.objects.create(
                kind=kind, title=title, body=body, author=request.user,
                organization_id=org_id, metadata=metadata, tags=tags,
                deadline=parse_datetime(deadline) if deadline else None,
            )
            award(request.user, POINTS["proposal_create"], "proposal_create",
                  domain="governance", target_type="proposal", target_id=prop.id)
            return redirect("society-proposal-detail", pk=prop.id)
        return render(request, "society/proposal_form.html", {
            "kind_slug": kind_slug, "app": app, "form_data": {},
            "orgs": Organization.objects.all(),
        })


    @login_required
    def dispute_create(request):
        if request.method == "POST":
            d = Dispute.objects.create(
                kind=request.POST.get("kind", "community"),
                title=(request.POST.get("title") or "").strip(),
                body=(request.POST.get("body") or "").strip(),
                claimant=request.user,
                jurisdiction=request.POST.get("jurisdiction", "").strip(),
            )
            return redirect("society-dispute-detail", pk=d.id)
        return render(request, "society/dispute_form.html", {})


    def dispute_detail(request, pk):
        d = get_object_or_404(Dispute, id=pk)
        return render(request, "society/dispute_detail.html", {
            "dispute": d,
            "mediations": d.mediations.select_related("mediator"),
            "models": _models(),
        })


    @login_required
    def oversight_create(request):
        if request.method == "POST":
            org_id = request.POST.get("organization")
            Over = OversightRequest.objects.create(
                kind=request.POST.get("kind", "explanation"),
                title=(request.POST.get("title") or "").strip(),
                body=(request.POST.get("body") or "").strip(),
                author=request.user,
                organization_id=org_id,
            )
            return redirect("society-oversight-list")
        return render(request, "society/oversight_form.html", {
            "orgs": Organization.objects.all(),
        })


    def analytics(request):
        from django.db.models import Avg, Sum
        proposals_by_kind = (
            Proposal.objects.exclude(state="deleted")
            .values("kind").annotate(n=Count("id"))
        )
        participation = Argument.objects.values("author").annotate(
            n=Count("id")).order_by("-n")[:20]
        top_contributors = []
        for row in participation:
            from accounts.models import User
            u = User.objects.filter(pk=row["author"]).first()
            if u:
                top_contributors.append({"user": u, "n": row["n"]})
        return render(request, "society/analytics.html", {
            "proposals_by_kind": proposals_by_kind,
            "top_contributors": top_contributors,
            "total_proposals": Proposal.objects.exclude(state="deleted").count(),
            "total_arguments": Argument.objects.count(),
            "total_evidence": Evidence.objects.count(),
            "total_disputes": Dispute.objects.count(),
        })
""")

file("society/urls.py", """
    from django.urls import path, include
    from rest_framework.routers import DefaultRouter
    from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
    from . import views, api

    router = DefaultRouter()
    router.register(r"organizations", api.OrganizationViewSet, basename="api-org")
    router.register(r"proposals",     api.ProposalViewSet,     basename="api-proposal")
    router.register(r"arguments",     api.ArgumentViewSet,     basename="api-argument")
    router.register(r"deliberations", api.DeliberationViewSet, basename="api-deliberation")
    router.register(r"evidence",      api.EvidenceViewSet,     basename="api-evidence")
    router.register(r"endorsements",  api.EndorsementViewSet,  basename="api-endorse")
    router.register(r"amendments",    api.AmendmentViewSet,    basename="api-amendment")
    router.register(r"ballots",       api.BallotViewSet,       basename="api-ballot")
    router.register(r"ballot-votes",  api.BallotVoteViewSet,   basename="api-ballot-vote")
    router.register(r"disputes",      api.DisputeViewSet,      basename="api-dispute")
    router.register(r"mediations",    api.MediationViewSet,    basename="api-mediation")
    router.register(r"oversight",     api.OversightViewSet,    basename="api-oversight")

    urlpatterns = [
        path("", views.home, name="society-home"),
        path("analytics/", views.analytics, name="society-analytics"),
        path("organizations/<slug:slug>/", views.organization_detail, name="society-org-detail"),
        path("proposals/<uuid:pk>/", views.proposal_detail, name="society-proposal-detail"),
        path("<slug:kind_slug>/", views.app_view, name="society-app"),
        path("<slug:kind_slug>/new/", views.proposal_create, name="society-proposal-create"),
        path("justice/new/", views.dispute_create, name="society-dispute-create"),
        path("justice/<uuid:pk>/", views.dispute_detail, name="society-dispute-detail"),
        path("oversight/new/", views.oversight_create, name="society-oversight-create"),

        path("api/v1/", include(router.urls)),
        path("api/v1/me/", api.MeView.as_view(), name="society-api-me"),
        path("api/v1/schema/", SpectacularAPIView.as_view(), name="society-schema"),
        path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="society-schema"), name="society-swagger"),
    ]
""")

file("society/admin.py", """
    from django.contrib import admin
    from .models import (
        Organization, Membership, Proposal, Deliberation, Argument, Evidence,
        Endorsement, Amendment, Ballot, BallotOption, BallotVote,
        Dispute, Mediation, OversightRequest, AIContribution, ReputationEvent,
        AuditLog, ArgumentVote,
    )

    @admin.register(Organization)
    class OrgAdmin(admin.ModelAdmin):
        list_display = ("name","kind","jurisdiction","verified","created_at")
        list_filter = ("kind","verified")
        search_fields = ("name","description")
        prepopulated_fields = {"slug": ("name",)}

    @admin.register(Proposal)
    class ProposalAdmin(admin.ModelAdmin):
        list_display = ("title","kind","state","organization","author","updated_at")
        list_filter = ("kind","state")
        search_fields = ("title","body")
        readonly_fields = ("id","slug","created_at","updated_at")

    @admin.register(Argument)
    class ArgumentAdmin(admin.ModelAdmin):
        list_display = ("proposal","stance","author","is_ai","created_at")
        list_filter = ("stance","is_ai")
        search_fields = ("body",)

    @admin.register(Dispute)
    class DisputeAdmin(admin.ModelAdmin):
        list_display = ("title","kind","state","claimant","created_at")
        list_filter = ("kind","state")

    @admin.register(OversightRequest)
    class OversightAdmin(admin.ModelAdmin):
        list_display = ("title","kind","organization","state","created_at")
        list_filter = ("kind","state")

    @admin.register(AIContribution)
    class AIContributionAdmin(admin.ModelAdmin):
        list_display = ("action","model","invoked_by","proposal","dispute","created_at")
        list_filter = ("action","model")

    @admin.register(ReputationEvent)
    class ReputationAdmin(admin.ModelAdmin):
        list_display = ("user","delta","domain","reason","created_at")
        list_filter = ("domain","reason")
        readonly_fields = [f.name for f in ReputationEvent._meta.fields]

    admin.site.register([Membership, Deliberation, Evidence, Endorsement, Amendment,
                         Ballot, BallotOption, BallotVote, Mediation, ArgumentVote, AuditLog])
""")

file("society/context_processors.py", """
    def trustopen_context(request):
        return {"TO_SERVICE": "Society", "TO_VERSION": "1.0.0"}
""")

# ===========================================================================
# 5. Templates
# ===========================================================================

file("templates/base.html", """
    <!DOCTYPE html>
    <html lang="en" data-theme="light">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <meta name="csrf-token" content="{{ csrf_token }}">
      <meta name="description" content="TrustOpen Society — civic governance platform.">
      <title>{% block title %}TrustOpen Society{% endblock %}</title>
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
      <link rel="stylesheet" href="{% static 'css/society.css' %}">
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
              <circle cx="20" cy="20" r="8" stroke="var(--secondary)" stroke-width="3" fill="none"/>
              <circle cx="20" cy="20" r="2" fill="var(--secondary)"/>
            </svg>
            <span class="brand__text">
              <span class="brand__name">TrustOpen <span class="brand__accent">Society</span></span>
              <span class="brand__tagline">Civic participation &amp; governance</span>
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
          &copy; {% now "Y" %} TrustOpen Society &middot; AGPL-3.0 &middot;
          <a href="https://trustopen.org">trustopen.org</a>
        </div>
      </footer>

      <script>
      (function(){
        var THEMES = ["light","dark","contrast"];
        var LABELS = {
          light: "Switch to dark mode",
          dark:  "Switch to high-contrast mode",
          contrast: "Switch to light mode"
        };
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
""")

file("templates/accounts/login.html", """
    {% extends "base.html" %}
    {% block title %}Sign in · TrustOpen Society{% endblock %}
    {% block content %}
    <section class="section">
      <div class="container container--narrow">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Welcome back</p>
          <h1 class="section__title">Sign in</h1>
          <p class="section__lead">Participate in governance across your communities.</p>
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
""")

file("templates/accounts/register.html", """
    {% extends "base.html" %}
    {% block title %}Create account · TrustOpen Society{% endblock %}
    {% block content %}
    <section class="section">
      <div class="container container--narrow">
        <div class="section__head section__head--left">
          <p class="section__eyebrow">Get started</p>
          <h1 class="section__title">Create your civic account</h1>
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
""")

for name, title in [
    ("password_reset", "Reset password"),
    ("password_reset_done", "Check your email"),
    ("password_reset_confirm", "Set a new password"),
    ("password_reset_complete", "Password updated"),
]:
    file(f"templates/accounts/{name}.html", f"""
    {{% extends "base.html" %}}
    {{% block content %}}
    <section class="section"><div class="container container--narrow">
      <h1>{title}</h1>
      <form method="post" class="form-stack">{{% csrf_token %}}{{{{ form.as_p }}}}
        <button type="submit" class="btn btn--primary">Continue</button>
      </form>
    </div></section>
    {{% endblock %}}
    """)

file("templates/accounts/password_reset_email.html", """
    You requested a password reset for your TrustOpen Society account.
    Visit: {{ protocol }}://{{ domain }}{% url 'password_reset_confirm' uidb64=uid token=token %}
""")

file("templates/society/partials/apps_nav.html", """
    {% comment %}
    Nine-app ribbon for TrustOpen Society.
    The slug `kind_slug` (set by views.app_view and proposal views) drives
    the active tab. On the home page it's empty, so no tab highlights.
    {% endcomment %}
    <nav class="society-apps" aria-label="Society applications">
      <a href="/consultations/" class="society-app {% if kind_slug == 'consultations' %}is-current{% endif %}" style="--app-accent:#15803D"><span class="society-app__dot"></span>Consultations</a>
      <a href="/policies/"      class="society-app {% if kind_slug == 'policies' %}is-current{% endif %}"      style="--app-accent:#0369A1"><span class="society-app__dot"></span>Policy</a>
      <a href="/legislation/"   class="society-app {% if kind_slug == 'legislation' %}is-current{% endif %}"   style="--app-accent:#7C3AED"><span class="society-app__dot"></span>Legislation</a>
      <a href="/budgets/"       class="society-app {% if kind_slug == 'budgets' %}is-current{% endif %}"       style="--app-accent:#CA8A04"><span class="society-app__dot"></span>Budgets</a>
      <a href="/universities/"  class="society-app {% if kind_slug == 'universities' %}is-current{% endif %}"  style="--app-accent:#0891B2"><span class="society-app__dot"></span>Universities</a>
      <a href="/organizations/" class="society-app {% if kind_slug == 'organizations' %}is-current{% endif %}" style="--app-accent:#15803D"><span class="society-app__dot"></span>Organizations</a>
      <a href="/justice/"       class="society-app {% if kind_slug == 'justice' %}is-current{% endif %}"       style="--app-accent:#B91C1C"><span class="society-app__dot"></span>Justice</a>
      <a href="/oversight/"     class="society-app {% if kind_slug == 'oversight' %}is-current{% endif %}"     style="--app-accent:#0F766E"><span class="society-app__dot"></span>Oversight</a>
      <a href="/innovation/"    class="society-app {% if kind_slug == 'innovation' %}is-current{% endif %}"    style="--app-accent:#7C3AED"><span class="society-app__dot"></span>Innovation</a>
    </nav>
""")

file("templates/society/home.html", """
    {% extends "base.html" %}
    {% load static %}
    {% block title %}TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}

    <section class="hero">
      <div class="hero__bg"></div>
      <div class="container hero__inner" style="grid-template-columns:1fr">
        <div>
          <span class="hero__eyebrow"><span class="dot"></span>TrustOpen Society</span>
          <h1 class="hero__title">Participatory <span class="hero__title-accent">governance</span>, built on evidence</h1>
          <p class="hero__sub">Where citizens, institutions, and AI systems collaborate on public policy, law, budgets, justice, and accountability.</p>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="section__head">
          <p class="section__eyebrow">Nine applications</p>
          <h2 class="section__title">Enter a civic space</h2>
        </div>
        <div class="module-grid">
          <article class="module-card" style="--module-accent:#15803D">
            <div class="module-card__body">
              <h3 class="module-card__title"><a href="/consultations/">Public Consultations</a></h3>
              <p class="module-card__desc">Structured consultation on policies, regulations, and community projects before decisions are made.</p>
              <a class="btn btn--module" href="/consultations/">Enter →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#0369A1">
            <div class="module-card__body">
              <h3 class="module-card__title"><a href="/policies/">Policy Development</a></h3>
              <p class="module-card__desc">Draft, amend, and compare public policies. AI-assisted comparative analysis and impact assessment.</p>
              <a class="btn btn--module" href="/policies/">Enter →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#7C3AED">
            <div class="module-card__body">
              <h3 class="module-card__title"><a href="/legislation/">Legislative Participation</a></h3>
              <p class="module-card__desc">Review bills, propose amendments, and understand legal language in plain terms.</p>
              <a class="btn btn--module" href="/legislation/">Enter →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#CA8A04">
            <div class="module-card__body">
              <h3 class="module-card__title"><a href="/budgets/">Participatory Budgeting</a></h3>
              <p class="module-card__desc">Propose, debate, and vote on spending priorities for municipalities, universities, and community organizations.</p>
              <a class="btn btn--module" href="/budgets/">Enter →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#0891B2">
            <div class="module-card__body">
              <h3 class="module-card__title"><a href="/universities/">University Governance</a></h3>
              <p class="module-card__desc">Shared governance across faculties, students, staff, and boards — senates, councils, program reviews.</p>
              <a class="btn btn--module" href="/universities/">Enter →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#15803D">
            <div class="module-card__body">
              <h3 class="module-card__title"><a href="/organizations/">Organizational Governance</a></h3>
              <p class="module-card__desc">Board consultations, member resolutions, and strategic planning for corporations, NGOs, and co-ops.</p>
              <a class="btn btn--module" href="/organizations/">Enter →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#B91C1C">
            <div class="module-card__body">
              <h3 class="module-card__title"><a href="/justice/">Law &amp; Justice</a></h3>
              <p class="module-card__desc">Community justice, mediation, restorative practices, and a legal knowledge commons. AI-generated legal information is not legal advice.</p>
              <a class="btn btn--module" href="/justice/">Enter →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#0F766E">
            <div class="module-card__body">
              <h3 class="module-card__title"><a href="/oversight/">Public Oversight</a></h3>
              <p class="module-card__desc">Track commitments, measure outcomes, and hold institutions accountable with transparent reports.</p>
              <a class="btn btn--module" href="/oversight/">Enter →</a>
            </div>
          </article>
          <article class="module-card" style="--module-accent:#7C3AED">
            <div class="module-card__body">
              <h3 class="module-card__title"><a href="/innovation/">Civic Innovation Lab</a></h3>
              <p class="module-card__desc">Propose new governance models, electoral reforms, and democratic innovations — with AI-assisted simulation and modeling.</p>
              <a class="btn btn--module" href="/innovation/">Enter →</a>
            </div>
          </article>
        </div>
      </div>
    </section>

    <section class="section section--stats">
      <div class="container">
        <div class="stats">
          <div class="stat"><p class="stat__value">{{ stats.organizations }}</p><p class="stat__label">Organizations</p></div>
          <div class="stat"><p class="stat__value">{{ stats.proposals }}</p><p class="stat__label">Active proposals</p></div>
          <div class="stat"><p class="stat__value">{{ stats.arguments }}</p><p class="stat__label">Arguments</p></div>
          <div class="stat"><p class="stat__value">{{ stats.disputes }}</p><p class="stat__label">Open disputes</p></div>
        </div>
      </div>
    </section>
    {% endblock %}
""")

file("templates/society/proposal_list.html", """
    {% extends "base.html" %}
    {% load static %}
    {% block title %}{{ app.label }} · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}

    <div class="container" style="padding-block: var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Society</a> › {{ app.label }}</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{{ app.label }}</p>
        <h1 class="section__title">{{ app.label }}</h1>
      </div>

      <div class="society-filters">
        <a class="society-filter {% if not filter_state %}is-active{% endif %}" href="?">All</a>
        <a class="society-filter {% if filter_state == 'open' %}is-active{% endif %}" href="?state=open">Open</a>
        <a class="society-filter {% if filter_state == 'review' %}is-active{% endif %}" href="?state=review">Under Review</a>
        <a class="society-filter {% if filter_state == 'adopted' %}is-active{% endif %}" href="?state=adopted">Adopted</a>
        <a class="society-filter {% if filter_state == 'archived' %}is-active{% endif %}" href="?state=archived">Archived</a>
      </div>

      <form method="get" class="filter-bar">
        <input type="search" name="q" value="{{ filter_q }}" placeholder="Search proposals…" aria-label="Search">
        <select name="org" aria-label="Organization">
          <option value="">All organizations</option>
          {% for o in orgs %}<option value="{{ o.slug }}">{{ o.name }}</option>{% endfor %}
        </select>
        <button class="btn btn--primary btn--sm" type="submit">Filter</button>
        {% if user.is_authenticated %}
        <a class="btn btn--outline btn--sm" href="/{{ kind_slug }}/new/" style="margin-left:auto">+ New proposal</a>
        {% endif %}
      </form>

      <ul class="card-list">
        {% for p in proposals %}
        <li class="card proposal-card">
          <h3 class="card__title"><a href="/proposals/{{ p.id }}/">{{ p.title }}</a></h3>
          <p class="card__meta">
            {% if p.organization %}By <strong>{{ p.organization.name }}</strong> · {% endif %}
            {{ p.author.display_name }} · {{ p.created_at|timesince }} ago ·
            <span class="badge">{{ p.get_state_display }}</span>
            {% if p.deadline %} · Deadline: {{ p.deadline|date:"Y-m-d" }}{% endif %}
          </p>
          {% if p.body %}<p style="font-size:.92rem;color:var(--text-muted)">{{ p.body|truncatechars:240 }}</p>{% endif %}
          <div class="proposal-card__stats">
            <span>{{ p.n_args }} argument{{ p.n_args|pluralize }}</span>
            <span>{{ p.n_amd }} amendment{{ p.n_amd|pluralize }}</span>
            <span>{{ p.views_count }} view{{ p.views_count|pluralize }}</span>
          </div>
          {% if p.tags %}<div class="tags">{% for t in p.tags %}<span class="tag">{{ t }}</span>{% endfor %}</div>{% endif %}
        </li>
        {% empty %}
        <li class="empty-state">
          No proposals yet.{% if user.is_authenticated %}
          <a href="/{{ kind_slug }}/new/">Create the first one →</a>{% endif %}
        </li>
        {% endfor %}
      </ul>
    </div>
    {% endblock %}
""")

file("templates/society/proposal_form.html", """
    {% extends "base.html" %}
    {% block title %}New {{ app.label }} · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}

    <div class="container container--narrow" style="padding-block: var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Society</a> › <a href="/{{ kind_slug }}/">{{ app.label }}</a> › New</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">New {{ app.label }} proposal</h1>
      </div>
      {% if error %}<div class="alert alert--error">{{ error }}</div>{% endif %}
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field">
          <label for="title">Title</label>
          <input type="text" id="title" name="title" required maxlength="300"
                 value="{{ form_data.title }}" placeholder="Clear, specific headline">
        </div>
        <div class="form-field">
          <label for="organization">Publishing organization (optional)</label>
          <select id="organization" name="organization">
            <option value="">— Personal submission —</option>
            {% for o in orgs %}<option value="{{ o.id }}">{{ o.name }} ({{ o.get_kind_display }})</option>{% endfor %}
          </select>
        </div>
        <div class="form-field">
          <label for="body">Details</label>
          <textarea id="body" name="body" rows="10" placeholder="Full description (Markdown supported)">{{ form_data.body }}</textarea>
        </div>
        <div class="form-field">
          <label for="deadline">Consultation deadline (optional)</label>
          <input type="datetime-local" id="deadline" name="deadline" value="{{ form_data.deadline }}">
        </div>

        {% if kind_slug == "budgets" %}
        <div class="form-row" style="display:grid;grid-template-columns:2fr 1fr;gap:var(--space-sm)">
          <div class="form-field"><label for="amount">Amount</label>
            <input id="amount" name="amount" value="{{ form_data.amount }}" placeholder="e.g. 2500000"></div>
          <div class="form-field"><label for="currency">Currency</label>
            <input id="currency" name="currency" value="{{ form_data.currency|default:'CAD' }}"></div>
        </div>
        {% endif %}

        {% if kind_slug == "consultations" %}
        <div class="form-field">
          <label for="consultation_type">Consultation type</label>
          <select id="consultation_type" name="consultation_type">
            <option value="regulation">Regulation</option>
            <option value="strategic_plan">Strategic Plan</option>
            <option value="budget_proposal">Budget Proposal</option>
            <option value="initiative">Legislative Initiative</option>
            <option value="project">Community Project</option>
          </select>
        </div>
        {% endif %}

        {% if kind_slug == "legislation" %}
        <div class="form-field">
          <label for="bill_number">Bill number (optional)</label>
          <input id="bill_number" name="bill_number" value="{{ form_data.bill_number }}" placeholder="e.g. Bill C-234">
        </div>
        {% endif %}

        <div class="form-field">
          <label for="tags">Tags (comma separated)</label>
          <input id="tags" name="tags" value="{{ form_data.tags }}" placeholder="housing, transit, accessibility">
        </div>

        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Publish proposal</button>
          <a class="btn btn--ghost" href="/{{ kind_slug }}/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
""")

file("templates/society/proposal_detail.html", """
    {% extends "base.html" %}
    {% load static %}
    {% block title %}{{ proposal.title }} · TrustOpen Society{% endblock %}

    {% block extra_head %}
    <style>
      .proposal-shell { display: grid; grid-template-columns: 1fr 400px;
                        gap: var(--space-lg); padding-block: var(--space-lg); }
      @media (max-width: 1200px) { .proposal-shell { grid-template-columns: 1fr; } }
    </style>
    {% endblock %}

    {% block content %}
    {% include "society/partials/apps_nav.html" %}

    <div class="container proposal-shell" data-proposal-id="{{ proposal.id }}">

      <main>
        <nav class="breadcrumb">
          <a href="/">Society</a> ›
          <a href="/{{ kind_slug }}/">{{ app.label|default:"Proposals" }}</a> ›
          {{ proposal.title|truncatechars:60 }}
        </nav>

        <article class="proposal-header">
          <p class="section__eyebrow">{{ proposal.get_kind_display }} · {{ proposal.get_state_display }}</p>
          <h1 class="section__title">{{ proposal.title }}</h1>
          <p class="card__meta">
            {% if proposal.organization %}<strong>{{ proposal.organization.name }}</strong> · {% endif %}
            {{ proposal.author.display_name }} · {{ proposal.created_at|timesince }} ago
            {% if proposal.deadline %} · Deadline <strong>{{ proposal.deadline|date:"Y-m-d H:i" }}</strong>{% endif %}
          </p>
          {% if proposal.tags %}<div class="tags">{% for t in proposal.tags %}<span class="tag">{{ t }}</span>{% endfor %}</div>{% endif %}
        </article>

        {% if proposal.body %}
        <section class="proposal-body wisdom-prose">
          <script type="text/plain" class="bubble__source">{{ proposal.body }}</script>
          <div class="bubble__content"></div>
        </section>
        {% endif %}

        {% if proposal.metadata %}
        <section class="proposal-body">
          <h2>Kind-specific details</h2>
          <dl class="metadata-grid">
            {% for k, v in proposal.metadata.items %}
            <div class="metadata-card">
              <dt class="metadata-card__title">{{ k|title }}</dt>
              <dd class="metadata-card__body">{{ v|default:"—" }}</dd>
            </div>
            {% endfor %}
          </dl>
        </section>
        {% endif %}

        {# ---------- Structured debate ---------- #}
        <section id="arguments">
          <h2>Structured debate <span class="badge">{{ arguments_by_stance|length }}</span></h2>
          <div class="argument-grid">
            {% for stance, items in arguments_by_stance.items %}
            {% if items %}
            <div class="argument-column argument-column--{{ stance }}">
              <h3 class="argument-column__head">
                {% if stance == "for" %}For{% elif stance == "against" %}Against{% elif stance == "evidence" %}Evidence{% else %}Questions{% endif %}
                <span class="badge">{{ items|length }}</span>
              </h3>
              {% for a in items %}
              {% include "society/partials/argument.html" %}
              {% endfor %}
            </div>
            {% endif %}
            {% endfor %}
          </div>

          {% if user.is_authenticated and proposal.is_open %}
          <form id="new-argument-form" class="form-stack" style="margin-top:var(--space-lg)">
            {% csrf_token %}
            <div class="form-field">
              <label for="arg-stance">Stance</label>
              <select id="arg-stance" name="stance">
                <option value="for">For</option>
                <option value="against">Against</option>
                <option value="evidence">Evidence</option>
                <option value="question">Question</option>
              </select>
            </div>
            <div class="form-field">
              <label for="arg-body">Your argument</label>
              <textarea id="arg-body" rows="5" placeholder="Markdown supported. Cite evidence where relevant."></textarea>
            </div>
            <div class="form-actions">
              <button class="btn btn--primary" type="submit">Post argument</button>
            </div>
          </form>
          {% endif %}
        </section>

        {# ---------- Amendments ---------- #}
        {% if amendments %}
        <section>
          <h2>Amendments <span class="badge">{{ amendments|length }}</span></h2>
          {% for m in amendments %}
          <article class="amendment-card">
            <h3 class="card__title">{{ m.title }}</h3>
            <p class="card__meta">{{ m.author.display_name }} · {{ m.created_at|timesince }} ago · <span class="badge">{{ m.get_status_display }}</span></p>
            <script type="text/plain" class="bubble__source">{{ m.body }}</script>
            <div class="bubble__content"></div>
            {% if m.rationale %}<p style="font-size:.9rem;color:var(--text-muted)"><strong>Rationale:</strong> {{ m.rationale }}</p>{% endif %}
          </article>
          {% endfor %}
        </section>
        {% endif %}

        {# ---------- Ballots ---------- #}
        {% if ballots %}
        <section>
          <h2>Ballots</h2>
          {% for b in ballots %}
          {% include "society/partials/ballot.html" with ballot=b %}
          {% endfor %}
        </section>
        {% endif %}

        {# ---------- Evidence ---------- #}
        {% if evidence %}
        <section>
          <h2>Evidence <span class="badge">{{ evidence|length }}</span></h2>
          <ul class="card-list">
            {% for e in evidence %}
            <li class="card">
              <h3 class="card__title">{% if e.url %}<a href="{{ e.url }}" target="_blank" rel="noopener">{{ e.title }}</a>{% else %}{{ e.title }}{% endif %}</h3>
              <p class="card__meta">{{ e.author.display_name }} · credibility {{ e.credibility }}/5</p>
              {% if e.body %}<p style="font-size:.9rem">{{ e.body }}</p>{% endif %}
            </li>
            {% endfor %}
          </ul>
        </section>
        {% endif %}
      </main>

      <aside class="proposal-aside">
        {# ---------- Endorsement ---------- #}
        <div class="aside-panel">
          <h3>Endorsements</h3>
          <div class="endorse-bars">
            <div class="endorse-bar endorse-bar--support" style="--pct: {{ tally.support|default:0 }}">
              <span class="endorse-bar__label">Support</span>
              <span class="endorse-bar__count">{{ tally.support|default:0 }}</span>
            </div>
            <div class="endorse-bar endorse-bar--oppose" style="--pct: {{ tally.oppose|default:0 }}">
              <span class="endorse-bar__label">Oppose</span>
              <span class="endorse-bar__count">{{ tally.oppose|default:0 }}</span>
            </div>
            <div class="endorse-bar endorse-bar--critical" style="--pct: {{ tally.critical|default:0 }}">
              <span class="endorse-bar__label">Critical</span>
              <span class="endorse-bar__count">{{ tally.critical|default:0 }}</span>
            </div>
          </div>
          {% if user.is_authenticated %}
          <div class="endorse-actions">
            <button class="btn btn--sm {% if my_endorsement.stance == 'support' %}btn--primary{% else %}btn--outline{% endif %}" data-endorse="support">Support</button>
            <button class="btn btn--sm {% if my_endorsement.stance == 'oppose' %}btn--primary{% else %}btn--outline{% endif %}" data-endorse="oppose">Oppose</button>
            <button class="btn btn--sm {% if my_endorsement.stance == 'critical' %}btn--primary{% else %}btn--outline{% endif %}" data-endorse="critical">Critical</button>
          </div>
          {% endif %}
        </div>

        {# ---------- AI assistance panel ---------- #}
        <div class="aside-panel">
          <h3>AI assistance</h3>
          <p style="font-size:.85rem;color:var(--text-subtle)">
            Get a neutral analysis. AI output is informational — it is not legal advice and does not replace human judgment.
          </p>
          <label for="ai-model" class="visually-hidden">Model</label>
          <select id="ai-model">
            {% for m in models %}<option value="{{ m }}">{{ m }}</option>{% endfor %}
          </select>
          <div class="ai-actions">
            <button class="btn btn--outline btn--sm" data-ai="summarize">Summarize</button>
            <button class="btn btn--outline btn--sm" data-ai="impact">Impact analysis</button>
            <button class="btn btn--outline btn--sm" data-ai="consensus">Consensus</button>
            <button class="btn btn--outline btn--sm" data-ai="explain">Explain in plain terms</button>
            <button class="btn btn--outline btn--sm" data-ai="compare">Compare</button>
            <button class="btn btn--outline btn--sm" data-ai="draft">Draft</button>
          </div>
          <div id="ai-output" class="ai-output" aria-live="polite"></div>

          {% if ai_history %}
          <h4 style="margin-top:var(--space-md);font-size:.82rem;text-transform:uppercase;letter-spacing:.08em;color:var(--text-subtle)">Recent AI contributions</h4>
          {% for h in ai_history %}
          <details class="ai-history">
            <summary>{{ h.get_action_display|default:h.action }} · {{ h.created_at|timesince }} ago</summary>
            <p class="card__meta">model {{ h.model }} · invoked by {{ h.invoked_by.display_name|default:"—" }}</p>
            <script type="text/plain" class="bubble__source">{{ h.body }}</script>
            <div class="bubble__content"></div>
          </details>
          {% endfor %}
          {% endif %}
        </div>
      </aside>
    </div>
    {% endblock %}

    {% block extra_js %}
    <script>
    (function(){
      const csrf = document.querySelector('meta[name="csrf-token"]').content;
      const proposalId = "{{ proposal.id }}";

      // Hydrate all markdown sources
      document.querySelectorAll(".bubble__source").forEach((src) => {
        const host = src.nextElementSibling;
        if (host && host.classList.contains("bubble__content") && window.TOMarkdown) {
          TOMarkdown.render(host, src.textContent, { highlight: true, copyButtons: true });
        }
      });

      // ---- Post argument ----
      const argForm = document.getElementById("new-argument-form");
      if (argForm) {
        argForm.addEventListener("submit", async (e) => {
          e.preventDefault();
          const body = document.getElementById("arg-body").value.trim();
          const stance = document.getElementById("arg-stance").value;
          if (!body) return;
          const r = await fetch("/api/v1/arguments/", {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
            body: JSON.stringify({ proposal: proposalId, body, stance }),
          });
          if (r.ok) location.reload();
          else alert("Failed: " + (await r.text()));
        });
      }

      // ---- Endorsement ----
      document.querySelectorAll("[data-endorse]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const stance = btn.dataset.endorse;
          const r = await fetch("/api/v1/endorsements/", {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
            body: JSON.stringify({ proposal: proposalId, stance }),
          });
          if (r.ok) location.reload();
          else alert("Failed: " + (await r.text()));
        });
      });

      // ---- AI assist (WebSocket) ----
      const aiOutput = document.getElementById("ai-output");
      const aiModel = document.getElementById("ai-model");
      let socket = null, currentBuf = "", currentTarget = null;

      function connect() {
        const proto = location.protocol === "https:" ? "wss" : "ws";
        socket = new WebSocket(`${proto}://${location.host}/ws/society/`);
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
            if (window.TOMarkdown) {
              TOMarkdown.render(currentTarget, currentBuf, { highlight: false });
            } else {
              currentTarget.textContent = currentBuf;
            }
          } else if (m.type === "end") {
            if (window.TOMarkdown) {
              TOMarkdown.render(currentTarget, currentBuf, { highlight: true, copyButtons: true });
            }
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
          if (!socket || socket.readyState !== WebSocket.OPEN) {
            alert("Not connected"); return;
          }
          aiOutput.innerHTML = '<em>Asking AI…</em>';
          socket.send(JSON.stringify({
            action: "ai_assist",
            assist: btn.dataset.ai,
            model: aiModel.value,
            proposal_id: proposalId,
          }));
        });
      });
    })();
    </script>
    {% endblock %}
""")

file("templates/society/partials/argument.html", """
    <article class="argument-card argument-card--{{ a.stance }}">
      <header class="argument-card__meta">
        {% if a.is_ai %}
          <span class="badge badge--ai">✦ AI · {{ a.ai_model }}</span>
          <span>invoked by {{ a.invoked_by.display_name|default:"—" }}</span>
        {% else %}
          <strong>{{ a.author.display_name }}</strong>
        {% endif %}
        <span>{{ a.created_at|timesince }} ago</span>
        <span class="argument-card__score">▲ {{ a.score }}</span>
      </header>
      <script type="text/plain" class="bubble__source">{{ a.body }}</script>
      <div class="bubble__content"></div>
      {% if user.is_authenticated %}
      <div class="argument-card__actions">
        <button class="btn btn--ghost btn--xs" data-arg-vote="1" data-arg-id="{{ a.id }}">▲</button>
        <button class="btn btn--ghost btn--xs" data-arg-vote="-1" data-arg-id="{{ a.id }}">▼</button>
        {% if user == proposal.author or user.role in "staff,admin" %}
        {% if not a.is_accepted %}
        <button class="btn btn--ghost btn--xs" data-accept-arg="{{ a.id }}">✓ Mark accepted</button>
        {% endif %}
        {% endif %}
      </div>
      {% endif %}
    </article>
""")

file("templates/society/partials/ballot.html", """
    <article class="ballot-card">
      <h3 class="card__title">{{ ballot.title }}</h3>
      <p class="card__meta">
        Voting system: <strong>{{ ballot.get_voting_system_display }}</strong>
        · {{ ballot.votes.count }} vote{{ ballot.votes.count|pluralize }}
        {% if ballot.closes_at %} · Closes {{ ballot.closes_at|date:"Y-m-d H:i" }}{% endif %}
        {% if ballot.is_open %}<span class="badge badge--accent">Open</span>{% else %}<span class="badge">Closed</span>{% endif %}
      </p>
      {% if ballot.description %}<p style="font-size:.92rem">{{ ballot.description }}</p>{% endif %}
      <ul class="ballot-options">
        {% for o in ballot.options.all %}
        <li class="ballot-option">
          <span class="ballot-option__label">{{ o.label }}</span>
          {% if o.description %}<span class="ballot-option__desc">{{ o.description }}</span>{% endif %}
        </li>
        {% endfor %}
      </ul>
      {% if ballot.is_open and user.is_authenticated %}
      <p style="font-size:.82rem;color:var(--text-subtle)">
        Cast your vote via the API at <code>/api/v1/ballot-votes/</code>.
      </p>
      {% endif %}
    </article>
""")

file("templates/society/organization_list.html", """
    {% extends "base.html" %}
    {% block title %}{{ app.label }} · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}
    <div class="container" style="padding-block: var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Society</a> › {{ app.label }}</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">{{ app.label }}</h1>
      </div>

      <h2 style="font-size:var(--step-2)">Organizations</h2>
      <ul class="card-list">
        {% for o in organizations %}
        <li class="card">
          <h3 class="card__title"><a href="/organizations/{{ o.slug }}/">{{ o.name }}</a></h3>
          <p class="card__meta">{{ o.get_kind_display }}{% if o.jurisdiction %} · {{ o.jurisdiction }}{% endif %}</p>
          {% if o.description %}<p style="font-size:.92rem;color:var(--text-muted)">{{ o.description }}</p>{% endif %}
        </li>
        {% empty %}
        <li class="empty-state">No organizations yet.</li>
        {% endfor %}
      </ul>

      {% if proposals %}
      <h2 style="margin-top:var(--space-xl);font-size:var(--step-2)">Recent proposals</h2>
      <ul class="card-list">
        {% for p in proposals %}
        <li class="card">
          <h3 class="card__title"><a href="/proposals/{{ p.id }}/">{{ p.title }}</a></h3>
          <p class="card__meta">{{ p.organization.name }} · {{ p.get_kind_display }} · {{ p.get_state_display }} · {{ p.created_at|timesince }} ago</p>
        </li>
        {% endfor %}
      </ul>
      {% endif %}
    </div>
    {% endblock %}
""")

file("templates/society/organization_detail.html", """
    {% extends "base.html" %}
    {% block title %}{{ org.name }} · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}
    <div class="container" style="padding-block: var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Society</a> › <a href="/organizations/">Organizations</a> › {{ org.name }}</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{{ org.get_kind_display }}{% if org.jurisdiction %} · {{ org.jurisdiction }}{% endif %}</p>
        <h1 class="section__title">{{ org.name }}</h1>
        {% if org.description %}<p class="section__lead">{{ org.description }}</p>{% endif %}
      </div>

      <h2 style="font-size:var(--step-2)">Proposals</h2>
      <ul class="card-list">
        {% for p in proposals %}
        <li class="card">
          <h3 class="card__title"><a href="/proposals/{{ p.id }}/">{{ p.title }}</a></h3>
          <p class="card__meta">{{ p.get_kind_display }} · {{ p.get_state_display }} · {{ p.created_at|timesince }} ago</p>
        </li>
        {% empty %}
        <li class="empty-state">No proposals yet.</li>
        {% endfor %}
      </ul>

      {% if members %}
      <h2 style="margin-top:var(--space-xl);font-size:var(--step-2)">Members</h2>
      <ul class="member-list">
        {% for m in members %}
        <li class="member">
          <strong>{{ m.user.display_name }}</strong>
          <span class="muted">{{ m.get_role_display }}</span>
          {% if m.verified %}<span class="badge badge--accepted">Verified</span>{% endif %}
        </li>
        {% endfor %}
      </ul>
      {% endif %}
    </div>
    {% endblock %}
""")

file("templates/society/dispute_list.html", """
    {% extends "base.html" %}
    {% block title %}Law & Justice · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}
    <div class="container" style="padding-block: var(--xl)">
      <nav class="breadcrumb"><a href="/">Society</a> › Law &amp; Justice</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Law &amp; Justice</p>
        <h1 class="section__title">Community Justice</h1>
        <p class="section__lead">Disputes, mediation, and restorative practices. <strong>AI-generated legal information is not legal advice.</strong></p>
      </div>

      <div class="society-filters">
        <a class="society-filter {% if not filter_state %}is-active{% endif %}" href="?">All</a>
        <a class="society-filter {% if filter_state == 'open' %}is-active{% endif %}" href="?state=open">Open</a>
        <a class="society-filter {% if filter_state == 'mediation' %}is-active{% endif %}" href="?state=mediation">In Mediation</a>
        <a class="society-filter {% if filter_state == 'resolved' %}is-active{% endif %}" href="?state=resolved">Resolved</a>
      </div>

      {% if user.is_authenticated %}
      <p><a class="btn btn--primary btn--sm" href="/justice/new/">+ Submit a dispute</a></p>
      {% endif %}

      <ul class="card-list">
        {% for d in disputes %}
        <li class="card">
          <h3 class="card__title"><a href="/justice/{{ d.id }}/">{{ d.title }}</a></h3>
          <p class="card__meta">{{ d.get_kind_display }} · {{ d.get_state_display }} · claimant {{ d.claimant.display_name }} · {{ d.created_at|timesince }} ago</p>
          <p style="font-size:.9rem;color:var(--text-muted)">{{ d.body|truncatechars:200 }}</p>
        </li>
        {% empty %}
        <li class="empty-state">No disputes yet.</li>
        {% endfor %}
      </ul>
    </div>
    {% endblock %}
""")

file("templates/society/dispute_detail.html", """
    {% extends "base.html" %}
    {% block title %}{{ dispute.title }} · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}
    <div class="container" style="padding-block: var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Society</a> › <a href="/justice/">Law &amp; Justice</a> › {{ dispute.title|truncatechars:60 }}</nav>
      <div class="section__head section__head--left">
        <p class="section__eyebrow">{{ dispute.get_kind_display }} · {{ dispute.get_state_display }}</p>
        <h1 class="section__title">{{ dispute.title }}</h1>
        <p class="card__meta">Filed by {{ dispute.claimant.display_name }} · {{ dispute.created_at|timesince }} ago</p>
      </div>

      <div class="alert alert--info">
        <strong>Important:</strong> AI-generated information on this page is not legal advice.
        Consult a licensed professional for legal decisions.
      </div>

      <section class="wisdom-prose">
        <script type="text/plain" class="bubble__source">{{ dispute.body }}</script>
        <div class="bubble__content"></div>
      </section>

      {% if mediations %}
      <h2 style="margin-top:var(--space-xl)">Mediations</h2>
      {% for m in mediations %}
      <article class="card">
        <p class="card__meta">Mediator: {{ m.mediator.display_name }} · {{ m.created_at|timesince }} ago {% if m.resolved %}<span class="badge badge--accepted">Resolved</span>{% endif %}</p>
        <script type="text/plain" class="bubble__source">{{ m.body }}</script>
        <div class="bubble__content"></div>
        {% if m.proposed_resolution %}
        <div class="alert alert--info" style="margin-top:var(--space-sm)"><strong>Proposed resolution:</strong> {{ m.proposed_resolution }}</div>
        {% endif %}
      </article>
      {% endfor %}
      {% endif %}
    </div>
    {% endblock %}
""")

file("templates/society/dispute_form.html", """
    {% extends "base.html" %}
    {% block title %}New dispute · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}
    <div class="container container--narrow" style="padding-block: var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Society</a> › <a href="/justice/">Law &amp; Justice</a> › New dispute</nav>
      <h1 class="section__title">Submit a dispute</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field">
          <label for="kind">Dispute type</label>
          <select id="kind" name="kind">
            <option value="community">Community</option>
            <option value="contractual">Contractual</option>
            <option value="restorative">Restorative Justice</option>
            <option value="landlord_tenant">Landlord-Tenant</option>
          </select>
        </div>
        <div class="form-field"><label for="title">Title</label>
          <input id="title" name="title" required maxlength="300"></div>
        <div class="form-field"><label for="body">Description</label>
          <textarea id="body" name="body" rows="8" required></textarea></div>
        <div class="form-field"><label for="jurisdiction">Jurisdiction (optional)</label>
          <input id="jurisdiction" name="jurisdiction" placeholder="e.g. Toronto, ON"></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Submit dispute</button>
          <a class="btn btn--ghost" href="/justice/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
""")

file("templates/society/oversight_list.html", """
    {% extends "base.html" %}
    {% block title %}Public Oversight · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}
    <div class="container" style="padding-block: var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Society</a> › Public Oversight</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Public Oversight &amp; Accountability</h1>
      </div>

      {% if user.is_authenticated %}
      <p><a class="btn btn--primary btn--sm" href="/oversight/new/">+ New oversight request</a></p>
      {% endif %}

      <ul class="card-list">
        {% for r in requests %}
        <li class="card">
          <h3 class="card__title">{{ r.title }}</h3>
          <p class="card__meta">{{ r.get_kind_display }} · {{ r.organization.name }} · {{ r.get_state_display }} · {{ r.created_at|timesince }} ago</p>
          {% if r.response %}<p style="font-size:.9rem"><strong>Response:</strong> {{ r.response|truncatechars:300 }}</p>{% endif %}
        </li>
        {% empty %}
        <li class="empty-state">No oversight requests yet.</li>
        {% endfor %}
      </ul>
    </div>
    {% endblock %}
""")

file("templates/society/oversight_form.html", """
    {% extends "base.html" %}
    {% block title %}New oversight request · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}
    <div class="container container--narrow" style="padding-block: var(--space-xl)">
      <h1 class="section__title">New oversight request</h1>
      <form method="post" class="form-stack">
        {% csrf_token %}
        <div class="form-field">
          <label for="kind">Type</label>
          <select id="kind" name="kind">
            <option value="explanation">Request for Explanation</option>
            <option value="commitment">Commitment Tracking</option>
            <option value="report">Accountability Report</option>
            <option value="outcome">Outcome Measurement</option>
          </select>
        </div>
        <div class="form-field"><label for="organization">Organization</label>
          <select id="organization" name="organization">
            {% for o in orgs %}<option value="{{ o.id }}">{{ o.name }}</option>{% endfor %}
          </select></div>
        <div class="form-field"><label for="title">Title</label>
          <input id="title" name="title" required maxlength="300"></div>
        <div class="form-field"><label for="body">Details</label>
          <textarea id="body" name="body" rows="8" required></textarea></div>
        <div class="form-actions">
          <button class="btn btn--primary" type="submit">Submit</button>
          <a class="btn btn--ghost" href="/oversight/">Cancel</a>
        </div>
      </form>
    </div>
    {% endblock %}
""")

file("templates/society/analytics.html", """
    {% extends "base.html" %}
    {% block title %}Analytics · TrustOpen Society{% endblock %}
    {% block content %}
    {% include "society/partials/apps_nav.html" %}
    <div class="container" style="padding-block: var(--space-xl)">
      <nav class="breadcrumb"><a href="/">Society</a> › Analytics</nav>
      <div class="section__head section__head--left">
        <h1 class="section__title">Civic analytics</h1>
      </div>

      <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(160px,1fr))">
        <div class="stat"><p class="stat__value">{{ total_proposals }}</p><p class="stat__label">Proposals</p></div>
        <div class="stat"><p class="stat__value">{{ total_arguments }}</p><p class="stat__label">Arguments</p></div>
        <div class="stat"><p class="stat__value">{{ total_evidence }}</p><p class="stat__label">Evidence</p></div>
        <div class="stat"><p class="stat__value">{{ total_disputes }}</p><p class="stat__label">Disputes</p></div>
      </div>

      <h2 style="margin-top:var(--space-xl)">Proposals by application</h2>
      <ul class="card-list">
        {% for row in proposals_by_kind %}
        <li class="card">
          <strong>{{ row.kind|capfirst }}</strong>
          <span style="float:right">{{ row.n }}</span>
        </li>
        {% endfor %}
      </ul>

      <h2 style="margin-top:var(--space-xl)">Top contributors</h2>
      <ul class="member-list">
        {% for c in top_contributors %}
        <li class="member">
          <strong>{{ c.user.display_name }}</strong>
          <span class="muted">{{ c.n }} argument{{ c.n|pluralize }}</span>
        </li>
        {% empty %}
        <li class="empty-state">No arguments yet.</li>
        {% endfor %}
      </ul>
    </div>
    {% endblock %}
""")

# ===========================================================================
# 6. Static: society.css + markdown.js + master.css fallback
# ===========================================================================

file("static/css/society.css", """
    /* ==========================================================================
       TrustOpen Society — zone stylesheet
       Companion to master.css. Sets the civic green identity + component
       signatures (9-app ribbon, argument columns, endorsement bars).
       ========================================================================== */

    :root {
      --primary:        #15803D;               /* civic green */
      --primary-hover:  #166534;
      --secondary:      #0369A1;               /* institutional sky blue */
      --accent:         #CA8A04;               /* civic gold */
      --to-blue:        #15803D;
      --to-teal:        #0369A1;
      --to-gold:        #CA8A04;

      --bg:             #F6F8F5;
      --bg-subtle:      #EEF2EC;
      --surface:        #FFFFFF;
      --surface-alt:    #F1F4EF;
      --border:         #DEE5DA;
      --border-strong:  #BDCAB7;

      --focus-ring:     0 0 0 3px rgba(21, 128, 61, .35);

      --radius-sm:      8px;
      --radius:         14px;
      --radius-lg:      22px;
      --shadow-sm:      0 1px 4px rgba(15, 70, 40, .06);
      --shadow-md:      0 6px 20px rgba(15, 70, 40, .08);
      --header-h:       68px;
    }

    [data-theme="dark"] {
      --primary:        #4ADE80;
      --primary-hover:  #86EFAC;
      --secondary:      #38BDF8;
      --accent:         #FCD34D;
      --to-blue:        #4ADE80;
      --to-teal:        #38BDF8;
      --to-gold:        #FCD34D;
      --bg:             #0F1A14;
      --bg-subtle:      #152219;
      --surface:        #16241C;
      --surface-alt:    #1B2D23;
      --border:         #2A3D32;
      --border-strong:  #3F5849;
      --text:           #E4EDE7;
      --text-muted:     #B0C1B8;
      --text-subtle:    #8199 8A;
      --text-subtle:    #81998A;
      --focus-ring:     0 0 0 3px rgba(74, 222, 128, .45);
    }

    [data-theme="contrast"] {
      --primary: #FFD400;
      --secondary: #00E5FF;
      --accent: #FFD400;
    }

    /* ---------- Signature: 9-app ribbon ---------- */
    .society-apps {
      position: sticky;
      top: calc(var(--header-h) + 1px);
      z-index: 90;
      display: flex;
      gap: .15rem;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding-inline: max(var(--space-md), calc((100% - var(--container)) / 2));
      overflow-x: auto;
      scrollbar-width: none;
    }
    .society-apps::-webkit-scrollbar { display: none; }

    .society-app {
      display: inline-flex;
      align-items: center;
      gap: .45rem;
      padding: .8rem .8rem;
      font-size: .86rem;
      font-weight: 600;
      text-decoration: none;
      color: var(--text-muted);
      border-bottom: 3px solid transparent;
      white-space: nowrap;
      transition: color var(--transition), border-color var(--transition),
                  background var(--transition);
    }
    .society-app:hover { color: var(--text); background: var(--surface-alt); }
    .society-app.is-current {
      color: var(--primary);
      border-bottom-color: var(--primary);
      background: color-mix(in srgb, var(--primary) 5%, var(--surface));
    }
    .society-app__dot {
      display: inline-block; width: 7px; height: 7px; border-radius: 50%;
      background: var(--app-accent, var(--primary)); flex: none;
    }
    .society-app:first-child { padding-left: 0; }
    .society-app:last-child  { padding-right: 0; }

    /* ---------- Signature: argument columns ---------- */
    .argument-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: var(--space-md);
      margin-block: var(--space-md);
    }
    .argument-column {
      padding: var(--space-sm);
      border-radius: var(--radius);
      background: var(--surface-alt);
    }
    .argument-column--for      { border-top: 3px solid #15803D; }
    .argument-column--against  { border-top: 3px solid #B91C1C; }
    .argument-column--evidence { border-top: 3px solid #0369A1; }
    .argument-column--question { border-top: 3px solid #CA8A04; }
    .argument-column__head {
      font-size: .78rem; font-weight: 750; letter-spacing: .08em;
      text-transform: uppercase; color: var(--text-subtle);
      margin: 0 0 var(--space-sm); display: flex; justify-content: space-between;
    }

    .argument-card {
      padding: var(--space-md);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      margin-bottom: var(--space-sm);
    }
    .argument-card--for      { border-left: 3px solid #15803D; }
    .argument-card--against  { border-left: 3px solid #B91C1C; }
    .argument-card--evidence { border-left: 3px solid #0369A1; }
    .argument-card--question { border-left: 3px solid #CA8A04; }
    .argument-card__meta {
      font-size: .78rem; color: var(--text-subtle);
      display: flex; flex-wrap: wrap; gap: .5rem; align-items: center;
      margin-bottom: .5rem;
    }
    .argument-card__score { color: var(--primary); font-weight: 700; margin-left: auto; }
    .argument-card__actions { display: flex; gap: .25rem; margin-top: .5rem; flex-wrap: wrap; }

    /* ---------- Signature: endorsement bars ---------- */
    .endorse-bars { display: grid; gap: .35rem; margin: .5rem 0; }
    .endorse-bar {
      position: relative;
      padding: .5rem .75rem;
      background: var(--surface-alt);
      border-radius: var(--radius-sm);
      display: flex;
      justify-content: space-between;
      font-size: .88rem;
      border-left: 3px solid var(--border-strong);
    }
    .endorse-bar--support  { border-left-color: #15803D; }
    .endorse-bar--oppose   { border-left-color: #B91C1C; }
    .endorse-bar--critical { border-left-color: #CA8A04; }
    .endorse-bar__label { font-weight: 600; }
    .endorse-bar__count { font-variant-numeric: tabular-nums; color: var(--text-muted); }

    .endorse-actions { display: flex; gap: .35rem; margin-top: .5rem; flex-wrap: wrap; }

    /* ---------- Layout primitives ---------- */
    .proposal-shell { display: grid; grid-template-columns: minmax(0, 1fr) 400px;
                      gap: var(--space-lg); }
    @media (max-width: 1200px) { .proposal-shell { grid-template-columns: 1fr; } }

    .proposal-aside { display: grid; gap: var(--space-md); align-content: start; position: sticky;
                      top: calc(var(--header-h) + var(--space-lg)); }
    @media (max-width: 1200px) { .proposal-aside { position: static; } }
    .aside-panel {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: var(--radius); padding: var(--space-md);
    }
    .aside-panel h3 { font-size: .82rem; text-transform: uppercase;
                      letter-spacing: .08em; color: var(--text-subtle);
                      margin: 0 0 var(--space-sm); }

    .proposal-header { padding-block: var(--space-md) var(--space-lg);
                       border-bottom: 1px solid var(--border);
                       margin-bottom: var(--space-lg); }
    .proposal-header h1 { font-family: var(--font-serif); letter-spacing: -.02em; }
    .proposal-body { margin-block: var(--space-lg); }
    .proposal-body h2 { font-size: var(--step-2); margin-bottom: var(--space-sm); }

    .metadata-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: var(--space-sm); }
    .metadata-card { padding: var(--space-sm) var(--space-md); background: var(--surface-alt);
                     border: 1px solid var(--border); border-radius: var(--radius-sm); }
    .metadata-card__title { font-size: .72rem; font-weight: 750; text-transform: uppercase;
                             letter-spacing: .08em; color: var(--text-subtle); }
    .metadata-card__body { margin: 0; font-size: .9rem; color: var(--text); word-break: break-word; }

    .society-filters { display: flex; gap: .35rem; flex-wrap: wrap; margin-block: var(--space-md); }
    .society-filter {
      padding: .4rem .85rem; font-size: .86rem; font-weight: 600;
      color: var(--text-muted); background: var(--surface-alt);
      border: 1px solid var(--border); border-radius: var(--radius-pill);
      text-decoration: none; transition: all var(--transition);
    }
    .society-filter:hover { color: var(--text); border-color: var(--border-strong); }
    .society-filter.is-active { color: #fff; background: var(--primary); border-color: var(--primary); }
    [data-theme="dark"] .society-filter.is-active { color: #0F1A14; }

    .ai-output { margin-top: var(--space-sm); }
    .ai-output__head { display: flex; gap: .35rem; margin-bottom: var(--space-xs); }
    .ai-output__body { font-size: var(--step-0); }

    .ai-history { margin-top: var(--space-sm); border-top: 1px solid var(--border); padding-top: var(--space-sm); }
    .ai-history summary { cursor: pointer; font-size: .85rem; font-weight: 600; }
    .ai-history .bubble__content { margin-top: var(--space-sm); font-size: .92rem; }

    .proposal-card__stats {
      display: flex; gap: 1rem; font-size: .82rem; color: var(--text-subtle); margin-top: .35rem;
    }

    .wisdom-prose,
    .wisdom-prose p,
    .bubble__content p {
      font-family: var(--font-serif);
      font-size: 1.02em;
      line-height: 1.7;
    }
    .wisdom-prose h1, .wisdom-prose h2, .wisdom-prose h3 { font-family: var(--font-serif); }

    .btn--xs { padding: .15rem .45rem; font-size: .72rem; border-radius: 4px; }

    /* Markdown bubble content */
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
    .bubble__content th, .bubble__content td { border: 1px solid var(--border); padding: .35em .65em; text-align: left; }
    .bubble__content code { font-family: var(--font-mono); font-size: .88em;
        padding: .1em .35em; background: var(--surface); border: 1px solid var(--border); border-radius: 4px; }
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

    /* High contrast */
    [data-theme="contrast"] .bubble__content pre { background: #000; color: #FFD400; border: 2px solid #FFF; }
    [data-theme="contrast"] .bubble__content code { background: #1F1F1F; color: #FFD400; border: 1px solid #FFF; }
""")

file("static/js/markdown.js", """
    /* TrustOpen Society — markdown + math + code renderer. */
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
""")

file("static/css/master.css", """
    /* =========================================================================
       TrustOpen master.css — FALLBACK (tokens-only)
       Replace with your production master.css for full parity.
       ========================================================================= */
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
                background:radial-gradient(58ch 40ch at 12% 8%, rgba(21,128,61,.10), transparent 70%),
                           radial-gradient(46ch 34ch at 88% 14%, rgba(3,105,161,.10), transparent 70%),
                           radial-gradient(38ch 30ch at 70% 92%, rgba(202,138,4,.08), transparent 70%); }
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
    .module-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr)); gap:var(--space-lg); }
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
""")

# ===========================================================================
# 7. Docker / deploy / docs
# ===========================================================================

file("Dockerfile", """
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
""")

file("docker-compose.yml", """
    services:
      web:
        build: .
        command: daphne -b 0.0.0.0 -p 8000 config.asgi:application
        env_file: .env
        ports: ["8002:8000"]
        volumes: [".:/app", "static:/app/staticfiles", "media:/app/media"]
        depends_on: [redis]
      redis: { image: redis:7-alpine, volumes: ["redis:/data"] }
      ollama:
        image: ollama/ollama:latest
        ports: ["11434:11434"]
        volumes: ["ollama:/root/.ollama"]
    volumes: { redis: {}, ollama: {}, static: {}, media: {} }
""")

file("nginx/society.trustopen.org.conf", """
    upstream society_backend { server web:8000; }

    server {
        listen 80;
        server_name society.trustopen.org;
        return 301 https://$host$request_uri;
    }

    server {
        listen 443 ssl http2;
        server_name society.trustopen.org;
        ssl_certificate     /etc/letsencrypt/live/society.trustopen.org/fullchain.pem;
        ssl_certificate_key /etc/letsencrypt/live/society.trustopen.org/privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
        add_header X-Content-Type-Options nosniff always;
        add_header X-Frame-Options DENY always;
        client_max_body_size 25m;

        location /ws/ {
            proxy_pass http://society_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;
        }
        location /static/ { alias /var/www/static/; expires 30d; }
        location /media/  { alias /var/www/media/;  expires 7d;  }
        location / {
            proxy_pass http://society_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_read_timeout 300s;
        }
    }
""")

file(".env.example", """
    DJANGO_SECRET_KEY=generate-with-django-admin-start-project
    DEBUG=True
    ALLOWED_HOSTS=localhost,127.0.0.1,society.trustopen.org
    CSRF_TRUSTED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000,https://society.trustopen.org
    REDIS_URL=
    OLLAMA_BASE_URL=http://127.0.0.1:11434
    OLLAMA_DEFAULT_MODEL=llama3
    OLLAMA_REQUEST_TIMEOUT=300
    EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
""")

file(".gitignore", """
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
""")

file("README.md", """
    # TrustOpen Society — standalone

    Independent Django project for **society.trustopen.org**.

    ## Quick start
    ```bash
    source .venv/bin/activate
    python manage.py runserver 8002
    ```
    Open http://127.0.0.1:8002 — the four seed organizations
    (City of Toronto, UofT, Parkdale Community, Ontario) are created
    automatically on first migrate.

    ## AI assistance
    ```bash
    ollama serve
    ollama pull llama3
    ```
    The "AI assistance" panel on every proposal runs through
    `/ws/society/` with six actions: summarize, impact, consensus,
    explain, compare, draft.

    ## Replace master.css
    A tokens-only fallback lives at `static/css/master.css`.
    For visual parity with the rest of TrustOpen:
    ```bash
    cp ~/Dev/trustopen-chat/static/css/master.css static/css/master.css
    ```

    ## Ports
    Wisdom runs on 8001, Chat on 8000. Society uses **8002** so all three
    can run side by side during development.

    ## Key URLs
    - `/` — 9-app home
    - `/consultations/`, `/policies/`, `/legislation/`, `/budgets/`,
      `/universities/`, `/organizations/`, `/justice/`, `/oversight/`,
      `/innovation/`
    - `/analytics/` — civic dashboards
    - `/api/v1/docs/` — Swagger UI
    - `/admin/` — Django admin
""")

file(".vscode/settings.json", """
    {
      "python.defaultInterpreterPath": ".venv/bin/python",
      "python.terminal.activateEnvironment": true,
      "editor.formatOnSave": true,
      "[python]": { "editor.tabSize": 4 },
      "[html]":   { "editor.tabSize": 2 },
      "files.associations": { "**/*.html": "django-html" }
    }
""")

file(".vscode/launch.json", """
    {
      "version": "0.2.0",
      "configurations": [
        {
          "name": "Django (Daphne ASGI, port 8002)",
          "type": "debugpy", "request": "launch",
          "module": "daphne",
          "args": ["-b","0.0.0.0","-p","8002","config.asgi:application"],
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
""")

file(".vscode/tasks.json", """
    {
      "version": "2.0.0",
      "tasks": [
        { "label": "Django: makemigrations", "type": "shell",
          "command": ".venv/bin/python manage.py makemigrations society" },
        { "label": "Django: migrate", "type": "shell",
          "command": ".venv/bin/python manage.py migrate" },
        { "label": "Django: runserver 8002", "type": "shell",
          "command": ".venv/bin/python manage.py runserver 8002", "isBackground": true },
        { "label": "Ollama: pull llama3", "type": "shell", "command": "ollama pull llama3" }
      ]
    }
""")

file(".vscode/extensions.json", """
    {
      "recommendations": [
        "ms-python.python","ms-python.vscode-pylance",
        "batisteo.vscode-django","ms-azuretools.vscode-docker"
      ]
    }
""")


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
            except py_compile.PyCompileError: failed.append(rel)
        if failed:
            log(f"{len(failed)} .py files failed to compile", "err")
            for f in failed: log(f"  • {f}", "err")
        else:
            log(f"All {len([r for r in FILES if r.endswith('.py')])} .py files compile cleanly", "ok")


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
        ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,society.trustopen.org
        CSRF_TRUSTED_ORIGINS=http://localhost:8002,http://127.0.0.1:8002,https://society.trustopen.org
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
    run([str(py), "manage.py", "makemigrations", "accounts", "society"], cwd=root)
    log("migrate…")
    run([str(py), "manage.py", "migrate"], cwd=root)
    log("Database ready (4 sample orgs seeded)", "ok")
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
    log("Ollama not installed — install manually: https://ollama.com", "warn")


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
        else Path.cwd() / "trustopen-society"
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
    print("=" * 64)
    print("  TrustOpen Society is ready.")
    print("=" * 64)
    print(f"  Project:  {root}")
    print(f"  Activate: source {root}/.venv/bin/activate")
    print(f"  Run:      cd {root} && python manage.py runserver 8002")
    print(f"  Open:     http://127.0.0.1:8002")
    print(f"  Admin:    http://127.0.0.1:8002/admin/  "
          f"({args.superuser.split(':')[0] if not args.no_superuser else 'no superuser'})")
    print(f"  API docs: http://127.0.0.1:8002/api/v1/docs/")
    print()
    print("  Ports — run all three side by side:")
    print("    chat:    8000")
    print("    wisdom:  8001")
    print("    society: 8002")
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
python3 bootstrap_trustopen_society.py
```

Then:

```bash
cd ~/Dev/trustopen-society
source .venv/bin/activate
python manage.py runserver 8002
```

Open **http://127.0.0.1:8002** — the four seed organizations are already in the DB and visible at `/universities/` (UofT) and `/organizations/`.

---

## Verify the 9 applications

| URL | What you'll see |
|---|---|
| `/` | Home: 9-app grid, four stats |
| `/consultations/` | Empty list → **+ New proposal** works |
| `/policies/` | Same shape, policy kind |
| `/legislation/` | Same, with bill_number field on the form |
| `/budgets/` | Same, with amount/currency fields |
| `/universities/` | UofT card (from seed) + its proposals |
| `/organizations/` | Toronto, Parkdale, Ontario + proposals |
| `/justice/` | Dispute list (empty) → **+ Submit dispute** |
| `/oversight/` | Oversight requests → **+ New request** |
| `/innovation/` | Same as policy/consultation |
| `/analytics/` | Live counts + top contributors |
| `/api/v1/docs/` | Swagger UI — full API |
| `/admin/` | Django admin for everything |

**The AI panel demo** (after `ollama serve` + `ollama pull llama3`):

1. Create a policy at `/policies/new/`.
2. On its detail page, right column → **AI assistance** → click **Impact analysis**.
3. Watch the output stream via `/ws/society/`. When done, the contribution is saved and appears in **Recent AI contributions**.
4. Repeat for **Summarize**, **Consensus**, **Explain**, **Compare**, **Draft**.

---

## Identity notes — what makes Society *Society*

| Aspect | Chat | Wisdom | **Society** |
|---|---|---|---|
| Primary accent | TrustOpen blue | Amber `#B45309` | **Civic green `#15803D`** |
| Secondary | Teal | Burnt sienna | **Institutional blue `#0369A1`** |
| Background | White | Cream | **Paper-green `#F6F8F5`** |
| Ribbon | Left sidebar (session list) | 5 apps | **9 apps, denser, scrollable** |
| Signature element | Chat bubbles | Annotated margins | **Argument columns (for/against/evidence/question) + endorsement bars** |
| Text | Sans | Serif prose | **Serif prose (`.wisdom-prose`)** |
| Header height | 72 px | 68 px | **68 px** |
| Dominant layout | Left rail + centre | 3-column research | **2-column deliberation (main + right aside)** |
| Domain-specific visuals | N/A | Contrib cards | **Vote tally bars, argument tree, debate columns** |

Same TrustOpen family, three distinct civic personalities — and three completely independent Django projects, each with its own `db.sqlite3`, `.venv`, `.env`, and git history. Adding TrustOpen Research, Health, Press, or Cohort follows the same recipe: copy the bootstrap, change the accent + one signature element + the domain models.

---

## What's shipped vs. deferred

| Shipped | Deferred to Phase 2+ |
|---|---|
| 9-app home + navigation | Real-time collaborative editing |
| Organization & membership models | Delegated voting chains |
| Proposal CRUD across 5 kinds | Quadratic voting UI (API-only now) |
| Structured arguments (for/against/evidence/question) with vote | Citizen Jury simulation module |
| Deliberation threads | Notification service integration |
| Amendments with accept/reject status | Cross-service SSO (accounts shared via DB) |
| Ballots with 6 voting systems (schema + API; ranked/approval payloads parse) | Budget Cycle allocation tables |
| Endorsement support/oppose/critical | Advanced analytics (sentiment, deliberation quality) |
| Disputes + Mediations | Legal Commons case-law model |
| Oversight requests | Commitment-to-outcome tracking |
| AI assist (6 actions) via WebSocket | AI moderation/summarisation pipeline |
| Reputation ledger by domain | Cross-service reputation propagation |
| Analytics dashboard | Public API client libraries |
| Docker + Nginx + VS Code configs | Full GraphQL schema |

The foundation is production-shaped: everything is UUID-keyed, every mutation is audited in `AuditLog`, reputation is append-only, the WebSocket pattern is identical to Chat and Wisdom (so operations knowledge transfers directly), and the `master.css` swap keeps Society visually part of the TrustOpen family.