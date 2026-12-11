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
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="society_audit_logs", on_delete=models.SET_NULL,
                             null=True, blank=True)
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    original_value = models.JSONField(default=dict, blank=True)
    modified_value = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    class Meta:
        ordering = ["-created_at"]
