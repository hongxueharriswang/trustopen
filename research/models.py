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
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="research_audit_logs", on_delete=models.SET_NULL,
                             null=True, blank=True)
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    original_value = models.JSONField(default=dict, blank=True)
    modified_value = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    class Meta: ordering = ["-created_at"]
