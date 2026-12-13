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
class CohortKind(models.TextChoices):
    ORGANIZATIONAL = "organizational", "Organizational"
    PROJECT        = "project",        "Project"
    COMMUNITY      = "community",      "Community"
    EDUCATIONAL    = "educational",    "Educational"
    SOCIAL         = "social",         "Social"

class CohortVisibility(models.TextChoices):
    PUBLIC     = "public",     "Public — anyone can find and join"
    RESTRICTED = "restricted", "Restricted — request to join"
    PRIVATE    = "private",    "Private — invite only"

class MemberRole(models.TextChoices):
    MEMBER    = "member",    "Member"
    MODERATOR = "moderator", "Moderator"
    ADMIN     = "admin",     "Administrator"
    OWNER     = "owner",     "Owner"

class ChannelKind(models.TextChoices):
    PUBLIC  = "public",  "Public channel"
    PRIVATE = "private", "Private channel"
    TOPIC   = "topic",   "Topic discussion"

class EventKind(models.TextChoices):
    MEETING    = "meeting",    "Meeting"
    WORKSHOP   = "workshop",   "Workshop"
    CLASS      = "class",      "Class"
    CONFERENCE = "conference", "Conference"
    WEBINAR    = "webinar",    "Webinar"
    SOCIAL     = "social",     "Social gathering"

class PollKind(models.TextChoices):
    SINGLE   = "single",   "Single choice"
    MULTIPLE = "multiple", "Multiple choice"
    RATING   = "rating",   "Rating scale"
    RANKED   = "ranked",   "Ranked choice"
    APPROVAL = "approval", "Approval voting"

class TaskState(models.TextChoices):
    BACKLOG  = "backlog",  "Backlog"
    TODO     = "todo",     "To do"
    DOING    = "doing",    "In progress"
    REVIEW   = "review",   "In review"
    DONE     = "done",     "Done"


# ---- Cohort ------------------------------------------------------------
class Cohort(TimeStampedModel):
    #slug = models.SlugField(unique=True, max_length=180)
    name = models.CharField(max_length=200)
    tagline = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=CohortKind.choices,
                             default=CohortKind.COMMUNITY)
    visibility = models.CharField(max_length=20, choices=CohortVisibility.choices,
                                   default=CohortVisibility.PUBLIC)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                               related_name="owned_cohorts")
    emoji = models.CharField(max_length=8, blank=True, default="🌱")
    cover_color = models.CharField(max_length=7, blank=True, default="#7C3AED",
        help_text="Hex color for the cohort's cover tile")
    region = models.CharField(max_length=120, blank=True)
    language = models.CharField(max_length=8, default="en")
    tags = models.JSONField(default=list, blank=True)
    rules = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False)

    slug = models.SlugField(max_length=120, unique=True, blank=False)  # blank=False

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(getattr(self, 'name', '') or 'cohort') or 'cohort'
            slug, n = base, 2
            qs = type(self).objects.exclude(pk=self.pk)
            while qs.filter(slug=slug).exists():
                slug = f'{base}-{n}'
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["kind","visibility","-updated_at"]),
            models.Index(fields=["slug"]),
        ]

    def __str__(self): return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:160] or str(self.id)[:8]
            self.slug = base
            n, original = 1, base
            while Cohort.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                n += 1
                self.slug = f"{original}-{n}"
        super().save(*args, **kwargs)

    @property
    def member_count(self):
        return self.memberships.count()

    def member_list(self, limit=5):
        return list(self.memberships.select_related("user").order_by("-created_at")[:limit])


# ---- Membership -------------------------------------------------------
class Membership(TimeStampedModel):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE,
                                related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name="cohort_memberships")
    role = models.CharField(max_length=20, choices=MemberRole.choices,
                             default=MemberRole.MEMBER)
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(default=timezone.now)
    nickname = models.CharField(max_length=80, blank=True)
    bio = models.CharField(max_length=300, blank=True)
    class Meta:
        unique_together = [("cohort","user")]
        ordering = ["-joined_at"]

    def can_moderate(self):
        return self.role in (MemberRole.ADMIN, MemberRole.OWNER, MemberRole.MODERATOR)

    def can_admin(self):
        return self.role in (MemberRole.ADMIN, MemberRole.OWNER)


# ---- Channels & messages ---------------------------------------------
class Channel(TimeStampedModel):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE,
                                related_name="channels")
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=300, blank=True)
    kind = models.CharField(max_length=20, choices=ChannelKind.choices,
                             default=ChannelKind.PUBLIC)
    is_archived = models.BooleanField(default=False)
    order = models.IntegerField(default=0)
    class Meta:
        unique_together = [("cohort","name")]
        ordering = ["order","name"]

    def __str__(self): return f"#{self.name} · {self.cohort.name}"


class ChannelMessage(TimeStampedModel):
    channel = models.ForeignKey(Channel, on_delete=models.CASCADE,
                                 related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="cohort_messages")
    body = models.TextField()
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True,
                                blank=True, related_name="replies")
    is_ai = models.BooleanField(default=False)
    ai_model = models.CharField(max_length=100, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    reactions = models.JSONField(default=dict, blank=True,
        help_text="{emoji: [user_uuid, ...]}")
    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["channel","-created_at"])]


# ---- Events -----------------------------------------------------------
class Event(TimeStampedModel):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE,
                                related_name="events")
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=EventKind.choices,
                             default=EventKind.MEETING)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    location = models.CharField(max_length=300, blank=True)
    virtual_url = models.URLField(blank=True)
    capacity = models.IntegerField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name="cohort_events")
    is_cancelled = models.BooleanField(default=False)
    ai_summary = models.TextField(blank=True)
    class Meta:
        ordering = ["-starts_at"]


class EventAttendance(TimeStampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE,
                               related_name="attendance")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, default="going",
        choices=[("going","Going"),("maybe","Maybe"),("declined","Declined")])
    class Meta:
        unique_together = [("event","user")]


# ---- Polls ------------------------------------------------------------
class Poll(TimeStampedModel):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE,
                                related_name="polls")
    question = models.CharField(max_length=400)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=PollKind.choices,
                             default=PollKind.SINGLE)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    closes_at = models.DateTimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)
    class Meta: ordering = ["-created_at"]

    def is_open(self):
        if self.is_closed: return False
        if self.closes_at and timezone.now() > self.closes_at: return False
        return True


class PollOption(TimeStampedModel):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="options")
    label = models.CharField(max_length=300)
    order = models.IntegerField(default=0)
    class Meta: ordering = ["order"]


class PollVote(TimeStampedModel):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    payload = models.JSONField(default=dict, blank=True,
        help_text="{'option_id': uuid} | {'option_ids': [...]} | {'ranking': [...]} | {'rating': N}")
    class Meta:
        unique_together = [("poll","user")]


# ---- Projects & tasks -------------------------------------------------
class Project(TimeStampedModel):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE,
                                related_name="projects")
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    is_archived = models.BooleanField(default=False)
    class Meta: ordering = ["-created_at"]


class Task(TimeStampedModel):
    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                 related_name="tasks")
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    state = models.CharField(max_length=20, choices=TaskState.choices,
                              default=TaskState.TODO)
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name="cohort_tasks")
    due_date = models.DateField(null=True, blank=True)
    priority = models.CharField(max_length=10, default="normal",
        choices=[("low","Low"),("normal","Normal"),("high","High"),("urgent","Urgent")])
    order = models.IntegerField(default=0)
    class Meta: ordering = ["state","order","due_date"]


# ---- Documents --------------------------------------------------------
class Document(TimeStampedModel):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE,
                                related_name="documents")
    title = models.CharField(max_length=300)
    body = models.TextField(blank=True, help_text="Markdown")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    last_edited_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                        on_delete=models.SET_NULL, null=True,
                                        blank=True,
                                        related_name="cohort_docs_edited")
    version = models.IntegerField(default=1)
    class Meta: ordering = ["-updated_at"]


# ---- Announcements ----------------------------------------------------
class Announcement(TimeStampedModel):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE,
                                related_name="announcements")
    title = models.CharField(max_length=300)
    body = models.TextField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    is_pinned = models.BooleanField(default=False)
    class Meta: ordering = ["-is_pinned","-created_at"]


# ---- Achievements -----------------------------------------------------
class Badge(TimeStampedModel):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=300, blank=True)
    emoji = models.CharField(max_length=8, default="🏅")
    class Meta: ordering = ["name"]
    def __str__(self): return f"{self.emoji} {self.name}"


class UserBadge(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name="cohort_badges")
    badge = models.ForeignKey(Badge, on_delete=models.CASCADE)
    cohort = models.ForeignKey(Cohort, on_delete=models.SET_NULL, null=True,
                                blank=True)
    awarded_at = models.DateTimeField(default=timezone.now)
    class Meta:
        unique_together = [("user","badge","cohort")]
        ordering = ["-awarded_at"]


# ---- Reputation -------------------------------------------------------
class ReputationEvent(TimeStampedModel):
    DOMAINS = [
        ("participation","Participation"),
        ("leadership","Leadership"),
        ("helpfulness","Helpfulness"),
        ("creativity","Creativity"),
        ("moderation","Moderation"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="cohort_reputation")
    cohort = models.ForeignKey(Cohort, on_delete=models.SET_NULL, null=True,
                                blank=True)
    delta = models.IntegerField()
    domain = models.CharField(max_length=20, choices=DOMAINS, default="participation")
    reason = models.CharField(max_length=64)
    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user","-created_at"]),
                   models.Index(fields=["cohort","-created_at"])]


# ---- AI --------------------------------------------------------------
class AIContribution(TimeStampedModel):
    ACTIONS = [
        ("welcome",      "Welcome message"),
        ("summarize",    "Summarize discussion"),
        ("facilitate",   "Facilitate discussion"),
        ("suggest",      "Suggest topics"),
        ("plan_event",   "Plan an event"),
        ("schedule",     "Schedule tasks"),
        ("faq",          "Answer FAQ"),
        ("mentor",       "Suggest mentors"),
        ("poll",         "Draft poll"),
        ("announce",     "Draft announcement"),
    ]
    cohort = models.ForeignKey(Cohort, on_delete=models.SET_NULL, null=True,
                                blank=True, related_name="ai_contributions")
    channel = models.ForeignKey(Channel, on_delete=models.SET_NULL, null=True,
                                 blank=True)
    invoked_by = models.ForeignKey(settings.AUTH_USER_MODEL,
                                    on_delete=models.SET_NULL, null=True,
                                    related_name="cohort_ai_invocations")
    action = models.CharField(max_length=30, choices=ACTIONS)
    model = models.CharField(max_length=100)
    provider = models.CharField(max_length=100, default="ollama")
    prompt = models.TextField(blank=True)
    body = models.TextField()
    accepted = models.BooleanField(default=False)
    class Meta: ordering = ["-created_at"]


# ---- Audit ------------------------------------------------------------
class AuditLog(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="cohort_audit_logs", on_delete=models.SET_NULL,
                             null=True, blank=True)
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    original_value = models.JSONField(default=dict, blank=True)
    modified_value = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    class Meta: ordering = ["-created_at"]
