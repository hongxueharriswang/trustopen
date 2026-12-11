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
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="press_audit_logs", on_delete=models.SET_NULL,
                             null=True, blank=True)
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    original_value = models.JSONField(default=dict, blank=True)
    modified_value = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    class Meta: ordering = ["-created_at"]
