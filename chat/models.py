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

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_sessions"
    )
    title = models.CharField(max_length=255, default="New Chat")
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sessions",
    )
    ai_model = models.CharField(max_length=100)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE
    )
    summary = models.TextField(blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.title} ({self.ai_model})"

    def soft_delete(self):
        self.status = self.STATUS_DELETED
        self.deleted_at = timezone.now()
        self.save(update_fields=["status", "deleted_at", "updated_at"])


class ChatEntry(TimeStampedModel):
    session = models.ForeignKey(
        ChatSession, on_delete=models.CASCADE, related_name="entries"
    )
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


class ChatAttachment(TimeStampedModel):
    """A file uploaded alongside a chat entry.

    Lifecycle:
      - created via POST /api/v1/attachments/upload/ with entry=NULL
      - linked to a ChatEntry when the user sends the message
      - orphans (entry=NULL) are cleaned up by a periodic task
    """

    class Status(models.TextChoices):
        READY = "ready", "Ready"
        ERROR = "error", "Error"

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="chat_attachments",
    )
    entry = models.ForeignKey(
        ChatEntry,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attachments",
    )
    original_name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100, default="application/octet-stream")
    size = models.IntegerField(default=0)
    file = models.FileField(upload_to="attachments/%Y/%m/%d/")
    extracted_text = models.TextField(blank=True)
    extraction_error = models.CharField(max_length=500, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.READY
    )

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["entry"]), models.Index(fields=["uploaded_by"])]

    def __str__(self):
        return f"{self.original_name} ({self.size} B)"


class AuditLog(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="chat_audit_logs", on_delete=models.SET_NULL, null=True, blank=True
    )
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    original_value = models.JSONField(default=dict, blank=True)
    modified_value = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class UserPreference(TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="preference"
    )
    theme = models.CharField(max_length=10, default="light")
    default_model = models.CharField(max_length=100, blank=True)
    receive_email_summary = models.BooleanField(default=False)


class ExportJob(TimeStampedModel):
    STATUS_CHOICES = [("queued", "Queued"), ("done", "Done"), ("error", "Error")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    session_ids = models.JSONField(default=list)
    fmt = models.CharField(
        max_length=10,
        choices=[
            ("pdf", "PDF"),
            ("md", "Markdown"),
            ("html", "HTML"),
            ("json", "JSON"),
            ("csv", "CSV"),
        ],
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued")
    file = models.FileField(upload_to="exports/%Y/%m/%d/", blank=True, null=True)
    error = models.TextField(blank=True)
