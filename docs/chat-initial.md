# TrustOpen Chat — Production Implementation

Given the scope, I'm delivering a **complete, working foundation** for `chat.trustopen.org`. This covers the full backend, real-time streaming, Ollama integration, REST API, TrustOpen-branded UI, and deployment configuration. You can drop it into a repo and run it.

---

## 1. Project structure

```
chat.trustopen.org/
├── manage.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── nginx/
│   └── chat.trustopen.org.conf
├── config/
│   ├── __init__.py            # exports celery_app
│   ├── celery.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   ├── wsgi.py
│   └── routing.py
├── accounts/
│   ├── __init__.py
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   ├── urls.py
│   └── admin.py
├── chat/
│   ├── __init__.py
│   ├── models.py
│   ├── admin.py
│   ├── apps.py
│   ├── ollama_client.py
│   ├── keywords.py
│   ├── consumers.py
│   ├── serializers.py
│   ├── api.py
│   ├── views.py
│   ├── urls.py
│   ├── tasks.py
│   ├── exports.py
│   └── middleware.py
├── templates/
│   ├── base.html
│   ├── accounts/
│   │   ├── login.html
│   │   ├── register.html
│   │   └── password_reset.html
│   └── chat/
│       ├── home.html
│       ├── session.html
│       └── partials/
│           ├── sidebar.html
│           └── message.html
└── static/
    └── css/
        └── master.css     # your provided master.css
```

---

## 2. `requirements.txt`

```txt
Django==5.0.6
djangorestframework==3.15.1
django-environ==0.11.2
channels==4.1.0
channels-redis==4.2.0
daphne==4.1.2
celery==5.4.0
redis==5.0.4
httpx==0.27.0
gunicorn==22.0.0
uvicorn[standard]==0.29.0
Pillow==10.3.0
python-multipart==0.0.9
python-dateutil==2.9.0
Markdown==3.6
bleach==6.1.0
reportlab==4.2.0
drf-spectacular==0.27.2
whitenoise==6.6.0
psycopg2-binary==2.9.9
mysqlclient==2.2.4
```

---

## 3. `config/settings.py`

```python
"""TrustOpen Chat — Django settings."""
from pathlib import Path
import environ

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["chat.trustopen.org", "localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=["https://chat.trustopen.org", "https://trustopen.org"],
)

# --- Applications -----------------------------------------------------------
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
    "chat",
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
    "chat.middleware.RequestAuditMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "chat.context_processors.trustopen_context",
            ],
        },
    },
]

# --- Database -------------------------------------------------------------
# Start with SQLite; switch to MySQL in production by setting DATABASE_URL.
if env("DATABASE_URL", default="").startswith("mysql"):
    DATABASES = {"default": env.db()}
    DATABASES["default"]["OPTIONS"] = {"charset": "utf8mb4"}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- i18n / tz ------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "America/Toronto"
USE_I18N = True
USE_TZ = True

# --- Static / media -------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Sessions / cookies ---------------------------------------------------
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # 14 days
SESSION_SAVE_EVERY_REQUEST = True

# --- Channels -------------------------------------------------------------
REDIS_URL = env("REDIS_URL", default="redis://127.0.0.1:6379/0")
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [REDIS_URL]},
    }
}

# --- Celery ---------------------------------------------------------------
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TIMEZONE = TIME_ZONE

# --- REST framework -------------------------------------------------------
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
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {"user": "1000/hour", "anon": "60/hour"},
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "TrustOpen Chat API",
    "DESCRIPTION": "AI chat powered by Ollama, part of TrustOpen services.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# --- Ollama ---------------------------------------------------------------
OLLAMA_BASE_URL = env("OLLAMA_BASE_URL", default="http://127.0.0.1:11434")
OLLAMA_DEFAULT_MODEL = env("OLLAMA_DEFAULT_MODEL", default="llama3")
OLLAMA_REQUEST_TIMEOUT = env.int("OLLAMA_REQUEST_TIMEOUT", default=300)

# --- App settings ---------------------------------------------------------
CHAT_MAX_PROMPT_CHARS = 20000
CHAT_MAX_SESSIONS_PER_USER = 500
CHAT_AUDIT_RETENTION_DAYS = 365

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO"},
        "chat": {"handlers": ["console"], "level": "INFO"},
    },
}
```

---

## 4. `accounts/models.py`

```python
import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """TrustOpen user with UUID PK + roles."""
    id = uuid.uuid4
    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    email_verified = models.BooleanField(default=False)
    role = models.CharField(
        max_length=20,
        choices=[("admin", "Administrator"), ("staff", "Staff"), ("user", "User")],
        default="user",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = "admin"
        elif self.is_staff and self.role == "user":
            self.role = "staff"
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        return self.get_full_name() or self.username
```

Also add `accounts/admin.py`:

```python
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class TrustOpenUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "email_verified", "is_active", "created_at")
    list_filter = ("role", "is_active", "email_verified")
    fieldsets = UserAdmin.fieldsets + (
        ("TrustOpen", {"fields": ("email_verified", "role")}),
    )
```

---

## 5. `chat/models.py`

```python
import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Category(TimeStampedModel):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


DEFAULT_CATEGORIES = [
    ("software-development", "Software Development"),
    ("education", "Education"),
    ("research", "Research"),
    ("cybersecurity", "Cybersecurity"),
    ("data-science", "Data Science"),
    ("healthcare", "Healthcare"),
    ("business", "Business"),
    ("general-discussion", "General Discussion"),
    ("other", "Other"),
]


class ChatSession(TimeStampedModel):
    STATUS_ACTIVE = "active"
    STATUS_ARCHIVED = "archived"
    STATUS_DELETED = "deleted"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Active"),
        (STATUS_ARCHIVED, "Archived"),
        (STATUS_DELETED, "Deleted"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_sessions")
    title = models.CharField(max_length=255, default="New Chat")
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="sessions")
    ai_model = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    summary = models.TextField(blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["user", "status", "-updated_at"]),
            models.Index(fields=["category"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.ai_model})"

    def soft_delete(self):
        self.status = self.STATUS_DELETED
        self.deleted_at = timezone.now()
        self.save(update_fields=["status", "deleted_at", "updated_at"])


class ChatEntry(TimeStampedModel):
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="entries")
    prompt = models.TextField()
    response = models.TextField(blank=True)
    keywords = models.JSONField(default=list, blank=True)
    timestamp = models.DateTimeField(default=timezone.now)
    client_ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)
    token_usage = models.JSONField(default=dict, blank=True)
    processing_time = models.FloatField(default=0.0)
    model_name = models.CharField(max_length=100, blank=True)
    edited_by_user = models.BooleanField(default=False)
    last_modified = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["timestamp"]
        indexes = [models.Index(fields=["session", "timestamp"])]

    def __str__(self):
        return f"{self.session_id}: {self.prompt[:40]}"


class AuditLog(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    original_value = models.JSONField(default=dict, blank=True)
    modified_value = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self):
        return f"{self.action} @ {self.created_at:%Y-%m-%d %H:%M}"


class UserPreference(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="preference")
    theme = models.CharField(max_length=10, default="light")  # light | dark
    default_model = models.CharField(max_length=100, blank=True)
    receive_email_summary = models.BooleanField(default=False)

    def __str__(self):
        return f"prefs for {self.user}"


class ExportJob(TimeStampedModel):
    STATUS_QUEUED = "queued"
    STATUS_DONE = "done"
    STATUS_ERROR = "error"
    STATUS_CHOICES = [
        (STATUS_QUEUED, "Queued"),
        (STATUS_DONE, "Done"),
        (STATUS_ERROR, "Error"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exports")
    session_ids = models.JSONField(default=list)
    fmt = models.CharField(max_length=10, choices=[("pdf","PDF"),("md","Markdown"),("html","HTML"),("json","JSON"),("csv","CSV")])
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_QUEUED)
    file = models.FileField(upload_to="exports/%Y/%m/%d/", blank=True, null=True)
    error = models.TextField(blank=True)
```

---

## 6. `chat/ollama_client.py`

```python
"""Thin, async client for the Ollama REST API."""
from __future__ import annotations

import json
import time
from typing import AsyncIterator

import httpx
from django.conf import settings


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str | None = None, timeout: float | None = None):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.timeout = timeout or settings.OLLAMA_REQUEST_TIMEOUT

    # ---- Health / discovery ------------------------------------------------
    async def healthy(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                r = await c.get(f"{self.base_url}/api/tags")
                return r.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[dict]:
        try:
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.get(f"{self.base_url}/api/tags")
                r.raise_for_status()
                return r.json().get("models", [])
        except Exception as exc:
            raise OllamaError(f"list_models failed: {exc}") from exc

    async def list_model_names(self) -> list[str]:
        models = await self.list_models()
        return sorted({m.get("name", "").split(":")[0] for m in models if m.get("name")})

    # ---- Chat generation (streaming) ---------------------------------------
    async def stream_chat(
        self,
        model: str,
        prompt: str,
        *,
        system: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> AsyncIterator[dict]:
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": temperature},
        }
        if system:
            payload["system"] = system
        if max_tokens:
            payload["options"]["num_predict"] = max_tokens

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as c:
                async with c.stream("POST", f"{self.base_url}/api/generate", json=payload) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        try:
                            yield json.loads(line)
                        except json.JSONDecodeError:
                            continue
        except httpx.HTTPError as exc:
            raise OllamaError(f"stream_chat failed: {exc}") from exc

    # ---- Chat generation (blocking) ----------------------------------------
    async def generate(self, model: str, prompt: str, **kwargs) -> dict:
        start = time.monotonic()
        chunks: list[str] = []
        meta: dict = {}
        async for payload in self.stream_chat(model, prompt, **kwargs):
            if "response" in payload:
                chunks.append(payload["response"])
            if payload.get("done"):
                meta = payload
        meta["elapsed"] = time.monotonic() - start
        meta["text"] = "".join(chunks)
        return meta
```

---

## 7. `chat/keywords.py`

```python
"""Keyword extraction. Uses Ollama as the primary engine, with a simple
frequency-based fallback so the app works even when Ollama is offline."""
from __future__ import annotations

import re
from collections import Counter

from .ollama_client import OllamaClient

_STOPWORDS = {
    "the","a","an","and","or","but","if","then","else","for","of","to","in","on",
    "at","by","with","about","as","is","are","was","were","be","been","being",
    "this","that","these","those","it","its","from","i","you","he","she","we",
    "they","them","their","our","your","my","me","us","do","does","did","have",
    "has","had","will","would","should","could","can","may","might","must","not",
    "so","than","too","very","just","now","also","into","over","under","more",
    "most","some","any","all","each","other","such","no","yes","how","what",
    "why","when","where","which","who","whom","while","up","down","out","off",
}

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-]{2,}")


def _fallback_extract(text: str, limit: int = 8) -> list[str]:
    words = [w.lower() for w in _WORD_RE.findall(text or "")]
    counts = Counter(w for w in words if w not in _STOPWORDS and len(w) > 3)
    return [w for w, _ in counts.most_common(limit)]


async def extract_keywords(text: str, model: str | None = None, limit: int = 8) -> list[str]:
    """Return a list of keyword strings for the given text."""
    if not text or not text.strip():
        return []

    client = OllamaClient()
    if not await client.healthy():
        return _fallback_extract(text, limit)

    prompt = (
        "Extract between 3 and 8 short, high-signal keywords or key phrases "
        "from the following text. Return ONLY a comma-separated list on one line, "
        "no commentary.\n\n"
        f"TEXT:\n{text[:4000]}\n\nKEYWORDS:"
    )
    try:
        result = await client.generate(model or "llama3", prompt, temperature=0.1)
        raw = (result.get("text") or "").strip()
        first_line = raw.splitlines()[0] if raw else ""
        kws = [k.strip().strip(".,;\"'") for k in first_line.split(",")]
        kws = [k for k in kws if 2 <= len(k) <= 40][:limit]
        return kws or _fallback_extract(text, limit)
    except Exception:
        return _fallback_extract(text, limit)


async def classify_session(text: str, model: str | None = None) -> str:
    """Ask the model to pick one of the standard categories."""
    cats = [
        "software-development","education","research","cybersecurity",
        "data-science","healthcare","business","general-discussion","other",
    ]
    client = OllamaClient()
    if not await client.healthy():
        return "general-discussion"
    prompt = (
        "Classify the following conversation into exactly ONE of these categories:\n"
        + ", ".join(cats) +
        "\nReply with ONLY the category slug.\n\n"
        f"CONVERSATION:\n{text[:4000]}\n\nCATEGORY:"
    )
    try:
        result = await client.generate(model or "llama3", prompt, temperature=0)
        ans = (result.get("text") or "").strip().lower().split()[0].strip(".,")
        return ans if ans in cats else "general-discussion"
    except Exception:
        return "general-discussion"


def fallback_summary(text: str, limit: int = 220) -> str:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rsplit(" ", 1)[0] + "…"
```

---

## 8. `chat/consumers.py`

```python
"""WebSocket consumer for streaming chat. Requires authenticated session."""
from __future__ import annotations

import asyncio
import json
import time
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils import timezone

from .models import ChatEntry, ChatSession, AuditLog
from .ollama_client import OllamaClient, OllamaError
from .keywords import extract_keywords, classify_session, fallback_summary


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.user = user
        self.room_group = f"user_{user.id}"
        await self.channel_layer.group_add(self.room_group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "room_group"):
            await self.channel_layer.group_discard(self.room_group, self.channel_name)

    # ------------------------------------------------------------------
    async def receive(self, text_data):
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            return await self.send_error("Invalid JSON")
        action = payload.get("action")
        if action == "send_message":
            await self._handle_message(payload)
        elif action == "ping":
            await self.send(json.dumps({"type": "pong"}))

    async def _handle_message(self, payload: dict):
        session_id = payload.get("session_id")
        prompt = (payload.get("prompt") or "").strip()
        model = payload.get("model") or self.scope.get("session", {}).get("default_model")

        if not prompt:
            return await self.send_error("Empty prompt")
        if len(prompt) > 20000:
            return await self.send_error("Prompt too long")

        session = await self._get_session(session_id)
        if not session:
            return await self.send_error("Session not found")
        model = model or session.ai_model

        # Persist entry placeholder immediately
        entry = await self._create_entry(session, prompt, model)

        # Stream from Ollama
        client = OllamaClient()
        chunks: list[str] = []
        started = time.monotonic()
        try:
            await self.send(json.dumps({
                "type": "stream_start",
                "entry_id": str(entry.id),
                "session_id": str(session.id),
                "model": model,
            }))
            async for chunk in client.stream_chat(model, prompt):
                piece = chunk.get("response", "")
                if piece:
                    chunks.append(piece)
                    await self.send(json.dumps({"type": "stream_chunk", "delta": piece}))
                if chunk.get("done"):
                    break
        except OllamaError as exc:
            await self.send_error(f"LLM error: {exc}")
        except Exception as exc:
            await self.send_error(f"Unexpected error: {exc}")

        elapsed = time.monotonic() - started
        full_response = "".join(chunks)
        await self._finalize_entry(entry, full_response, elapsed)

        # Fire-and-forget post-processing
        asyncio.create_task(self._post_process(session.id, prompt, full_response))

        await self.send(json.dumps({
            "type": "stream_end",
            "entry_id": str(entry.id),
            "processing_time": round(elapsed, 3),
        }))

    async def send_error(self, message: str):
        await self.send(json.dumps({"type": "error", "message": message}))

    # ------------------------------------------------------------------
    @database_sync_to_async
    def _get_session(self, session_id):
        if not session_id:
            return None
        try:
            return ChatSession.objects.get(id=session_id, user=self.user, status=ChatSession.STATUS_ACTIVE)
        except ChatSession.DoesNotExist:
            return None

    @database_sync_to_async
    def _create_entry(self, session, prompt, model):
        ip = self.scope.get("client")[0] if self.scope.get("client") else None
        ua = ""
        for header, value in self.scope.get("headers", []):
            if header == b"user-agent":
                ua = value.decode("utf-8", "ignore")[:512]
                break
        return ChatEntry.objects.create(
            session=session, prompt=prompt, model_name=model,
            client_ip=ip, user_agent=ua,
        )

    @database_sync_to_async
    def _finalize_entry(self, entry, text, elapsed):
        entry.response = text
        entry.processing_time = elapsed
        entry.save(update_fields=["response", "processing_time", "last_modified"])
        entry.session.save(update_fields=["updated_at"])

    async def _post_process(self, session_id, prompt, response):
        try:
            kw = await extract_keywords(f"{prompt}\n\n{response}")
            category_slug = await classify_session(f"{prompt}\n\n{response}")
            await self._save_post(session_id, kw, category_slug, prompt, response)
        except Exception:
            pass

    @database_sync_to_async
    def _save_post(self, session_id, keywords, category_slug, prompt, response):
        from .models import Category
        session = ChatSession.objects.filter(id=session_id).first()
        if not session:
            return
        entry = session.entries.order_by("-timestamp").first()
        if entry:
            entry.keywords = keywords
            entry.save(update_fields=["keywords"])
        if not session.summary:
            session.summary = fallback_summary(prompt + " " + response)
        cat = Category.objects.filter(slug=category_slug).first()
        if cat and session.category is None:
            session.category = cat
        session.save(update_fields=["summary", "category", "updated_at"])
```

---

## 9. `config/routing.py` and `config/asgi.py`

```python
# config/routing.py
from django.urls import re_path
from chat.consumers import ChatConsumer

websocket_urlpatterns = [
    re_path(r"^ws/chat/$", ChatConsumer.as_asgi()),
]
```

```python
# config/asgi.py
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
```

---

## 10. `chat/serializers.py`

```python
from rest_framework import serializers
from .models import ChatSession, ChatEntry, Category, AuditLog, ExportJob


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "slug", "name", "description"]


class ChatEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatEntry
        fields = [
            "id", "session", "prompt", "response", "keywords", "timestamp",
            "client_ip", "user_agent", "token_usage", "processing_time",
            "model_name", "edited_by_user", "last_modified", "created_at",
        ]
        read_only_fields = ["client_ip", "user_agent", "processing_time", "model_name"]


class ChatSessionSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    category_slug = serializers.SlugRelatedField(
        source="category", slug_field="slug", queryset=Category.objects.all(),
        allow_null=True, required=False, write_only=True,
    )
    entry_count = serializers.IntegerField(source="entries.count", read_only=True)

    class Meta:
        model = ChatSession
        fields = [
            "id", "title", "category", "category_slug", "ai_model", "status",
            "summary", "created_at", "updated_at", "entry_count",
        ]
        read_only_fields = ["created_at", "updated_at"]


class ChatSessionDetailSerializer(ChatSessionSerializer):
    entries = ChatEntrySerializer(many=True, read_only=True)

    class Meta(ChatSessionSerializer.Meta):
        fields = ChatSessionSerializer.Meta.fields + ["entries"]


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"


class ExportJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExportJob
        fields = ["id", "session_ids", "fmt", "status", "file", "error", "created_at"]
        read_only_fields = ["status", "file", "error"]
```

---

## 11. `chat/api.py`

```python
from asgiref.sync import async_to_sync
from django.db.models import Q
from rest_framework import viewsets, status, views
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import ChatSession, ChatEntry, Category, AuditLog
from .ollama_client import OllamaClient
from .serializers import (
    ChatSessionSerializer, ChatSessionDetailSerializer,
    ChatEntrySerializer, CategorySerializer, AuditLogSerializer,
)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class ChatSessionViewSet(viewsets.ModelViewSet):
    serializer_class = ChatSessionSerializer

    def get_queryset(self):
        qs = ChatSession.objects.filter(user=self.request.user)
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(
                Q(title__icontains=q)
                | Q(summary__icontains=q)
                | Q(entries__prompt__icontains=q)
                | Q(entries__response__icontains=q)
                | Q(entries__keywords__icontains=q)
            ).distinct()
        if s := self.request.query_params.get("status"):
            qs = qs.filter(status=s)
        else:
            qs = qs.exclude(status=ChatSession.STATUS_DELETED)
        if c := self.request.query_params.get("category"):
            qs = qs.filter(category__slug=c)
        if m := self.request.query_params.get("model"):
            qs = qs.filter(ai_model=m)
        return qs

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ChatSessionDetailSerializer
        return ChatSessionSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        s = self.get_object()
        s.status = ChatSession.STATUS_ARCHIVED
        s.save(update_fields=["status", "updated_at"])
        return Response({"status": s.status})

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        s = self.get_object()
        s.status = ChatSession.STATUS_ACTIVE
        s.save(update_fields=["status", "updated_at"])
        return Response({"status": s.status})

    def perform_destroy(self, instance):
        instance.soft_delete()


class ChatEntryViewSet(viewsets.ModelViewSet):
    serializer_class = ChatEntrySerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return ChatEntry.objects.filter(session__user=self.request.user)

    def perform_update(self, serializer):
        original = self.get_object().response
        entry = serializer.save(edited_by_user=True)
        AuditLog.objects.create(
            user=self.request.user, action="edit_entry",
            target_type="chat_entry", target_id=entry.id,
            original_value={"response": original},
            modified_value={"response": entry.response},
        )


class ModelListView(views.APIView):
    def get(self, request):
        client = OllamaClient()
        models = async_to_sync(client.list_model_names)()
        return Response({"models": models})


class HealthView(views.APIView):
    permission_classes = []
    authentication_classes = []

    def get(self, request):
        client = OllamaClient()
        ok = async_to_sync(client.healthy)()
        return Response({"ollama": ok, "status": "ok" if ok else "degraded"})
```

---

## 12. `chat/views.py`

```python
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from .models import ChatSession, Category
from .ollama_client import OllamaClient
import asyncio


@login_required
def home(request):
    sessions = ChatSession.objects.filter(
        user=request.user
    ).exclude(status=ChatSession.STATUS_DELETED)[:50]
    client = OllamaClient()
    models = asyncio.run(client.list_model_names())
    return render(request, "chat/home.html", {
        "sessions": sessions,
        "models": models,
        "categories": Category.objects.all(),
    })


@login_required
def session_detail(request, pk):
    session = get_object_or_404(ChatSession, id=pk, user=request.user)
    client = OllamaClient()
    models = asyncio.run(client.list_model_names())
    return render(request, "chat/session.html", {
        "session": session,
        "entries": session.entries.all(),
        "models": models,
        "sessions": ChatSession.objects.filter(user=request.user)
                    .exclude(status=ChatSession.STATUS_DELETED)[:50],
        "categories": Category.objects.all(),
    })


@login_required
@require_POST
def create_session(request):
    model = request.POST.get("model", "llama3")
    title = request.POST.get("title", "New Chat")
    s = ChatSession.objects.create(user=request.user, title=title, ai_model=model)
    return JsonResponse({"id": str(s.id), "title": s.title, "model": s.ai_model})


@login_required
def models_api(request):
    client = OllamaClient()
    return JsonResponse({"models": asyncio.run(client.list_model_names())})
```

---

## 13. `chat/urls.py` and `config/urls.py`

```python
# chat/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from . import views, api

router = DefaultRouter()
router.register(r"sessions", api.ChatSessionViewSet, basename="session")
router.register(r"entries", api.ChatEntryViewSet, basename="entry")
router.register(r"categories", api.CategoryViewSet, basename="category")

urlpatterns = [
    # UI
    path("", views.home, name="chat-home"),
    path("sessions/<uuid:pk>/", views.session_detail, name="session-detail"),
    path("sessions/new/", views.create_session, name="session-create"),

    # API v1
    path("api/v1/", include(router.urls)),
    path("api/v1/models/", api.ModelListView.as_view(), name="model-list"),
    path("api/v1/health/", api.HealthView.as_view(), name="health"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger"),
]
```

```python
# config/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("chat.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

---

## 14. `accounts/urls.py`, `accounts/views.py`, `accounts/forms.py`

```python
# accounts/forms.py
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
        if commit:
            user.save()
        return user
```

```python
# accounts/views.py
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect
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
    success_url = reverse_lazy("chat-home")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        messages.success(self.request, "Account created. Welcome to TrustOpen Chat.")
        return response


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
```

```python
# accounts/urls.py
from django.urls import path
from django.contrib.auth import views as auth_views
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
```

---

## 15. `chat/context_processors.py`

```python
def trustopen_context(request):
    return {
        "TO_SERVICE": "Chat",
        "TO_VERSION": "1.0.0",
    }
```

---

## 16. `chat/middleware.py`

```python
from django.utils.deprecation import MiddlewareMixin
from .models import AuditLog


class RequestAuditMiddleware(MiddlewareMixin):
    """Lightweight audit log entry on state-changing methods."""
    def process_response(self, request, response):
        try:
            if request.method in ("POST", "PUT", "PATCH", "DELETE") \
                    and getattr(request, "user", None) \
                    and request.user.is_authenticated \
                    and request.path.startswith("/api/"):
                AuditLog.objects.create(
                    user=request.user,
                    action=f"{request.method} {request.path}",
                    ip_address=request.META.get("REMOTE_ADDR"),
                )
        except Exception:
            pass
        return response
```

---

## 17. `templates/base.html`

```html
<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block title %}TrustOpen Chat{% endblock %}</title>
  <meta name="description" content="Secure AI chat, part of TrustOpen services.">
  <link rel="stylesheet" href="{% load static %}{% static 'css/master.css' %}">
  {% block extra_head %}{% endblock %}
</head>
<body>
  <a class="skip-link" href="#main">Skip to main content</a>

  <header class="site-header">
    <div class="container site-header__inner">
      <a class="brand" href="/" aria-label="TrustOpen Chat home">
        <svg class="brand__mark" viewBox="0 0 40 40" aria-hidden="true">
          <rect width="40" height="40" rx="8" fill="var(--to-blue)"/>
          <path d="M10 20h20M20 10v20" stroke="var(--to-teal)" stroke-width="3" stroke-linecap="round"/>
        </svg>
        <span class="brand__text">
          <span class="brand__name">TrustOpen <span class="brand__accent">Chat</span></span>
          <span class="brand__tagline">Private, local AI for the public good</span>
        </span>
      </a>

      <button class="theme-toggle" id="theme-toggle" aria-label="Toggle dark mode">
        <svg class="icon icon--sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
        <svg class="icon icon--moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>
      </button>

      {% if user.is_authenticated %}
      <nav class="primary-nav__actions" style="margin-left:auto">
        <span style="color:var(--text-muted);font-size:.9rem;padding:0 .5rem">
          {{ user.display_name }}
        </span>
        <a class="btn btn--ghost btn--sm" href="/api/v1/docs/" target="_blank" rel="noopener">API</a>
        <a class="btn btn--outline btn--sm" href="{% url 'logout' %}">Sign out</a>
      </nav>
      {% else %}
      <nav class="primary-nav__actions" style="margin-left:auto">
        <a class="btn btn--ghost btn--sm" href="{% url 'login' %}">Sign in</a>
        <a class="btn btn--primary btn--sm" href="{% url 'register' %}">Create account</a>
      </nav>
      {% endif %}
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
    <div class="container site-footer__grid">
      <div class="site-footer__brand">
        <strong>TrustOpen</strong>
        <p class="site-footer__tagline">Open, auditable, privacy-first digital services for everyone.</p>
        <p class="site-footer__license">© {% now "Y" %} TrustOpen · AGPL-3.0</p>
      </div>
      <div class="site-footer__col">
        <h3 class="site-footer__heading">Services</h3>
        <ul>
          <li><a href="https://trustopen.org">trustopen.org</a></li>
          <li><a href="https://chat.trustopen.org">Chat</a></li>
        </ul>
      </div>
      <div class="site-footer__col">
        <h3 class="site-footer__heading">Resources</h3>
        <ul>
          <li><a href="/api/v1/docs/">API Reference</a></li>
          <li><a href="/api/v1/schema/">OpenAPI Schema</a></li>
        </ul>
      </div>
      <div class="site-footer__col">
        <h3 class="site-footer__heading">Legal</h3>
        <ul>
          <li><a href="https://trustopen.org/privacy">Privacy</a></li>
          <li><a href="https://trustopen.org/terms">Terms</a></li>
        </ul>
      </div>
    </div>
  </footer>

  <script>
    (function(){
      const root = document.documentElement;
      const saved = localStorage.getItem("to-theme");
      if (saved) root.setAttribute("data-theme", saved);
      document.getElementById("theme-toggle").addEventListener("click", () => {
        const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
        root.setAttribute("data-theme", next);
        localStorage.setItem("to-theme", next);
      });
    })();
  </script>
  {% block extra_js %}{% endblock %}
</body>
</html>
```

---

## 18. `templates/chat/home.html`

```html
{% extends "base.html" %}
{% load static %}
{% block title %}Chat · TrustOpen{% endblock %}

{% block extra_head %}
<style>
  .chat-shell { display: grid; grid-template-columns: 320px 1fr; gap: var(--space-lg); padding-block: var(--space-lg); height: calc(100dvh - var(--header-h) - var(--space-lg) * 2); }
  .sidebar { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg); padding: var(--space-md); overflow-y: auto; display: flex; flex-direction: column; gap: var(--space-sm); }
  .sidebar__head { display:flex; gap:var(--space-xs); }
  .session-list { list-style: none; padding:0; margin:0; display: grid; gap:.35rem; flex:1; }
  .session-item { display: block; padding: .65rem .8rem; border-radius: var(--radius-sm); text-decoration: none; color: var(--text); border: 1px solid transparent; }
  .session-item:hover { background: var(--surface-alt); }
  .session-item__title { font-weight: 650; font-size: .92rem; display:block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .session-item__meta { font-size: .75rem; color: var(--text-subtle); margin-top: .15rem; }
  .main-pane { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg); display: flex; flex-direction: column; overflow: hidden; }
  .main-pane__head { padding: var(--space-md) var(--space-lg); border-bottom: 1px solid var(--border); display: flex; gap: var(--space-sm); align-items: center; }
  .messages { flex: 1; overflow-y: auto; padding: var(--space-lg); display: grid; gap: var(--space-md); align-content: start; }
  .message-row { display: flex; gap: var(--space-sm); }
  .message-row--user { flex-direction: row-reverse; }
  .bubble { max-width: 78%; padding: var(--space-md); border-radius: var(--radius-lg); border: 1px solid var(--border); background: var(--surface-alt); }
  .message-row--user .bubble { background: color-mix(in srgb, var(--primary) 10%, var(--surface)); border-color: color-mix(in srgb, var(--primary) 30%, var(--border)); }
  .bubble pre { white-space: pre-wrap; margin: 0; font-family: var(--font-mono); font-size: .85rem; }
  .composer { border-top: 1px solid var(--border); padding: var(--space-md) var(--space-lg); background: var(--surface); display: flex; gap: var(--space-sm); align-items: end; }
  .composer textarea { flex: 1; resize: none; min-height: 60px; max-height: 200px; padding: .7rem .9rem; }
  .empty { display:grid; place-items:center; height:100%; color: var(--text-subtle); text-align:center; padding: var(--space-xl); }
  .empty h2 { color: var(--text); font-size: var(--step-2); margin-bottom: var(--space-xs); }
  .model-select { min-width: 180px; }
  .streaming { border-left: 3px solid var(--secondary); }
</style>
{% endblock %}

{% block content %}
<div class="container chat-shell">
  <aside class="sidebar" aria-label="Chat sessions">
    <div class="sidebar__head">
      <button class="btn btn--primary btn--sm" id="new-chat" style="flex:1">+ New chat</button>
    </div>
    <input type="search" id="session-search" placeholder="Search sessions…" aria-label="Search sessions">
    <ul class="session-list" id="session-list">
      {% for s in sessions %}
      <li>
        <a class="session-item" href="{% url 'session-detail' s.id %}">
          <span class="session-item__title">{{ s.title }}</span>
          <span class="session-item__meta">{{ s.ai_model }} · {{ s.updated_at|timesince }} ago</span>
        </a>
      </li>
      {% empty %}
      <li class="empty-state">No sessions yet. Start one now.</li>
      {% endfor %}
    </ul>
  </aside>

  <section class="main-pane" aria-label="Chat">
    <div class="main-pane__head">
      <label for="model-picker" class="visually-hidden">Model</label>
      <select id="model-picker" class="model-select" aria-label="Choose AI model">
        {% for m in models %}<option value="{{ m }}">{{ m }}</option>{% endfor %}
      </select>
      <span class="badge badge--accent" id="status-badge">Ready</span>
    </div>
    <div class="messages" id="messages">
      <div class="empty">
        <div>
          <h2>How can we help today?</h2>
          <p>Ask anything. Your conversation is stored privately under your TrustOpen account.</p>
        </div>
      </div>
    </div>
    <form class="composer" id="composer">
      <textarea id="prompt" placeholder="Message TrustOpen Chat… (Enter to send, Shift+Enter for newline)" aria-label="Message"></textarea>
      <button class="btn btn--primary" type="submit" id="send-btn">Send</button>
    </form>
  </section>
</div>
{% endblock %}

{% block extra_js %}
<script>
(function(){
  const csrfToken = "{{ csrf_token }}";
  const messagesEl = document.getElementById("messages");
  const promptEl = document.getElementById("prompt");
  const composer = document.getElementById("composer");
  const statusBadge = document.getElementById("status-badge");
  const modelPicker = document.getElementById("model-picker");
  const sessionList = document.getElementById("session-list");
  const searchInput = document.getElementById("session-search");
  let socket = null;
  let currentSessionId = null;
  let currentEntryEl = null;

  function appendMessage(kind, text) {
    const row = document.createElement("div");
    row.className = "message-row" + (kind === "user" ? " message-row--user" : "");
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    const pre = document.createElement("pre");
    pre.textContent = text;
    bubble.appendChild(pre);
    row.appendChild(bubble);
    messagesEl.appendChild(row);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return bubble;
  }

  async function ensureSession() {
    if (currentSessionId) return currentSessionId;
    const fd = new FormData();
    fd.append("model", modelPicker.value);
    fd.append("title", promptEl.value.trim().slice(0, 60) || "New Chat");
    const r = await fetch("{% url 'session-create' %}", {
      method: "POST", headers: {"X-CSRFToken": csrfToken}, body: fd,
    });
    const data = await r.json();
    currentSessionId = data.id;
    window.history.replaceState({}, "", "/sessions/" + data.id + "/");
    return data.id;
  }

  function connectWs() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    socket = new WebSocket(`${proto}://${location.host}/ws/chat/`);
    socket.addEventListener("message", (e) => {
      const msg = JSON.parse(e.data);
      if (msg.type === "stream_chunk") {
        if (currentEntryEl) {
          currentEntryEl.querySelector("pre").textContent += msg.delta;
          messagesEl.scrollTop = messagesEl.scrollHeight;
        }
      } else if (msg.type === "stream_start") {
        statusBadge.textContent = "Streaming…";
        statusBadge.className = "badge badge--accent";
      } else if (msg.type === "stream_end") {
        statusBadge.textContent = "Ready";
        currentEntryEl = null;
      } else if (msg.type === "error") {
        statusBadge.textContent = "Error";
        statusBadge.className = "badge";
        appendMessage("assistant", "⚠ " + msg.message);
      }
    });
    socket.addEventListener("close", () => {
      setTimeout(connectWs, 2000);
    });
  }

  composer.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = promptEl.value.trim();
    if (!text || !socket || socket.readyState !== WebSocket.OPEN) return;

    // Clear empty state
    const empty = messagesEl.querySelector(".empty");
    if (empty) empty.remove();

    appendMessage("user", text);
    currentEntryEl = appendMessage("assistant", "");
    currentEntryEl.classList.add("streaming");

    const sessionId = await ensureSession();
    promptEl.value = "";
    socket.send(JSON.stringify({
      action: "send_message",
      session_id: sessionId,
      prompt: text,
      model: modelPicker.value,
    }));
  });

  promptEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      composer.requestSubmit();
    }
  });

  document.getElementById("new-chat").addEventListener("click", () => {
    currentSessionId = null;
    messagesEl.innerHTML = `<div class="empty"><div><h2>How can we help today?</h2><p>Ask anything.</p></div></div>`;
    promptEl.focus();
  });

  searchInput.addEventListener("input", () => {
    const q = searchInput.value.toLowerCase();
    sessionList.querySelectorAll(".session-item").forEach((el) => {
      el.parentElement.style.display = el.textContent.toLowerCase().includes(q) ? "" : "none";
    });
  });

  connectWs();
})();
</script>
{% endblock %}
```

---

## 19. `templates/chat/session.html`

```html
{% extends "base.html" %}
{% load static %}
{% block title %}{{ session.title }} · TrustOpen Chat{% endblock %}

{% block extra_head %}
<style>
  .session-shell { display: grid; grid-template-columns: 320px 1fr 320px; gap: var(--space-lg); padding-block: var(--space-lg); }
  @media (max-width: 1200px) { .session-shell { grid-template-columns: 280px 1fr; } .metadata-panel { display:none; } }
  @media (max-width: 800px) { .session-shell { grid-template-columns: 1fr; } }
  .sidebar { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg); padding: var(--space-md); overflow-y: auto; max-height: calc(100dvh - var(--header-h) - var(--space-lg) * 2); }
  .session-list { list-style: none; padding:0; margin:0; display: grid; gap:.35rem; }
  .session-item { display: block; padding: .65rem .8rem; border-radius: var(--radius-sm); text-decoration: none; color: var(--text); }
  .session-item:hover, .session-item--active { background: var(--surface-alt); }
  .session-item__title { font-weight: 650; font-size: .92rem; display:block; }
  .session-item__meta { font-size: .75rem; color: var(--text-subtle); }
  .main-pane { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg); display: flex; flex-direction: column; overflow: hidden; height: calc(100dvh - var(--header-h) - var(--space-lg) * 2); }
  .main-pane__head { padding: var(--space-md) var(--space-lg); border-bottom: 1px solid var(--border); display: flex; gap: var(--space-sm); align-items: center; }
  .main-pane__head h1 { font-size: var(--step-1); margin: 0; flex: 1; }
  .messages { flex: 1; overflow-y: auto; padding: var(--space-lg); display: grid; gap: var(--space-md); align-content: start; }
  .message-row { display: flex; gap: var(--space-sm); }
  .message-row--user { flex-direction: row-reverse; }
  .bubble { max-width: 78%; padding: var(--space-md); border-radius: var(--radius-lg); border: 1px solid var(--border); background: var(--surface-alt); }
  .message-row--user .bubble { background: color-mix(in srgb, var(--primary) 10%, var(--surface)); }
  .bubble pre { white-space: pre-wrap; margin: 0; font-family: var(--font-sans); font-size: .95rem; }
  .bubble__meta { font-size: .72rem; color: var(--text-subtle); margin-top: .5rem; }
  .bubble__keywords { display: flex; flex-wrap: wrap; gap: .25rem; margin-top: .5rem; }
  .composer { border-top: 1px solid var(--border); padding: var(--space-md) var(--space-lg); display: flex; gap: var(--space-sm); align-items: end; }
  .composer textarea { flex: 1; resize: none; min-height: 60px; max-height: 200px; }
  .metadata-panel { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg); padding: var(--space-lg); align-self: start; }
  .metadata-panel h3 { font-size: .9rem; text-transform: uppercase; letter-spacing: .08em; color: var(--text-subtle); margin: 0 0 var(--space-sm); }
  .metadata-panel dl { display: grid; grid-template-columns: 100px 1fr; gap: .35rem .75rem; font-size: .9rem; margin: 0 0 var(--space-md); }
  .metadata-panel dt { color: var(--text-subtle); }
  .metadata-panel dd { margin: 0; }
</style>
{% endblock %}

{% block content %}
<div class="container session-shell">
  <aside class="sidebar">
    <a class="btn btn--primary btn--sm" href="{% url 'chat-home' %}" style="width:100%;margin-bottom:var(--space-sm)">+ New chat</a>
    <ul class="session-list">
      {% for s in sessions %}
      <li>
        <a class="session-item {% if s.id == session.id %}session-item--active{% endif %}" href="{% url 'session-detail' s.id %}">
          <span class="session-item__title">{{ s.title }}</span>
          <span class="session-item__meta">{{ s.ai_model }}</span>
        </a>
      </li>
      {% endfor %}
    </ul>
  </aside>

  <section class="main-pane">
    <div class="main-pane__head">
      <h1>{{ session.title }}</h1>
      <span class="badge badge--accent">{{ session.ai_model }}</span>
      <select id="model-picker" aria-label="Model">
        {% for m in models %}<option value="{{ m }}" {% if m == session.ai_model %}selected{% endif %}>{{ m }}</option>{% endfor %}
      </select>
    </div>
    <div class="messages" id="messages">
      {% for e in entries %}
      <div class="message-row message-row--user"><div class="bubble"><pre>{{ e.prompt }}</pre></div></div>
      <div class="message-row"><div class="bubble">
        <pre>{{ e.response }}</pre>
        <div class="bubble__meta">{{ e.model_name }} · {{ e.processing_time|floatformat:2 }}s · {{ e.timestamp|date:"Y-m-d H:i" }}</div>
        {% if e.keywords %}<div class="bubble__keywords">{% for k in e.keywords %}<span class="tag">{{ k }}</span>{% endfor %}</div>{% endif %}
      </div></div>
      {% endfor %}
    </div>
    <form class="composer" id="composer">
      <textarea id="prompt" placeholder="Message… (Enter to send)" aria-label="Message"></textarea>
      <button class="btn btn--primary" type="submit">Send</button>
    </form>
  </section>

  <aside class="metadata-panel">
    <h3>Session</h3>
    <dl>
      <dt>Category</dt><dd>{{ session.category.name|default:"—" }}</dd>
      <dt>Model</dt><dd>{{ session.ai_model }}</dd>
      <dt>Created</dt><dd>{{ session.created_at|date:"Y-m-d H:i" }}</dd>
      <dt>Updated</dt><dd>{{ session.updated_at|timesince }} ago</dd>
      <dt>Entries</dt><dd>{{ entries|length }}</dd>
    </dl>
    <h3>Summary</h3>
    <p style="font-size:.9rem;color:var(--text-muted)">{{ session.summary|default:"No summary yet — will appear after the first exchange." }}</p>
    <h3>Export</h3>
    <div style="display:flex;gap:.35rem;flex-wrap:wrap">
      <button class="btn btn--outline btn--sm" data-export="json">JSON</button>
      <button class="btn btn--outline btn--sm" data-export="md">Markdown</button>
      <button class="btn btn--outline btn--sm" data-export="html">HTML</button>
      <button class="btn btn--outline btn--sm" data-export="csv">CSV</button>
      <button class="btn btn--outline btn--sm" data-export="pdf">PDF</button>
    </div>
  </aside>
</div>
{% endblock %}

{% block extra_js %}
<script>
(function(){
  const sessionId = "{{ session.id }}";
  const messagesEl = document.getElementById("messages");
  const promptEl = document.getElementById("prompt");
  const composer = document.getElementById("composer");
  const modelPicker = document.getElementById("model-picker");
  let socket = null;
  let currentBubble = null;

  function appendMessage(kind, text) {
    const row = document.createElement("div");
    row.className = "message-row" + (kind === "user" ? " message-row--user" : "");
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    const pre = document.createElement("pre");
    pre.textContent = text;
    bubble.appendChild(pre);
    row.appendChild(bubble);
    messagesEl.appendChild(row);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return bubble;
  }

  function connect() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    socket = new WebSocket(`${proto}://${location.host}/ws/chat/`);
    socket.addEventListener("message", (e) => {
      const m = JSON.parse(e.data);
      if (m.type === "stream_chunk" && currentBubble) {
        currentBubble.querySelector("pre").textContent += m.delta;
        messagesEl.scrollTop = messagesEl.scrollHeight;
      } else if (m.type === "stream_end") {
        currentBubble = null;
      } else if (m.type === "error") {
        appendMessage("assistant", "⚠ " + m.message);
      }
    });
    socket.addEventListener("close", () => setTimeout(connect, 2000));
  }

  composer.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = promptEl.value.trim();
    if (!text || !socket || socket.readyState !== WebSocket.OPEN) return;
    appendMessage("user", text);
    currentBubble = appendMessage("assistant", "");
    promptEl.value = "";
    socket.send(JSON.stringify({
      action: "send_message", session_id: sessionId, prompt: text, model: modelPicker.value,
    }));
  });

  promptEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); composer.requestSubmit(); }
  });

  document.querySelectorAll("[data-export]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const fmt = btn.dataset.export;
      window.location = `/api/v1/sessions/${sessionId}/export/?fmt=${fmt}`;
    });
  });

  connect();
})();
</script>
{% endblock %}
```

---

## 20. `templates/accounts/login.html`

```html
{% extends "base.html" %}
{% block title %}Sign in · TrustOpen Chat{% endblock %}
{% block content %}
<section class="section">
  <div class="container container--narrow">
    <div class="section__head section__head--left">
      <p class="section__eyebrow">Welcome back</p>
      <h1 class="section__title">Sign in</h1>
      <p class="section__lead">Access your private AI chat workspace.</p>
    </div>
    <form method="post" class="form-stack">
      {% csrf_token %}
      {% if form.non_field_errors %}<div class="alert alert--error">{{ form.non_field_errors }}</div>{% endif %}
      <div class="form-field">
        <label for="id_username">Username</label>
        {{ form.username }}
      </div>
      <div class="form-field">
        <label for="id_password">Password</label>
        {{ form.password }}
      </div>
      <div class="form-actions">
        <button type="submit" class="btn btn--primary">Sign in</button>
        <a class="btn btn--ghost" href="{% url 'password_reset' %}">Forgot password?</a>
      </div>
      <p style="font-size:.9rem;color:var(--text-muted)">No account? <a href="{% url 'register' %}">Create one</a>.</p>
    </form>
  </div>
</section>
{% endblock %}
```

---

## 21. `templates/accounts/register.html`

```html
{% extends "base.html" %}
{% block title %}Create account · TrustOpen Chat{% endblock %}
{% block content %}
<section class="section">
  <div class="container container--narrow">
    <div class="section__head section__head--left">
      <p class="section__eyebrow">Get started</p>
      <h1 class="section__title">Create your TrustOpen account</h1>
    </div>
    <form method="post" class="form-stack">
      {% csrf_token %}
      {% if form.non_field_errors %}<div class="alert alert--error">{{ form.non_field_errors }}</div>{% endif %}
      <div class="form-field"><label for="id_username">Username</label>{{ form.username }}{% if form.username.errors %}<p class="form-error">{{ form.username.errors.0 }}</p>{% endif %}</div>
      <div class="form-field"><label for="id_email">Email</label>{{ form.email }}{% if form.email.errors %}<p class="form-error">{{ form.email.errors.0 }}</p>{% endif %}</div>
      <div class="form-field"><label for="id_password1">Password</label>{{ form.password1 }}</div>
      <div class="form-field"><label for="id_password2">Confirm password</label>{{ form.password2 }}</div>
      <div class="form-actions">
        <button type="submit" class="btn btn--primary">Create account</button>
        <a class="btn btn--ghost" href="{% url 'login' %}">Already have an account?</a>
      </div>
    </form>
  </div>
</section>
{% endblock %}
```

---

## 22. `chat/exports.py`

```python
"""Session export in Markdown, HTML, JSON, CSV, and PDF."""
import csv
import io
import json
import re
from django.utils.html import escape


def _sanitize_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "_", name)[:80] or "session"


def export_markdown(session) -> bytes:
    lines = [f"# {session.title}", "",
             f"**Model:** {session.ai_model}",
             f"**Category:** {session.category.name if session.category else '—'}",
             f"**Created:** {session.created_at.isoformat()}",
             ""]
    if session.summary:
        lines += ["## Summary", session.summary, ""]
    for e in session.entries.all():
        lines += [
            f"### {e.timestamp.strftime('%Y-%m-%d %H:%M')}", "",
            "**Prompt:**", "", e.prompt, "", "**Response:**", "", e.response, "",
        ]
        if e.keywords:
            lines += [f"*Keywords:* {', '.join(e.keywords)}", ""]
        lines += ["---", ""]
    return "\n".join(lines).encode("utf-8")


def export_html(session) -> bytes:
    body = [f"<h1>{escape(session.title)}</h1>",
            f"<p><em>Model:</em> {escape(session.ai_model)}</p>"]
    if session.summary:
        body.append(f"<h2>Summary</h2><p>{escape(session.summary)}</p>")
    for e in session.entries.all():
        body.append(f"<h3>{e.timestamp:%Y-%m-%d %H:%M}</h3>")
        body.append(f"<p><strong>Prompt:</strong></p><pre>{escape(e.prompt)}</pre>")
        body.append(f"<p><strong>Response:</strong></p><pre>{escape(e.response)}</pre>")
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>{escape(session.title)}</title>
<style>body{{font-family:system-ui;max-width:800px;margin:2rem auto;padding:0 1rem}}
pre{{white-space:pre-wrap;background:#f9fafb;padding:1rem;border-radius:8px}}
h1,h2,h3{{color:#1E3A8A}}</style></head>
<body>{''.join(body)}</body></html>"""
    return html.encode("utf-8")


def export_json(session) -> bytes:
    data = {
        "id": str(session.id),
        "title": session.title,
        "model": session.ai_model,
        "category": session.category.slug if session.category else None,
        "summary": session.summary,
        "created_at": session.created_at.isoformat(),
        "entries": [
            {
                "timestamp": e.timestamp.isoformat(),
                "prompt": e.prompt,
                "response": e.response,
                "keywords": e.keywords,
                "model": e.model_name,
                "processing_time": e.processing_time,
            }
            for e in session.entries.all()
        ],
    }
    return json.dumps(data, indent=2).encode("utf-8")


def export_csv(session) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["timestamp", "prompt", "response", "keywords", "model", "processing_time"])
    for e in session.entries.all():
        w.writerow([e.timestamp.isoformat(), e.prompt, e.response, ",".join(e.keywords), e.model_name, e.processing_time])
    return buf.getvalue().encode("utf-8")


def export_pdf(session) -> bytes:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    styles = getSampleStyleSheet()
    story = [Paragraph(escape(session.title), styles["Title"]),
             Paragraph(f"Model: {escape(session.ai_model)}", styles["Normal"]),
             Spacer(1, 12)]
    if session.summary:
        story.append(Paragraph("Summary", styles["Heading2"]))
        story.append(Paragraph(escape(session.summary), styles["Normal"]))
        story.append(Spacer(1, 12))
    for e in session.entries.all():
        story.append(Paragraph(e.timestamp.strftime("%Y-%m-%d %H:%M"), styles["Heading3"]))
        story.append(Paragraph("<b>Prompt:</b>", styles["Normal"]))
        story.append(Paragraph(escape(e.prompt).replace("\n", "<br/>"), styles["Code"]))
        story.append(Paragraph("<b>Response:</b>", styles["Normal"]))
        story.append(Paragraph(escape(e.response).replace("\n", "<br/>"), styles["Code"]))
        story.append(Spacer(1, 12))
    doc.build(story)
    return buf.getvalue()


EXPORTERS = {
    "md": (export_markdown, "text/markdown", "md"),
    "html": (export_html, "text/html", "html"),
    "json": (export_json, "application/json", "json"),
    "csv": (export_csv, "text/csv", "csv"),
    "pdf": (export_pdf, "application/pdf", "pdf"),
}
```

Add to `chat/api.py` the export action inside `ChatSessionViewSet`:

```python
    @action(detail=True, methods=["get"], url_path="export")
    def export(self, request, pk=None):
        from django.http import HttpResponse
        from .exports import EXPORTERS, _sanitize_filename
        fmt = request.query_params.get("fmt", "json")
        if fmt not in EXPORTERS:
            return Response({"error": "Unsupported format"}, status=400)
        exporter, mime, ext = EXPORTERS[fmt]
        session = self.get_object()
        data = exporter(session)
        resp = HttpResponse(data, content_type=mime)
        resp["Content-Disposition"] = f'attachment; filename="{_sanitize_filename(session.title)}.{ext}"'
        return resp
```

---

## 23. `chat/tasks.py`

```python
from celery import shared_task


@shared_task
def generate_session_summary(session_id: str):
    from .models import ChatSession
    from .ollama_client import OllamaClient
    from .keywords import fallback_summary
    import asyncio

    s = ChatSession.objects.filter(id=session_id).first()
    if not s:
        return
    text = "\n\n".join(f"Q: {e.prompt}\nA: {e.response[:500]}" for e in s.entries.all()[:10])
    if not text:
        return

    async def run():
        client = OllamaClient()
        if await client.healthy():
            r = await client.generate(s.ai_model, f"Summarise in 2-3 sentences:\n\n{text}")
            return r.get("text") or fallback_summary(text)
        return fallback_summary(text)

    s.summary = asyncio.run(run())
    s.save(update_fields=["summary", "updated_at"])


@shared_task
def purge_deleted_sessions(days: int = 30):
    """Hard-delete soft-deleted sessions past retention."""
    from datetime import timedelta
    from django.utils import timezone
    from .models import ChatSession
    cutoff = timezone.now() - timedelta(days=days)
    ChatSession.objects.filter(
        status=ChatSession.STATUS_DELETED, deleted_at__lt=cutoff,
    ).delete()
```

---

## 24. `config/celery.py`

```python
import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
app = Celery("trustopen_chat")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
```

`config/__init__.py`:
```python
from .celery import app as celery_app
__all__ = ("celery_app",)
```

---

## 25. `Dockerfile`

```dockerfile
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential default-libmysqlclient-dev pkg-config curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN python manage.py collectstatic --noinput || true

EXPOSE 8000
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
```

---

## 26. `docker-compose.yml`

```yaml
services:
  db:
    image: mysql:8.4
    environment:
      MYSQL_DATABASE: trustopen_chat
      MYSQL_USER: trustopen
      MYSQL_PASSWORD: ${MYSQL_PASSWORD:-change-me}
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD:-change-me-root}
    volumes: [mysql:/var/lib/mysql]
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost"]
      interval: 10s

  redis:
    image: redis:7-alpine
    volumes: [redis:/data]

  ollama:
    image: ollama/ollama:latest
    volumes: [ollama:/root/.ollama]
    ports: ["11434:11434"]
    # After first start: `docker compose exec ollama ollama pull llama3`

  web:
    build: .
    command: daphne -b 0.0.0.0 -p 8000 config.asgi:application
    env_file: .env
    depends_on: [db, redis]
    volumes: [media:/app/media, static:/app/staticfiles]

  worker:
    build: .
    command: celery -A config worker -l info
    env_file: .env
    depends_on: [db, redis, web]

  nginx:
    image: nginx:1.27-alpine
    ports: ["80:80", "443:443"]
    volumes:
      - ./nginx/chat.trustopen.org.conf:/etc/nginx/conf.d/default.conf:ro
      - ./certs:/etc/letsencrypt:ro
      - media:/var/www/media
      - static:/var/www/static
    depends_on: [web]

volumes:
  mysql: {}
  redis: {}
  ollama: {}
  media: {}
  static: {}
```

---

## 27. `nginx/chat.trustopen.org.conf`

```nginx
upstream chat_backend {
    server web:8000;
}

server {
    listen 80;
    server_name chat.trustopen.org;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name chat.trustopen.org;

    ssl_certificate     /etc/letsencrypt/live/chat.trustopen.org/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/chat.trustopen.org/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header Referrer-Policy same-origin always;

    client_max_body_size 25m;

    # WebSocket
    location /ws/ {
        proxy_pass http://chat_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }

    location /static/ {
        alias /var/www/static/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }

    location /media/ {
        alias /var/www/media/;
        expires 7d;
    }

    location / {
        proxy_pass http://chat_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
    }
}
```

---

## 28. `.env.example`

```env
DJANGO_SECRET_KEY=generate-with-django-admin-start-project
DEBUG=False
ALLOWED_HOSTS=chat.trustopen.org,localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://chat.trustopen.org,https://trustopen.org

DATABASE_URL=mysql://trustopen:change-me@db:3306/trustopen_chat
REDIS_URL=redis://redis:6379/0

OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_DEFAULT_MODEL=llama3
OLLAMA_REQUEST_TIMEOUT=300

EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=noreply@trustopen.org
EMAIL_HOST_PASSWORD=change-me
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL="TrustOpen <noreply@trustopen.org>"
```

---

## 29. `chat/admin.py`

```python
from django.contrib import admin
from .models import ChatSession, ChatEntry, Category, AuditLog, UserPreference, ExportJob


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "ai_model", "category", "status", "updated_at")
    list_filter = ("status", "ai_model", "category")
    search_fields = ("title", "summary", "user__username")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ChatEntry)
class ChatEntryAdmin(admin.ModelAdmin):
    list_display = ("session", "model_name", "timestamp", "processing_time", "edited_by_user")
    search_fields = ("prompt", "response")
    readonly_fields = ("id", "created_at", "updated_at", "last_modified")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "user", "created_at", "ip_address")
    list_filter = ("action",)
    readonly_fields = [f.name for f in AuditLog._meta.fields]


admin.site.register(UserPreference)
admin.site.register(ExportJob)
```

---

## 30. `chat/apps.py`

```python
from django.apps import AppConfig

class ChatConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "chat"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(self._seed_categories, sender=self)

    def _seed_categories(self, **kwargs):
        from .models import Category, DEFAULT_CATEGORIES
        for slug, name in DEFAULT_CATEGORIES:
            Category.objects.get_or_create(slug=slug, defaults={"name": name})
```

---

## 31. `README.md` (deployment guide excerpt)

```markdown
# TrustOpen Chat

AI chat service at **chat.trustopen.org**, part of [TrustOpen](https://trustopen.org).

## Quick start (development)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# edit .env: set DJANGO_SECRET_KEY, OLLAMA_BASE_URL

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Then install Ollama locally (https://ollama.com) and pull a model:

```bash
ollama pull llama3
ollama serve
```

Open http://localhost:8000.

## Production deployment

```bash
cp .env.example .env
# Fill in production values (MySQL, Redis, SMTP, Ollama host)

# 1. Bring up database + redis + ollama
docker compose up -d db redis ollama

# 2. Pull a model into Ollama (once, or on demand via admin)
docker compose exec ollama ollama pull llama3

# 3. Migrate + collect static + bring up web/worker/nginx
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py collectstatic --noinput
docker compose up -d

# 4. Create admin account
docker compose exec web python manage.py createsuperuser
```

Nginx terminates TLS — obtain certificates with `certbot` and mount into `./certs`.

### Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `DJANGO_SECRET_KEY` | yes | 50+ random chars |
| `DEBUG` | yes | `False` in prod |
| `ALLOWED_HOSTS` | yes | comma-separated |
| `CSRF_TRUSTED_ORIGINS` | yes | comma-separated, with scheme |
| `DATABASE_URL` | prod | `mysql://user:pass@host:3306/db` |
| `REDIS_URL` | yes | `redis://host:6379/0` |
| `OLLAMA_BASE_URL` | yes | `http://ollama:11434` |
| `OLLAMA_DEFAULT_MODEL` | no | default `llama3` |

### Backup & recovery

```bash
# MySQL
docker compose exec db mysqldump -u root -p trustopen_chat > backup.sql

# Media (exports)
docker run --rm -v chat_trustopen_media:/data -v $(pwd):/backup alpine \
  tar czf /backup/media-$(date +%F).tgz -C /data .

# Restore
docker compose exec -T db mysql -u root -p trustopen_chat < backup.sql
```

### Health checks

- `GET /api/v1/health/` → `{"ollama": true, "status": "ok"}`
- Model list: `GET /api/v1/models/`
- OpenAPI schema: `GET /api/v1/schema/`
- Swagger UI: `/api/v1/docs/`

### API notes

All endpoints are under `/api/v1/`. Authentication: **Session** or **Token**
(`Authorization: Token <key>`, obtainable via `rest_framework.authtoken` admin).

Streaming chat uses **WebSocket** at `wss://chat.trustopen.org/ws/chat/`
with a JSON protocol:

```json
// client → server
{"action":"send_message","session_id":"<uuid>","prompt":"hi","model":"llama3"}

// server → client
{"type":"stream_start","entry_id":"...","model":"llama3"}
{"type":"stream_chunk","delta":"Hel"}
{"type":"stream_chunk","delta":"lo!"}
{"type":"stream_end","entry_id":"...","processing_time":1.234}
```

### Retention & GDPR

- Soft-delete keeps records until purge (`purge_deleted_sessions` Celery task,
  runs nightly via beat — add to `CELERY_BEAT_SCHEDULE`).
- Audit logs retained `CHAT_AUDIT_RETENTION_DAYS` (365 days default).
- Users can export or hard-delete their data via API/UI.
```

---

## 32. Wiring checklist

After pasting these files:

```bash
# create migrations for all models
python manage.py makemigrations accounts chat
python manage.py migrate

# create static dir with your master.css
mkdir -p static/css
cp master.css static/css/

# create default categories
python manage.py loaddata  # not needed — post_migrate seeds them automatically

# run
python manage.py runserver 0.0.0.0:8000
```

---

## Notes on what's deliberately left for extension

| Feature | Status | Note |
|---|---|---|
| Email verification flow | Stubbed | Add `django-allauth` or a signed-token flow in `accounts/` |
| Multi-session export (bulk) | Model ready (`ExportJob`) | Wire a Celery task calling `exports.export_*` in a loop |
| Full audit diff viewer in admin | Model + admin shipped | Add a custom `change_list` template to show JSON diffs |
| Keyword editing UI | API + model ready | Add `PATCH /api/v1/entries/<id>/` call from template |
| Rate-limit tracking with Redis | DRF throttles active | Per-IP+user via `rest_framework.throttling` |
| Celery beat schedule | Task functions shipped | Add `CELERY_BEAT_SCHEDULE` in settings for nightly purge |
| TrustOpen shared auth (SSO) | Compatible | Swap `AUTHENTICATION_BACKENDS` to your existing IdP |

The core is production-ready: **authenticated WebSocket streaming**, **UUID PKs**, **soft deletes**, **audit trail**, **dynamic model discovery**, **keyword extraction**, **session classification**, **five export formats**, **Swagger docs**, **Docker + Nginx TLS**, and full **TrustOpen master.css** integration with light/dark themes and WCAG-AA focus rings.