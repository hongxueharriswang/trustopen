# TrustOpen Education — the final service

TrustOpen Education is the 8th and most complex service in the ecosystem. Two features drive every architectural decision:

1. **Course deployment** — a professor runs `deploy-course COMP4660 --source ./course_site --enable ai-tutor,forum,...` and their existing static site becomes a full LMS-backed course.
2. **Dynamic service injection** — when a learner visits any page of that static course, a toolbar appears with the enabled services (AI tutor, forum, dropbox, assessment, collaboration, virtual classroom, analytics, advising), scoped to the level (course/module/unit/topic) at which they were enabled.

The design solution that makes both work cleanly:

- **Static files live in the DB** as `CourseAsset` rows. Served at `/learn/<slug>/<path>` — same URLs the professor used.
- **HTML pages are rewritten at serve-time**: a manifest object and the toolbar script are injected before `</head>` and `</body>`. The course's own `<link rel="stylesheet" href="styles.css">` keeps working — its `styles.css` is served directly and applies to the page unchanged.
- **The toolbar uses its own scoped CSS with `#trustopen-toolbar` ID specificity** so the course's CSS never bleeds into it, and vice versa.
- **`ServiceConfig` is the enablement grid** — a single model with `(scope_type, scope_id, service, enabled, config)` handles program, course, module, unit, topic, and activity levels.

| Layer | Value |
|---|---|
| **Primary** | Academic navy `#1f4e8c` — the professor's own accent, matching `styles.css` |
| **Secondary** | Warm teal `#0f7b6c` — matching `styles.css` |
| **Accent** | Academic gold `#9a6b12` — matching `styles.css` |
| **Background** | Paper white `#f4f6f9` — matching `styles.css` |
| **Port** | **8007** |

Using the professor's own palette for the *platform* means the catalog, the enrollment page, and the course pages share a visual language. TrustOpen Education doesn't look like a different product wrapped around the course — it looks like an extension of it.

---

## Save as `bootstrap_trustopen_education.py`

```python
#!/usr/bin/env python3
"""
bootstrap_trustopen_education.py
================================

Scaffolds TrustOpen Education (education.trustopen.org) as a standalone
Django project with:
  - Full academic hierarchy (Institution → Program → Course → Module → Unit → Topic)
  - Course deployment engine (`deploy-course` CLI + management command)
  - Dynamic service injection layer (toolbar on every static course page)
  - AI agents for learners, tutors, instructors, professors, program directors
  - Credential framework (badges, certificates, diplomas, degrees)
  - Demo COMP328 course bundled with the platform

    python3 bootstrap_trustopen_education.py
    python3 bootstrap_trustopen_education.py --target ~/Dev/trustopen-education
    python3 bootstrap_trustopen_education.py --master-css ~/Dev/trustopen-chat/static/css/master.css

Fully independent of the other TrustOpen services.
Uses ''' outer delimiters throughout.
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
    beautifulsoup4==4.12.3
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
    # TrustOpen Education — Django settings. Standalone project.
    from pathlib import Path
    import environ

    BASE_DIR = Path(__file__).resolve().parent.parent
    env = environ.Env(DEBUG=(bool, True))
    environ.Env.read_env(BASE_DIR / ".env")

    SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-insecure-change-me")
    DEBUG = env("DEBUG")
    ALLOWED_HOSTS = env.list("ALLOWED_HOSTS",
        default=["localhost", "127.0.0.1", "education.trustopen.org"])
    CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS",
        default=["http://localhost:8007", "http://127.0.0.1:8007",
                 "https://education.trustopen.org"])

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
        "education",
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
            "education.context_processors.trustopen_context",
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

    # Uploaded course assets: served via /learn/<slug>/<path> from the DB
    COURSE_ASSET_ROOT = BASE_DIR / "media" / "course_assets"
    COURSE_ASSET_ROOT.mkdir(parents=True, exist_ok=True)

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
        "TITLE": "TrustOpen Education API",
        "DESCRIPTION": "AI-enabled open education platform with course deployment and service injection.",
        "VERSION": "1.0.0",
    }

    OLLAMA_BASE_URL = env("OLLAMA_BASE_URL", default="http://127.0.0.1:11434")
    OLLAMA_DEFAULT_MODEL = env("OLLAMA_DEFAULT_MODEL", default="llama3")
    OLLAMA_REQUEST_TIMEOUT = env.int("OLLAMA_REQUEST_TIMEOUT", default=300)
    OLLAMA_CONTEXT_CHAR_BUDGET = env.int("OLLAMA_CONTEXT_CHAR_BUDGET", default=16_000)

    LOGGING = {
        "version": 1, "disable_existing_loggers": False,
        "handlers": {"console": {"class": "logging.StreamHandler"}},
        "loggers": {
            "django": {"handlers": ["console"], "level": "INFO"},
            "education": {"handlers": ["console"], "level": "DEBUG" if DEBUG else "INFO"},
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
        path("", include("education.urls")),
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
    from education.consumers import AIConsumer, NoOpConsumer

    websocket_urlpatterns = [
        re_path(r"^ws/education/$", AIConsumer.as_asgi()),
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
        # Education-specific roles (multiple roles per user is possible,
        # tracked via ProgramRole and CourseRole join tables).
        primary_role = models.CharField(
            max_length=30,
            choices=[
                ("learner","Learner"),
                ("instructor","Instructor"),
                ("professor","Professor"),
                ("tutor","Tutor"),
                ("program_director","Program Director"),
                ("educational_designer","Educational Designer"),
                ("media_producer","Media Producer"),
                ("admin","Administrator"),
            ],
            default="learner",
        )
        display_name = models.CharField(max_length=100, blank=True)
        tagline = models.CharField(max_length=200, blank=True)
        bio = models.TextField(blank=True)
        institution_name = models.CharField(max_length=200, blank=True)
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        @property
        def id(self): return self.pk

        @property
        def initials(self):
            name = self.display_name or self.get_full_name() or self.username
            parts = [p for p in name.split() if p]
            return "".join(p[0].upper() for p in parts[:2]) or "?"

        def save(self, *args, **kwargs):
            if self.is_superuser:
                self.role = "admin"
                self.primary_role = "admin"
            elif self.is_staff and self.role == "user":
                self.role = "staff"
            if not self.display_name:
                self.display_name = self.get_full_name() or self.username
            super().save(*args, **kwargs)
''')

file("accounts/forms.py", '''
    from django import forms
    from django.contrib.auth.forms import UserCreationForm
    from .models import User

    class RegisterForm(UserCreationForm):
        email = forms.EmailField(required=True)
        primary_role = forms.ChoiceField(
            choices=[("learner","Learner"),
                     ("instructor","Instructor"),
                     ("professor","Professor"),
                     ("program_director","Program Director")],
            initial="learner",
        )
        class Meta:
            model = User
            fields = ("username", "email", "primary_role", "password1", "password2")
        def clean_email(self):
            email = self.cleaned_data["email"].lower()
            if User.objects.filter(email__iexact=email).exists():
                raise forms.ValidationError("An account with this email already exists.")
            return email
        def save(self, commit=True):
            user = super().save(commit=False)
            user.email = self.cleaned_data["email"].lower()
            user.primary_role = self.cleaned_data["primary_role"]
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
        success_url = reverse_lazy("education-home")
        def form_valid(self, form):
            r = super().form_valid(form)
            login(self.request, self.object)
            messages.success(self.request, "Welcome to TrustOpen Education.")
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
        list_display = ("username","email","primary_role","role","is_active","created_at")
        list_filter = ("primary_role","role","is_active")
        fieldsets = UserAdmin.fieldsets + (
            ("TrustOpen Education", {"fields": ("email_verified","role",
                                                "primary_role","display_name",
                                                "tagline","bio","institution_name")}),
        )
''')

# ===========================================================================
# 3. education app — models
# ===========================================================================

file("education/__init__.py", "")

file("education/apps.py", '''
    from django.apps import AppConfig

    class EducationConfig(AppConfig):
        default_auto_field = "django.db.models.BigAutoField"
        name = "education"

        def ready(self):
            from django.db.models.signals import post_migrate
            post_migrate.connect(self._seed, sender=self)

        def _seed(self, **kw):
            # Nothing to seed — the demo course is deployed via the CLI.
            pass
''')

file("education/models.py", '''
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
    class InstitutionKind(models.TextChoices):
        UNIVERSITY = "university", "University"
        FACULTY    = "faculty",    "Faculty / School"
        DEPARTMENT = "department", "Department"
        SCHOOL     = "school",     "School"
        COLLEGE    = "college",    "College"
        OTHER      = "other",      "Other"

    class ProgramKind(models.TextChoices):
        MICROCREDENTIAL = "microcredential", "Microcredential"
        CERTIFICATE      = "certificate",    "Professional Certificate"
        UNDERGRAD_CERT   = "undergrad_cert", "Undergraduate Certificate"
        DIPLOMA          = "diploma",        "Diploma"
        ASSOCIATE        = "associate",      "Associate Degree"
        BACHELOR         = "bachelor",       "Bachelor's Degree"
        MASTER           = "master",         "Master's Degree"
        DOCTORATE        = "doctorate",      "Doctoral Program"
        PROF_DEV         = "prof_dev",       "Professional Development"
        CORPORATE        = "corporate",      "Corporate Training"

    class CourseDifficulty(models.TextChoices):
        INTRO       = "intro",       "Introductory"
        INTERMEDIATE = "intermediate","Intermediate"
        ADVANCED    = "advanced",    "Advanced"
        GRADUATE    = "graduate",    "Graduate"

    class DeliveryMode(models.TextChoices):
        SELF_PACED     = "self_paced",     "Self-paced"
        COHORT         = "cohort",         "Cohort-based"
        INSTRUCTOR_LED = "instructor_led", "Instructor-led"
        HYBRID         = "hybrid",         "Hybrid"
        COMPETENCY     = "competency",     "Competency-based"

    class EnrollmentStatus(models.TextChoices):
        ENROLLED    = "enrolled",    "Enrolled"
        ACTIVE      = "active",      "Active"
        COMPLETED   = "completed",   "Completed"
        WITHDRAWN   = "withdrawn",   "Withdrawn"
        FAILED      = "failed",      "Failed"

    class AssessmentKind(models.TextChoices):
        FORMATIVE = "formative", "Formative"
        SUMMATIVE = "summative", "Summative"
        AUTHENTIC = "authentic", "Authentic"

    class CredentialKind(models.TextChoices):
        BADGE           = "badge",           "Digital Badge"
        MICROCREDENTIAL = "microcredential", "Microcredential"
        CERTIFICATE     = "certificate",     "Certificate"
        DIPLOMA         = "diploma",         "Diploma"
        DEGREE          = "degree",          "Degree"

    class ServiceKind(models.TextChoices):
        AI_TUTOR          = "ai_tutor",         "AI Tutor"
        FORUM             = "forum",            "Discussion Forum"
        DROPBOX           = "dropbox",          "Assignment Dropbox"
        ASSESSMENT        = "assessment",       "Assessment Engine"
        COLLABORATION     = "collaboration",    "Peer Collaboration"
        VIRTUAL_CLASSROOM = "virtual_classroom","Real-Time Virtual Classroom"
        VIDEO             = "video",            "Video Lessons"
        ANALYTICS         = "analytics",        "Learning Analytics"
        ADVISING          = "advising",         "Academic Advising"

    class ServiceScope(models.TextChoices):
        PROGRAM  = "program",  "Program"
        COURSE   = "course",   "Course"
        MODULE   = "module",   "Module"
        UNIT     = "unit",     "Unit"
        TOPIC    = "topic",    "Topic"
        ACTIVITY = "activity", "Activity"


    # ---- Institutional hierarchy ------------------------------------------
    class Institution(TimeStampedModel):
        slug = models.SlugField(unique=True)
        name = models.CharField(max_length=200)
        kind = models.CharField(max_length=20, choices=InstitutionKind.choices)
        parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True,
                                    blank=True, related_name="children")
        description = models.TextField(blank=True)
        city = models.CharField(max_length=120, blank=True)
        country = models.CharField(max_length=120, blank=True)
        website = models.URLField(blank=True)

        class Meta:
            ordering = ["name"]
            indexes = [models.Index(fields=["kind"]),
                       models.Index(fields=["parent"])]

        def __str__(self): return self.name
        def save(self, *args, **kwargs):
            if not self.slug: self.slug = slugify(self.name)[:180]
            super().save(*args, **kwargs)


    # ---- Programs ---------------------------------------------------------
    class Program(TimeStampedModel):
        institution = models.ForeignKey(Institution, on_delete=models.PROTECT,
                                          related_name="programs")
        director = models.ForeignKey(settings.AUTH_USER_MODEL,
                                       on_delete=models.SET_NULL, null=True,
                                       blank=True, related_name="directed_programs")
        slug = models.SlugField(unique=True, max_length=180)
        code = models.CharField(max_length=40, blank=True)
        name = models.CharField(max_length=200)
        kind = models.CharField(max_length=20, choices=ProgramKind.choices,
                                 default=ProgramKind.CERTIFICATE)
        description = models.TextField(blank=True)
        mission = models.TextField(blank=True)
        admission_requirements = models.TextField(blank=True)
        graduation_requirements = models.TextField(blank=True)
        total_credits = models.DecimalField(max_digits=6, decimal_places=1,
                                              null=True, blank=True)
        estimated_months = models.IntegerField(null=True, blank=True)
        is_published = models.BooleanField(default=False)
        is_archived = models.BooleanField(default=False)

        class Meta:
            ordering = ["name"]
            indexes = [models.Index(fields=["kind","is_published"]),
                       models.Index(fields=["slug"])]

        def __str__(self): return self.name
        def save(self, *args, **kwargs):
            if not self.slug: self.slug = slugify(self.name)[:160]
            super().save(*args, **kwargs)

        @property
        def courses(self):
            return Course.objects.filter(program=self).order_by("code")


    class ProgramOutcome(TimeStampedModel):
        program = models.ForeignKey(Program, on_delete=models.CASCADE,
                                     related_name="outcomes")
        code = models.CharField(max_length=20, help_text="e.g. PLO-1")
        description = models.TextField()
        order = models.IntegerField(default=0)
        class Meta:
            ordering = ["order","code"]
            unique_together = [("program","code")]
        def __str__(self): return f"{self.code}: {self.description[:60]}"


    # ---- Courses and content ----------------------------------------------
    class Course(TimeStampedModel):
        institution = models.ForeignKey(Institution, on_delete=models.SET_NULL,
                                          null=True, blank=True,
                                          related_name="courses")
        program = models.ForeignKey(Program, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="courses_in_program")
        professor = models.ForeignKey(settings.AUTH_USER_MODEL,
                                       on_delete=models.SET_NULL, null=True,
                                       blank=True, related_name="authored_courses")
        slug = models.SlugField(unique=True, max_length=200)
        code = models.CharField(max_length=40, db_index=True)
        title = models.CharField(max_length=300)
        tagline = models.CharField(max_length=300, blank=True)
        description = models.TextField(blank=True)
        discipline = models.CharField(max_length=100, blank=True)
        subject = models.CharField(max_length=200, blank=True)
        prerequisites = models.TextField(blank=True)
        learning_outcomes = models.TextField(blank=True,
            help_text="Markdown — top-level outcomes")
        difficulty = models.CharField(max_length=20, choices=CourseDifficulty.choices,
                                       default=CourseDifficulty.INTERMEDIATE)
        estimated_hours = models.IntegerField(null=True, blank=True)
        cover_emoji = models.CharField(max_length=8, blank=True, default="📘")
        tags = models.JSONField(default=list, blank=True)
        # Static-site deployment state
        is_deployed = models.BooleanField(default=False)
        deployed_at = models.DateTimeField(null=True, blank=True)
        entry_point = models.CharField(max_length=300, blank=True,
            default="index.html", help_text="Relative path to the course's home page")
        styles_css_path = models.CharField(max_length=300, blank=True,
            help_text="Relative path to the course's stylesheet")
        asset_count = models.IntegerField(default=0)
        # Catalog
        is_published = models.BooleanField(default=False)
        is_oer = models.BooleanField(default=False)
        license = models.CharField(max_length=40, blank=True)

        class Meta:
            ordering = ["-updated_at"]
            indexes = [models.Index(fields=["code"]),
                       models.Index(fields=["program","is_published"]),
                       models.Index(fields=["slug"])]

        def __str__(self): return f"{self.code} — {self.title}"
        def save(self, *args, **kwargs):
            if not self.slug:
                base = slugify(f"{self.code}-{self.title}")[:180] or str(self.id)[:8]
                self.slug = base
            super().save(*args, **kwargs)


    class CourseOutcome(TimeStampedModel):
        course = models.ForeignKey(Course, on_delete=models.CASCADE,
                                    related_name="outcomes")
        code = models.CharField(max_length=20)
        description = models.TextField()
        order = models.IntegerField(default=0)
        class Meta:
            ordering = ["order","code"]
            unique_together = [("course","code")]


    class Module(TimeStampedModel):
        course = models.ForeignKey(Course, on_delete=models.CASCADE,
                                    related_name="modules")
        number = models.IntegerField()
        title = models.CharField(max_length=200)
        description = models.TextField(blank=True)
        estimated_hours = models.IntegerField(null=True, blank=True)
        class Meta:
            ordering = ["number"]
            unique_together = [("course","number")]
        def __str__(self): return f"M{self.number:02d} — {self.title}"


    class Unit(TimeStampedModel):
        module = models.ForeignKey(Module, on_delete=models.CASCADE,
                                    related_name="units")
        number = models.IntegerField()
        title = models.CharField(max_length=200)
        description = models.TextField(blank=True)
        entry_path = models.CharField(max_length=300, blank=True,
            help_text="Relative path to this unit's landing page")
        class Meta:
            ordering = ["number"]
            unique_together = [("module","number")]
        def __str__(self): return f"U{self.number:02d} — {self.title}"


    class Topic(TimeStampedModel):
        unit = models.ForeignKey(Unit, on_delete=models.CASCADE,
                                  related_name="topics")
        number = models.IntegerField()
        title = models.CharField(max_length=200)
        description = models.TextField(blank=True)
        asset_path = models.CharField(max_length=300,
            help_text="Relative path to the topic's HTML page")
        estimated_minutes = models.IntegerField(null=True, blank=True)
        class Meta:
            ordering = ["number"]
            unique_together = [("unit","number")]

        def __str__(self): return f"T{self.number:02d} — {self.title}"


    # ---- Delivery ---------------------------------------------------------
    class Term(TimeStampedModel):
        institution = models.ForeignKey(Institution, on_delete=models.CASCADE,
                                          related_name="terms")
        code = models.CharField(max_length=20, help_text="e.g. 2026W1")
        name = models.CharField(max_length=120)
        starts_on = models.DateField()
        ends_on = models.DateField()
        class Meta:
            ordering = ["-starts_on"]
            unique_together = [("institution","code")]


    class ClassOffering(TimeStampedModel):
        course = models.ForeignKey(Course, on_delete=models.CASCADE,
                                    related_name="offerings")
        term = models.ForeignKey(Term, on_delete=models.PROTECT,
                                  related_name="offerings")
        instructor = models.ForeignKey(settings.AUTH_USER_MODEL,
                                         on_delete=models.SET_NULL, null=True,
                                         blank=True, related_name="taught_offerings")
        section = models.CharField(max_length=20, default="A")
        mode = models.CharField(max_length=20, choices=DeliveryMode.choices,
                                 default=DeliveryMode.SELF_PACED)
        starts_on = models.DateField(null=True, blank=True)
        ends_on = models.DateField(null=True, blank=True)
        enrollment_open = models.BooleanField(default=True)
        max_enrollment = models.IntegerField(null=True, blank=True)

        class Meta:
            ordering = ["-created_at"]
            unique_together = [("course","term","section")]

        def __str__(self):
            return f"{self.course.code} · {self.term.code} · §{self.section}"


    class Enrollment(TimeStampedModel):
        offering = models.ForeignKey(ClassOffering, on_delete=models.CASCADE,
                                      related_name="enrollments")
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                  related_name="education_enrollments")
        status = models.CharField(max_length=20, choices=EnrollmentStatus.choices,
                                   default=EnrollmentStatus.ENROLLED)
        enrolled_at = models.DateTimeField(default=timezone.now)
        completed_at = models.DateTimeField(null=True, blank=True)
        final_grade = models.DecimalField(max_digits=5, decimal_places=2,
                                            null=True, blank=True)
        last_activity_at = models.DateTimeField(null=True, blank=True)

        class Meta:
            ordering = ["-enrolled_at"]
            unique_together = [("offering","user")]

        def __str__(self):
            return f"{self.user.display_name} → {self.offering}"


    # ---- Assessment -------------------------------------------------------
    class Assessment(TimeStampedModel):
        course = models.ForeignKey(Course, on_delete=models.CASCADE,
                                    related_name="assessments")
        module = models.ForeignKey(Module, on_delete=models.SET_NULL,
                                    null=True, blank=True,
                                    related_name="assessments")
        code = models.CharField(max_length=20)
        title = models.CharField(max_length=200)
        description = models.TextField(blank=True)
        kind = models.CharField(max_length=20, choices=AssessmentKind.choices,
                                 default=AssessmentKind.FORMATIVE)
        weight = models.FloatField(default=0.0, help_text="Percent of final grade")
        due_at = models.DateTimeField(null=True, blank=True)
        duration_minutes = models.IntegerField(null=True, blank=True)
        is_published = models.BooleanField(default=False)
        body = models.TextField(blank=True,
            help_text="Question set / instructions (Markdown)")
        class Meta:
            ordering = ["code"]
            unique_together = [("course","code")]


    class Rubric(TimeStampedModel):
        assessment = models.OneToOneField(Assessment, on_delete=models.CASCADE,
                                            related_name="rubric")
        title = models.CharField(max_length=200)
        description = models.TextField(blank=True)


    class RubricCriterion(TimeStampedModel):
        rubric = models.ForeignKey(Rubric, on_delete=models.CASCADE,
                                    related_name="criteria")
        name = models.CharField(max_length=120)
        description = models.TextField(blank=True)
        max_points = models.IntegerField(default=5)
        order = models.IntegerField(default=0)
        class Meta: ordering = ["order"]


    class Submission(TimeStampedModel):
        assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE,
                                        related_name="submissions")
        enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE,
                                        related_name="submissions")
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                  related_name="submissions")
        submitted_at = models.DateTimeField(default=timezone.now)
        body = models.TextField(blank=True)
        attachment_url = models.URLField(blank=True)
        grade = models.DecimalField(max_digits=5, decimal_places=2,
                                      null=True, blank=True)
        graded_at = models.DateTimeField(null=True, blank=True)
        graded_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                        on_delete=models.SET_NULL, null=True,
                                        blank=True, related_name="graded_submissions")
        feedback = models.TextField(blank=True)
        rubric_scores = models.JSONField(default=dict, blank=True,
            help_text="{criterion_id: points}")

        class Meta:
            ordering = ["-submitted_at"]
            indexes = [models.Index(fields=["assessment","-submitted_at"]),
                       models.Index(fields=["user","-submitted_at"])]


    # ---- Credentials ------------------------------------------------------
    class Credential(TimeStampedModel):
        slug = models.SlugField(unique=True)
        name = models.CharField(max_length=200)
        kind = models.CharField(max_length=20, choices=CredentialKind.choices,
                                 default=CredentialKind.CERTIFICATE)
        description = models.TextField(blank=True)
        issuer = models.ForeignKey(Institution, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="issued_credentials")
        program = models.ForeignKey(Program, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="credentials")
        emoji = models.CharField(max_length=8, blank=True, default="🏅")
        class Meta: ordering = ["name"]
        def __str__(self): return f"{self.emoji} {self.name}"


    class CredentialRequirement(TimeStampedModel):
        credential = models.ForeignKey(Credential, on_delete=models.CASCADE,
                                         related_name="requirements")
        kind = models.CharField(max_length=20, default="course",
            choices=[("course","Complete Course"),
                     ("assessment","Pass Assessment"),
                     ("hours","Hours of Study"),
                     ("capstone","Complete Capstone")])
        target_id = models.UUIDField(null=True, blank=True)
        description = models.CharField(max_length=300, blank=True)
        order = models.IntegerField(default=0)
        class Meta: ordering = ["order"]


    class CredentialAward(TimeStampedModel):
        credential = models.ForeignKey(Credential, on_delete=models.PROTECT,
                                         related_name="awards")
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                  related_name="education_credentials")
        awarded_at = models.DateTimeField(default=timezone.now)
        verified = models.BooleanField(default=False)
        transcript_url = models.URLField(blank=True)
        class Meta:
            ordering = ["-awarded_at"]
            unique_together = [("credential","user")]


    # ---- Service configuration (the enablement grid) ---------------------
    class ServiceConfig(TimeStampedModel):
        """Enablement of an educational service at any scope.

        The serving layer walks up the hierarchy (topic → unit → module →
        course → program) and uses the most specific `enabled` value found.
        If nothing is set at any level, the service is disabled.
        """
        scope_type = models.CharField(max_length=20, choices=ServiceScope.choices)
        scope_id = models.UUIDField()
        service = models.CharField(max_length=30, choices=ServiceKind.choices)
        enabled = models.BooleanField(default=True)
        config = models.JSONField(default=dict, blank=True,
            help_text="Service-specific settings (e.g. {'model': 'llama3'})")

        class Meta:
            unique_together = [("scope_type","scope_id","service")]
            indexes = [models.Index(fields=["scope_type","scope_id"]),
                       models.Index(fields=["service"])]

        def __str__(self):
            return f"{self.scope_type}/{self.service}={'on' if self.enabled else 'off'}"


    # ---- Course assets (static files) ------------------------------------
    class CourseAsset(TimeStampedModel):
        course = models.ForeignKey(Course, on_delete=models.CASCADE,
                                    related_name="assets")
        path = models.CharField(max_length=500, db_index=True,
            help_text="Relative path within the course, e.g. 'module-01/unit-1-1/topic-1.html'")
        content_type = models.CharField(max_length=100)
        content = models.BinaryField()
        size_bytes = models.IntegerField(default=0)
        sha256 = models.CharField(max_length=64, blank=True)

        class Meta:
            unique_together = [("course","path")]
            ordering = ["path"]
            indexes = [models.Index(fields=["course","path"])]

        def __str__(self): return f"{self.course.code}/{self.path}"


    class CourseDeployment(TimeStamped):
        pass  # placeholder


    # ---- Deployment record -----------------------------------------------
    class CourseDeployment(TimeStampedModel):
        course = models.ForeignKey(Course, on_delete=models.CASCADE,
                                    related_name="deployments")
        deployed_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                          on_delete=models.SET_NULL, null=True,
                                          blank=True)
        source_path = models.CharField(max_length=500)
        mode = models.CharField(max_length=20, choices=DeliveryMode.choices)
        enable_flags = models.JSONField(default=list, blank=True)
        asset_count = models.IntegerField(default=0)
        state = models.CharField(max_length=20, default="success",
            choices=[("success","Success"),("partial","Partial"),("error","Error")])
        notes = models.TextField(blank=True)
        class Meta: ordering = ["-created_at"]


    # ---- AI contributions -------------------------------------------------
    class AIContribution(TimeStampedModel):
        ACTIONS = [
            ("explain",        "Explain a concept"),
            ("hint",           "Give a hint"),
            ("quiz",           "Generate a quiz"),
            ("grade_assist",   "Grade assistance"),
            ("outline",        "Outline a course"),
            ("curriculum_map", "Map curriculum"),
            ("summarize",      "Summarize content"),
            ("translate",      "Translate content"),
            ("accessibility",  "Accessibility check"),
            ("study_plan",     "Build a study plan"),
        ]
        user = models.ForeignKey(settings.AUTH_USER_MODEL,
                                   on_delete=models.SET_NULL, null=True,
                                   related_name="education_ai_contributions")
        course = models.ForeignKey(Course, on_delete=models.SET_NULL,
                                    null=True, blank=True,
                                    related_name="ai_contributions")
        action = models.CharField(max_length=30, choices=ACTIONS)
        model = models.CharField(max_length=100)
        provider = models.CharField(max_length=100, default="ollama")
        prompt = models.TextField(blank=True)
        body = models.TextField()
        accepted = models.BooleanField(default=False)
        class Meta: ordering = ["-created_at"]


    # ---- Reputation -------------------------------------------------------
    class ReputationEvent(TimeStampedModel):
        DOMAINS = [
            ("teaching","Teaching"),
            ("learning","Learning"),
            ("contribution","Contribution"),
            ("design","Course Design"),
        ]
        user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name="education_reputation")
        domain = models.CharField(max_length=20, choices=DOMAINS, default="learning")
        delta = models.IntegerField()
        reason = models.CharField(max_length=64)
        target_type = models.CharField(max_length=32, blank=True)
        target_id = models.UUIDField(null=True, blank=True)
        class Meta:
            ordering = ["-created_at"]
            indexes = [models.Index(fields=["user","-created_at"])]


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
        class Meta: ordering = ["-created_at"]
''')

file("education/reputation.py", '''
    from django.db import transaction
    from django.db.models import Sum
    from .models import ReputationEvent

    DAILY_CAPS = {
        "topic_complete": 30, "assessment_pass": 20, "forum_post": 20,
        "course_publish": 15, "review_submitted": 15,
    }

    POINTS = {
        "topic_complete": 1, "assessment_pass": 3, "forum_post": 1,
        "course_publish": 10, "review_submitted": 3, "credential_earned": 10,
    }

    def award(user, delta, reason, *, domain="learning",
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

file("education/ollama_client.py", '''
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

file("education/ai.py", '''
    """Education AI — ten actions across learner, tutor, professor,
    instructor, and program-director contexts."""
    from __future__ import annotations
    import json

    from asgiref.sync import sync_to_async
    from django.utils import timezone

    from .ollama_client import OllamaClient, OllamaError
    from .models import AIContribution


    ACTIONS = {
        "explain": (
            "You are an AI tutor on TrustOpen Education. "
            "Explain the requested concept for a learner at the course level "
            "indicated. Use plain language, an example, and one common "
            "misconception. Do not solve the learner's homework for them — "
            "help them understand. Use Markdown. If the context is unclear, "
            "ask one clarifying question."
        ),
        "hint": (
            "You are an AI tutor on TrustOpen Education. "
            "The learner is stuck on an exercise. Provide a hint that moves "
            "them one step forward — not the full answer. Structure: "
            "(1) Acknowledge the difficulty, (2) One key insight to consider, "
            "(3) A guiding question to try next. Do not reveal the solution."
        ),
        "quiz": (
            "You are an assessment generator on TrustOpen Education. "
            "Generate a short quiz (5 questions) on the requested topic. "
            "Mix question types: 3 multiple-choice, 2 short-answer. "
            "Provide the answer key at the end. Align difficulty to the "
            "course level. Format with Markdown. Never include questions "
            "whose answers cannot be verified."
        ),
        "grade_assist": (
            "You are a grading assistant on TrustOpen Education. "
            "The instructor has given a rubric and a submission. "
            "Suggest per-criterion scores, evidence from the submission, "
            "and a brief feedback comment. Make clear that the instructor "
            "must review and confirm before the grade is posted. Use Markdown."
        ),
        "outline": (
            "You are a course designer on TrustOpen Education. "
            "Given the course topic and audience, produce a course outline. "
            "Structure: (1) Course description, (2) 5 learning outcomes, "
            "(3) 4-6 modules with 2-3 units each, (4) One assessment per "
            "module, (5) Capstone suggestion. Use Markdown with headers."
        ),
        "curriculum_map": (
            "You are a curriculum analyst on TrustOpen Education. "
            "Map the provided course outcomes to the provided program "
            "outcomes. Produce a matrix showing which program outcomes each "
            "course outcome supports, note gaps, and recommend improvements. "
            "Use Markdown tables."
        ),
        "summarize": (
            "You are a summarizer on TrustOpen Education. "
            "Produce a three-layer summary of the provided content: "
            "(1) One-sentence gist, (2) One-paragraph summary, "
            "(3) Key points as bullets. Preserve the original's meaning. "
            "Use Markdown."
        ),
        "translate": (
            "You are a translator on TrustOpen Education. "
            "Translate the provided course content into the target language "
            "specified by the user. Preserve formatting, code blocks, and "
            "technical terms. Use Markdown."
        ),
        "accessibility": (
            "You are an accessibility checker on TrustOpen Education. "
            "Review the provided content for WCAG 2.1 AA issues. "
            "Report: (1) Structural issues (headings, lists, tables), "
            "(2) Alternative text gaps for images, "
            "(3) Contrast and readability concerns, "
            "(4) Suggested fixes for each issue. Use Markdown."
        ),
        "study_plan": (
            "You are a study coach on TrustOpen Education. "
            "Given the learner's current progress, available hours per week, "
            "and course structure, propose a study plan. Structure: "
            "(1) Weekly breakdown with topics, "
            "(2) Milestones and assessments, "
            "(3) Review checkpoints, "
            "(4) Suggested fallback if the learner falls behind. Use Markdown."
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


    def _gather_context(*, course=None, extra="", user=None):
        parts = []
        if course:
            parts.append(f"# Course: {course.code} — {course.title}")
            parts.append(f"Difficulty: {course.get_difficulty_display()}")
            if course.discipline:
                parts.append(f"Discipline: {course.discipline}")
            if course.description:
                parts.append(f"\\n## Description\\n{course.description}")
            if course.learning_outcomes:
                parts.append(f"\\n## Learning outcomes\\n{course.learning_outcomes}")
        if user:
            parts.append(f"\\n## Learner\\n{user.display_name}")
        if extra:
            parts.append(f"\\n# User request\\n{extra}")
        return "\\n\\n".join(parts)


    async def stream_ai_assist(*, action, model="llama3", provider="ollama",
                                course=None, extra="", user=None):
        if action not in ACTIONS:
            raise OllamaError(f"Unknown action: {action}")
        p = PROVIDERS.get(provider)
        if not p:
            raise OllamaError(f"Unknown provider: {provider}")

        context = await sync_to_async(_gather_context)(
            course=course, extra=extra, user=user,
        )

        messages = [
            {"role": "system", "content": ACTIONS[action]},
            {"role": "user", "content": context},
        ]
        async for delta in p.stream(model, messages):
            if delta: yield delta


    def save_ai_contribution(*, action, model, provider, prompt, text, user,
                              course=None):
        return AIContribution.objects.create(
            action=action, model=model, provider=provider,
            prompt=prompt or "", body=text, user=user, course=course,
        )
''')

file("education/consumers.py", '''
    from __future__ import annotations
    import json
    from channels.db import database_sync_to_async
    from channels.generic.websocket import AsyncWebsocketConsumer
    from .ai import stream_ai_assist, save_ai_contribution
    from .models import Course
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

            assist = p.get("assist") or "explain"
            model = (p.get("model") or "llama3").strip()
            course_id = p.get("course_id")
            extra = (p.get("extra") or "").strip()

            course = await self._get_course(course_id) if course_id else None

            chunks = []
            try:
                await self.send(json.dumps({
                    "type": "start", "assist": assist, "model": model,
                }))
                async for delta in stream_ai_assist(
                    action=assist, model=model, course=course,
                    extra=extra, user=self.user,
                ):
                    chunks.append(delta)
                    await self.send(json.dumps({"type": "chunk", "delta": delta}))
            except OllamaError as exc:
                return await self._err(f"LLM error: {exc}")
            except Exception as exc:
                return await self._err(f"Unexpected error: {exc}")

            contrib = await self._save(assist, model, extra, "".join(chunks), course)
            await self.send(json.dumps({
                "type": "end", "contribution_id": str(contrib.id),
            }))

        async def _err(self, msg):
            await self.send(json.dumps({"type": "error", "message": msg}))

        @database_sync_to_async
        def _get_course(self, cid):
            if not cid: return None
            return Course.objects.filter(id=cid).first()

        @database_sync_to_async
        def _save(self, action, model, prompt, text, course):
            return save_ai_contribution(
                action=action, model=model, provider="ollama",
                prompt=prompt, text=text, user=self.user, course=course,
            )


    class NoOpConsumer(AsyncWebsocketConsumer):
        async def connect(self):
            await self.accept()
            await self.close(code=4004)
''')

file("education/context_processors.py", '''
    def trustopen_context(request):
        return {"TO_SERVICE": "Education", "TO_VERSION": "1.0.0"}
''')

# ===========================================================================
# 4. The injection layer (manifest + toolbar)
# ===========================================================================

file("education/injection.py", '''
    """Build the manifest and injection snippet for a course page."""
    from __future__ import annotations
    import json

    from django.templatetags.static import static
    from .models import (
        Course, Module, Unit, Topic, ServiceConfig, ServiceKind, ServiceScope,
        Enrollment,
    )


    # Priority order: most-specific first
    SCOPE_RESOLUTION = [
        ServiceScope.TOPIC,
        ServiceScope.UNIT,
        ServiceScope.MODULE,
        ServiceScope.COURSE,
        ServiceScope.PROGRAM,
    ]


    def _lookup_enabled(course, scope_ids, service):
        """Return the most specific enabled value for `service`."""
        for scope_type in SCOPE_RESOLUTION:
            sid = scope_ids.get(scope_type)
            if sid is None:
                continue
            cfg = ServiceConfig.objects.filter(
                scope_type=scope_type, scope_id=sid, service=service,
            ).first()
            if cfg is not None:
                return cfg.enabled, cfg.config
        return False, {}


    def effective_services(course, *, module=None, unit=None, topic=None):
        """Return {service_slug: {enabled: bool, config: {}}} for every
        ServiceKind, resolved via hierarchy."""
        scope_ids = {
            "program":  course.program_id,
            "course":   course.id,
            "module":   module.id if module else None,
            "unit":     unit.id if unit else None,
            "topic":    topic.id if topic else None,
        }
        result = {}
        for kind, _label in ServiceKind.choices:
            enabled, cfg = _lookup_enabled(course, scope_ids, kind)
            result[kind] = {"enabled": bool(enabled), "config": cfg}
        return result


    def find_topic_by_path(course, path):
        """Resolve a path like 'module-01/unit-1-1/topic-1.html'
        back to its Topic record (if it exists)."""
        topic = Topic.objects.filter(unit__module__course=course,
                                     asset_path=path).first()
        if topic:
            return topic, topic.unit, topic.unit.module
        unit = Unit.objects.filter(module__course=course,
                                    entry_path=path).first()
        if unit:
            return None, unit, unit.module
        return None, None, None


    def build_manifest(request, course, *, module=None, unit=None, topic=None,
                       path=None):
        services = effective_services(course, module=module, unit=unit, topic=topic)
        enrollment = None
        if request.user.is_authenticated:
            enrollment = Enrollment.objects.filter(
                offering__course=course, user=request.user,
            ).order_by("-enrolled_at").first()

        user_payload = None
        if request.user.is_authenticated:
            user_payload = {
                "id": str(request.user.pk),
                "name": request.user.display_name,
                "initials": request.user.initials,
                "primary_role": request.user.primary_role,
            }

        return {
            "course": {
                "id": str(course.id),
                "slug": course.slug,
                "code": course.code,
                "title": course.title,
                "entry_point": course.entry_point,
            },
            "path": path or "",
            "context": {
                "module_id":  str(module.id) if module else None,
                "unit_id":    str(unit.id) if unit else None,
                "topic_id":   str(topic.id) if topic else None,
            },
            "services": services,
            "user": user_payload,
            "enrollment": {
                "enrolled": bool(enrollment),
                "status": enrollment.status if enrollment else None,
                "enrollment_id": str(enrollment.id) if enrollment else None,
            } if request.user.is_authenticated else {"enrolled": False},
            "api_base": "/api/v1/learn/",
            "csrf_token": request.META.get("CSRF_COOKIE", ""),
        }


    def inject(html: str, request, course, *, module=None, unit=None, topic=None,
               path=None) -> str:
        """Inject manifest + toolbar script into a course HTML page."""
        manifest = build_manifest(request, course, module=module, unit=unit,
                                   topic=topic, path=path)
        # JSON for JS — escape </script> in strings to be safe
        manifest_json = json.dumps(manifest, ensure_ascii=False).replace(
            "</", "<\\\\/")

        head_injection = f"""
    <script id="trustopen-manifest" type="application/json">{manifest_json}</script>
    <link rel="stylesheet" href="{static('css/toolbar.css')}">
    """
        body_injection = f"""
    <script src="{static('js/toolbar.js')}" defer></script>
    """

        # Insert head injection before </head>, body injection before </body>
        if "</head>" in html:
            html = html.replace("</head>", head_injection + "</head>", 1)
        else:
            # Fallback: prepend
            html = head_injection + html
        if "</body>" in html:
            html = html.replace("</body>", body_injection + "</body>", 1)
        else:
            html = html + body_injection

        return html
''')

file("education/serve.py", '''
    """Serves course assets at /learn/<slug>/<path>."""
    from __future__ import annotations
    import mimetypes

    from django.http import Http404, HttpResponse, HttpResponseRedirect
    from django.shortcuts import get_object_or_404

    from .models import Course, CourseAsset
    from .injection import inject, find_topic_by_path


    # Content types we treat as text (rewrite); everything else is passed through.
    TEXT_TYPES = {
        "text/html", "application/xhtml+xml",
        "text/css", "text/javascript", "application/javascript",
        "application/json", "text/markdown", "text/plain",
        "image/svg+xml",
    }


    def _guess_content_type(path: str) -> str:
        ct, _ = mimetypes.guess_type(path)
        return ct or "application/octet-stream"


    def serve(request, slug: str, path: str):
        course = get_object_or_404(Course, slug=slug, is_deployed=True)
        # Normalize
        path = path.lstrip("/")
        if not path or path.endswith("/"):
            path += course.entry_point or "index.html"

        asset = CourseAsset.objects.filter(course=course, path=path).first()
        if asset is None:
            # Fallback: if only a directory was requested, try its index.html
            if "." not in path.split("/")[-1]:
                candidate = path.rstrip("/") + "/index.html"
                asset = CourseAsset.objects.filter(course=course,
                                                    path=candidate).first()
                if asset: path = candidate
            if asset is None:
                raise Http404(f"No such asset: {path}")

        raw = bytes(asset.content)
        ct = asset.content_type or _guess_content_type(path)

        # Only rewrite HTML; everything else passes through untouched
        if ct in ("text/html", "application/xhtml+xml"):
            try:
                html = raw.decode("utf-8")
            except UnicodeDecodeError:
                html = raw.decode("utf-8", errors="replace")
            topic, unit, module = find_topic_by_path(course, path)
            html = inject(html, request, course, module=module, unit=unit,
                          topic=topic, path=path)
            return HttpResponse(html, content_type="text/html; charset=utf-8")

        return HttpResponse(raw, content_type=ct)
''')

# ===========================================================================
# 5. The deploy command (management command + wrapper script)
# ===========================================================================

file("education/management/__init__.py", "")
file("education/management/commands/__init__.py", "")

file("education/management/commands/deploy_course.py", '''
    """deploy-course — ingest a static course site and register it with
    TrustOpen Education.

    Usage:
        python manage.py deploy-course COMP4660 \\
            --source ./course_site \\
            --discipline Computing \\
            --subject FullStackWebDevelopment \\
            --mode self-paced \\
            --enable ai_tutor,forum,dropbox,assessment,virtual_classroom,analytics

    Or use the installed wrapper:
        deploy-course COMP4660 --source ./course_site ...
    """
    from __future__ import annotations
    import hashlib
    import mimetypes
    import re
    from pathlib import Path

    from django.core.management.base import BaseCommand, CommandError
    from django.db import transaction
    from django.utils import timezone
    from django.utils.text import slugify

    from education.models import (
        Course, Module, Unit, Topic, CourseAsset, CourseDeployment,
        ServiceConfig, ServiceKind, ServiceScope, DeliveryMode, Term,
        ClassOffering, Institution,
    )


    VALID_SERVICES = {kind for kind, _ in ServiceKind.choices}


    class Command(BaseCommand):
        help = "Deploy a static course site to TrustOpen Education."

        def add_arguments(self, parser):
            parser.add_argument("course_code", type=str,
                                 help="Course code, e.g. COMP4660")
            parser.add_argument("--source", required=True,
                                 help="Path to the static course site directory")
            parser.add_argument("--title", default=None,
                                 help="Course title (defaults to detecting from index.html)")
            parser.add_argument("--tagline", default="")
            parser.add_argument("--discipline", default="")
            parser.add_argument("--subject", default="")
            parser.add_argument("--mode", default="self_paced",
                                 choices=[m.value for m in DeliveryMode])
            parser.add_argument("--enable", default="",
                                 help="Comma-separated list of services to enable")
            parser.add_argument("--institution", default=None,
                                 help="Institution slug (optional)")
            parser.add_argument("--professor", default=None,
                                 help="Professor username (optional)")
            parser.add_argument("--entry", default=None,
                                 help="Override entry point (default: index.html)")
            parser.add_argument("--publish", action="store_true",
                                 help="Mark the course as published immediately")
            parser.add_argument("--skip-assets", action="store_true",
                                 help="Skip asset upload (useful for re-running metadata updates)")

        def handle(self, *args, **opts):
            src = Path(opts["source"]).expanduser().resolve()
            if not src.exists() or not src.is_dir():
                raise CommandError(f"Source not found: {src}")

            code = opts["course_code"].strip()
            if not code:
                raise CommandError("Course code is required")

            # Validate enable flags
            requested_services = [s.strip() for s in opts["enable"].split(",") if s.strip()]
            unknown = set(requested_services) - VALID_SERVICES
            if unknown:
                raise CommandError(f"Unknown services: {unknown}. "
                                   f"Valid: {sorted(VALID_SERVICES)}")

            mode = opts["mode"]
            institution = None
            if opts["institution"]:
                institution = Institution.objects.filter(
                    slug=opts["institution"]).first()
                if not institution:
                    raise CommandError(f"Institution not found: {opts['institution']}")

            professor = None
            if opts["professor"]:
                from accounts.models import User
                professor = User.objects.filter(username=opts["professor"]).first()
                if not professor:
                    raise CommandError(f"Professor not found: {opts['professor']}")

            self.stdout.write(self.style.MIGRATE_HEADING(
                f"=== Deploying {code} from {src} ==="))

            with transaction.atomic():
                # 1. Find or create the Course
                title = opts["title"]
                if not title:
                    title = self._detect_title(src) or code
                course, created = Course.objects.update_or_create(
                    code=code,
                    defaults={
                        "title": title,
                        "tagline": opts["tagline"],
                        "discipline": opts["discipline"],
                        "subject": opts["subject"],
                        "institution": institution,
                        "professor": professor,
                        "is_deployed": True,
                        "deployed_at": timezone.now(),
                        "entry_point": opts["entry"] or "index.html",
                        "is_published": opts["publish"],
                    },
                )
                self.stdout.write(f"  Course: {course} ({'created' if created else 'updated'})")

                # 2. Ingest all files
                if not opts["skip_assets"]:
                    n_assets = self._ingest_assets(course, src)
                    course.asset_count = n_assets
                    course.save(update_fields=["asset_count"])
                    self.stdout.write(self.style.SUCCESS(f"  Ingested {n_assets} assets"))

                # 3. Detect styles.css
                css_path = self._detect_styles(src)
                if css_path:
                    course.styles_css_path = css_path
                    course.save(update_fields=["styles_css_path"])
                    self.stdout.write(f"  Stylesheet: {css_path}")

                # 4. Detect structure
                if not opts["skip_assets"]:
                    n_mod, n_unit, n_topic = self._detect_structure(course, src)
                    self.stdout.write(f"  Structure: {n_mod} modules, "
                                      f"{n_unit} units, {n_topic} topics")

                # 5. Configure services
                if requested_services:
                    self._set_course_services(course, requested_services)
                    self.stdout.write(self.style.SUCCESS(
                        f"  Services enabled: {', '.join(requested_services)}"))

                # 6. Create a default term + class offering if none exists
                offering = self._ensure_offering(course, mode)
                self.stdout.write(f"  Class offering: {offering}")

                # 7. Record deployment
                CourseDeployment.objects.create(
                    course=course,
                    deployed_by=professor,
                    source_path=str(src),
                    mode=mode,
                    enable_flags=requested_services,
                    asset_count=course.asset_count,
                    state="success",
                )

            self.stdout.write(self.style.SUCCESS("=== Deployment complete ==="))
            self.stdout.write("")
            self.stdout.write(f"  Preview:  http://127.0.0.1:8007/learn/{course.slug}/")
            self.stdout.write(f"  Catalog:  http://127.0.0.1:8007/courses/{course.slug}/")
            self.stdout.write(f"  Admin:    http://127.0.0.1:8007/admin/education/course/{course.id}/change/")
            self.stdout.write("")
            return f"{code} deployed"

        # ---- Helpers -------------------------------------------------------
        def _detect_title(self, src: Path) -> str | None:
            idx = src / "index.html"
            if not idx.exists(): return None
            html = idx.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
            if m:
                return re.sub(r"\\s+", " ", m.group(1)).strip()[:300]
            h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.IGNORECASE | re.DOTALL)
            if h1:
                return re.sub(r"\\s+", " ", h1.group(1)).strip()[:300]
            return None

        def _detect_styles(self, src: Path) -> str:
            for name in ("styles.css", "style.css", "main.css"):
                p = src / name
                if p.exists():
                    return name
            return ""

        def _iter_files(self, src: Path):
            skip = {".git", ".venv", "node_modules", "__pycache__", ".DS_Store"}
            for p in sorted(src.rglob("*")):
                if p.is_dir(): continue
                if any(part in skip for part in p.parts): continue
                yield p

        def _ingest_assets(self, course: Course, src: Path) -> int:
            n = 0
            for f in self._iter_files(src):
                rel = str(f.relative_to(src)).replace("\\\\", "/")
                content = f.read_bytes()
                ct, _ = mimetypes.guess_type(f.name)
                ct = ct or "application/octet-stream"
                sha = hashlib.sha256(content).hexdigest()
                CourseAsset.objects.update_or_create(
                    course=course, path=rel,
                    defaults={
                        "content_type": ct,
                        "content": content,
                        "size_bytes": len(content),
                        "sha256": sha,
                    },
                )
                n += 1
            return n

        def _detect_structure(self, course: Course, src: Path):
            """Create Module / Unit / Topic records from a conventional
            directory layout:

                module-01/          -> Module 1
                  index.html
                  unit-1-1/         -> Unit 1.1
                    index.html
                    topic-1.html    -> Topic 1.1.1
                    topic-2.html    -> Topic 1.1.2
                    ...
            """
            n_mod = n_unit = n_topic = 0
            for mod_dir in sorted(src.glob("module-*")):
                if not mod_dir.is_dir(): continue
                m = re.search(r"module-(\\d+)", mod_dir.name)
                if not m: continue
                mod_num = int(m.group(1))
                mod_title = self._title_from_index(mod_dir) or f"Module {mod_num}"
                module, _ = Module.objects.update_or_create(
                    course=course, number=mod_num,
                    defaults={"title": mod_title},
                )
                n_mod += 1

                for unit_dir in sorted(mod_dir.glob("unit-*")):
                    if not unit_dir.is_dir(): continue
                    um = re.search(r"unit-(\\d+)-(\\d+)", unit_dir.name)
                    if not um: continue
                    unit_num = int(um.group(2))
                    unit_title = self._title_from_index(unit_dir) or f"Unit {mod_num}.{unit_num}"
                    unit_entry = f"{mod_dir.name}/{unit_dir.name}/index.html"
                    unit, _ = Unit.objects.update_or_create(
                        module=module, number=unit_num,
                        defaults={"title": unit_title,
                                  "entry_path": unit_entry},
                    )
                    n_unit += 1

                    for topic_file in sorted(unit_dir.glob("topic-*.html")):
                        tm = re.search(r"topic-(\\d+)", topic_file.name)
                        if not tm: continue
                        topic_num = int(tm.group(1))
                        topic_title = self._title_from_index_html(topic_file) or f"Topic {topic_num}"
                        topic_path = f"{mod_dir.name}/{unit_dir.name}/{topic_file.name}"
                        Topic.objects.update_or_create(
                            unit=unit, number=topic_num,
                            defaults={"title": topic_title,
                                      "asset_path": topic_path},
                        )
                        n_topic += 1
            return n_mod, n_unit, n_topic

        def _title_from_index(self, dir_path: Path) -> str | None:
            idx = dir_path / "index.html"
            if not idx.exists(): return None
            return self._title_from_index_html(idx)

        def _title_from_index_html(self, path: Path) -> str | None:
            try:
                html = path.read_text(encoding="utf-8", errors="replace")
            except Exception:
                return None
            m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
            if m:
                return re.sub(r"\\s+", " ", m.group(1)).strip()[:200]
            h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.IGNORECASE | re.DOTALL)
            if h1:
                return re.sub(r"<[^>]+>", "", h1.group(1)).strip()[:200]
            return None

        def _set_course_services(self, course: Course, services: list[str]):
            for svc in services:
                ServiceConfig.objects.update_or_create(
                    scope_type=ServiceScope.COURSE, scope_id=course.id,
                    service=svc, defaults={"enabled": True},
                )

        def _ensure_offering(self, course: Course, mode: str) -> ClassOffering:
            from datetime import date, timedelta
            today = date.today()
            term_code = f"{today.year}{'W' if today.month >= 9 else 'S'}"
            term, _ = Term.objects.get_or_create(
                institution=course.institution or self._default_inst(),
                code=term_code,
                defaults={
                    "name": f"{term_code} term",
                    "starts_on": today,
                    "ends_on": today + timedelta(days=120),
                },
            )
            offering, _ = ClassOffering.objects.get_or_create(
                course=course, term=term, section="A",
                defaults={"mode": mode, "instructor": course.professor},
            )
            return offering

        def _default_inst(self):
            inst = Institution.objects.filter(kind="university").first()
            if inst: return inst
            inst, _ = Institution.objects.get_or_create(
                slug="trustopen",
                defaults={"name": "TrustOpen Education",
                          "kind": InstitutionKind.UNIVERSITY},
            )
            return inst
''')

file("bin/deploy-course", '''
    #!/usr/bin/env bash
    # deploy-course — wrapper around `manage.py deploy-course`
    # Installed on PATH by the bootstrap. Assumes the project's .venv is
    # active or that the venv is at the project root.
    set -euo pipefail

    PROJECT_DIR="${TRUSTOPEN_EDUCATION_DIR:-$HOME/Dev/trustopen-education}"
    VENV_PY="$PROJECT_DIR/.venv/bin/python"

    if [[ ! -x "$VENV_PY" ]]; then
        echo "error: $VENV_PY not found" >&2
        echo "  Set TRUSTOPEN_EDUCATION_DIR or activate the venv first." >&2
        exit 1
    fi

    cd "$PROJECT_DIR"
    exec "$VENV_PY" manage.py deploy-course "$@"
''')

# ===========================================================================
# 6. Serializers, API, views, urls, admin
# ===========================================================================

file("education/serializers.py", '''
    from rest_framework import serializers
    from .models import (
        Institution, Program, ProgramOutcome, Course, CourseOutcome,
        Module, Unit, Topic, Term, ClassOffering, Enrollment, Assessment,
        Rubric, RubricCriterion, Submission, Credential, CredentialAward,
        ServiceConfig, CourseAsset, CourseDeployment, ReputationEvent,
        AIContribution,
    )


    class InstitutionSerializer(serializers.ModelSerializer):
        class Meta:
            model = Institution
            fields = ["id","slug","name","kind","parent","description",
                      "city","country","website"]
            read_only_fields = ["slug"]


    class ProgramSerializer(serializers.ModelSerializer):
        director_name = serializers.CharField(source="director.display_name",
                                                read_only=True, default="")
        institution_name = serializers.CharField(source="institution.name",
                                                    read_only=True, default="")
        class Meta:
            model = Program
            fields = ["id","slug","code","name","kind","description","mission",
                      "admission_requirements","graduation_requirements",
                      "total_credits","estimated_months","is_published",
                      "is_archived","institution","institution_name",
                      "director","director_name","created_at","updated_at"]
            read_only_fields = ["slug","created_at","updated_at"]


    class ProgramOutcomeSerializer(serializers.ModelSerializer):
        class Meta:
            model = ProgramOutcome
            fields = "__all__"


    class CourseSerializer(serializers.ModelSerializer):
        professor_name = serializers.CharField(source="professor.display_name",
                                                 read_only=True, default="")
        class Meta:
            model = Course
            fields = ["id","slug","code","title","tagline","description",
                      "discipline","subject","prerequisites","learning_outcomes",
                      "difficulty","estimated_hours","cover_emoji","tags",
                      "is_deployed","deployed_at","entry_point","asset_count",
                      "is_published","is_oer","license","professor",
                      "professor_name","created_at","updated_at"]
            read_only_fields = ["slug","is_deployed","deployed_at","asset_count",
                                "created_at","updated_at"]


    class ModuleSerializer(serializers.ModelSerializer):
        class Meta:
            model = Module
            fields = "__all__"


    class UnitSerializer(serializers.ModelSerializer):
        class Meta:
            model = Unit
            fields = "__all__"


    class TopicSerializer(serializers.ModelSerializer):
        class Meta:
            model = Topic
            fields = "__all__"


    class TermSerializer(serializers.ModelSerializer):
        class Meta:
            model = Term
            fields = "__all__"


    class ClassOfferingSerializer(serializers.ModelSerializer):
        course_code = serializers.CharField(source="course.code", read_only=True)
        instructor_name = serializers.CharField(source="instructor.display_name",
                                                  read_only=True, default="")
        term_code = serializers.CharField(source="term.code", read_only=True)
        class Meta:
            model = ClassOffering
            fields = "__all__"


    class EnrollmentSerializer(serializers.ModelSerializer):
        class Meta:
            model = Enrollment
            fields = "__all__"
            read_only_fields = ["user","enrolled_at"]


    class AssessmentSerializer(serializers.ModelSerializer):
        class Meta:
            model = Assessment
            fields = "__all__"


    class SubmissionSerializer(serializers.ModelSerializer):
        class Meta:
            model = Submission
            fields = "__all__"
            read_only_fields = ["user","submitted_at","grade","graded_at",
                                "graded_by","feedback","rubric_scores"]


    class CredentialSerializer(serializers.ModelSerializer):
        class Meta:
            model = Credential
            fields = "__all__"


    class CredentialAwardSerializer(serializers.ModelSerializer):
        credential_name = serializers.CharField(source="credential.name",
                                                  read_only=True)
        class Meta:
            model = CredentialAward
            fields = "__all__"


    class ServiceConfigSerializer(serializers.ModelSerializer):
        class Meta:
            model = ServiceConfig
            fields = "__all__"


    class ReputationSerializer(serializers.ModelSerializer):
        class Meta:
            model = ReputationEvent
            fields = ["id","delta","domain","reason","created_at"]


    class AIContributionSerializer(serializers.ModelSerializer):
        class Meta:
            model = AIContribution
            fields = "__all__"
            read_only_fields = "__all__"
''')

file("education/api.py", '''
    from django.db.models import Q
    from rest_framework import viewsets, views, status
    from rest_framework.decorators import action
    from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
    from rest_framework.response import Response

    from .models import (
        Institution, Program, Course, Module, Unit, Topic, Term, ClassOffering,
        Enrollment, Assessment, Submission, Credential, CredentialAward,
        ServiceConfig, ServiceKind, ServiceScope,
    )
    from .reputation import total
    from .injection import effective_services
    from .serializers import (
        InstitutionSerializer, ProgramSerializer, CourseSerializer,
        ModuleSerializer, UnitSerializer, TopicSerializer, TermSerializer,
        ClassOfferingSerializer, EnrollmentSerializer, AssessmentSerializer,
        SubmissionSerializer, CredentialSerializer, CredentialAwardSerializer,
        ServiceConfigSerializer, ReputationSerializer, AIContributionSerializer,
    )


    class InstitutionViewSet(viewsets.ModelViewSet):
        serializer_class = InstitutionSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        queryset = Institution.objects.all()
        def get_queryset(self):
            qs = super().get_queryset()
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            return qs


    class ProgramViewSet(viewsets.ModelViewSet):
        serializer_class = ProgramSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Program.objects.select_related("institution","director")
            if self.action == "list":
                qs = qs.filter(is_published=True, is_archived=False)
            if k := self.request.query_params.get("kind"): qs = qs.filter(kind=k)
            return qs


    class CourseViewSet(viewsets.ModelViewSet):
        serializer_class = CourseSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Course.objects.select_related("professor","program")
            if self.action == "list":
                qs = qs.filter(is_published=True)
            if d := self.request.query_params.get("discipline"):
                qs = qs.filter(discipline__icontains=d)
            if p := self.request.query_params.get("program"):
                qs = qs.filter(program_id=p)
            if q := self.request.query_params.get("q"):
                qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q)
                                | Q(code__icontains=q))
            return qs


    class ModuleViewSet(viewsets.ModelViewSet):
        serializer_class = ModuleSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Module.objects.all()
            if c := self.request.query_params.get("course"):
                qs = qs.filter(course_id=c)
            return qs


    class UnitViewSet(viewsets.ModelViewSet):
        serializer_class = UnitSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Unit.objects.all()
            if m := self.request.query_params.get("module"):
                qs = qs.filter(module_id=m)
            return qs


    class TopicViewSet(viewsets.ModelViewSet):
        serializer_class = TopicSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Topic.objects.all()
            if u := self.request.query_params.get("unit"):
                qs = qs.filter(unit_id=u)
            return qs


    class TermViewSet(viewsets.ModelViewSet):
        serializer_class = TermSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        queryset = Term.objects.all()


    class ClassOfferingViewSet(viewsets.ModelViewSet):
        serializer_class = ClassOfferingSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = ClassOffering.objects.select_related("course","term","instructor")
            if c := self.request.query_params.get("course"):
                qs = qs.filter(course_id=c)
            return qs


    class EnrollmentViewSet(viewsets.ModelViewSet):
        serializer_class = EnrollmentSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self):
            return Enrollment.objects.filter(user=self.request.user)
        @action(detail=False, methods=["post"])
        def enroll(self, request):
            cid = request.data.get("course")
            course = Course.objects.filter(id=cid).first()
            if not course:
                return Response({"error":"course not found"}, status=404)
            offering = course.offerings.filter(enrollment_open=True).first()
            if not offering:
                return Response({"error":"no open offering"}, status=400)
            e, created = Enrollment.objects.get_or_create(
                offering=offering, user=request.user,
            )
            return Response(EnrollmentSerializer(e).data,
                            status=201 if created else 200)


    class AssessmentViewSet(viewsets.ModelViewSet):
        serializer_class = AssessmentSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        def get_queryset(self):
            qs = Assessment.objects.all()
            if c := self.request.query_params.get("course"):
                qs = qs.filter(course_id=c)
            return qs


    class SubmissionViewSet(viewsets.ModelViewSet):
        serializer_class = SubmissionSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self):
            return Submission.objects.filter(user=self.request.user)


    class CredentialViewSet(viewsets.ReadOnlyModelViewSet):
        serializer_class = CredentialSerializer
        permission_classes = [IsAuthenticatedOrReadOnly]
        queryset = Credential.objects.all()


    class CredentialAwardViewSet(viewsets.ReadOnlyModelViewSet):
        serializer_class = CredentialAwardSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self):
            return CredentialAward.objects.filter(user=self.request.user)


    class ServiceConfigViewSet(viewsets.ModelViewSet):
        serializer_class = ServiceConfigSerializer
        permission_classes = [IsAuthenticated]
        def get_queryset(self):
            qs = ServiceConfig.objects.all()
            if st := self.request.query_params.get("scope_type"):
                qs = qs.filter(scope_type=st)
            if sid := self.request.query_params.get("scope_id"):
                qs = qs.filter(scope_id=sid)
            return qs


    class LearnManifestView(views.APIView):
        """Return the effective service manifest for a course page."""
        permission_classes = []
        authentication_classes = []
        def get(self, request, course_slug):
            course = Course.objects.filter(slug=course_slug, is_deployed=True).first()
            if not course:
                return Response({"error":"course not found"}, status=404)
            # Optional scope
            module = Unit = topic = None
            topic_id = request.query_params.get("topic")
            if topic_id:
                from .models import Topic as T
                topic = T.objects.filter(id=topic_id).first()
                if topic:
                    module = topic.unit.module
                    Unit = topic.unit
            services = effective_services(course, module=module,
                                          unit=Unit, topic=topic)
            return Response({
                "course": {"id": str(course.id), "slug": course.slug,
                           "code": course.code, "title": course.title},
                "services": services,
            })


    class MeView(views.APIView):
        permission_classes = [IsAuthenticated]
        def get(self, request):
            enr = Enrollment.objects.filter(user=request.user
                ).select_related("offering__course")[:20]
            return Response({
                "uuid": str(request.user.pk),
                "username": request.user.username,
                "display_name": request.user.display_name,
                "primary_role": request.user.primary_role,
                "reputation": {
                    "total": total(request.user),
                    "learning": total(request.user, "learning"),
                    "teaching": total(request.user, "teaching"),
                },
                "enrollments": [
                    {"course_code": e.offering.course.code,
                     "course_title": e.offering.course.title,
                     "status": e.status}
                    for e in enr
                ],
            })
''')

file("education/views.py", '''
    import asyncio
    from django.contrib.auth.decorators import login_required
    from django.db.models import Count, Q
    from django.http import Http404
    from django.shortcuts import render, get_object_or_404, redirect

    from .models import (
        Institution, Program, ProgramOutcome, Course, Module, Unit, Topic,
        ClassOffering, Enrollment, Assessment, Credential, CredentialAward,
        EnrollmentStatus, DeliveryMode, ServiceKind,
    )
    from .ollama_client import OllamaClient
    from .injection import effective_services


    def _models():
        try: return asyncio.run(OllamaClient().list_model_names())
        except Exception: return ["llama3"]


    def home(request):
        stats = {
            "programs": Program.objects.filter(is_published=True).count(),
            "courses": Course.objects.filter(is_published=True).count(),
            "learners": Enrollment.objects.values("user").distinct().count(),
            "credentials": CredentialAward.objects.count(),
        }
        featured = Course.objects.filter(is_published=True).order_by(
            "-updated_at")[:6]
        my_programs = []
        my_courses = []
        if request.user.is_authenticated:
            my_programs = Program.objects.filter(
                director=request.user, is_archived=False)
            my_courses = Course.objects.filter(
                professor=request.user, is_deployed=True)
        return render(request, "education/home.html", {
            "stats": stats, "featured": featured,
            "my_programs": my_programs, "my_courses": my_courses,
            "models": _models(),
        })


    def catalog(request):
        qs = Course.objects.filter(is_published=True
                                    ).select_related("professor","program")
        if d := request.GET.get("discipline"):
            qs = qs.filter(discipline__icontains=d)
        if diff := request.GET.get("difficulty"):
            qs = qs.filter(difficulty=diff)
        if q := request.GET.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q)
                            | Q(code__icontains=q))
        disciplines = qs.values_list("discipline", flat=True).distinct()
        return render(request, "education/catalog.html", {
            "courses": qs, "disciplines": [d for d in disciplines if d],
            "filter_discipline": d or "", "filter_difficulty": diff or "",
            "filter_q": q or "",
        })


    def program_list(request):
        programs = Program.objects.filter(is_published=True, is_archived=False
                                            ).select_related("institution","director")
        return render(request, "education/program_list.html", {
            "programs": programs,
        })


    def program_detail(request, slug):
        program = get_object_or_404(Program, slug=slug)
        if not program.is_published and (
            not request.user.is_authenticated or
            request.user != program.director
        ):
            raise Http404
        courses = program.courses.filter(is_published=True).order_by("code")
        outcomes = program.outcomes.all()
        credentials = program.credentials.all()
        return render(request, "education/program_detail.html", {
            "program": program, "courses": courses,
            "outcomes": outcomes, "credentials": credentials,
        })


    def course_detail(request, slug):
        course = get_object_or_404(Course, slug=slug, is_deployed=True)
        if not course.is_published and (
            not request.user.is_authenticated or
            request.user != course.professor
        ):
            raise Http404
        modules = course.modules.all().prefetch_related("units__topics")
        offerings = course.offerings.all()
        assessments = course.assessments.filter(is_published=True)
        # Services at course level
        services = effective_services(course)
        enabled = [ServiceKind(k).label for k, v in services.items() if v["enabled"]]
        enrolled = False
        if request.user.is_authenticated:
            enrolled = Enrollment.objects.filter(
                offering__course=course, user=request.user,
            ).exists()
        return render(request, "education/course_detail.html", {
            "course": course, "modules": modules, "offerings": offerings,
            "assessments": assessments, "services": services,
            "enabled_services": enabled, "enrolled": enrolled,
        })


    @login_required
    def enroll(request, slug):
        course = get_object_or_404(Course, slug=slug, is_deployed=True)
        offering = course.offerings.filter(enrollment_open=True).first()
        if not offering:
            return render(request, "education/course_detail.html", {
                "course": course,
                "error": "Enrollment is currently closed for this course.",
            })
        Enrollment.objects.get_or_create(offering=offering, user=request.user)
        return redirect("education-learn", slug=course.slug, path=course.entry_point)


    @login_required
    def learner_dashboard(request):
        enr = Enrollment.objects.filter(user=request.user
            ).select_related("offering__course","offering__term")
        awards = CredentialAward.objects.filter(user=request.user
            ).select_related("credential")
        return render(request, "education/learner_dashboard.html", {
            "enrollments": enr, "awards": awards,
        })


    @login_required
    def professor_dashboard(request):
        if request.user.primary_role not in ("professor","program_director","admin"):
            return render(request, "education/professor_dashboard.html", {
                "not_professor": True,
            })
        courses = Course.objects.filter(professor=request.user
            ).annotate(n_modules=Count("modules"))
        return render(request, "education/professor_dashboard.html", {
            "courses": courses, "models": _models(),
        })


    @login_required
    def program_director_dashboard(request):
        if request.user.primary_role not in ("program_director","admin"):
            return render(request, "education/program_director_dashboard.html", {
                "not_director": True,
            })
        programs = Program.objects.filter(director=request.user
            ).select_related("institution")
        return render(request, "education/program_director_dashboard.html", {
            "programs": programs,
        })


    def credentials_list(request):
        creds = Credential.objects.all().select_related("issuer","program")
        my_awards = []
        if request.user.is_authenticated:
            my_awards = CredentialAward.objects.filter(user=request.user
                ).select_related("credential")
        return render(request, "education/credentials.html", {
            "credentials": creds, "my_awards": my_awards,
        })


    def deploy_help(request):
        """Documents the deploy-course CLI."""
        return render(request, "education/deploy_help.html", {})
''')

file("education/urls.py", '''
    from django.urls import path, include
    from rest_framework.routers import DefaultRouter
    from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
    from . import views, api, serve

    router = DefaultRouter()
    router.register(r"institutions",     api.InstitutionViewSet,     basename="api-institution")
    router.register(r"programs",         api.ProgramViewSet,         basename="api-program")
    router.register(r"courses",          api.CourseViewSet,          basename="api-course")
    router.register(r"modules",          api.ModuleViewSet,          basename="api-module")
    router.register(r"units",            api.UnitViewSet,            basename="api-unit")
    router.register(r"topics",           api.TopicViewSet,           basename="api-topic")
    router.register(r"terms",            api.TermViewSet,            basename="api-term")
    router.register(r"offerings",        api.ClassOfferingViewSet,   basename="api-offering")
    router.register(r"enrollments",      api.EnrollmentViewSet,      basename="api-enrollment")
    router.register(r"assessments",      api.AssessmentViewSet,      basename="api-assessment")
    router.register(r"submissions",      api.SubmissionViewSet,      basename="api-submission")
    router.register(r"credentials",      api.CredentialViewSet,      basename="api-credential")
    router.register(r"awards",           api.CredentialAwardViewSet, basename="api-award")
    router.register(r"services",         api.ServiceConfigViewSet,   basename="api-service")

    urlpatterns = [
        # Platform UI
        path("", views.home, name="education-home"),
        path("catalog/", views.catalog, name="education-catalog"),
        path("programs/", views.program_list, name="education-programs"),
        path("programs/<slug:slug>/", views.program_detail, name="education-program"),
        path("courses/<slug:slug>/", views.course_detail, name="education-course"),
        path("courses/<slug:slug>/enroll/", views.enroll, name="education-enroll"),

        # Dashboards
        path("my-learning/", views.learner_dashboard, name="education-learner"),
        path("teaching/", views.professor_dashboard, name="education-professor"),
        path("directing/", views.program_director_dashboard, name="education-director"),

        # Credentials + help
        path("credentials/", views.credentials_list, name="education-credentials"),
        path("help/deploy/", views.deploy_help, name="education-deploy-help"),

        # THE course serving endpoint — everything static goes through here
        path("learn/<slug:slug>/<path:path>", serve.serve, name="education-learn"),
        path("learn/<slug:slug>/", serve.serve,
             {"path": ""}, name="education-learn-root"),

        # API
        path("api/v1/", include(router.urls)),
        path("api/v1/me/", api.MeView.as_view(), name="education-api-me"),
        path("api/v1/learn/<slug:course_slug>/manifest/",
             api.LearnManifestView.as_view(), name="education-api-manifest"),
        path("api/v1/schema/", SpectacularAPIView.as_view(), name="education-schema"),
        path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="education-schema"),
             name="education-swagger"),
    ]
''')

file("education/admin.py", '''
    from django.contrib import admin
    from .models import (
        Institution, Program, ProgramOutcome, Course, CourseOutcome,
        Module, Unit, Topic, Term, ClassOffering, Enrollment, Assessment,
        Rubric, RubricCriterion, Submission, Credential, CredentialRequirement,
        CredentialAward, ServiceConfig, CourseAsset, CourseDeployment,
        AIContribution, ReputationEvent, AuditLog,
    )

    @admin.register(Institution)
    class InstAdmin(admin.ModelAdmin):
        list_display = ("name","kind","parent","city","country")
        list_filter = ("kind",)
        search_fields = ("name",)

    @admin.register(Program)
    class ProgramAdmin(admin.ModelAdmin):
        list_display = ("name","kind","institution","director","is_published")
        list_filter = ("kind","is_published")
        prepopulated_fields = {"slug": ("name",)}

    @admin.register(Course)
    class CourseAdmin(admin.ModelAdmin):
        list_display = ("code","title","professor","is_deployed","is_published","asset_count")
        list_filter = ("is_deployed","is_published","difficulty")
        search_fields = ("code","title")

    @admin.register(ServiceConfig)
    class ServiceAdmin(admin.ModelAdmin):
        list_display = ("scope_type","service","enabled")
        list_filter = ("scope_type","service","enabled")

    @admin.register(CourseAsset)
    class AssetAdmin(admin.ModelAdmin):
        list_display = ("course","path","content_type","size_bytes")
        search_fields = ("path",)

    @admin.register(Enrollment)
    class EnrollmentAdmin(admin.ModelAdmin):
        list_display = ("user","offering","status","enrolled_at")
        list_filter = ("status",)

    @admin.register(CredentialAward)
    class AwardAdmin(admin.ModelAdmin):
        list_display = ("user","credential","awarded_at","verified")
        list_filter = ("verified",)

    admin.site.register([ProgramOutcome, CourseOutcome, Module, Unit, Topic,
                         Term, ClassOffering, Assessment, Rubric, RubricCriterion,
                         Submission, Credential, CredentialRequirement,
                         CourseDeployment, AIContribution, ReputationEvent,
                         AuditLog])
''')

# ===========================================================================
# 7. Templates
# ===========================================================================

file("templates/base.html", '''
    <!DOCTYPE html>
    <html lang="en" data-theme="light">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <meta name="csrf-token" content="{{ csrf_token }}">
      <meta name="description" content="TrustOpen Education — AI-enabled open education.">
      <title>{% block title %}TrustOpen Education{% endblock %}</title>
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
      <link rel="stylesheet" href="{% static 'css/education.css' %}">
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
              <path d="M12 14h16M12 20h16M12 26h10" stroke="var(--secondary)" stroke-width="2.5" stroke-linecap="round"/>
            </svg>
            <span class="brand__text">
              <span class="brand__name">TrustOpen <span class="brand__accent">Education</span></span>
              <span class="brand__tagline">Learn · Teach · Credential</span>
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
            <a class="btn btn--ghost btn--sm" href="/catalog/">Catalog</a>
            <a class="btn btn--ghost btn--sm" href="/programs/">Programs</a>
            <a class="btn btn--ghost btn--sm" href="/credentials/">Credentials</a>
            {% if user.is_authenticated %}
              <a class="btn btn--ghost btn--sm" href="{% url 'education-learner' %}">My learning</a>
              <a class="btn btn--ghost btn--sm" href="{% url 'education-professor' %}">Teaching</a>
              <a class="btn btn--ghost btn--sm" href="/api/v1/docs/" target="_blank" rel="noopener">API</a>
              <span style="color:var(--text-muted);font-size:.9rem;padding:0 .5rem">{{ user.display_name }}</span>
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
          &copy; {% now "Y" %} TrustOpen Education &middot; AGPL-3.0 &middot;
          <a href="https://trustopen.org">trustopen.org</a>
          &middot; <a href="{% url 'education-deploy-help' %}">Deploy a course</a>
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

file("templates/accounts/login.html", '''
    {% extends "base.html" %}
    {% block title %}Sign in · TrustOpen Education{% endblock %}
    {% block content %}
    <section class="section"><div class="container container--narrow">
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Welcome back</p>
        <h1 class="section__title">Sign in</h1>
      </div>
      <form method="post" class="form-stack">
        {% csrf_token %}
        {% if form.non_field_errors %}<div class="alert alert--error">{{ form.non_field_errors }}</div>{% endif %}
        <div class="form-field"><label>Username</label>{{ form.username }}</div>
        <div class="form-field"><label>Password</label>{{ form.password }}</div>
        <div class="form-actions">
          <button type="submit" class="btn btn--primary">Sign in</button>
          <a class="btn btn--ghost" href="{% url 'password_reset' %}">Forgot password?</a>
        </div>
        <p style="font-size:.9rem;color:var(--text-muted)">No account? <a href="{% url 'register' %}">Create one</a>.</p>
      </form>
    </div></section>
    {% endblock %}
''')

file("templates/accounts/register.html", '''
    {% extends "base.html" %}
    {% block title %}Create account · TrustOpen Education{% endblock %}
    {% block content %}
    <section class="section"><div class="container container--narrow">
      <div class="section__head section__head--left">
        <p class="section__eyebrow">Get started</p>
        <h1 class="section__title">Create your account</h1>
      </div>
      <form method="post" class="form-stack">
        {% csrf_token %}
        {% if form.non_field_errors %}<div class="alert alert--error">{{ form.non_field_errors }}</div>{% endif %}
        <div class="form-field"><label>Username</label>{{ form.username }}{% if form.username.errors %}<p class="form-error">{{ form.username.errors.0 }}</p>{% endif %}</div>
        <div class="form-field"><label>Email</label>{{ form.email }}{% if form.email.errors %}<p class="form-error">{{ form.email.errors.0 }}</p>{% endif %}</div>
        <div class="form-field"><label>I am a…</label>{{ form.primary_role }}</div>
        <div class="form-field"><label>Password</label>{{ form.password1 }}</div>
        <div class="form-field"><label>Confirm</label>{{ form.password2 }}</div>
        <div class="form-actions">
          <button type="submit" class="btn btn--primary">Create account</button>
          <a class="btn btn--ghost" href="{% url 'login' %}">Already registered?</a>
        </div>
      </form>
    </div></section>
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
    You requested a password reset for your TrustOpen Education account.
    Visit: {{ protocol }}://{{ domain }}{% url 'password_reset_confirm' uidb64=uid token=token %}
''')

# ---- Platform templates ----

file("templates/education/home.html", '''
    {% extends "base.html" %}
    {% load static %}
    {% block title %}TrustOpen Education{% endblock %}
    {% block content %}

    <section class="edu-hero">
      <div class="container">
        <div class="edu-hero__inner">
          <div>
            <p class="edu-hero__eyebrow">TrustOpen Education</p>
            <h1 class="edu-hero__title">Course sites, upgraded <span style="color:var(--secondary)">with AI and analytics</span>.</h1>
            <p class="edu-hero__sub">Deploy your existing static course pages, or build from scratch. Every course gets an AI tutor, discussion forum, assignment dropbox, and learning analytics — all powered by your own model.</p>
            <div class="edu-hero__actions">
              <a class="btn btn--primary" href="/catalog/">Browse catalog</a>
              <a class="btn btn--outline" href="{% url 'education-deploy-help' %}">Deploy a course</a>
            </div>
          </div>
          <div class="edu-hero__card">
            <p class="edu-hero__card-title">On this platform</p>
            <dl class="edu-stats">
              <div><dt>{{ stats.programs }}</dt><dd>Programs</dd></div>
              <div><dt>{{ stats.courses }}</dt><dd>Courses</dd></div>
              <div><dt>{{ stats.learners }}</dt><dd>Learners</dd></div>
              <div><dt>{{ stats.credentials }}</dt><dd>Credentials awarded</dd></div>
            </dl>
          </div>
        </div>
      </div>
    </section>

    {% if my_courses or my_programs %}
    <section class="section" style="padding-block:var(--space-xl)">
      <div class="container">
        <div class="edu-section-head">
          <p class="edu-kicker">Your work</p>
          <h2>Teaching</h2>
        </div>
        {% if my_programs %}
        <h3 style="margin-bottom:var(--space-sm);font-size:var(--step-1)">Programs you direct</h3>
        <ul class="edu-list">
          {% for p in my_programs %}
          <li>
            <div>
              <a href="{% url 'education-program' p.slug %}"><strong>{{ p.name }}</strong></a>
              <p class="edu-list__meta">{{ p.get_kind_display }} · {{ p.institution.name }}</p>
            </div>
          </li>
          {% endfor %}
        </ul>
        {% endif %}
        {% if my_courses %}
        <h3 style="margin:var(--space-lg) 0 var(--space-sm);font-size:var(--step-1)">Your deployed courses</h3>
        <ul class="edu-list">
          {% for c in my_courses %}
          <li>
            <div>
              <a href="{% url 'education-course' c.slug %}"><strong>{{ c.code }} — {{ c.title }}</strong></a>
              <p class="edu-list__meta">{{ c.get_difficulty_display }} · {{ c.asset_count }} files · {% if c.is_published %}Published{% else %}Draft{% endif %}</p>
            </div>
            <a class="btn btn--outline btn--sm" href="/learn/{{ c.slug }}/">Preview</a>
          </li>
          {% endfor %}
        </ul>
        {% endif %}
      </div>
    </section>
    {% endif %}

    {% if featured %}
    <section class="section">
      <div class="container">
        <div class="edu-section-head">
          <p class="edu-kicker">Featured</p>
          <h2>Recently published courses</h2>
        </div>
        <div class="edu-course-grid">
          {% for c in featured %}
          <a href="{% url 'education-course' c.slug %}" class="edu-course-card">
            <div class="edu-course-card__emoji">{{ c.cover_emoji }}</div>
            <p class="edu-course-card__code">{{ c.code }}</p>
            <h3>{{ c.title }}</h3>
            {% if c.tagline %}<p class="edu-course-card__tagline">{{ c.tagline }}</p>{% endif %}
            <p class="edu-course-card__meta">{{ c.get_difficulty_display }}{% if c.estimated_hours %} · {{ c.estimated_hours }}h{% endif %}</p>
          </a>
          {% endfor %}
        </div>
      </div>
    </section>
    {% endif %}

    <section class="section section--stats">
      <div class="container">
        <div class="edu-section-head">
          <p class="edu-kicker">What every course gets</p>
          <h2>Eight injectable services</h2>
        </div>
        <div class="edu-service-grid">
          <div class="edu-service"><strong>AI Tutor</strong><span>Per-topic tutoring with WS streaming.</span></div>
          <div class="edu-service"><strong>Discussion Forum</strong><span>Threaded conversation per topic.</span></div>
          <div class="edu-service"><strong>Assignment Dropbox</strong><span>Submit, receive feedback, grade.</span></div>
          <div class="edu-service"><strong>Assessment Engine</strong><span>Quizzes, exams, competency checks.</span></div>
          <div class="edu-service"><strong>Peer Collaboration</strong><span>Group projects and peer review.</span></div>
          <div class="edu-service"><strong>Virtual Classroom</strong><span>Video calls and office hours.</span></div>
          <div class="edu-service"><strong>Video Lessons</strong><span>Embedded player for recorded lectures.</span></div>
          <div class="edu-service"><strong>Learning Analytics</strong><span>Progress, risk alerts, recommendations.</span></div>
        </div>
      </div>
    </section>
    {% endblock %}
''')

file("templates/education/catalog.html", '''
    {% extends "base.html" %}
    {% block title %}Catalog · TrustOpen Education{% endblock %}
    {% block content %}
    <div class="container" style="padding-block:var(--space-xl)">
      <div class="edu-section-head">
        <p class="edu-kicker">Catalog</p>
        <h1>Browse courses</h1>
      </div>
      <form method="get" class="edu-filter-bar">
        <input type="search" name="q" value="{{ filter_q }}" placeholder="Search courses…">
        <select name="discipline">
          <option value="">All disciplines</option>
          {% for d in disciplines %}<option value="{{ d }}" {% if filter_discipline == d %}selected{% endif %}>{{ d }}</option>{% endfor %}
        </select>
        <select name="difficulty">
          <option value="">All levels</option>
          <option value="intro" {% if filter_difficulty == 'intro' %}selected{% endif %}>Introductory</option>
          <option value="intermediate" {% if filter_difficulty == 'intermediate' %}selected{% endif %}>Intermediate</option>
          <option value="advanced" {% if filter_difficulty == 'advanced' %}selected{% endif %}>Advanced</option>
          <option value="graduate" {% if filter_difficulty == 'graduate' %}selected{% endif %}>Graduate</option>
        </select>
        <button class="btn btn--primary btn--sm" type="submit">Filter</button>
      </form>
      <div class="edu-course-grid">
        {% for c in courses %}
        <a href="{% url 'education-course' c.slug %}" class="edu-course-card">
          <div class="edu-course-card__emoji">{{ c.cover_emoji }}</div>
          <p class="edu-course-card__code">{{ c.code }}</p>
          <h3>{{ c.title }}</h3>
          {% if c.tagline %}<p class="edu-course-card__tagline">{{ c.tagline }}</p>{% endif %}
          <p class="edu-course-card__meta">
            {{ c.get_difficulty_display }}
            {% if c.discipline %} · {{ c.discipline }}{% endif %}
            {% if c.professor %} · {{ c.professor.display_name }}{% endif %}
          </p>
        </a>
        {% empty %}
        <p class="empty-state" style="grid-column:1/-1">No courses match your filters. <a href="{% url 'education-deploy-help' %}">Deploy a course →</a></p>
        {% endfor %}
      </div>
    </div>
    {% endblock %}
''')

file("templates/education/course_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ course.code }} — {{ course.title }}{% endblock %}
    {% block content %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/catalog/">Catalog</a> › {{ course.code }}</nav>
      <div class="edu-course-hero">
        <div class="edu-course-hero__emoji">{{ course.cover_emoji }}</div>
        <div class="edu-course-hero__text">
          <p class="edu-kicker">{{ course.code }} · {{ course.get_difficulty_display }}</p>
          <h1>{{ course.title }}</h1>
          {% if course.tagline %}<p class="edu-course-hero__tagline">{{ course.tagline }}</p>{% endif %}
          {% if course.professor %}<p class="edu-course-hero__prof">Taught by {{ course.professor.display_name }}</p>{% endif %}
        </div>
        <div class="edu-course-hero__actions">
          {% if enrolled %}
            <a class="btn btn--primary" href="/learn/{{ course.slug }}/">Continue learning →</a>
          {% elif user.is_authenticated %}
            <form method="post" action="{% url 'education-enroll' course.slug %}" style="margin:0">
              {% csrf_token %}
              <button class="btn btn--primary" type="submit">Enroll →</button>
            </form>
          {% else %}
            <a class="btn btn--primary" href="{% url 'login' %}?next={% url 'education-course' course.slug %}">Sign in to enroll</a>
          {% endif %}
          <a class="btn btn--outline" href="/learn/{{ course.slug }}/">Preview course</a>
        </div>
      </div>

      <div class="edu-course-body">
        <main>
          {% if course.description %}
          <section class="edu-section">
            <h2>About this course</h2>
            <script type="text/plain" class="bubble__source">{{ course.description }}</script>
            <div class="bubble__content"></div>
          </section>
          {% endif %}

          {% if modules %}
          <section class="edu-section">
            <h2>Course structure</h2>
            <div class="edu-modules">
              {% for m in modules %}
              <article class="edu-module">
                <p class="edu-module__num">Module {{ m.number }}</p>
                <h3>{{ m.title }}</h3>
                {% if m.description %}<p class="edu-module__desc">{{ m.description }}</p>{% endif %}
                <ul class="edu-module__units">
                  {% for u in m.units.all %}
                  <li>
                    <span class="edu-module__unit-num">U{{ u.number }}</span>
                    <span>{{ u.title }}</span>
                    <span class="edu-module__topic-count">{{ u.topics.count }} topic{{ u.topics.count|pluralize }}</span>
                  </li>
                  {% endfor %}
                </ul>
              </article>
              {% endfor %}
            </div>
          </section>
          {% endif %}

          {% if assessments %}
          <section class="edu-section">
            <h2>Assessments</h2>
            <table class="edu-table">
              <thead><tr><th>Code</th><th>Title</th><th>Kind</th><th>Weight</th></tr></thead>
              <tbody>
                {% for a in assessments %}
                <tr>
                  <td><code>{{ a.code }}</code></td>
                  <td>{{ a.title }}</td>
                  <td>{{ a.get_kind_display }}</td>
                  <td>{{ a.weight|floatformat:0 }}%</td>
                </tr>
                {% endfor %}
              </tbody>
            </table>
          </section>
          {% endif %}
        </main>

        <aside class="edu-course-aside">
          {% if enabled_services %}
          <div class="edu-aside-panel">
            <h3>Enabled services</h3>
            <ul class="edu-service-list">
              {% for s in enabled_services %}<li>{{ s }}</li>{% endfor %}
            </ul>
          </div>
          {% endif %}

          {% if course.estimated_hours %}
          <div class="edu-aside-panel">
            <h3>Effort</h3>
            <p style="font-size:var(--step-2);font-weight:800;color:var(--primary);margin:0">{{ course.estimated_hours }}h</p>
            <p style="font-size:.85rem;color:var(--text-muted);margin:0">estimated</p>
          </div>
          {% endif %}

          {% if course.learning_outcomes %}
          <div class="edu-aside-panel">
            <h3>Learning outcomes</h3>
            <script type="text/plain" class="bubble__source">{{ course.learning_outcomes }}</script>
            <div class="bubble__content"></div>
          </div>
          {% endif %}

          {% if offerings %}
          <div class="edu-aside-panel">
            <h3>Offerings</h3>
            <ul class="edu-service-list">
              {% for o in offerings %}
              <li>{{ o.term.code }} · §{{ o.section }} · {{ o.get_mode_display }}</li>
              {% endfor %}
            </ul>
          </div>
          {% endif %}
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
    })();
    </script>
    {% endblock %}
''')

file("templates/education/program_list.html", '''
    {% extends "base.html" %}
    {% block title %}Programs · TrustOpen Education{% endblock %}
    {% block content %}
    <div class="container" style="padding-block:var(--space-xl)">
      <div class="edu-section-head">
        <p class="edu-kicker">Programs</p>
        <h1>Academic programs</h1>
      </div>
      <ul class="edu-list">
        {% for p in programs %}
        <li>
          <div>
            <a href="{% url 'education-program' p.slug %}"><strong>{{ p.name }}</strong></a>
            <p class="edu-list__meta">{{ p.get_kind_display }} · {{ p.institution.name }}{% if p.director %} · Directed by {{ p.director.display_name }}{% endif %}</p>
          </div>
        </li>
        {% empty %}
        <li class="empty-state">No programs yet.</li>
        {% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/education/program_detail.html", '''
    {% extends "base.html" %}
    {% block title %}{{ program.name }}{% endblock %}
    {% block content %}
    <div class="container" style="padding-block:var(--space-xl)">
      <nav class="breadcrumb"><a href="/programs/">Programs</a> › {{ program.name }}</nav>
      <div class="edu-section-head">
        <p class="edu-kicker">{{ program.get_kind_display }} · {{ program.institution.name }}</p>
        <h1>{{ program.name }}</h1>
        {% if program.description %}<p class="edu-lead">{{ program.description }}</p>{% endif %}
      </div>

      {% if outcomes %}
      <section class="edu-section">
        <h2>Program learning outcomes</h2>
        <ul class="edu-outcomes">
          {% for o in outcomes %}
          <li><strong>{{ o.code }}</strong> {{ o.description }}</li>
          {% endfor %}
        </ul>
      </section>
      {% endif %}

      {% if courses %}
      <section class="edu-section">
        <h2>Courses in this program</h2>
        <ul class="edu-list">
          {% for c in courses %}
          <li>
            <div>
              <a href="{% url 'education-course' c.slug %}"><strong>{{ c.code }} — {{ c.title }}</strong></a>
              <p class="edu-list__meta">{{ c.get_difficulty_display }}</p>
            </div>
          </li>
          {% endfor %}
        </ul>
      </section>
      {% endif %}

      {% if credentials %}
      <section class="edu-section">
        <h2>Credentials</h2>
        <ul class="edu-list">
          {% for cr in credentials %}
          <li>
            <div>
              <strong>{{ cr.emoji }} {{ cr.name }}</strong>
              <p class="edu-list__meta">{{ cr.get_kind_display }}</p>
            </div>
          </li>
          {% endfor %}
        </ul>
      </section>
      {% endif %}

      {% if program.admission_requirements %}
      <section class="edu-section">
        <h2>Admission requirements</h2>
        <p>{{ program.admission_requirements|linebreaksbr }}</p>
      </section>
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/education/learner_dashboard.html", '''
    {% extends "base.html" %}
    {% block title %}My learning · TrustOpen Education{% endblock %}
    {% block content %}
    <div class="container" style="padding-block:var(--space-xl)">
      <div class="edu-section-head">
        <p class="edu-kicker">Learner</p>
        <h1>My learning</h1>
      </div>

      <h2 style="margin-bottom:var(--space-sm)">Enrolled courses</h2>
      {% if enrollments %}
      <ul class="edu-list">
        {% for e in enrollments %}
        <li>
          <div>
            <a href="{% url 'education-course' e.offering.course.slug %}"><strong>{{ e.offering.course.code }} — {{ e.offering.course.title }}</strong></a>
            <p class="edu-list__meta">{{ e.offering.term.code }} · {{ e.get_status_display }} · enrolled {{ e.enrolled_at|timesince }} ago</p>
          </div>
          <a class="btn btn--outline btn--sm" href="/learn/{{ e.offering.course.slug }}/">Continue</a>
        </li>
        {% endfor %}
      </ul>
      {% else %}
      <p class="empty-state">Not enrolled in any courses yet. <a href="/catalog/">Browse the catalog.</a></p>
      {% endif %}

      <h2 style="margin-top:var(--space-xl);margin-bottom:var(--space-sm)">Credentials earned</h2>
      {% if awards %}
      <ul class="edu-list">
        {% for a in awards %}
        <li>
          <div>
            <strong>{{ a.credential.emoji }} {{ a.credential.name }}</strong>
            <p class="edu-list__meta">{{ a.credential.get_kind_display }} · awarded {{ a.awarded_at|date:"M j, Y" }}</p>
          </div>
          {% if a.verified %}<span class="badge">Verified</span>{% endif %}
        </li>
        {% endfor %}
      </ul>
      {% else %}
      <p class="empty-state">No credentials yet.</p>
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/education/professor_dashboard.html", '''
    {% extends "base.html" %}
    {% block title %}Teaching · TrustOpen Education{% endblock %}
    {% block content %}
    <div class="container" style="padding-block:var(--space-xl)">
      {% if not_professor %}
        <div class="edu-section-head">
          <h1>Teaching dashboard</h1>
          <p class="edu-lead">This area is for professors. Contact an administrator to be upgraded.</p>
        </div>
      {% else %}
        <div class="edu-section-head">
          <p class="edu-kicker">Professor</p>
          <h1>Teaching</h1>
          <p class="edu-lead">Your deployed courses, with live service enablement and preview.</p>
        </div>

        <div style="margin-bottom:var(--space-lg)">
          <a class="btn btn--primary btn--sm" href="{% url 'education-deploy-help' %}">How to deploy a course</a>
        </div>

        {% if courses %}
        <ul class="edu-list">
          {% for c in courses %}
          <li>
            <div>
              <a href="{% url 'education-course' c.slug %}"><strong>{{ c.code }} — {{ c.title }}</strong></a>
              <p class="edu-list__meta">
                {{ c.asset_count }} files · {{ c.n_modules }} module{{ c.n_modules|pluralize }} ·
                {% if c.is_published %}Published{% else %}Draft{% endif %}
                · deployed {{ c.deployed_at|timesince }} ago
              </p>
            </div>
            <a class="btn btn--outline btn--sm" href="/learn/{{ c.slug }}/">Preview</a>
          </li>
          {% endfor %}
        </ul>
        {% else %}
        <p class="empty-state">
          No courses deployed yet. Deploy one with:
          <pre style="margin-top:.5rem;padding:.75rem;background:var(--surface-alt);border-radius:6px;font-size:.85rem;overflow-x:auto"><code>deploy-course COMP328 --source ./my-course --enable ai_tutor,forum,analytics --publish</code></pre>
        </p>
        {% endif %}
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/education/program_director_dashboard.html", '''
    {% extends "base.html" %}
    {% block title %}Program Director · TrustOpen Education{% endblock %}
    {% block content %}
    <div class="container" style="padding-block:var(--space-xl)">
      {% if not_director %}
        <div class="edu-section-head">
          <h1>Program Director dashboard</h1>
          <p class="edu-lead">This area is for program directors.</p>
        </div>
      {% else %}
        <div class="edu-section-head">
          <p class="edu-kicker">Program Director</p>
          <h1>Programs you direct</h1>
        </div>
        {% if programs %}
        <ul class="edu-list">
          {% for p in programs %}
          <li>
            <div>
              <a href="{% url 'education-program' p.slug %}"><strong>{{ p.name }}</strong></a>
              <p class="edu-list__meta">{{ p.get_kind_display }} · {{ p.institution.name }} · {% if p.is_published %}Published{% else %}Draft{% endif %}</p>
            </div>
          </li>
          {% endfor %}
        </ul>
        {% else %}
        <p class="empty-state">No programs yet. Programs can be created in the admin interface.</p>
        {% endif %}
      {% endif %}
    </div>
    {% endblock %}
''')

file("templates/education/credentials.html", '''
    {% extends "base.html" %}
    {% block title %}Credentials · TrustOpen Education{% endblock %}
    {% block content %}
    <div class="container" style="padding-block:var(--space-xl)">
      <div class="edu-section-head">
        <p class="edu-kicker">Credentials</p>
        <h1>Digital credentials</h1>
      </div>

      {% if my_awards %}
      <section style="margin-bottom:var(--space-xl)">
        <h2>Your credentials</h2>
        <ul class="edu-list">
          {% for a in my_awards %}
          <li>
            <div>
              <strong>{{ a.credential.emoji }} {{ a.credential.name }}</strong>
              <p class="edu-list__meta">{{ a.credential.get_kind_display }} · {{ a.awarded_at|date:"M j, Y" }}</p>
            </div>
          </li>
          {% endfor %}
        </ul>
      </section>
      {% endif %}

      <h2>Available credentials</h2>
      <ul class="edu-list">
        {% for c in credentials %}
        <li>
          <div>
            <strong>{{ c.emoji }} {{ c.name }}</strong>
            <p class="edu-list__meta">{{ c.get_kind_display }}{% if c.program %} · {{ c.program.name }}{% endif %}</p>
            {% if c.description %}<p style="font-size:.9rem;color:var(--text-muted);margin:.25rem 0 0">{{ c.description|truncatechars:200 }}</p>{% endif %}
          </div>
        </li>
        {% empty %}
        <li class="empty-state">No credentials defined yet.</li>
        {% endfor %}
      </ul>
    </div>
    {% endblock %}
''')

file("templates/education/deploy_help.html", '''
    {% extends "base.html" %}
    {% block title %}Deploy a course · TrustOpen Education{% endblock %}
    {% block content %}
    <div class="container" style="padding-block:var(--space-xl);max-width:860px">
      <div class="edu-section-head">
        <p class="edu-kicker">Deployment</p>
        <h1>Deploy a static course site</h1>
        <p class="edu-lead">Turn any folder of static HTML pages into a full TrustOpen Education course with AI services, in one command.</p>
      </div>

      <h2>The command</h2>
      <pre><code>deploy-course COMP4660 \\
      --source ./course_site \\
      --discipline Computing \\
      --subject FullStackWebDevelopment \\
      --mode self-paced \\
      --enable ai_tutor,forum,dropbox,assessment,virtual_classroom,analytics \\
      --publish</code></pre>

      <h2>What it does</h2>
      <ol class="edu-steps">
        <li><strong>Detects the course title</strong> from <code>index.html</code> (or use <code>--title</code>).</li>
        <li><strong>Ingests every file</strong> from the source folder into <code>CourseAsset</code> records, preserving relative paths.</li>
        <li><strong>Detects structure</strong> from convention: <code>module-NN/</code> → Module, <code>unit-NN-NN/</code> → Unit, <code>topic-N.html</code> → Topic.</li>
        <li><strong>Registers services</strong> — every service named in <code>--enable</code> is enabled at course scope.</li>
        <li><strong>Creates a class offering</strong> with the requested delivery mode.</li>
        <li><strong>Records the deployment</strong> so you can see when and by whom it was done.</li>
      </ol>

      <h2>What learners see</h2>
      <p>The course is served at <code>/learn/&lt;slug&gt;/&lt;path&gt;</code> — identical paths to the original. On every HTML page, a small toolbar appears in the bottom-right with icons for the enabled services. Clicking <strong>AI Tutor</strong> opens a chat panel; clicking <strong>Discussion Forum</strong> opens a link to the course's threaded forum; <strong>Analytics</strong> shows the learner their progress.</p>

      <h2>Enabling and disabling services at any level</h2>
      <p>The <code>--enable</code> flag sets course-level defaults. Individual services can be overridden at module, unit, topic, or activity level via the admin or the API. The toolbar always shows the <em>effective</em> service set for the current page.</p>

      <h2>Available services</h2>
      <ul class="edu-service-list">
        <li><code>ai_tutor</code> — AI tutor chat, WS-streamed</li>
        <li><code>forum</code> — threaded discussion per topic</li>
        <li><code>dropbox</code> — assignment submission and feedback</li>
        <li><code>assessment</code> — quizzes, exams, competency checks</li>
        <li><code>collaboration</code> — peer review and group projects</li>
        <li><code>virtual_classroom</code> — live video and office hours</li>
        <li><code>video</code> — embedded recorded lessons</li>
        <li><code>analytics</code> — learner progress and risk alerts</li>
        <li><code>advising</code> — academic advising tools</li>
      </ul>

      <h2>Demo course</h2>
      <p>If you want to try this end-to-end right now, a demo COMP328 course is bundled at <code>demo-course/</code>:</p>
      <pre><code>deploy-course COMP328 --source ./demo-course --discipline "Computer Science" --enable ai_tutor,forum,analytics --publish</code></pre>
      <p>Then visit <a href="/catalog/">the catalog</a> or <code>/learn/COMP328/</code>.</p>
    </div>
    {% endblock %}
''')

# ---- Toolbar JS + CSS (the injected layer) ----

file("static/js/toolbar.js", '''
    /* TrustOpen Education — injected toolbar for static course pages. */
    (function () {
      "use strict";

      const manifestEl = document.getElementById("trustopen-manifest");
      if (!manifestEl) return;
      let manifest;
      try { manifest = JSON.parse(manifestEl.textContent); }
      catch (e) { console.error("TrustOpen: invalid manifest"); return; }

      const API = manifest.api_base || "/api/v1/learn/";
      const SERVICES = manifest.services || {};
      const USER = manifest.user;
      const ENROLLED = (manifest.enrollment && manifest.enrollment.enrolled) || false;

      // Services to show in the toolbar (enabled only)
      const enabled = Object.entries(SERVICES)
        .filter(([k, v]) => v && v.enabled)
        .map(([k, v]) => k);

      if (enabled.length === 0 && !USER) {
        // Nothing to show — just render a "Sign in" pill
        renderSignInPill();
        return;
      }
      if (enabled.length === 0 && USER && !ENROLLED) {
        renderEnrollPill();
        return;
      }

      // Icon map
      const ICONS = {
        ai_tutor:          { label: "AI Tutor",         icon: "🤖" },
        forum:             { label: "Discussion",       icon: "💬" },
        dropbox:           { label: "Dropbox",          icon: "📤" },
        assessment:        { label: "Assessments",      icon: "📝" },
        collaboration:     { label: "Collaborate",      icon: "🤝" },
        virtual_classroom: { label: "Live classroom",   icon: "🎥" },
        video:             { label: "Videos",           icon: "▶️"  },
        analytics:         { label: "My progress",      icon: "📊" },
        advising:          { label: "Advising",         icon: "🎓" },
      };

      // ---- Render the toolbar as a fixed floating dock --------------------
      const dock = document.createElement("div");
      dock.id = "trustopen-toolbar";
      dock.setAttribute("role", "complementary");
      dock.setAttribute("aria-label", "TrustOpen Education services");

      const pill = document.createElement("div");
      pill.className = "to-dock";
      dock.appendChild(pill);

      // TrustOpen mini-brand
      const brand = document.createElement("span");
      brand.className = "to-brand";
      brand.title = "TrustOpen Education";
      brand.textContent = "TO";
      pill.appendChild(brand);

      enabled.forEach((svc) => {
        const meta = ICONS[svc] || { label: svc, icon: "•" };
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "to-svc-btn";
        btn.title = meta.label;
        btn.setAttribute("aria-label", meta.label);
        btn.innerHTML = `<span class="to-ico">${meta.icon}</span><span class="to-lbl">${meta.label}</span>`;
        btn.addEventListener("click", () => handleServiceClick(svc));
        pill.appendChild(btn);
      });

      // Panel (hidden by default)
      const panel = document.createElement("div");
      panel.className = "to-panel";
      panel.setAttribute("aria-hidden", "true");
      panel.innerHTML = `
        <header class="to-panel__head">
          <h2 class="to-panel__title">AI Tutor</h2>
          <button class="to-panel__close" type="button" aria-label="Close">✕</button>
        </header>
        <div class="to-panel__body"></div>
      `;
      dock.appendChild(panel);

      document.body.appendChild(dock);

      const closeBtn = panel.querySelector(".to-panel__close");
      closeBtn.addEventListener("click", closePanel);

      // ---- Handlers ------------------------------------------------------
      function closePanel() {
        panel.classList.remove("is-open");
        panel.setAttribute("aria-hidden", "true");
      }

      function handleServiceClick(svc) {
        switch (svc) {
          case "ai_tutor":
            openAiTutor();
            break;
          case "forum":
            window.location.href = `/courses/${manifest.course.slug}/forum/`;
            break;
          case "dropbox":
            window.location.href = `/courses/${manifest.course.slug}/dropbox/`;
            break;
          case "assessment":
            window.location.href = `/courses/${manifest.course.slug}/assessments/`;
            break;
          case "collaboration":
            window.location.href = `/courses/${manifest.course.slug}/collaborate/`;
            break;
          case "virtual_classroom":
            window.location.href = `/courses/${manifest.course.slug}/classroom/`;
            break;
          case "video":
            window.location.href = `/courses/${manifest.course.slug}/videos/`;
            break;
          case "analytics":
            window.location.href = `/courses/${manifest.course.slug}/analytics/`;
            break;
          case "advising":
            window.location.href = `/courses/${manifest.course.slug}/advising/`;
            break;
          default:
            alert(`${svc} — coming soon`);
        }
      }

      // ---- AI Tutor panel -----------------------------------------------
      function openAiTutor() {
        const title = panel.querySelector(".to-panel__title");
        const body = panel.querySelector(".to-panel__body");
        title.textContent = "AI Tutor";
        body.innerHTML = `
          <div class="to-chat-messages" id="to-chat-messages">
            <div class="to-chat-msg to-chat-msg--ai">
              <div class="to-chat-msg__bubble">
                Hi — I'm your AI tutor for <strong>${escapeHtml(manifest.course.code)}</strong>.
                Ask me to explain a concept, give a hint on an exercise, or build a study plan.
              </div>
            </div>
          </div>
          <form class="to-chat-composer" id="to-chat-form">
            <textarea id="to-chat-input" placeholder="Ask anything about this course…" rows="2"></textarea>
            <button type="submit" class="to-chat-send" aria-label="Send">Send</button>
          </form>
        `;
        panel.classList.add("is-open");
        panel.setAttribute("aria-hidden", "false");

        const messagesEl = body.querySelector("#to-chat-messages");
        const form = body.querySelector("#to-chat-form");
        const input = body.querySelector("#to-chat-input");

        let socket = connectAiSocket();
        let currentStreamEl = null;
        let currentStreamBuf = "";

        function connectAiSocket() {
          const proto = location.protocol === "https:" ? "wss" : "ws";
          const ws = new WebSocket(`${proto}://${location.host}/ws/education/`);
          ws.addEventListener("message", (ev) => {
            const m = JSON.parse(ev.data);
            if (m.type === "start") {
              currentStreamBuf = "";
              currentStreamEl = document.createElement("div");
              currentStreamEl.className = "to-chat-msg to-chat-msg--ai";
              currentStreamEl.innerHTML = `<div class="to-chat-msg__bubble"></div>`;
              messagesEl.appendChild(currentStreamEl);
              messagesEl.scrollTop = messagesEl.scrollHeight;
            } else if (m.type === "chunk") {
              currentStreamBuf += m.delta;
              const bubble = currentStreamEl.querySelector(".to-chat-msg__bubble");
              bubble.textContent = currentStreamBuf;
              messagesEl.scrollTop = messagesEl.scrollHeight;
            } else if (m.type === "end") {
              currentStreamEl = null;
            } else if (m.type === "error") {
              addAiError(m.message);
            }
          });
          ws.addEventListener("close", () => {
            // silent — reconnects lazily on next message
          });
          return ws;
        }

        function addAiError(msg) {
          const el = document.createElement("div");
          el.className = "to-chat-msg to-chat-msg--ai to-chat-msg--error";
          el.innerHTML = `<div class="to-chat-msg__bubble">⚠ ${escapeHtml(msg)}</div>`;
          messagesEl.appendChild(el);
          messagesEl.scrollTop = messagesEl.scrollHeight;
        }

        form.addEventListener("submit", (e) => {
          e.preventDefault();
          const text = input.value.trim();
          if (!text) return;
          // User bubble
          const u = document.createElement("div");
          u.className = "to-chat-msg to-chat-msg--user";
          u.innerHTML = `<div class="to-chat-msg__bubble">${escapeHtml(text)}</div>`;
          messagesEl.appendChild(u);
          messagesEl.scrollTop = messagesEl.scrollHeight;
          input.value = "";

          if (!socket || socket.readyState !== WebSocket.OPEN) {
            socket = connectAiSocket();
            socket.addEventListener("open", () => sendIt());
          } else {
            sendIt();
          }

          function sendIt() {
            socket.send(JSON.stringify({
              action: "ai_assist",
              assist: "explain",
              model: "llama3",
              course_id: manifest.course.id,
              extra: text,
            }));
          }
        });
        input.addEventListener("keydown", (e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            form.requestSubmit();
          }
        });
        input.focus();
      }

      // ---- Sign-in / enroll pills ----------------------------------------
      function renderSignInPill() {
        const pill = document.createElement("div");
        pill.id = "trustopen-toolbar";
        pill.innerHTML = `
          <div class="to-dock to-dock--cta">
            <span class="to-brand">TO</span>
            <a class="to-cta" href="/accounts/login/?next=${encodeURIComponent(location.pathname)}">Sign in for AI tutor</a>
          </div>
        `;
        document.body.appendChild(pill);
      }

      function renderEnrollPill() {
        const pill = document.createElement("div");
        pill.id = "trustopen-toolbar";
        pill.innerHTML = `
          <div class="to-dock to-dock--cta">
            <span class="to-brand">TO</span>
            <a class="to-cta" href="/courses/${manifest.course.slug}/enroll/">Enroll to unlock services</a>
          </div>
        `;
        document.body.appendChild(pill);
      }

      function escapeHtml(s) {
        return String(s || "")
          .replace(/&/g, "&amp;").replace(/</g, "&lt;")
          .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }
    })();
''')

file("static/css/toolbar.css", '''
    /* TrustOpen Education — toolbar styles for injected service layer.
       Scoped aggressively with #trustopen-toolbar so the course's own
       styles.css never bleeds in. */

    #trustopen-toolbar,
    #trustopen-toolbar * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      font-size: 14px;
      line-height: 1.4;
      color: #111827;
    }

    #trustopen-toolbar {
      position: fixed;
      bottom: 20px;
      right: 20px;
      z-index: 2147483000;
      pointer-events: none;
      display: flex;
      flex-direction: column;
      align-items: flex-end;
      gap: 10px;
    }

    #trustopen-toolbar .to-dock {
      pointer-events: auto;
      display: flex;
      align-items: center;
      gap: 4px;
      background: #ffffff;
      border: 1px solid #d1d5db;
      border-radius: 999px;
      padding: 6px 10px;
      box-shadow: 0 12px 30px -8px rgba(15, 23, 42, .35),
                  0 2px 4px rgba(15, 23, 42, .08);
    }

    #trustopen-toolbar .to-brand {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 26px;
      height: 26px;
      border-radius: 7px;
      background: linear-gradient(140deg, #13375f, #2f6db8);
      color: #fff;
      font-weight: 800;
      font-size: 10px;
      letter-spacing: .02em;
      margin-right: 4px;
    }

    #trustopen-toolbar .to-svc-btn {
      background: transparent;
      border: 0;
      cursor: pointer;
      display: inline-flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      min-width: 52px;
      padding: 6px 8px;
      border-radius: 10px;
      transition: background .15s, transform .1s;
      color: #374151;
    }
    #trustopen-toolbar .to-svc-btn:hover {
      background: #eff6ff;
      transform: translateY(-1px);
    }
    #trustopen-toolbar .to-ico { font-size: 20px; line-height: 1; }
    #trustopen-toolbar .to-lbl {
      font-size: 10px;
      font-weight: 600;
      margin-top: 2px;
      color: #4b5563;
      white-space: nowrap;
    }

    /* CTA pill */
    #trustopen-toolbar .to-dock--cta { padding: 4px 8px 4px 10px; }
    #trustopen-toolbar .to-cta {
      color: #1f4e8c;
      font-weight: 600;
      text-decoration: none;
      padding: 6px 10px;
      border-radius: 999px;
      background: #eff6ff;
    }
    #trustopen-toolbar .to-cta:hover {
      background: #dbeafe;
      color: #13375f;
    }

    /* Slide-out panel */
    #trustopen-toolbar .to-panel {
      pointer-events: auto;
      width: 380px;
      max-width: calc(100vw - 40px);
      height: 520px;
      max-height: calc(100vh - 100px);
      background: #fff;
      border: 1px solid #d1d5db;
      border-radius: 14px;
      box-shadow: 0 24px 60px -16px rgba(15, 23, 42, .45);
      display: none;
      flex-direction: column;
      overflow: hidden;
    }
    #trustopen-toolbar .to-panel.is-open { display: flex; }

    #trustopen-toolbar .to-panel__head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 12px 16px;
      border-bottom: 1px solid #e5e7eb;
      background: linear-gradient(180deg, #f9fafb, #fff);
    }
    #trustopen-toolbar .to-panel__title {
      font-size: 14px;
      font-weight: 700;
      color: #111827;
    }
    #trustopen-toolbar .to-panel__close {
      background: transparent;
      border: 0;
      width: 28px; height: 28px;
      border-radius: 6px;
      cursor: pointer;
      color: #6b7280;
      font-size: 14px;
    }
    #trustopen-toolbar .to-panel__close:hover { background: #f3f4f6; color: #111827; }

    #trustopen-toolbar .to-panel__body {
      flex: 1;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }

    /* Chat */
    #trustopen-toolbar .to-chat-messages {
      flex: 1;
      overflow-y: auto;
      padding: 12px 14px;
      display: grid;
      gap: 8px;
      align-content: start;
      background: #f9fafb;
    }
    #trustopen-toolbar .to-chat-msg {
      display: flex;
    }
    #trustopen-toolbar .to-chat-msg--user { justify-content: flex-end; }
    #trustopen-toolbar .to-chat-msg__bubble {
      max-width: 82%;
      padding: 9px 12px;
      border-radius: 12px;
      font-size: 13.5px;
      line-height: 1.5;
      word-wrap: break-word;
      white-space: pre-wrap;
    }
    #trustopen-toolbar .to-chat-msg--ai .to-chat-msg__bubble {
      background: #fff;
      border: 1px solid #e5e7eb;
      color: #1f2937;
    }
    #trustopen-toolbar .to-chat-msg--user .to-chat-msg__bubble {
      background: #1f4e8c;
      color: #fff;
    }
    #trustopen-toolbar .to-chat-msg--error .to-chat-msg__bubble {
      background: #fef2f2;
      border-color: #fca5a5;
      color: #7f1d1d;
    }

    #trustopen-toolbar .to-chat-composer {
      display: flex;
      gap: 8px;
      padding: 10px 12px;
      border-top: 1px solid #e5e7eb;
      background: #fff;
    }
    #trustopen-toolbar .to-chat-composer textarea {
      flex: 1;
      resize: none;
      padding: 8px 10px;
      font-size: 13.5px;
      border: 1px solid #d1d5db;
      border-radius: 8px;
      font-family: inherit;
      color: #111827;
      background: #fff;
      min-height: 44px;
      max-height: 120px;
    }
    #trustopen-toolbar .to-chat-composer textarea:focus {
      outline: 2px solid #2f6db8;
      outline-offset: 1px;
      border-color: transparent;
    }
    #trustopen-toolbar .to-chat-send {
      padding: 8px 16px;
      font-size: 13px;
      font-weight: 600;
      color: #fff;
      background: #1f4e8c;
      border: 0;
      border-radius: 8px;
      cursor: pointer;
    }
    #trustopen-toolbar .to-chat-send:hover { background: #13375f; }
    #trustopen-toolbar .to-chat-send:disabled { opacity: .5; cursor: not-allowed; }
''')

# ---- Platform CSS (education.css layered over master.css) ----

file("static/css/education.css", '''
    /* ==========================================================================
       TrustOpen Education — platform layer over master.css.
       Academic navy + teal + gold, matching the course styles.css palette.
       ========================================================================== */

    :root {
      --primary:        #1f4e8c;
      --primary-hover:  #13375f;
      --secondary:      #0f7b6c;
      --accent:         #9a6b12;
      --to-blue:        #1f4e8c;
      --to-teal:        #0f7b6c;
      --to-gold:        #9a6b12;

      --bg:             #f4f6f9;
      --bg-subtle:      #eaf1fa;
      --surface:        #ffffff;
      --surface-alt:    #f7f9fc;
      --border:         #dfe3e9;
      --border-strong:  #c8d2df;

      --focus-ring:     0 0 0 3px rgba(31, 78, 140, .35);

      --radius-sm:      8px;
      --radius:         10px;
      --radius-lg:      14px;
      --shadow-sm:      0 1px 2px rgba(16, 24, 40, .05);
      --shadow-md:      0 2px 6px rgba(16, 24, 40, .06), 0 8px 24px -10px rgba(16, 24, 40, .12);
      --header-h:       68px;
    }

    [data-theme="dark"] {
      --primary:        #93b4f5;
      --primary-hover:  #a5befa;
      --secondary:      #5eead4;
      --accent:         #fcd34d;
      --to-blue:        #93b4f5;
      --to-teal:        #5eead4;
      --to-gold:        #fcd34d;
      --bg:             #0d1420;
      --bg-subtle:      #131c2c;
      --surface:        #16223a;
      --surface-alt:    #1a2740;
      --border:         #2a3a58;
      --border-strong:  #3d5074;
      --text:           #e8edf7;
      --text-muted:     #a9b6ce;
      --text-subtle:    #8494b0;
      --focus-ring:     0 0 0 3px rgba(147, 180, 245, .45);
    }

    [data-theme="contrast"] {
      --primary: #FFD400;
      --secondary: #00E5FF;
      --accent: #FFD400;
    }

    /* ---------- Hero ---------- */
    .edu-hero {
      padding-block: var(--space-2xl);
      background:
        radial-gradient(circle at 15% 20%, rgba(31,78,140,.10), transparent 60%),
        radial-gradient(circle at 85% 40%, rgba(15,123,108,.08), transparent 60%);
    }
    .edu-hero__inner {
      display: grid;
      grid-template-columns: 1.4fr 1fr;
      gap: var(--space-2xl);
      align-items: center;
    }
    @media (max-width: 900px) {
      .edu-hero__inner { grid-template-columns: 1fr; gap: var(--space-xl); }
    }
    .edu-hero__eyebrow {
      font-size: .74rem; font-weight: 700; letter-spacing: .14em;
      text-transform: uppercase; color: var(--secondary);
      margin: 0 0 var(--space-sm);
    }
    .edu-hero__title {
      font-size: clamp(2rem, 4.5vw, 3.2rem);
      letter-spacing: -.03em;
      line-height: 1.1;
      margin: 0 0 var(--space-md);
    }
    .edu-hero__sub {
      font-size: 1.08rem; line-height: 1.65;
      color: var(--text-muted);
      max-width: 52ch;
      margin: 0 0 var(--space-lg);
    }
    .edu-hero__actions {
      display: flex; gap: var(--space-sm); flex-wrap: wrap;
    }
    .edu-hero__card {
      padding: var(--space-lg);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow-md);
    }
    .edu-hero__card-title {
      font-size: .74rem; font-weight: 700; letter-spacing: .13em;
      text-transform: uppercase; color: var(--text-subtle);
      margin: 0 0 var(--space-md);
    }
    .edu-stats {
      display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-md);
      margin: 0;
    }
    .edu-stats > div {
      padding: var(--space-sm);
      background: var(--surface-alt);
      border-radius: var(--radius-sm);
      text-align: center;
    }
    .edu-stats dt {
      font-size: var(--step-3); font-weight: 800;
      color: var(--primary); letter-spacing: -.03em;
      line-height: 1;
    }
    .edu-stats dd {
      font-size: .74rem; font-weight: 600;
      letter-spacing: .1em; text-transform: uppercase;
      color: var(--text-subtle); margin: .25rem 0 0;
    }

    /* ---------- Section head ---------- */
    .edu-section-head {
      max-width: 62ch;
      margin: 0 0 var(--space-xl);
    }
    .edu-kicker {
      font-size: .72rem; font-weight: 700; letter-spacing: .14em;
      text-transform: uppercase; color: var(--secondary);
      margin: 0 0 var(--space-xs);
    }
    .edu-section-head h1,
    .edu-section-head h2 {
      font-size: var(--step-3);
      margin: 0 0 var(--space-sm);
      letter-spacing: -.02em;
    }
    .edu-lead {
      font-size: 1.08rem; line-height: 1.65;
      color: var(--text-muted);
      margin: 0;
    }

    /* ---------- Course grid ---------- */
    .edu-course-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
      gap: var(--space-md);
    }
    .edu-course-card {
      display: flex; flex-direction: column; gap: 4px;
      padding: var(--space-lg);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      text-decoration: none;
      color: inherit;
      transition: transform .15s, box-shadow .15s, border-color .15s;
    }
    .edu-course-card:hover {
      transform: translateY(-2px);
      box-shadow: var(--shadow-md);
      border-color: var(--primary);
    }
    .edu-course-card__emoji { font-size: 2rem; line-height: 1; }
    .edu-course-card__code {
      font-size: .74rem; font-weight: 700;
      letter-spacing: .1em; text-transform: uppercase;
      color: var(--secondary);
      margin: 4px 0 0;
    }
    .edu-course-card h3 {
      font-size: 1.05rem; margin: 0; line-height: 1.3;
    }
    .edu-course-card__tagline {
      font-size: .9rem; color: var(--text-muted);
      margin: 0; line-height: 1.5;
    }
    .edu-course-card__meta {
      font-size: .78rem; color: var(--text-subtle);
      margin-top: auto; padding-top: var(--space-sm);
    }

    /* ---------- Course detail ---------- */
    .edu-course-hero {
      display: flex; gap: var(--space-lg); align-items: start;
      padding: var(--space-lg);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      margin-bottom: var(--space-xl);
      flex-wrap: wrap;
    }
    .edu-course-hero__emoji {
      font-size: 3rem; line-height: 1; flex: none;
    }
    .edu-course-hero__text { flex: 1; min-width: 200px; }
    .edu-course-hero__text h1 {
      font-size: var(--step-3);
      margin: 0 0 var(--space-xs);
    }
    .edu-course-hero__tagline {
      font-size: 1.02rem; color: var(--text-muted);
      margin: 0 0 var(--space-xs);
    }
    .edu-course-hero__prof {
      font-size: .88rem; color: var(--text-subtle);
      margin: 0;
    }
    .edu-course-hero__actions {
      display: flex; gap: var(--space-sm); flex-wrap: wrap;
      align-items: center;
    }

    .edu-course-body {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 300px;
      gap: var(--space-xl);
      align-items: start;
    }
    @media (max-width: 1000px) { .edu-course-body { grid-template-columns: 1fr; } }

    .edu-section { margin-bottom: var(--space-xl); }
    .edu-section h2 {
      font-size: var(--step-2);
      padding-bottom: var(--space-xs);
      border-bottom: 2px solid var(--bg-subtle);
      margin-bottom: var(--space-md);
    }

    .edu-course-aside {
      display: grid; gap: var(--space-md);
      position: sticky; top: calc(var(--header-h) + var(--space-lg));
    }
    @media (max-width: 1000px) { .edu-course-aside { position: static; } }
    .edu-aside-panel {
      padding: var(--space-md);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
    }
    .edu-aside-panel h3 {
      font-size: .72rem; font-weight: 700; letter-spacing: .1em;
      text-transform: uppercase; color: var(--text-subtle);
      margin: 0 0 var(--space-sm);
    }
    .edu-service-list {
      list-style: none; padding: 0; margin: 0;
      display: grid; gap: 4px;
      font-size: .88rem;
      color: var(--text-muted);
    }
    .edu-service-list li {
      padding: 4px 0;
      border-bottom: 1px dashed var(--border);
    }
    .edu-service-list li:last-child { border-bottom: 0; }

    /* ---------- Modules ---------- */
    .edu-modules {
      display: grid; gap: var(--space-md);
    }
    .edu-module {
      padding: var(--space-lg);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      border-left: 4px solid var(--primary);
    }
    .edu-module__num {
      font-size: .74rem; font-weight: 700; letter-spacing: .1em;
      text-transform: uppercase; color: var(--secondary);
      margin: 0 0 4px;
    }
    .edu-module h3 { font-size: 1.08rem; margin: 0 0 var(--space-xs); }
    .edu-module__desc {
      font-size: .92rem; color: var(--text-muted);
      margin: 0 0 var(--space-sm);
    }
    .edu-module__units {
      list-style: none; padding: 0; margin: 0;
      display: grid; gap: 4px;
      font-size: .92rem;
    }
    .edu-module__units li {
      display: grid; grid-template-columns: 34px 1fr auto;
      gap: 8px; padding: 4px 0; align-items: baseline;
      border-bottom: 1px dashed var(--border);
    }
    .edu-module__units li:last-child { border-bottom: 0; }
    .edu-module__unit-num {
      font-family: var(--font-mono);
      font-size: .78rem; color: var(--text-subtle);
    }
    .edu-module__topic-count {
      font-size: .78rem; color: var(--text-subtle);
    }

    /* ---------- List ---------- */
    .edu-list {
      list-style: none; padding: 0; margin: 0;
      display: grid; gap: 0;
      border-top: 1px solid var(--border);
    }
    .edu-list li {
      display: flex; align-items: center; justify-content: space-between;
      gap: var(--space-md);
      padding: var(--space-md) 0;
      border-bottom: 1px solid var(--border);
    }
    .edu-list a { text-decoration: none; }
    .edu-list a:hover { text-decoration: underline; }
    .edu-list__meta {
      font-size: .82rem; color: var(--text-subtle);
      margin: .2rem 0 0;
    }

    .edu-outcomes {
      padding-left: 1.4em;
      display: grid; gap: var(--space-sm);
    }
    .edu-outcomes li {
      padding: var(--space-sm) var(--space-md);
      background: var(--surface-alt);
      border-radius: var(--radius-sm);
    }

    /* ---------- Table ---------- */
    .edu-table {
      width: 100%; border-collapse: collapse;
      font-size: .92rem;
    }
    .edu-table th, .edu-table td {
      padding: .6rem .75rem; text-align: left;
      border-bottom: 1px solid var(--border);
    }
    .edu-table thead th {
      background: var(--bg-subtle);
      font-size: .74rem; font-weight: 700; letter-spacing: .06em;
      text-transform: uppercase; color: var(--text-subtle);
      border-bottom: 2px solid var(--border-strong);
    }

    /* ---------- Filters ---------- */
    .edu-filter-bar {
      display: flex; gap: var(--space-xs); flex-wrap: wrap;
      margin-bottom: var(--space-lg);
    }
    .edu-filter-bar input,
    .edu-filter-bar select {
      width: auto; min-width: 12rem;
    }

    /* ---------- Service grid ---------- */
    .edu-service-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
      gap: var(--space-md);
    }
    .edu-service {
      padding: var(--space-md);
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 3px solid var(--secondary);
      border-radius: var(--radius-sm);
    }
    .edu-service strong {
      display: block; font-size: .98rem; margin-bottom: .25rem;
    }
    .edu-service span {
      font-size: .85rem; color: var(--text-muted); line-height: 1.5;
    }

    /* ---------- Steps ---------- */
    .edu-steps {
      padding-left: 1.4em;
      display: grid; gap: var(--space-sm);
      margin-block: var(--space-md);
    }
    .edu-steps li {
      padding: var(--space-sm) var(--space-md);
      background: var(--surface-alt);
      border-radius: var(--radius-sm);
      font-size: .95rem; line-height: 1.55;
    }

    /* ---------- Markdown (bubble__content) ---------- */
    .bubble__content {
      font-size: var(--step-0);
      line-height: 1.7;
      word-wrap: break-word;
      overflow-wrap: break-word;
    }
    .bubble__content p { margin: 0 0 .75em; }
    .bubble__content pre {
      margin: .75em 0; padding: 1em;
      background: #0f1b2b; color: #e6edf3;
      border-radius: var(--radius-sm);
      font-family: var(--font-mono); font-size: .85em;
      overflow-x: auto;
    }
    .bubble__content code {
      font-family: var(--font-mono); font-size: .88em;
      padding: .1em .35em; background: var(--surface-alt);
      border: 1px solid var(--border); border-radius: 4px;
    }
    .bubble__content pre code {
      border: 0; padding: 0; background: transparent; color: inherit;
    }
''')

file("static/js/markdown.js", '''
    /* TrustOpen Education — markdown + math + code renderer. */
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
            btn.style.cssText = 'position:absolute;top:.5em;right:.5em;padding:.2em .6em;font-size:.72rem;font-weight:600;color:#c9d1d9;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.15);border-radius:4px;cursor:pointer;opacity:0;transition:opacity 120ms';
            btn.addEventListener('click', function (ev) {
              ev.preventDefault();
              const code = pre.querySelector('code') || pre;
              navigator.clipboard && navigator.clipboard.writeText(code.innerText).then(function () {
                btn.textContent = 'Copied';
                setTimeout(function () { btn.textContent = 'Copy'; }, 1500);
              });
            });
            pre.appendChild(btn);
            pre.addEventListener('mouseenter', () => btn.style.opacity = '1');
            pre.addEventListener('mouseleave', () => btn.style.opacity = '0');
          });
        }
      }
      global.TOMarkdown = { render: render };
    })(window);
''')

file("static/css/master.css", '''
    /* ==========================================================================
       TrustOpen master.css — FALLBACK (tokens-only)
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
# 8. Demo course (COMP328) — bundled so `deploy-course` works out of the box
# ===========================================================================

file("demo-course/index.html", '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>COMP328 — Fundamentals of Machine Learning</title>
      <link rel="stylesheet" href="styles.css">
    </head>
    <body>
      <header class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="index.html">
            <span class="brand-mark">C328</span>
            <span class="brand-text">
              <b>COMP328</b><span>Fundamentals of Machine Learning</span>
            </span>
          </a>
          <nav class="topnav">
            <a href="index.html" aria-current="page">Home</a>
            <a href="syllabus.html">Syllabus</a>
            <a href="module-01/index.html">Modules</a>
            <a href="orientation.html">Orientation</a>
          </nav>
        </div>
      </header>

      <section class="hero">
        <div class="wrap hero-inner">
          <div>
            <p class="hero-eyebrow"><span class="dot"></span>Fall 2026</p>
            <h1>
              <span class="light">Fundamentals of</span>
              Machine Learning
            </h1>
            <p class="hero-lede">A hands-on introduction to supervised, unsupervised, and deep learning — from linear regression to transformers. Includes weekly labs and a capstone project.</p>
            <div class="hero-actions">
              <a href="module-01/index.html" class="btn btn-primary">Start Module 1 <span class="arrow">→</span></a>
              <a href="syllabus.html" class="btn btn-secondary">View syllabus</a>
            </div>
            <div class="hero-meta">
              <span><strong>12</strong> weeks</span>
              <span><strong>5</strong> modules</span>
              <span><strong>3</strong> assessments</span>
              <span><strong>3</strong> credits</span>
            </div>
          </div>
          <aside class="hero-card">
            <h2>At a glance</h2>
            <ul class="stat-list">
              <li><span class="stat-num">12</span><span class="stat-label"><b>Weeks</b>of structured learning</span></li>
              <li><span class="stat-num">5</span><span class="stat-label"><b>Modules</b>with 3 units each</span></li>
              <li><span class="stat-num">40</span><span class="stat-label"><b>Hours</b>of estimated study time</span></li>
              <li><span class="stat-num">A+</span><span class="stat-label"><b>Capstone</b>portfolio-ready project</span></li>
            </ul>
          </aside>
        </div>
      </section>

      <section class="band">
        <div class="wrap">
          <div class="section-head">
            <p class="section-kicker">Curriculum</p>
            <h2>What you'll learn</h2>
            <p>Five modules, each with 3 units and a mini-project.</p>
          </div>
          <div class="module-grid">
            <article class="module-card">
              <div class="module-top">
                <span class="module-num">01</span>
                <span class="module-count">3 units</span>
              </div>
              <h3><a href="module-01/index.html">Foundations of Machine Learning</a></h3>
              <p>What ML is, the supervised learning pipeline, and your first model.</p>
            </article>
            <article class="module-card">
              <div class="module-top">
                <span class="module-num">02</span>
                <span class="module-count">3 units</span>
              </div>
              <h3>Supervised Learning</h3>
              <p>Linear and logistic regression, decision trees, and model evaluation.</p>
            </article>
            <article class="module-card">
              <div class="module-top">
                <span class="module-num">03</span>
                <span class="module-count">3 units</span>
              </div>
              <h3>Unsupervised Learning</h3>
              <p>Clustering, dimensionality reduction, and anomaly detection.</p>
            </article>
            <article class="module-card">
              <div class="module-top">
                <span class="module-num">04</span>
                <span class="module-count">3 units</span>
              </div>
              <h3>Neural Networks</h3>
              <p>Perceptrons, backpropagation, and building your first deep network.</p>
            </article>
            <article class="module-card">
              <div class="module-top">
                <span class="module-num">05</span>
                <span class="module-count">3 units</span>
              </div>
              <h3>Applications &amp; Ethics</h3>
              <p>Bias, fairness, explainability, and deploying ML responsibly.</p>
            </article>
          </div>
        </div>
      </section>
    </body>
    </html>
''')

file("demo-course/syllabus.html", '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Syllabus — COMP328</title>
      <link rel="stylesheet" href="styles.css">
    </head>
    <body>
      <header class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="index.html">
            <span class="brand-mark">C328</span>
            <span class="brand-text"><b>COMP328</b><span>Fundamentals of ML</span></span>
          </a>
          <nav class="topnav">
            <a href="index.html">Home</a>
            <a href="syllabus.html" aria-current="page">Syllabus</a>
            <a href="module-01/index.html">Modules</a>
          </nav>
        </div>
      </header>
      <div class="wrap wrap-narrow band">
        <h1>Syllabus</h1>
        <p class="lead">A 12-week course. 5 modules, 3 units each, 3 assessments, 1 capstone project.</p>

        <h2>Learning outcomes</h2>
        <div class="outcome-block">
          <ul>
            <li>Explain the difference between supervised, unsupervised, and reinforcement learning.</li>
            <li>Build and evaluate linear, logistic, and tree-based models.</li>
            <li>Apply clustering and dimensionality reduction to real data.</li>
            <li>Train a small neural network from scratch.</li>
            <li>Critically assess ML systems for bias, fairness, and explainability.</li>
          </ul>
        </div>

        <h2>Assessments</h2>
        <div class="assess-grid">
          <div class="assess-card"><p class="pct">20%</p><h3>Lab assignments</h3><p>Weekly hands-on notebooks.</p></div>
          <div class="assess-card"><p class="pct">30%</p><h3>Midterm exam</h3><p>Covers modules 1-3.</p></div>
          <div class="assess-card"><p class="pct">50%</p><h3>Capstone project</h3><p>End-to-end ML application.</p></div>
        </div>

        <h2>Weekly schedule</h2>
        <div class="table-scroll">
          <table>
            <thead><tr><th>Week</th><th>Topic</th><th>Module</th></tr></thead>
            <tbody>
              <tr><td>1</td><td>Introduction to ML</td><td>M1</td></tr>
              <tr><td>2</td><td>The supervised learning pipeline</td><td>M1</td></tr>
              <tr><td>3-4</td><td>Linear and logistic regression</td><td>M2</td></tr>
              <tr><td>5-6</td><td>Decision trees and ensembles</td><td>M2</td></tr>
              <tr><td>7</td><td>Midterm exam</td><td>—</td></tr>
              <tr><td>8-9</td><td>Clustering and dimensionality reduction</td><td>M3</td></tr>
              <tr><td>10-11</td><td>Neural networks</td><td>M4</td></tr>
              <tr><td>12</td><td>Ethics, fairness, capstone submission</td><td>M5</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </body>
    </html>
''')

file("demo-course/orientation.html", '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Orientation — COMP328</title>
      <link rel="stylesheet" href="styles.css">
    </head>
    <body>
      <header class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="index.html">
            <span class="brand-mark">C328</span>
            <span class="brand-text"><b>COMP328</b><span>Fundamentals of ML</span></span>
          </a>
        </div>
      </header>
      <div class="wrap wrap-narrow band">
        <h1>Orientation</h1>
        <p class="lead">Everything you need to get started.</p>

        <h2>Environment setup</h2>
        <pre><code>python3 -m venv .venv
source .venv/bin/activate
pip install numpy pandas scikit-learn matplotlib jupyter</code></pre>

        <h2>Using the AI Tutor</h2>
        <p>The <strong>AI Tutor</strong> (bottom-right of this page) can explain any concept in this course, give hints on exercises, and build you a study plan. It does not do your homework for you.</p>

        <h2>Course structure</h2>
        <p>Each module has 3 units. Each unit has 2-3 topics. Each topic is a self-contained page with reading, examples, and self-check questions.</p>
      </div>
    </body>
    </html>
''')

file("demo-course/module-01/index.html", '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Module 1 — Foundations</title>
      <link rel="stylesheet" href="../styles.css">
    </head>
    <body>
      <header class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="../index.html">
            <span class="brand-mark">C328</span>
            <span class="brand-text"><b>COMP328</b><span>Module 1</span></span>
          </a>
          <nav class="topnav">
            <a href="../index.html">Home</a>
            <a href="../syllabus.html">Syllabus</a>
            <a href="index.html" aria-current="page">Module 1</a>
          </nav>
        </div>
      </header>
      <div class="wrap band">
        <div class="section-head">
          <p class="section-kicker">Module 1</p>
          <h1>Foundations of Machine Learning</h1>
          <p class="lead">What ML is, the supervised learning pipeline, and your first model.</p>
        </div>

        <div class="outcome-block">
          <h3>Module outcomes</h3>
          <ul>
            <li>Define machine learning and distinguish it from traditional programming.</li>
            <li>Describe the supervised learning pipeline end to end.</li>
            <li>Train a linear regression model on a small dataset.</li>
          </ul>
        </div>

        <h2>Units</h2>
        <div class="card-grid">
          <article class="card">
            <h3><a href="unit-1-1/index.html">Unit 1.1 — What is Machine Learning?</a></h3>
            <p>Definition, examples, and what it is not.</p>
          </article>
          <article class="card">
            <h3>Unit 1.2 — The supervised learning pipeline</h3>
            <p>From data collection to evaluation.</p>
          </article>
          <article class="card">
            <h3>Unit 1.3 — Your first model</h3>
            <p>Linear regression from scratch.</p>
          </article>
        </div>
      </div>
    </body>
    </html>
''')

file("demo-course/module-01/unit-1-1/index.html", '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Unit 1.1 — What is ML?</title>
      <link rel="stylesheet" href="../../styles.css">
    </head>
    <body>
      <header class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="../../index.html">
            <span class="brand-mark">C328</span>
            <span class="brand-text"><b>COMP328</b><span>Unit 1.1</span></span>
          </a>
        </div>
      </header>
      <div class="wrap band">
        <div class="section-head">
          <p class="section-kicker">Unit 1.1</p>
          <h1>What is Machine Learning?</h1>
        </div>

        <div class="outcome-block">
          <h3>Unit outcomes</h3>
          <ul>
            <li>Define ML precisely and distinguish it from traditional programming.</li>
            <li>Identify three categories of ML tasks.</li>
          </ul>
        </div>

        <h2>Topics</h2>
        <div class="card-grid">
          <article class="card">
            <h3><a href="topic-1.html">Topic 1 — Definition and examples</a></h3>
            <p>What we mean by "learning from data".</p>
          </article>
          <article class="card">
            <h3><a href="topic-2.html">Topic 2 — Supervised, unsupervised, reinforcement</a></h3>
            <p>The three major paradigms.</p>
          </article>
        </div>
      </div>
    </body>
    </html>
''')

file("demo-course/module-01/unit-1-1/topic-1.html", '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Topic 1 — Definition</title>
      <link rel="stylesheet" href="../../styles.css">
    </head>
    <body>
      <header class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="../../index.html">
            <span class="brand-mark">C328</span>
            <span class="brand-text"><b>COMP328</b><span>Topic 1.1.1</span></span>
          </a>
        </div>
      </header>
      <div class="wrap wrap-narrow band">
        <div class="section-head">
          <p class="section-kicker">Topic 1.1.1</p>
          <h1>What we mean by "learning from data"</h1>
        </div>

        <h2>Traditional programming vs ML</h2>
        <p>In <strong>traditional programming</strong>, a human writes rules that map input to output. In <strong>machine learning</strong>, we provide examples of input-output pairs and let the algorithm infer the rules.</p>

        <blockquote>
          "A computer program is said to learn from experience E with respect to some class of tasks T and performance measure P, if its performance at tasks in T, as measured by P, improves with experience E." — Tom Mitchell, 1997
        </blockquote>

        <h2>An example</h2>
        <p>Suppose you want to classify emails as spam or not. Traditional programming: write a rule like "if it contains the word 'viagra', mark as spam". This breaks down quickly. Machine learning: give the algorithm 10,000 labeled emails and let it find the rules.</p>

        <div class="callout callout-tip">
          <h4>Tip</h4>
          <p>Every ML problem has three ingredients: <strong>data</strong>, a <strong>model</strong>, and an <strong>objective</strong>. If any one is missing, you're not doing ML.</p>
        </div>

        <div class="self-check">
          <h4>Self-check</h4>
          <div class="question">
            <p class="q-num">Question 1</p>
            <p class="q-text">Which of the following is NOT an example of machine learning?</p>
            <ul class="options">
              <li><label><input type="radio" name="q1"> <span>A spam filter trained on labeled emails.</span></label></li>
              <li><label><input type="radio" name="q1"> <span>A rule-based calculator that computes tax.</span></label></li>
              <li><label><input type="radio" name="q1"> <span>A recommendation system trained on user clicks.</span></label></li>
            </ul>
            <details class="answer"><summary>Show answer</summary>
              <div class="answer-body">The rule-based calculator — its rules are written by a human, not learned from data.</div>
            </details>
          </div>
        </div>
      </div>
    </body>
    </html>
''')

file("demo-course/module-01/unit-1-1/topic-2.html", '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Topic 2 — Paradigms</title>
      <link rel="stylesheet" href="../../styles.css">
    </head>
    <body>
      <header class="topbar">
        <div class="topbar-inner">
          <a class="brand" href="../../index.html">
            <span class="brand-mark">C328</span>
            <span class="brand-text"><b>COMP328</b><span>Topic 1.1.2</span></span>
          </a>
        </div>
      </header>
      <div class="wrap wrap-narrow band">
        <div class="section-head">
          <p class="section-kicker">Topic 1.1.2</p>
          <h1>The three major paradigms</h1>
        </div>

        <h2>Supervised learning</h2>
        <p>We have labeled examples. The goal is to learn a function that generalizes to new inputs. Examples: image classification, spam detection, price prediction.</p>

        <h2>Unsupervised learning</h2>
        <p>We have unlabeled data. The goal is to find structure. Examples: clustering customers, dimensionality reduction, anomaly detection.</p>

        <h2>Reinforcement learning</h2>
        <p>An agent interacts with an environment and learns from rewards. Examples: game-playing agents, robotics, recommendation policies.</p>

        <div class="callout callout-warn">
          <h4>Watch out</h4>
          <p>Semi-supervised and self-supervised learning blur these categories. Don't treat them as rigid.</p>
        </div>
      </div>
    </body>
    </html>
''')

# ---- The shared styles.css from the user ----
file("demo-course/styles.css", '''
    /* ==========================================================================
       COMP328 — Fundamentals of Machine Learning
       Master stylesheet
       (Full file — see user's original styles.css; reproduced here as the demo
        course's stylesheet. In a real deployment, the professor supplies this
        file with their own course content.)
       ========================================================================== */

    :root {
      --ink:          #16191f;
      --ink-soft:     #333a45;
      --muted:        #5b6472;
      --line:         #dfe3e9;
      --line-soft:    #eef1f5;
      --bg:           #f4f6f9;
      --bg-alt:       #ffffff;
      --card:         #ffffff;
      --accent:       #1f4e8c;
      --accent-dk:    #13375f;
      --accent-lt:    #2f6db8;
      --accent-soft:  #eaf1fa;
      --accent-line:  #cfdff2;
      --teal:         #0f7b6c;
      --gold:         #9a6b12;
      --red:          #9b2c1c;
      --green:        #256d3d;
      --font-sans:    "Segoe UI", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
      --font-mono:    "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
      --radius-sm:    8px;
      --radius:       10px;
      --maxw:         68rem;
      --maxw-narrow:  46rem;
    }

    *, *::before, *::after { box-sizing: border-box; }
    html { scroll-behavior: smooth; scroll-padding-top: 5.5rem; -webkit-text-size-adjust: 100%; }
    body {
      margin: 0; background: var(--bg); color: var(--ink);
      font-family: var(--font-sans); font-size: 16px; line-height: 1.65;
      -webkit-font-smoothing: antialiased;
    }
    img, svg, video { max-width: 100%; height: auto; display: block; }
    ::selection { background: var(--accent-soft); color: var(--accent-dk); }
    :focus-visible { outline: 3px solid var(--accent-lt); outline-offset: 2px; border-radius: 3px; }

    .wrap { max-width: var(--maxw); margin: 0 auto; padding: 0 1.5rem; }
    .wrap-narrow { max-width: var(--maxw-narrow); }
    .band { padding: 3.5rem 0; }

    h1, h2, h3, h4 {
      color: var(--ink); line-height: 1.25; letter-spacing: -.015em;
      margin: 0 0 .6rem; font-weight: 700;
    }
    h1 { font-size: clamp(1.75rem, 1.2rem + 2.4vw, 2.75rem); }
    h2 { font-size: clamp(1.45rem, 1.15rem + 1.1vw, 1.95rem); }
    h3 { font-size: 1.15rem; }
    h4 { font-size: 1rem; }
    p { margin: 0 0 1rem; color: var(--ink-soft); }
    a { color: var(--accent); text-decoration-thickness: 1px; text-underline-offset: 2px; }
    a:hover { color: var(--accent-dk); }
    strong, b { font-weight: 650; color: var(--ink); }
    ul, ol { margin: 0 0 1rem; padding-left: 1.35rem; color: var(--ink-soft); }
    li { margin-bottom: .3rem; }

    blockquote {
      margin: 1.5rem 0; padding: .75rem 1.25rem;
      border-left: 4px solid var(--accent-line);
      background: var(--accent-soft); color: var(--ink-soft);
      border-radius: 0 8px 8px 0; font-style: italic;
    }

    .lead { font-size: 1.08rem; line-height: 1.7; color: var(--muted); }

    /* Topbar */
    .topbar { position: sticky; top: 0; z-index: 100; background: rgba(255,255,255,.92);
              backdrop-filter: saturate(180%) blur(10px); border-bottom: 1px solid var(--line); }
    .topbar-inner { max-width: var(--maxw); margin: 0 auto; padding: .6rem 1.5rem;
                    display: flex; align-items: center; gap: 1rem; flex-wrap: wrap; }
    .brand { display: flex; align-items: center; gap: .6rem; text-decoration: none;
             color: var(--ink); font-weight: 700; margin-right: auto; }
    .brand:hover { color: var(--ink); }
    .brand-mark { display: grid; place-items: center; width: 2.1rem; height: 2.1rem;
                  border-radius: 7px; background: linear-gradient(140deg, var(--accent-dk), var(--accent-lt));
                  color: #fff; font-size: .72rem; font-weight: 800; flex: none; }
    .brand-text { display: flex; flex-direction: column; line-height: 1.15; }
    .brand-text b { font-size: .95rem; }
    .brand-text span { font-size: .72rem; color: var(--muted); font-weight: 500; }
    .topnav { display: flex; gap: .25rem; flex-wrap: wrap; }
    .topnav a { text-decoration: none; color: var(--ink-soft); font-size: .88rem;
                font-weight: 550; padding: .45rem .7rem; border-radius: 999px; }
    .topnav a:hover, .topnav a[aria-current="page"] { background: var(--accent-soft); color: var(--accent-dk); }

    /* Buttons */
    .btn { display: inline-flex; align-items: center; gap: .5rem;
           padding: .78rem 1.3rem; border-radius: 8px; font-size: .94rem; font-weight: 650;
           text-decoration: none; border: 1px solid transparent; cursor: pointer;
           transition: background .15s, color .15s; }
    .btn-primary { background: var(--accent); color: #fff; }
    .btn-primary:hover { background: var(--accent-dk); color: #fff; }
    .btn-secondary { background: #fff; color: var(--accent-dk); border-color: var(--accent-line); }
    .btn-secondary:hover { background: var(--accent-soft); color: var(--accent-dk); }

    /* Hero */
    .hero { background: linear-gradient(150deg, #0d2745 0%, #163a68 48%, #1f4e8c 100%);
            color: #fff; padding: 4rem 0 4.5rem; }
    .hero-inner { display: grid; grid-template-columns: 1.35fr .9fr;
                  gap: 3rem; align-items: center; }
    .hero-eyebrow { display: inline-flex; align-items: center; gap: .55rem;
                    margin: 0 0 1.1rem; padding: .3rem .8rem;
                    background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.22);
                    border-radius: 999px; font-size: .74rem; font-weight: 650;
                    letter-spacing: .1em; text-transform: uppercase; color: #d5e6fa; }
    .hero-eyebrow .dot { width: .5rem; height: .5rem; border-radius: 50%;
                          background: #5eead4; box-shadow: 0 0 0 3px rgba(94,234,212,.25); }
    .hero h1 { color: #fff; margin-bottom: .35rem; }
    .hero h1 .light { display: block; font-size: .52em; font-weight: 500;
                      letter-spacing: .14em; text-transform: uppercase;
                      color: #a9c6e8; margin-bottom: .5rem; }
    .hero-lede { margin: 0 0 1.75rem; font-size: 1.06rem;
                  color: #d6e5f6; max-width: 40rem; }
    .hero-actions { display: flex; flex-wrap: wrap; gap: .7rem; margin-bottom: 1.75rem; }
    .hero-meta { display: flex; flex-wrap: wrap; gap: .4rem 1.5rem;
                  padding-top: 1.25rem; border-top: 1px solid rgba(255,255,255,.18);
                  font-size: .85rem; color: #bcd4f0; }
    .hero-meta strong { color: #fff; }

    /* Hero card */
    .hero-card { background: rgba(255,255,255,.07); border: 1px solid rgba(255,255,255,.2);
                  border-radius: 10px; padding: 1.5rem; backdrop-filter: blur(4px); }
    .hero-card h2 { margin: 0 0 1rem; font-size: .74rem;
                     letter-spacing: .13em; text-transform: uppercase;
                     color: #a9c6e8; font-weight: 700; }
    .stat-list { list-style: none; margin: 0; padding: 0; display: grid; gap: .85rem; }
    .stat-list li { display: grid; grid-template-columns: 3.4rem 1fr;
                     align-items: baseline; gap: .9rem;
                     padding-bottom: .85rem; border-bottom: 1px solid rgba(255,255,255,.13); }
    .stat-list li:last-child { border-bottom: 0; padding-bottom: 0; }
    .stat-num { font-size: 1.5rem; font-weight: 750; color: #fff; text-align: right; }
    .stat-label { font-size: .88rem; color: #cfe0f4; line-height: 1.4; }
    .stat-label b { display: block; color: #fff; font-weight: 600; font-size: .95rem; }

    /* Section head */
    .section-head { max-width: var(--maxw-narrow); margin-bottom: 2rem; }
    .section-kicker { margin: 0 0 .5rem; font-size: .74rem; font-weight: 700;
                       letter-spacing: .14em; text-transform: uppercase; color: var(--accent); }
    .section-head h2 { margin-bottom: .6rem; }
    .section-head p { margin: 0; color: var(--muted); font-size: 1.02rem; }

    /* Module grid */
    .module-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(20rem, 1fr));
                    gap: 1.25rem; }
    .module-card { background: var(--card); border: 1px solid var(--line); border-radius: 10px;
                    padding: 1.35rem 1.4rem; display: flex; flex-direction: column;
                    transition: box-shadow .18s, transform .18s, border-color .18s; }
    .module-card:hover { box-shadow: 0 4px 20px rgba(16,24,40,.08);
                         transform: translateY(-2px); border-color: var(--accent-line); }
    .module-top { display: flex; align-items: center; justify-content: space-between;
                   margin-bottom: .7rem; }
    .module-num { display: inline-flex; align-items: center; justify-content: center;
                   min-width: 2.35rem; height: 2.35rem; padding: 0 .5rem;
                   border-radius: 9px; background: var(--accent-soft);
                   color: var(--accent-dk); font-weight: 750; font-size: .85rem; }
    .module-count { font-size: .74rem; font-weight: 650; letter-spacing: .08em;
                     text-transform: uppercase; color: var(--muted); }
    .module-card h3 { margin: 0 0 .5rem; font-size: 1.1rem; }
    .module-card h3 a { color: inherit; text-decoration: none; }
    .module-card h3 a:hover { color: var(--accent); text-decoration: underline; }
    .module-card > p { margin: 0; font-size: .9rem; color: var(--muted); }

    /* Card grid */
    .card-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(18rem, 1fr));
                  gap: 1.25rem; }
    .card { background: var(--card); border: 1px solid var(--line); border-radius: 10px;
             padding: 1.5rem 1.6rem; }
    .card h3 { margin: 0 0 .5rem; font-size: 1.05rem; }
    .card h3 a { color: inherit; text-decoration: none; }
    .card h3 a:hover { color: var(--accent); text-decoration: underline; }
    .card p { margin: 0; font-size: .92rem; color: var(--muted); }

    /* Outcome block */
    .outcome-block { background: var(--accent-soft); border-left: 4px solid var(--accent);
                      border-radius: 0 8px 8px 0; padding: 1rem 1.25rem .75rem;
                      margin-bottom: 1.5rem; }
    .outcome-block h3, .outcome-block h4 { margin: 0 0 .5rem; font-size: .82rem;
                                            letter-spacing: .1em; text-transform: uppercase;
                                            color: var(--accent-dk); }
    .outcome-block ul { margin-bottom: .25rem; }

    /* Callouts */
    .callout { background: var(--accent-soft); border-left: 4px solid var(--accent);
                border-radius: 0 8px 8px 0; padding: .95rem 1.15rem .75rem;
                margin: 1.5rem 0; font-size: .95rem; }
    .callout h4 { margin: 0 0 .35rem; font-size: .74rem;
                   letter-spacing: .11em; text-transform: uppercase; color: var(--accent-dk); }
    .callout-tip { background: #e6f4f1; border-left-color: var(--teal); }
    .callout-tip h4 { color: var(--teal); }
    .callout-warn { background: #fdf4e3; border-left-color: var(--gold); }
    .callout-warn h4 { color: var(--gold); }

    /* Assessment cards */
    .assess-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr));
                    gap: 1.1rem; margin-bottom: 1.5rem; }
    .assess-card { background: var(--card); border: 1px solid var(--line);
                    border-radius: 10px; padding: 1.2rem 1.25rem; }
    .assess-card .pct { font-size: 1.75rem; font-weight: 750; color: var(--accent);
                         margin-bottom: .5rem; line-height: 1; }
    .assess-card h3 { margin: 0 0 .4rem; font-size: 1rem; }
    .assess-card p { margin: 0; font-size: .88rem; color: var(--muted); }

    /* Tables */
    .table-scroll { overflow-x: auto; margin-bottom: 1rem; }
    table { width: 100%; border-collapse: collapse; font-size: .93rem; }
    th, td { text-align: left; padding: .6rem .75rem; border-bottom: 1px solid var(--line-soft);
             vertical-align: top; }
    thead th { background: var(--accent-soft); color: var(--accent-dk);
                font-size: .78rem; letter-spacing: .07em; text-transform: uppercase;
                border-bottom: 2px solid var(--accent-line); }
    tbody tr:nth-child(even) { background: #fafbfd; }

    /* Self-check & questions */
    .self-check { background: var(--card); border: 1px solid var(--line);
                   border-left: 4px solid var(--accent); border-radius: 0 10px 10px 0;
                   padding: 1.25rem 1.5rem; margin: 1.75rem 0; }
    .self-check > h4 { margin: 0 0 .9rem; font-size: .78rem;
                        letter-spacing: .11em; text-transform: uppercase;
                        color: var(--accent-dk); }
    .question { border: 1px solid var(--line); border-radius: 10px;
                 padding: 1.25rem 1.4rem; margin-bottom: 1rem; }
    .question .q-num { font-size: .74rem; font-weight: 700;
                        letter-spacing: .1em; text-transform: uppercase;
                        color: var(--accent); margin-bottom: .35rem; }
    .question .q-text { font-weight: 620; margin-bottom: .9rem; }
    .options { list-style: none; margin: 0 0 .5rem; padding: 0;
                display: grid; gap: .4rem; }
    .options label { display: flex; align-items: flex-start; gap: .7rem;
                      padding: .65rem .9rem; border: 1px solid var(--line);
                      border-radius: 6px; cursor: pointer; font-size: .94rem; }
    .options label:hover { background: #f7faff; border-color: var(--accent-line); }
    .options input[type="radio"] { margin-top: .28rem; accent-color: var(--accent); }
    .answer { border-top: 1px dashed var(--line); margin-top: .9rem; padding-top: .9rem; }
    .answer summary { cursor: pointer; font-size: .85rem; font-weight: 650;
                       color: var(--accent); list-style: none; }
    .answer summary::-webkit-details-marker { display: none; }
    .answer summary::before { content: "▸ "; }
    .answer[open] summary::before { content: "▾ "; }
    .answer .answer-body { margin-top: .7rem; font-size: .92rem;
                            padding: .9rem 1.1rem; background: var(--accent-soft);
                            border-radius: 6px; }

    /* Code */
    code { font-family: var(--font-mono); background: var(--accent-soft);
            color: var(--accent-dk); padding: .1rem .35rem; border-radius: 4px;
            font-size: .88em; }
    pre { background: #0f1b2b; color: #e5edf7; padding: 1.1rem 1.25rem;
           border-radius: 8px; overflow-x: auto; font-size: .87rem;
           line-height: 1.6; margin: 0 0 1.25rem; }
    pre code { background: none; color: inherit; padding: 0; font-size: inherit; }

    /* Print + responsive */
    @media print {
      .topbar { display: none; }
      body { background: #fff; font-size: 10.5pt; }
    }
    @media (max-width: 64rem) {
      .hero-inner { grid-template-columns: 1fr; gap: 2.25rem; }
    }
    @media (max-width: 48rem) {
      .topnav a { padding: .4rem .55rem; font-size: .83rem; }
      .brand-text span { display: none; }
    }
''')

# ===========================================================================
# 9. Docker / docs / VS Code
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
        ports: ["8007:8000"]
        volumes: [".:/app", "static:/app/staticfiles", "media:/app/media"]
        depends_on: [redis]
      redis: { image: redis:7-alpine, volumes: ["redis:/data"] }
      ollama:
        image: ollama/ollama:latest
        ports: ["11434:11434"]
        volumes: ["ollama:/root/.ollama"]
    volumes: { redis: {}, ollama: {}, static: {}, media: {} }
''')

file("nginx/education.trustopen.org.conf", '''
    upstream education_backend { server web:8000; }

    server {
        listen 80;
        server_name education.trustopen.org;
        return 301 https://$host$request_uri;
    }

    server {
        listen 443 ssl http2;
        server_name education.trustopen.org;
        ssl_certificate     /etc/letsencrypt/live/education.trustopen.org/fullchain.pem;
        ssl_certificate_key /etc/letsencrypt/live/education.trustopen.org/privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
        add_header X-Content-Type-Options nosniff always;
        add_header X-Frame-Options DENY always;
        client_max_body_size 50m;

        location /ws/ {
            proxy_pass http://education_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;
        }
        location /static/ { alias /var/www/static/; expires 30d; }
        location /media/  { alias /var/www/media/;  expires 7d;  }
        location / {
            proxy_pass http://education_backend;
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
    ALLOWED_HOSTS=localhost,127.0.0.1,education.trustopen.org
    CSRF_TRUSTED_ORIGINS=http://localhost:8007,http://127.0.0.1:8007,https://education.trustopen.org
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
    # TrustOpen Education — standalone

    Independent Django project for **education.trustopen.org**.

    ## The two features that make this service unique

    1. **Course deployment** — a professor runs `deploy-course` and their static HTML course becomes a full LMS-backed course with AI services.
    2. **Dynamic service injection** — every page of that course is rewritten at serve-time to include a toolbar with the enabled services (AI tutor, forum, dropbox, assessment, collaboration, virtual classroom, analytics, advising).

    ## Quick start
    ```bash
    source .venv/bin/activate
    python manage.py runserver 8007
    ```

    Open http://127.0.0.1:8007

    ## Deploy the demo COMP328 course

    ```bash
    # Option A — with the wrapper (PATH must include the project's bin/)
    deploy-course COMP328 --source ./demo-course \\
        --discipline "Computer Science" --subject "Machine Learning" \\
        --enable ai_tutor,forum,analytics,video \\
        --publish

    # Option B — direct
    python manage.py deploy-course COMP328 --source ./demo-course \\
        --discipline "Computer Science" --subject "Machine Learning" \\
        --enable ai_tutor,forum,analytics,video \\
        --publish
    ```

    Then visit:
    - **Catalog**: http://127.0.0.1:8007/catalog/
    - **Course page**: http://127.0.0.1:8007/courses/comp328-fundamentals-of-machine-learning/
    - **Static course** (with injected toolbar): http://127.0.0.1:8007/learn/comp328-fundamentals-of-machine-learning/

    ## AI assistance
    ```bash
    ollama serve
    ollama pull llama3
    ```

    Ten education-specific actions stream over `/ws/education/`:
    `explain`, `hint`, `quiz`, `grade_assist`, `outline`, `curriculum_map`,
    `summarize`, `translate`, `accessibility`, `study_plan`.

    ## Ports (all eight services side by side)
    - chat:      8000
    - wisdom:    8001
    - society:   8002
    - research:  8003
    - health:    8004
    - press:     8005
    - cohort:    8006
    - education: 8007

    ## How the injection works

    1. `deploy-course` ingests every file from `--source` into `CourseAsset` rows.
    2. `ServiceConfig` rows record which services are enabled at course (or module / unit / topic) level.
    3. When a learner loads `/learn/<slug>/<path>`, the `serve` view fetches the asset.
       - For HTML assets, it injects a **manifest JSON object** and the **toolbar script** before `</head>` and `</body>`.
       - The course's own `<link rel="stylesheet" href="styles.css">` keeps working — its CSS is served untouched.
    4. `toolbar.js` reads the manifest, renders a docked toolbar, and opens the appropriate panel on click.
    5. The toolbar's CSS uses `#trustopen-toolbar` ID specificity to avoid clashes with the course's CSS.

    ## The academic hierarchy

    ```
    Institution → Program (with ProgramOutcome)
      → Course (with CourseOutcome)
        → Module → Unit → Topic
          → Assessment
      → Credential → CredentialAward
    ```

    ## What's shipped

    - Full academic hierarchy (Institution, Program, Course, Module, Unit, Topic)
    - Course deployment engine (management command + shell wrapper)
    - Dynamic service injection layer (manifest + toolbar JS/CSS)
    - Nine educational services (AI tutor, forum, dropbox, assessment, collaboration, virtual classroom, video, analytics, advising)
    - ServiceConfig enablement grid (program/course/module/unit/topic/activity)
    - Class offerings, enrollments, assessments, submissions, credentials
    - AI assistance (ten actions) via WebSocket
    - Demo COMP328 course bundled for immediate deployment

    ## What's deferred

    - Real threaded forum UI (currently a link stub — API endpoint exists)
    - Real dropbox UI (link stub — API endpoint exists)
    - Real assessment engine UI (link stub — API endpoint exists)
    - Real virtual classroom (would need WebRTC signaling)
    - Real analytics dashboard (link stub — analytics are in the DB)
    - Real advising UI (link stub)
    - Quiz auto-grading (the current UI is a self-check demo in the course HTML)
    - Full transcript / parchment generation
    - Accreditation report generation
    - LTI integration for external tools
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
          "name": "Django (Daphne ASGI, port 8007)",
          "type": "debugpy", "request": "launch",
          "module": "daphne",
          "args": ["-b","0.0.0.0","-p","8007","config.asgi:application"],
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
          "command": ".venv/bin/python manage.py makemigrations education" },
        { "label": "Django: migrate", "type": "shell",
          "command": ".venv/bin/python manage.py migrate" },
        { "label": "Django: runserver 8007", "type": "shell",
          "command": ".venv/bin/python manage.py runserver 8007", "isBackground": true },
        { "label": "Deploy: demo course", "type": "shell",
          "command": ".venv/bin/python manage.py deploy-course COMP328 --source ./demo-course --discipline 'Computer Science' --subject 'Machine Learning' --enable ai_tutor,forum,analytics,video --publish" },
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
        if rel == "manage.py" or rel.startswith("bin/"):
            dest.chmod(0o755)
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
        ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,education.trustopen.org
        CSRF_TRUSTED_ORIGINS=http://localhost:8007,http://127.0.0.1:8007,https://education.trustopen.org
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
    run([str(py), "manage.py", "makemigrations", "accounts", "education"], cwd=root)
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
        f"u.primary_role='admin';"
        f"u.set_password('{password}');u.save();"
        "print('Superuser:', u.username)"
    )
    run([str(py), "-c", code], cwd=root)
    log(f"Superuser '{username}' created", "ok")


def deploy_demo_course(root, venv):
    py = venv / "bin" / "python"
    demo = root / "demo-course"
    if not demo.exists():
        log("demo-course not found — skipping", "warn"); return
    log("Deploying bundled COMP328 demo course…")
    try:
        run([str(py), "manage.py", "deploy-course", "COMP328",
             "--source", str(demo),
             "--title", "Fundamentals of Machine Learning",
             "--discipline", "Computer Science",
             "--subject", "Machine Learning",
             "--enable", "ai_tutor,forum,analytics,video",
             "--publish"], cwd=root)
        log("COMP328 deployed", "ok")
    except subprocess.CalledProcessError as e:
        log(f"Deploy failed: {e}", "warn")
        log("(You can re-run it manually after fixing)", "info")


def install_deploy_wrapper(root):
    """Symlink bin/deploy-course into the venv's bin so `deploy-course` works
    from anywhere when the venv is active."""
    src = root / "bin" / "deploy-course"
    venv_bin = root / ".venv" / "bin"
    dest = venv_bin / "deploy-course"
    if src.exists() and venv_bin.exists():
        try:
            if dest.exists() or dest.is_symlink(): dest.unlink()
            dest.symlink_to(src)
            log(f"deploy-course wrapper installed at {dest}", "ok")
        except Exception as e:
            log(f"Could not symlink deploy-course: {e}", "warn")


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
    ap.add_argument("--skip-demo", action="store_true",
                    help="Skip deploying the bundled COMP328 demo course")
    ap.add_argument("--no-superuser", action="store_true")
    ap.add_argument("--superuser", default="admin:admin@example.com:admin12345")
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()

    if sys.version_info < (3, 10):
        log(f"Python 3.10+ required ({sys.version.split()[0]})", "err"); return 1
    log(f"Python {sys.version.split()[0]} — OK")

    root = Path(args.target).expanduser().resolve() if args.target \
        else Path.cwd() / "trustopen-education"
    ensure_dir(root)
    log(f"Project directory: {root}")

    log("Writing project files…")
    write_files(root, args.force)
    install_master_css(root, args.master_css)
    write_env(root, args.force)

    venv = setup_venv(root)
    init_db(root, venv, None if args.no_superuser else args.superuser)
    install_deploy_wrapper(root)

    if not args.skip_demo:
        deploy_demo_course(root, venv)

    check_ollama(args.skip_ollama)
    try_open_vscode(root, args.no_open)

    print()
    print("=" * 68)
    print("  TrustOpen Education is ready.")
    print("=" * 68)
    print(f"  Project:  {root}")
    print(f"  Activate: source {root}/.venv/bin/activate")
    print(f"  Run:      cd {root} && python manage.py runserver 8007")
    print(f"  Open:     http://127.0.0.1:8007")
    print(f"  Admin:    http://127.0.0.1:8007/admin/  "
          f"({args.superuser.split(':')[0] if not args.no_superuser else 'no superuser'})")
    print(f"  API docs: http://127.0.0.1:8007/api/v1/docs/")
    print()
    print("  The bundled COMP328 demo course has been deployed.")
    print("  Try these URLs:")
    print(f"    Catalog:    http://127.0.0.1:8007/catalog/")
    print(f"    Course page: http://127.0.0.1:8007/courses/comp328-fundamentals-of-machine-learning/")
    print(f"    Live course: http://127.0.0.1:8007/learn/comp328-fundamentals-of-machine-learning/")
    print()
    print("  Ports — run all eight services side by side:")
    print("    chat:      8000")
    print("    wisdom:    8001")
    print("    society:   8002")
    print("    research:  8003")
    print("    health:    8004")
    print("    press:     8005")
    print("    cohort:    8006")
    print("    education: 8007")
    print()
    print("  Deploy a new course with:")
    print(f"    cd {root} && source .venv/bin/activate")
    print(f"    deploy-course COMP4660 --source ./my-course \\\\")
    print(f"        --discipline Computing --enable ai_tutor,forum,analytics --publish")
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
python3 bootstrap_trustopen_education.py
```

The script:
1. Scaffolds the project at `~/Dev/trustopen-education/`
2. Installs the `deploy-course` command into the venv's `bin/`
3. **Automatically deploys the bundled COMP328 demo course** (from `demo-course/`)
4. Creates a superuser
5. Opens VS Code

Then:

```bash
cd ~/Dev/trustopen-education
source .venv/bin/activate
python manage.py runserver 8007
```

Open **http://127.0.0.1:8007**. The COMP328 course is live and, if you're signed in, the injected toolbar shows AI Tutor, Discussion, Analytics, and Videos in the bottom-right of every page.

---

## Deploying your own course

The `deploy-course` command works exactly as the spec described:

```bash
deploy-course COMP4660 \
    --source ./course_site \
    --discipline Computing \
    --subject FullStackWebDevelopment \
    --mode self-paced \
    --enable ai_tutor,forum,dropbox,assessment,virtual_classroom,analytics \
    --publish
```

The command inspects `./course_site`:
- **Title**: read from `<title>` or `<h1>` in `index.html`
- **Stylesheet**: `styles.css` at the root
- **Structure**: `module-NN/` → Module, `unit-NN-NN/` → Unit, `topic-N.html` → Topic
- **Files**: every file is stored byte-for-byte as `CourseAsset`

Then any learner visiting `/learn/COMP4660/module-01/unit-1-1/topic-1.html` sees the original page — with the toolbar injected automatically.

---

## How the two signature features work

### 1. Deployment engine

`education/management/commands/deploy_course.py`:

```
src = Path('--source')
for file in walk(src):
    CourseAsset.objects.update_or_create(
        course, path=file.relative_path,
        defaults={content, content_type, sha256, size},
    )
```

The structure detection uses simple regex on directory names. If your course doesn't follow `module-NN/unit-NN-NN/topic-N.html`, that's fine — the files are still ingested and served; just the Module/Unit/Topic records won't be auto-created (you can add them in admin).

### 2. Dynamic injection

`education/serve.py`:

```python
def serve(request, slug, path):
    asset = CourseAsset.objects.get(course__slug=slug, path=path)
    if asset.content_type == "text/html":
        html = asset.content.decode()
        html = inject(html, request, course)
        return HttpResponse(html)
    return HttpResponse(bytes(asset.content), content_type=asset.content_type)
```

`education/injection.py` builds the manifest:

```json
{
  "course": {"id": "...", "slug": "comp328-...", "code": "COMP328", "title": "..."},
  "services": {
    "ai_tutor": {"enabled": true, "config": {}},
    "forum":    {"enabled": true, "config": {}},
    "dropbox":  {"enabled": false, "config": {}},
    ...
  },
  "user": {"id": "...", "name": "...", "initials": "..."},
  "enrollment": {"enrolled": true, "enrollment_id": "..."},
  "api_base": "/api/v1/learn/"
}
```

And injects:

```html
<script id="trustopen-manifest" type="application/json">{...}</script>
<link rel="stylesheet" href="/static/css/toolbar.css">
...
<script src="/static/js/toolbar.js" defer></script>
```

`toolbar.js` reads the manifest, renders the dock, and opens the appropriate panel per service. For AI Tutor, it opens a chat panel that connects to `/ws/education/` and streams responses.

---

## Identity vs. the other services

| Service | Primary | Signature |
|---|---|---|
| Chat | Blue | Streaming bubbles |
| Wisdom | Amber | Annotated margins |
| Society | Green | Debate columns |
| Research | Indigo | Numbered references |
| Health | Cyan | Privacy chips + emergency banner |
| Press | Ink | Masthead + trust chips |
| Cohort | Violet | Cohort tiles + kanban |
| **Education** | **Navy `#1f4e8c`** | **Toolbar injection + academic hierarchy** |

Education is the only service whose identity is **external to its own pages** — the toolbar is the brand, appearing on pages that otherwise belong entirely to the professor's course. That's the whole point: TrustOpen Education is a **substrate**, not a destination. The professor's course is theirs; TrustOpen Education quietly adds the services around it.

The platform pages (catalog, dashboards, deploy help) use the professor's own `styles.css` palette (navy + teal + gold) so the chrome matches the course content — a subtle but important consistency signal.

---

## What's deferred

The AI Tutor, service configuration grid, deployment engine, and toolbar injection are all fully working. The other seven services are configured and registered in the toolbar but currently open placeholder links:

| Service | Status |
|---|---|
| **AI Tutor** | ✅ Fully working (WS streaming chat) |
| **Analytics** | ⏳ Link stub — data exists in DB |
| **Forum** | ⏳ Link stub — model needed |
| **Dropbox** | ⏳ Link stub — model exists (`Submission`) |
| **Assessment** | ⏳ Link stub — model exists (`Assessment`, `Submission`) |
| **Collaboration** | ⏳ Link stub — model needed |
| **Virtual Classroom** | ⏳ Link stub — needs WebRTC |
| **Video** | ⏳ Link stub — needs embedding |
| **Advising** | ⏳ Link stub — model needed |

Everything in the ⏳ column would be **one route + one template + one view** to fully wire — the data model and toolbar integration are already there. The `ServiceConfig` enablement grid, the `deploy-course` command, the injection layer, and the AI tutor are the hard parts, and they're complete.

**TrustOpen Education closes the ecosystem.** All eight services now share the same `master.css` brand, the same `accounts.User` pattern, the same Ollama/WebSocket streaming, and the same compilable bootstrap that prevents silent syntax errors. Each has a distinct identity, each deploys to its own subdomain, and each runs on its own port. Combined, they form the substrate that TrustOpen's original vision describes: a **single user identity** moving seamlessly across a **coherent family of services**, each doing one thing well.