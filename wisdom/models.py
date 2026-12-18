import uuid
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils.text import slugify


class TimeStampedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: abstract = True


class SubjectKind(models.TextChoices):
    TRUTH         = "truth",         "The Truth"
    BEST_ANSWER   = "best_answer",   "The Best Answer"
    BEST_DESIGN   = "best_design",   "The Best Design"
    BEST_SPEECH   = "best_speech",   "The Best Speech"
    BEST_SOLUTION = "best_solution", "The Best Solution"


class SubjectState(models.TextChoices):
    DRAFT    = "draft",    "Draft"
    OPEN     = "open",     "Open"
    RESOLVED = "resolved", "Resolved"
    ARCHIVED = "archived", "Archived"
    DELETED  = "deleted",  "Deleted"


VERDICT_CHOICES = [
    ("true", "True"), ("false", "False"), ("partial", "Partially True"),
    ("undetermined", "Undetermined"), ("insufficient", "Insufficient Evidence"),
]


class WisdomSubject(TimeStampedModel):
    kind    = models.CharField(max_length=20, choices=SubjectKind.choices, db_index=True)
    title   = models.CharField(max_length=300)
    body    = models.TextField(blank=True)
    author  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                related_name="wisdom_subjects")
    state   = models.CharField(max_length=20, choices=SubjectState.choices,
                               default=SubjectState.OPEN)
    slug    = models.SlugField(max_length=300, blank=True, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    tags    = models.JSONField(default=list, blank=True)
    views_count = models.IntegerField(default=0)
    deleted_at  = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["kind", "state", "-updated_at"]),
            models.Index(fields=["author"]),
            models.Index(fields=["slug"]),
        ]

    def __str__(self): return f"{self.get_kind_display()}: {self.title[:60]}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:180] or str(self.id)[:8]
            self.slug = base
            n, original = 1, base
            while WisdomSubject.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                n += 1
                self.slug = f"{original}-{n}"
        super().save(*args, **kwargs)

    @property
    def contribution_count(self):
        return self.contributions.filter(deleted_at__isnull=True).count()

    def verdict_tally(self):
        from django.db.models import Count
        return dict(self.verdicts.values_list("verdict").annotate(n=Count("id"))
                    .values_list("verdict", "n"))

    def consensus(self):
        tally = self.verdict_tally()
        total = sum(tally.values())
        if not total: return None, 0.0
        verdict, count = max(tally.items(), key=lambda kv: kv[1])
        return verdict, round(count / total, 3)


class Contribution(TimeStampedModel):
    subject = models.ForeignKey(WisdomSubject, on_delete=models.CASCADE,
                                related_name="contributions")
    author  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                related_name="wisdom_contributions")
    body    = models.TextField()
    parent  = models.ForeignKey("self", on_delete=models.CASCADE, null=True,
                                blank=True, related_name="replies")
    state   = models.CharField(max_length=20, choices=SubjectState.choices,
                               default=SubjectState.OPEN)
    is_ai        = models.BooleanField(default=False, db_index=True)
    ai_model     = models.CharField(max_length=100, blank=True)
    ai_provider  = models.CharField(max_length=100, blank=True)
    invoked_by   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name="ai_invocations")
    generated_at = models.DateTimeField(null=True, blank=True)
    is_accepted  = models.BooleanField(default=False)
    accepted_at  = models.DateTimeField(null=True, blank=True)
    accepted_by  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="accepted_contributions")
    version      = models.IntegerField(default=1)
    deleted_at   = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["subject", "state"]),
            models.Index(fields=["author"]),
            models.Index(fields=["is_ai"]),
        ]

    def __str__(self):
        who = f"AI:{self.ai_model}" if self.is_ai else self.author.username
        return f"{who} on {self.subject.title[:40]}"

    def vote_score(self):
        from django.db.models import Sum
        return self.votes.aggregate(s=Sum("value"))["s"] or 0

    def rating_average(self):
        from django.db.models import Avg
        return self.ratings.aggregate(a=Avg("score"))["a"] or 0.0


class Revision(TimeStampedModel):
    contribution = models.ForeignKey(Contribution, on_delete=models.CASCADE,
                                     related_name="revisions")
    body         = models.TextField()
    revised_by   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason       = models.CharField(max_length=200, blank=True)
    version      = models.IntegerField()
    class Meta: ordering = ["-created_at"]


class EvaluationCriterion(TimeStampedModel):
    kind        = models.CharField(max_length=20, choices=SubjectKind.choices, db_index=True)
    slug        = models.SlugField()
    name        = models.CharField(max_length=80)
    description = models.CharField(max_length=255, blank=True)
    weight      = models.FloatField(default=1.0)
    order       = models.IntegerField(default=0)
    class Meta:
        unique_together = [("kind", "slug")]
        ordering = ["kind", "order", "name"]
    def __str__(self): return f"{self.get_kind_display()} · {self.name}"


class Rating(TimeStampedModel):
    contribution = models.ForeignKey(Contribution, on_delete=models.CASCADE,
                                     related_name="ratings")
    criterion    = models.ForeignKey(EvaluationCriterion, on_delete=models.CASCADE)
    user         = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    score        = models.SmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)])
    class Meta: unique_together = [("contribution", "criterion", "user")]


class Vote(TimeStampedModel):
    contribution = models.ForeignKey(Contribution, on_delete=models.CASCADE,
                                     related_name="votes")
    user         = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    value        = models.SmallIntegerField(
        validators=[MinValueValidator(-1), MaxValueValidator(1)])
    class Meta: unique_together = [("contribution", "user")]


class Verdict(TimeStampedModel):
    subject     = models.ForeignKey(WisdomSubject, on_delete=models.CASCADE,
                                    related_name="verdicts")
    user        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    verdict     = models.CharField(max_length=20, choices=VERDICT_CHOICES)
    confidence  = models.SmallIntegerField(default=3,
        validators=[MinValueValidator(1), MaxValueValidator(5)])
    evidence_url = models.URLField(blank=True)
    note         = models.TextField(blank=True)
    class Meta:
        unique_together = [("subject", "user")]
        ordering = ["-created_at"]


class Comment(TimeStampedModel):
    contribution = models.ForeignKey(Contribution, on_delete=models.CASCADE,
                                     related_name="comments")
    author       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    parent       = models.ForeignKey("self", on_delete=models.CASCADE,
                                     null=True, blank=True, related_name="replies")
    body         = models.TextField()
    state        = models.CharField(max_length=20, default="open")
    class Meta: ordering = ["created_at"]


class ReputationEvent(TimeStampedModel):
    user         = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                     related_name="reputation_events")
    delta        = models.IntegerField()
    reason       = models.CharField(max_length=64)
    subject_kind = models.CharField(max_length=20, blank=True)
    target_type  = models.CharField(max_length=32, blank=True)
    target_id    = models.UUIDField(null=True, blank=True)
    metadata     = models.JSONField(default=dict, blank=True)
    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]


class ModerationReport(TimeStampedModel):
    STATE_CHOICES = [
        ("open", "Open"), ("reviewing", "Reviewing"),
        ("resolved", "Resolved"), ("dismissed", "Dismissed"),
    ]
    reporter        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                        related_name="reports_made")
    target_type     = models.CharField(max_length=32)
    target_id       = models.UUIDField()
    reason          = models.CharField(max_length=64)
    details         = models.TextField(blank=True)
    state           = models.CharField(max_length=20, choices=STATE_CHOICES, default="open")
    resolved_by     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                        null=True, blank=True,
                                        related_name="reports_resolved")
    resolution_note = models.TextField(blank=True)


class Tag(TimeStampedModel):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    def __str__(self): return self.name
