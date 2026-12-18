import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class TimeStampedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


# ---- Enumerations ------------------------------------------------------
class InstitutionKind(models.TextChoices):
    UNIVERSITY = "university", "University"
    FACULTY = "faculty", "Faculty / School"
    DEPARTMENT = "department", "Department"
    SCHOOL = "school", "School"
    COLLEGE = "college", "College"
    OTHER = "other", "Other"


class ProgramKind(models.TextChoices):
    MICROCREDENTIAL = "microcredential", "Microcredential"
    CERTIFICATE = "certificate", "Professional Certificate"
    UNDERGRAD_CERT = "undergrad_cert", "Undergraduate Certificate"
    DIPLOMA = "diploma", "Diploma"
    ASSOCIATE = "associate", "Associate Degree"
    BACHELOR = "bachelor", "Bachelor's Degree"
    MASTER = "master", "Master's Degree"
    DOCTORATE = "doctorate", "Doctoral Program"
    PROF_DEV = "prof_dev", "Professional Development"
    CORPORATE = "corporate", "Corporate Training"


class CourseDifficulty(models.TextChoices):
    INTRO = "intro", "Introductory"
    INTERMEDIATE = "intermediate", "Intermediate"
    ADVANCED = "advanced", "Advanced"
    GRADUATE = "graduate", "Graduate"


class DeliveryMode(models.TextChoices):
    SELF_PACED = "self_paced", "Self-paced"
    COHORT = "cohort", "Cohort-based"
    INSTRUCTOR_LED = "instructor_led", "Instructor-led"
    HYBRID = "hybrid", "Hybrid"
    COMPETENCY = "competency", "Competency-based"


class EnrollmentStatus(models.TextChoices):
    ENROLLED = "enrolled", "Enrolled"
    ACTIVE = "active", "Active"
    COMPLETED = "completed", "Completed"
    WITHDRAWN = "withdrawn", "Withdrawn"
    FAILED = "failed", "Failed"


class AssessmentKind(models.TextChoices):
    FORMATIVE = "formative", "Formative"
    SUMMATIVE = "summative", "Summative"
    AUTHENTIC = "authentic", "Authentic"


class CredentialKind(models.TextChoices):
    BADGE = "badge", "Digital Badge"
    MICROCREDENTIAL = "microcredential", "Microcredential"
    CERTIFICATE = "certificate", "Certificate"
    DIPLOMA = "diploma", "Diploma"
    DEGREE = "degree", "Degree"


class ServiceKind(models.TextChoices):
    AI_TUTOR = "ai_tutor", "AI Tutor"
    FORUM = "forum", "Discussion Forum"
    DROPBOX = "dropbox", "Assignment Dropbox"
    ASSESSMENT = "assessment", "Assessment Engine"
    COLLABORATION = "collaboration", "Peer Collaboration"
    VIRTUAL_CLASSROOM = "virtual_classroom", "Real-Time Virtual Classroom"
    VIDEO = "video", "Video Lessons"
    ANALYTICS = "analytics", "Learning Analytics"
    ADVISING = "advising", "Academic Advising"


class ServiceScope(models.TextChoices):
    PROGRAM = "program", "Program"
    COURSE = "course", "Course"
    MODULE = "module", "Module"
    UNIT = "unit", "Unit"
    LESSON = "lesson", "Lesson"
    ACTIVITY = "activity", "Activity"


# ---- Institutional hierarchy ------------------------------------------
class Institution(TimeStampedModel):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=20, choices=InstitutionKind.choices)
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="children"
    )
    description = models.TextField(blank=True)
    city = models.CharField(max_length=120, blank=True)
    country = models.CharField(max_length=120, blank=True)
    website = models.URLField(blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["kind"]), models.Index(fields=["parent"])]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:180]
        super().save(*args, **kwargs)


# ---- Programs ---------------------------------------------------------
class Program(TimeStampedModel):
    institution = models.ForeignKey(
        Institution, on_delete=models.PROTECT, related_name="programs"
    )
    director = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="directed_programs",
    )
    slug = models.SlugField(unique=True, max_length=180)
    code = models.CharField(max_length=40, blank=True)
    name = models.CharField(max_length=200)
    kind = models.CharField(
        max_length=20, choices=ProgramKind.choices, default=ProgramKind.CERTIFICATE
    )
    description = models.TextField(blank=True)
    mission = models.TextField(blank=True)
    admission_requirements = models.TextField(blank=True)
    graduation_requirements = models.TextField(blank=True)
    total_credits = models.DecimalField(
        max_digits=6, decimal_places=1, null=True, blank=True
    )
    estimated_months = models.IntegerField(null=True, blank=True)
    is_published = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["kind", "is_published"]),
            models.Index(fields=["slug"]),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:160]
        super().save(*args, **kwargs)

    @property
    def courses(self):
        return Course.objects.filter(program=self).order_by("code")


class ProgramOutcome(TimeStampedModel):
    program = models.ForeignKey(
        Program, on_delete=models.CASCADE, related_name="outcomes"
    )
    code = models.CharField(max_length=20, help_text="e.g. PLO-1")
    description = models.TextField()
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ["order", "code"]
        unique_together = [("program", "code")]

    def __str__(self):
        return f"{self.code}: {self.description[:60]}"


# ---- Courses and content ----------------------------------------------
class Course(TimeStampedModel):
    institution = models.ForeignKey(
        Institution,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses",
    )
    program = models.ForeignKey(
        Program,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses_in_program",
    )
    professor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="authored_courses",
    )
    slug = models.SlugField(unique=True, max_length=200)
    code = models.CharField(max_length=40, db_index=True)
    title = models.CharField(max_length=300)
    tagline = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    discipline = models.CharField(max_length=100, blank=True)
    subject = models.CharField(max_length=200, blank=True)
    prerequisites = models.TextField(blank=True)
    learning_outcomes = models.TextField(
        blank=True, help_text="Markdown — top-level outcomes"
    )
    # Catalog linkage — populated by deploy-catalog, null for standalone
    catalog = models.ForeignKey(
        "Catalog",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses",
    )
    catalog_path = models.CharField(
        max_length=500, blank=True, help_text="e.g. computing/ai/kr/agis001"
    )
    catalog_depth = models.IntegerField(default=0)

    difficulty = models.CharField(
        max_length=20,
        choices=CourseDifficulty.choices,
        default=CourseDifficulty.INTERMEDIATE,
    )
    estimated_hours = models.IntegerField(null=True, blank=True)
    cover_emoji = models.CharField(max_length=8, blank=True, default="📘")
    tags = models.JSONField(default=list, blank=True)
    # Static-site deployment state
    is_deployed = models.BooleanField(default=False)
    deployed_at = models.DateTimeField(null=True, blank=True)
    entry_point = models.CharField(
        max_length=300,
        blank=True,
        default="index.html",
        help_text="Relative path to the course's home page",
    )
    styles_css_path = models.CharField(
        max_length=300, blank=True, help_text="Relative path to the course's stylesheet"
    )
    asset_count = models.IntegerField(default=0)
    # Catalog
    is_published = models.BooleanField(default=False)
    is_oer = models.BooleanField(default=False)
    license = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["code"]),
            models.Index(fields=["program", "is_published"]),
            models.Index(fields=["slug"]),
        ]

    def __str__(self):
        return f"{self.code} — {self.title}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(f"{self.code}-{self.title}")[:180] or str(self.id)[:8]
            self.slug = base
        super().save(*args, **kwargs)


class Catalog(TimeStampedModel):
    """A deployed catalog tree produced by copy_courses.py +
    make-landing-pages.py and ingested into TrustOpen Education."""

    slug = models.SlugField(unique=True, max_length=180)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    institution = models.ForeignKey(
        Institution,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="catalogs",
    )
    taxonomy = models.JSONField(
        default=dict,
        blank=True,
        help_text="Snapshot of taxonomy.json used to build this catalog",
    )
    source_root = models.CharField(max_length=500, blank=True)
    deployed_at = models.DateTimeField(default=timezone.now)
    deployed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deployed_catalogs",
    )
    search_index = models.JSONField(default=list, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["-deployed_at"]
        verbose_name_plural = "Catalogs"

    def __str__(self):
        return self.name


class CatalogNode(TimeStampedModel):
    """A container in the catalog tree — Faculty, Department, sub-department.

    Mirrors every folder that `build_tree_with_program.py` created with a
    `discipline.json` in it. Courses live below these nodes (via
    `Course.catalog_path`). This model exists so the Django admin and API
    can browse / search the taxonomy tree structurally rather than only
    as raw JSON files.
    """

    catalog = models.ForeignKey(Catalog, on_delete=models.CASCADE, related_name="nodes")
    path = models.CharField(
        max_length=500,
        db_index=True,
        help_text="e.g. computing/artificial_intelligence",
    )
    slug = models.SlugField(max_length=180)
    name = models.CharField(max_length=300)
    icon = models.CharField(
        max_length=100, blank=True, help_text="Font Awesome class, e.g. 'fas fa-flask'"
    )
    color = models.CharField(
        max_length=7, blank=True, help_text="Hex color for the discipline identity"
    )
    tagline = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="children"
    )
    depth = models.IntegerField(default=0)

    class Meta:
        unique_together = [("catalog", "path")]
        ordering = ["depth", "path"]
        indexes = [
            models.Index(fields=["catalog", "path"]),
            models.Index(fields=["catalog", "parent"]),
        ]

    def __str__(self):
        return f"{self.catalog.slug}/{self.path}"


class CatalogAsset(TimeStampedModel):
    """One file from the deployed tree. `role` decides how it's served."""

    class Role(models.TextChoices):
        TOOLBAR = "toolbar", "Course page (AI toolbar injected)"
        CONTAINER = "container", "Container landing page (raw)"
        SHARED = "shared", "Shared asset (raw)"

    catalog = models.ForeignKey(
        Catalog, on_delete=models.CASCADE, related_name="assets"
    )
    path = models.CharField(max_length=500, db_index=True)
    content_type = models.CharField(max_length=100)
    content = models.BinaryField()
    size_bytes = models.IntegerField(default=0)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.SHARED)
    # Which leaf course owns this file? Empty for container/shared.
    course_path = models.CharField(max_length=500, blank=True, db_index=True)

    class Meta:
        unique_together = [("catalog", "path")]
        ordering = ["path"]
        indexes = [
            models.Index(fields=["catalog", "path"]),
            models.Index(fields=["catalog", "course_path"]),
        ]

    def __str__(self):
        return f"{self.catalog.slug}/{self.path}"


class CourseOutcome(TimeStampedModel):
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="outcomes"
    )
    code = models.CharField(max_length=20)
    description = models.TextField()
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ["order", "code"]
        unique_together = [("course", "code")]


class Module(TimeStampedModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    number = models.IntegerField()
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    estimated_hours = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ["number"]
        unique_together = [("course", "number")]

    def __str__(self):
        return f"M{self.number:02d} — {self.title}"


class Unit(TimeStampedModel):
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="units")
    number = models.IntegerField()
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    entry_path = models.CharField(
        max_length=300,
        blank=True,
        help_text="Relative path to this unit's landing page",
    )

    class Meta:
        ordering = ["number"]
        unique_together = [("module", "number")]

    @property
    def lessons(self):
        """Backward-compat alias — returns the lessons QuerySet."""
        return self.lessons.all()

    def __str__(self):
        return f"U{self.number:02d} — {self.title}"


class Lesson(TimeStampedModel):
    """A lesson — the leaf of the course hierarchy. Holds the *content*
    that delivers the course material on a specific subject.

    Notes on the schema:
      - `body_md` is the primary source (Markdown).
      - `content_html` is the cached rendered form, regenerated on save.
      - `learning_objectives`, `readings`, `activities` are structured
        lists, each item carrying its own mini-schema.
      - The *topics* this lesson covers (`Topic`) are a future feature;
        the name `Topic` is reserved for that purpose.

    Editing note:
      This model is what students see after deployment. Direct edits
      here are discouraged — the source of truth for editing is the
      corresponding `DraftLesson`. Use the DraftLesson workflow to
      change content, then re-deploy.
    """

    unit = models.ForeignKey(
        Unit,
        on_delete=models.CASCADE,
        related_name="lessons",
    )
    number = models.IntegerField()
    title = models.CharField(max_length=200)
    description = models.TextField(
        blank=True,
        help_text="Short summary shown in lesson lists (1-2 sentences)",
    )

    # ---- Content -------------------------------------------------------
    body_md = models.TextField(
        blank=True,
        default="",
        help_text="Primary lesson content in Markdown",
    )
    content_html = models.TextField(
        blank=True,
        default="",
        help_text="Cached HTML rendering — regenerated on save",
    )
    learning_objectives = models.JSONField(
        default=list,
        blank=True,
        help_text="List of bullet objectives: [str, ...]",
    )
    readings = models.JSONField(
        default=list,
        blank=True,
        help_text='list of {"title": str, "url": str, '
        '"kind": "article"|"video"|"book"}',
    )
    activities = models.JSONField(
        default=list,
        blank=True,
        help_text='list of {"kind": "exercise"|"quiz"|"reflection", '
        '"prompt": str, "minutes": int}',
    )

    # ---- Publishing ----------------------------------------------------
    asset_path = models.CharField(
        max_length=300,
        help_text="Relative path to the deployed HTML page",
    )
    estimated_minutes = models.IntegerField(null=True, blank=True)
    is_published = models.BooleanField(default=True)
    version = models.IntegerField(default=1)

    # ---- Provenance ----------------------------------------------------
    last_edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="edited_lessons",
    )
    is_ai_assisted = models.BooleanField(
        default=False,
        help_text="True if any part of the body was AI-generated or AI-edited",
    )
    ai_disclosure = models.TextField(
        blank=True,
        help_text="Human-readable description of AI involvement",
    )

    class Meta:
        db_table = "education_topic"  # preserve existing table
        ordering = ["number"]
        unique_together = [("unit", "number")]

    def __str__(self):
        return f"L{self.number:02d} — {self.title}"

    def save(self, *args, **kwargs):
        # Cache the rendered HTML on every save if body_md changed
        if self.body_md and (self.pk is None or self._body_md_changed()):
            self.content_html = _render_markdown_safe(self.body_md)
        super().save(*args, **kwargs)

    def _body_md_changed(self) -> bool:
        try:
            old = Lesson.objects.get(pk=self.pk)
            return old.body_md != self.body_md
        except Lesson.DoesNotExist:
            return True


class Topic(TimeStampedModel):
    """A *topic* — a subject or concept covered by a course, module, unit,
    or lesson.

    This is DIFFERENT from a lesson:
      - A lesson is a container that delivers content.
      - A topic is a reusable subject-matter unit that can be covered
        by many lessons, modules, or courses.

    For example, the topic "Linear Regression" might be covered by:
      - COMP 3280, Module 2, Unit 2.1, Lesson 3 (the primary teaching)
      - COMP 4660, Module 5 (as a prerequisite recap)
      - STAT 210, Module 4 (in a different discipline's framing)

    Not yet wired into the UI. Reserved for:
      · cross-course topic search
      · curriculum coverage analysis
      · recommendation systems
      - linkage to learning outcomes
      - accreditation reporting

    The `Lesson.topics` / `Unit.topics` / etc. M2M relationships will be
    added in a future migration once the UI catches up.
    """

    slug = models.SlugField(unique=True, max_length=180)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
        help_text="For hierarchical topics (e.g. 'ML' → 'Supervised' → "
        "'Linear Regression')",
    )

    class Meta:
        db_table = "education_subjecttopic"
        ordering = ["name"]

    def __str__(self):
        return self.name


# ---- Delivery ---------------------------------------------------------
class Term(TimeStampedModel):
    institution = models.ForeignKey(
        Institution, on_delete=models.CASCADE, related_name="terms"
    )
    code = models.CharField(max_length=20, help_text="e.g. 2026W1")
    name = models.CharField(max_length=120)
    starts_on = models.DateField()
    ends_on = models.DateField()

    class Meta:
        ordering = ["-starts_on"]
        unique_together = [("institution", "code")]


class ClassOffering(TimeStampedModel):
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="offerings"
    )
    term = models.ForeignKey(Term, on_delete=models.PROTECT, related_name="offerings")
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="taught_offerings",
    )
    section = models.CharField(max_length=20, default="A")
    mode = models.CharField(
        max_length=20, choices=DeliveryMode.choices, default=DeliveryMode.SELF_PACED
    )
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    enrollment_open = models.BooleanField(default=True)
    max_enrollment = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = [("course", "term", "section")]

    def __str__(self):
        return f"{self.course.code} · {self.term.code} · §{self.section}"


class Enrollment(TimeStampedModel):
    offering = models.ForeignKey(
        ClassOffering, on_delete=models.CASCADE, related_name="enrollments"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="education_enrollments",
    )
    status = models.CharField(
        max_length=20,
        choices=EnrollmentStatus.choices,
        default=EnrollmentStatus.ENROLLED,
    )
    enrolled_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    final_grade = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    last_activity_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-enrolled_at"]
        unique_together = [("offering", "user")]

    def __str__(self):
        return f"{self.user.display_name} → {self.offering}"


# ---- Assessment -------------------------------------------------------
class Assessment(TimeStampedModel):
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="assessments"
    )
    module = models.ForeignKey(
        Module,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assessments",
    )
    code = models.CharField(max_length=20)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    kind = models.CharField(
        max_length=20, choices=AssessmentKind.choices, default=AssessmentKind.FORMATIVE
    )
    weight = models.FloatField(default=0.0, help_text="Percent of final grade")
    due_at = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.IntegerField(null=True, blank=True)
    is_published = models.BooleanField(default=False)
    body = models.TextField(
        blank=True, help_text="Question set / instructions (Markdown)"
    )

    class Meta:
        ordering = ["code"]
        unique_together = [("course", "code")]


class Rubric(TimeStampedModel):
    assessment = models.OneToOneField(
        Assessment, on_delete=models.CASCADE, related_name="rubric"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)


class RubricCriterion(TimeStampedModel):
    rubric = models.ForeignKey(
        Rubric, on_delete=models.CASCADE, related_name="criteria"
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    max_points = models.IntegerField(default=5)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ["order"]


class Submission(TimeStampedModel):
    assessment = models.ForeignKey(
        Assessment, on_delete=models.CASCADE, related_name="submissions"
    )
    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="submissions"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="submissions"
    )
    submitted_at = models.DateTimeField(default=timezone.now)
    body = models.TextField(blank=True)
    attachment_url = models.URLField(blank=True)
    grade = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    graded_at = models.DateTimeField(null=True, blank=True)
    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="graded_submissions",
    )
    feedback = models.TextField(blank=True)
    rubric_scores = models.JSONField(
        default=dict, blank=True, help_text="{criterion_id: points}"
    )

    class Meta:
        ordering = ["-submitted_at"]
        indexes = [
            models.Index(fields=["assessment", "-submitted_at"]),
            models.Index(fields=["user", "-submitted_at"]),
        ]


# ---- Credentials ------------------------------------------------------
class Credential(TimeStampedModel):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=200)
    kind = models.CharField(
        max_length=20,
        choices=CredentialKind.choices,
        default=CredentialKind.CERTIFICATE,
    )
    description = models.TextField(blank=True)
    issuer = models.ForeignKey(
        Institution,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issued_credentials",
    )
    program = models.ForeignKey(
        Program,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="credentials",
    )
    emoji = models.CharField(max_length=8, blank=True, default="🏅")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.emoji} {self.name}"


class CredentialRequirement(TimeStampedModel):
    credential = models.ForeignKey(
        Credential, on_delete=models.CASCADE, related_name="requirements"
    )
    kind = models.CharField(
        max_length=20,
        default="course",
        choices=[
            ("course", "Complete Course"),
            ("assessment", "Pass Assessment"),
            ("hours", "Hours of Study"),
            ("capstone", "Complete Capstone"),
        ],
    )
    target_id = models.UUIDField(null=True, blank=True)
    description = models.CharField(max_length=300, blank=True)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ["order"]


class CredentialAward(TimeStampedModel):
    credential = models.ForeignKey(
        Credential, on_delete=models.PROTECT, related_name="awards"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="education_credentials",
    )
    awarded_at = models.DateTimeField(default=timezone.now)
    verified = models.BooleanField(default=False)
    transcript_url = models.URLField(blank=True)

    class Meta:
        ordering = ["-awarded_at"]
        unique_together = [("credential", "user")]


# ---- Service configuration (the enablement grid) ---------------------
class ServiceConfig(TimeStampedModel):
    """Enablement of an educational service at any scope.

    The serving layer walks up the hierarchy (lesson → unit → module →
    course → program) and uses the most specific `enabled` value found.
    If nothing is set at any level, the service is disabled.
    """

    scope_type = models.CharField(max_length=20, choices=ServiceScope.choices)
    scope_id = models.UUIDField()
    service = models.CharField(max_length=30, choices=ServiceKind.choices)
    enabled = models.BooleanField(default=True)
    config = models.JSONField(
        default=dict,
        blank=True,
        help_text="Service-specific settings (e.g. {'model': 'llama3'})",
    )

    class Meta:
        unique_together = [("scope_type", "scope_id", "service")]
        indexes = [
            models.Index(fields=["scope_type", "scope_id"]),
            models.Index(fields=["service"]),
        ]

    def __str__(self):
        return f"{self.scope_type}/{self.service}={'on' if self.enabled else 'off'}"


# ---- Course assets (static files) ------------------------------------
class CourseAsset(TimeStampedModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="assets")
    path = models.CharField(
        max_length=500,
        db_index=True,
        help_text="Relative path within the course, e.g. 'module-01/unit-1-1/lesson-1.html'",
    )
    content_type = models.CharField(max_length=100)
    content = models.BinaryField()
    size_bytes = models.IntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True)

    class Meta:
        unique_together = [("course", "path")]
        ordering = ["path"]
        indexes = [models.Index(fields=["course", "path"])]

    def __str__(self):
        return f"{self.course.code}/{self.path}"


# ---- Deployment record -----------------------------------------------
class CourseDeployment(TimeStampedModel):
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="deployments"
    )
    deployed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    source_path = models.CharField(max_length=500)
    mode = models.CharField(max_length=20, choices=DeliveryMode.choices)
    enable_flags = models.JSONField(default=list, blank=True)
    asset_count = models.IntegerField(default=0)
    state = models.CharField(
        max_length=20,
        default="success",
        choices=[("success", "Success"), ("partial", "Partial"), ("error", "Error")],
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


# ---- Reputation -------------------------------------------------------
class ReputationEvent(TimeStampedModel):
    DOMAINS = [
        ("teaching", "Teaching"),
        ("learning", "Learning"),
        ("contribution", "Contribution"),
        ("design", "Course Design"),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="education_reputation",
    )
    domain = models.CharField(max_length=20, choices=DOMAINS, default="learning")
    delta = models.IntegerField()
    reason = models.CharField(max_length=64)
    target_type = models.CharField(max_length=32, blank=True)
    target_id = models.UUIDField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]


# ---- Audit ------------------------------------------------------------
class AuditLog(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="education_audit_logs", on_delete=models.SET_NULL, null=True, blank=True
    )
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    original_value = models.JSONField(default=dict, blank=True)
    modified_value = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


# ===========================================================================
# Injected service models
# ===========================================================================


class AssessmentQuestion(TimeStampedModel):
    """A single question within an Assessment. When an assessment has
    zero questions, it's treated as a free-form assignment (submission
    only), and gets routed through the Dropbox flow."""

    KIND_CHOICES = [
        ("multiple_choice", "Multiple choice"),
        ("short_answer", "Short answer"),
        ("long_answer", "Long answer"),
    ]
    assessment = models.ForeignKey(
        Assessment, on_delete=models.CASCADE, related_name="questions"
    )
    order = models.IntegerField(default=0)
    prompt = models.TextField()
    kind = models.CharField(
        max_length=20, choices=KIND_CHOICES, default="multiple_choice"
    )
    options = models.JSONField(
        default=list,
        blank=True,
        help_text="For multiple_choice: list of option strings",
    )
    correct_answer = models.CharField(
        max_length=500,
        blank=True,
        help_text="For multiple_choice: 0-based index as string. "
        "For short_answer: expected text.",
    )
    points = models.IntegerField(default=1)

    class Meta:
        ordering = ["order", "created_at"]

    def __str__(self):
        return f"{self.assessment.code} #{self.order + 1}"


# Extend Assessment with lesson scoping + a convenience for questions
Assessment.add_to_class(
    "lesson_path",
    models.CharField(
        max_length=500,
        blank=True,
        default="",
        help_text="If set, the assessment is scoped to a specific lesson path "
        "(e.g. 'module-01/unit-1-1/lesson-1.html'). Empty means "
        "course-level.",
    ),
)


class ForumThread(TimeStampedModel):
    """A discussion thread in a course. Scoped either to the course
    (`lesson_path=""`) or to a specific lesson page."""

    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="forum_threads"
    )
    lesson_path = models.CharField(max_length=500, blank=True, default="")
    title = models.CharField(max_length=300)
    body = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="forum_threads"
    )
    is_pinned = models.BooleanField(default=False)
    is_locked = models.BooleanField(default=False)
    view_count = models.IntegerField(default=0)

    class Meta:
        ordering = ["-is_pinned", "-updated_at"]
        indexes = [
            models.Index(fields=["course", "lesson_path", "-updated_at"]),
        ]

    def __str__(self):
        return self.title[:80]

    @property
    def reply_count(self):
        return self.posts.count()


class ForumPost(TimeStampedModel):
    thread = models.ForeignKey(
        ForumThread, on_delete=models.CASCADE, related_name="posts"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="forum_posts"
    )
    body = models.TextField()
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="replies"
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.author.display_name}: {self.body[:60]}"


class PageView(TimeStampedModel):
    """Lightweight page-view tracker for analytics."""

    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="page_views"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="course_page_views",
    )
    lesson_path = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["course", "-created_at"]),
        ]


# ===========================================================================
# Collaboration (peer review), Virtual Classroom, Advising
# ===========================================================================


class PeerReviewConfig(TimeStampedModel):
    """Enables peer review on an assessment. Only meaningful for
    free-form submissions — auto-graded quizzes skip this."""

    assessment = models.OneToOneField(
        Assessment,
        on_delete=models.CASCADE,
        related_name="peer_review_config",
    )
    reviewers_per_submission = models.IntegerField(default=2)
    anonymize_reviewers = models.BooleanField(default=True)
    anonymize_authors = models.BooleanField(default=True)
    instructions = models.TextField(blank=True)
    rubric = models.JSONField(
        default=list, blank=True, help_text="list of {name, description, max_points}"
    )

    def __str__(self):
        return f"Peer review for {self.assessment.code}"


class PeerReview(TimeStampedModel):
    """One peer's review of one submission."""

    STATUS_CHOICES = [
        ("assigned", "Assigned"),
        ("in_progress", "In progress"),
        ("submitted", "Submitted"),
        ("declined", "Declined"),
    ]
    submission = models.ForeignKey(
        Submission,
        on_delete=models.CASCADE,
        related_name="peer_reviews",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="peer_reviews_to_do",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="assigned")
    due_at = models.DateTimeField(null=True, blank=True)
    scores = models.JSONField(
        default=dict, blank=True, help_text="{'criterion_name': score}"
    )
    comments = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("submission", "reviewer")]
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["reviewer", "status"]),
            models.Index(fields=["submission"]),
        ]

    def __str__(self):
        return f"Review of submission {self.submission_id} by {self.reviewer.username}"


class VirtualSession(TimeStampedModel):
    """A synchronous session — office hours, tutorial, exam review."""

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("live", "Live"),
        ("ended", "Ended"),
        ("cancelled", "Cancelled"),
    ]
    KIND_CHOICES = [
        ("office_hours", "Office hours"),
        ("tutorial", "Tutorial"),
        ("review", "Exam review"),
        ("guest", "Guest speaker"),
        ("other", "Other"),
    ]
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="virtual_sessions",
    )
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="hosted_sessions",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="office_hours")
    starts_at = models.DateTimeField()
    duration_minutes = models.IntegerField(default=60)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="scheduled"
    )
    provider = models.CharField(max_length=20, default="jitsi")
    room_name = models.CharField(
        max_length=200, blank=True, help_text="Auto-generated for Jitsi"
    )
    external_url = models.URLField(blank=True, help_text="If provider is external")
    recording_url = models.URLField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-starts_at"]
        indexes = [models.Index(fields=["course", "-starts_at"])]

    def __str__(self):
        return f"{self.title} ({self.starts_at:%Y-%m-%d})"

    @property
    def ends_at(self):
        from datetime import timedelta

        return self.starts_at + timedelta(minutes=self.duration_minutes)

    @property
    def is_live(self):
        now = timezone.now()
        if self.status == "cancelled":
            return False
        if self.status == "live":
            return True
        if self.status == "scheduled":
            return self.starts_at <= now <= self.ends_at
        return False

    @property
    def join_url(self):
        if self.external_url:
            return self.external_url
        if self.room_name:
            return f"https://meet.jit.si/{self.room_name}"
        return ""

    def save(self, *args, **kwargs):
        if not self.room_name and self.provider == "jitsi":
            import uuid

            code = (self.course.code or "course")[:20].lower().replace(" ", "-")
            self.room_name = f"trustopen-{code}-{uuid.uuid4().hex[:10]}"
        super().save(*args, **kwargs)


class SessionAttendance(TimeStampedModel):
    session = models.ForeignKey(
        VirtualSession, on_delete=models.CASCADE, related_name="attendance"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="session_attendance",
    )
    joined_at = models.DateTimeField(default=timezone.now)
    left_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("session", "user")]
        ordering = ["-joined_at"]


class AdvisingRelationship(TimeStampedModel):
    """An advisor-advisee relationship, optionally scoped to a course."""

    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="advising_relationships_as_advisor",
    )
    advisee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="advising_relationships_as_advisee",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="advising_relationships",
    )
    active = models.BooleanField(default=True)

    class Meta:
        unique_together = [("advisor", "advisee", "course")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.advisor.username} → {self.advisee.username}"


class AdvisingSession(TimeStampedModel):
    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("held", "Held"),
        ("cancelled", "Cancelled"),
        ("no_show", "No show"),
    ]
    relationship = models.ForeignKey(
        AdvisingRelationship,
        on_delete=models.CASCADE,
        related_name="sessions",
    )
    title = models.CharField(max_length=200)
    scheduled_for = models.DateTimeField()
    held_at = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.IntegerField(default=30)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="scheduled"
    )
    notes = models.TextField(blank=True, help_text="Advisor-only notes")
    shared_notes = models.TextField(
        blank=True, help_text="Notes shared with the advisee"
    )

    class Meta:
        ordering = ["-scheduled_for"]


class AdvisingMessage(TimeStampedModel):
    """Async message in an advising relationship."""

    relationship = models.ForeignKey(
        AdvisingRelationship,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="advising_messages",
    )
    body = models.TextField()

    class Meta:
        ordering = ["created_at"]


# ===========================================================================
# Video rooms (ad-hoc WebRTC conferencing)
# ===========================================================================


class VideoRoom(TimeStampedModel):
    """An ad-hoc WebRTC room. Distinct from VirtualSession, which is a
    *scheduled* event typically served via an external provider (Jitsi).

    VideoRoom is instant-on: a learner clicks "Start room" and gets a
    URL they can share. Peers connect via WebRTC mesh through
    /ws/conference/<course>/<room>/.
    """

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="video_rooms",
    )
    name = models.SlugField(max_length=80)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_video_rooms",
    )
    description = models.CharField(max_length=300, blank=True)
    last_activity_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [("course", "name")]
        ordering = ["-last_activity_at"]
        indexes = [models.Index(fields=["course", "-last_activity_at"])]

    def __str__(self):
        return f"{self.course.code}/{self.name}"

    @property
    def is_active(self):
        from datetime import timedelta

        return self.last_activity_at >= timezone.now() - timedelta(hours=2)

    @property
    def active_member_count(self):
        return self.members.filter(left_at__isnull=True).count()


class VideoRoomMember(TimeStampedModel):
    """One user's presence in a room. Created on join; `left_at` set on
    disconnect. Rows persist so we can show "recently attended" later."""

    room = models.ForeignKey(
        VideoRoom,
        on_delete=models.CASCADE,
        related_name="members",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="video_room_memberships",
    )
    joined_at = models.DateTimeField(default=timezone.now)
    left_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-joined_at"]
        indexes = [models.Index(fields=["room", "left_at"])]


# ===========================================================================
# Draft authoring (in-DB course content before deployment)
# ===========================================================================


class DraftCourse(TimeStampedModel):
    """A course-in-progress. Editable by the professor and collaborators.
    Deployment compiles this to a static site + Course row."""

    class State(models.TextChoices):
        DRAFT = "draft", "Draft"
        IN_REVIEW = "in_review", "In review"
        APPROVED = "approved", "Approved"
        DEPLOYED = "deployed", "Deployed"
        ARCHIVED = "archived", "Archived"

    professor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="draft_courses"
    )
    program = models.ForeignKey(
        "Program",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="draft_courses",
    )
    # Link to the deployed Course after first deploy
    deployed_course = models.OneToOneField(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="draft_source",
    )

    slug = models.SlugField(unique=True, max_length=180)
    code = models.CharField(max_length=40)
    title = models.CharField(max_length=300)
    tagline = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    discipline = models.CharField(max_length=100, blank=True)
    subject = models.CharField(max_length=200, blank=True)
    difficulty = models.CharField(
        max_length=20,
        choices=CourseDifficulty.choices,
        default=CourseDifficulty.INTERMEDIATE,
    )
    cover_emoji = models.CharField(max_length=8, blank=True, default="📘")
    tags = models.JSONField(default=list, blank=True)
    license = models.CharField(max_length=40, blank=True, default="CC-BY-4.0")

    learning_outcomes = models.TextField(
        blank=True, help_text="Markdown — bullet list of outcomes"
    )

    state = models.CharField(max_length=20, choices=State.choices, default=State.DRAFT)
    is_public = models.BooleanField(
        default=False, help_text="Show in the catalog browser before deployment"
    )

    # Program alignment
    program_outcomes_covered = models.JSONField(
        default=list, blank=True, help_text="List of PLO codes this course supports"
    )

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["professor", "state"]),
            models.Index(fields=["slug"]),
        ]

    def __str__(self):
        return f"[Draft] {self.code} — {self.title}"


class DraftModule(TimeStampedModel):
    course = models.ForeignKey(
        DraftCourse, on_delete=models.CASCADE, related_name="modules"
    )
    number = models.IntegerField()
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ["number"]
        unique_together = [("course", "number")]

    def __str__(self):
        return f"M{self.number:02d} — {self.title}"


class DraftUnit(TimeStampedModel):
    module = models.ForeignKey(
        DraftModule, on_delete=models.CASCADE, related_name="units"
    )
    number = models.IntegerField()
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["number"]
        unique_together = [("module", "number")]

    @property
    def lessons(self):
        return self.lessons.all()

    def __str__(self):
        return f"U{self.number:02d} — {self.title}"


class DraftLesson(TimeStampedModel):
    """An editable lesson inside a DraftCourse.

    This is where the professor writes real content — with or without
    AI assistance. On deployment (via `deploy_draft_course`), a
    DraftLesson is compiled to a `Lesson` row and a `lesson-N.html`
    file in the catalog tree.
    """

    class State(models.TextChoices):
        EMPTY = "empty", "Empty"
        DRAFTING = "drafting", "Drafting"
        COMPLETE = "complete", "Complete"
        IN_REVIEW = "in_review", "In review"
        APPROVED = "approved", "Approved"

    unit = models.ForeignKey(
        DraftUnit,
        on_delete=models.CASCADE,
        related_name="lessons",
    )
    number = models.IntegerField()
    title = models.CharField(max_length=200)
    description = models.CharField(max_length=300, blank=True)

    # ---- Content (same shape as Lesson) -------------------------------
    body_md = models.TextField(
        blank=True,
        default="",
        help_text="Primary lesson content in Markdown",
    )
    learning_objectives = models.JSONField(default=list, blank=True)
    readings = models.JSONField(default=list, blank=True)
    activities = models.JSONField(default=list, blank=True)
    estimated_minutes = models.IntegerField(null=True, blank=True)

    # ---- Workflow -----------------------------------------------------
    state = models.CharField(
        max_length=20,
        choices=State.choices,
        default=State.EMPTY,
    )
    author_notes = models.TextField(
        blank=True,
        help_text="Private notes for the author, not published",
    )
    version = models.IntegerField(default=1)

    # ---- Provenance ---------------------------------------------------
    last_edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="edited_draft_lessons",
    )
    is_ai_assisted = models.BooleanField(default=False)
    ai_disclosure = models.TextField(blank=True)

    class Meta:
        db_table = "education_drafttopic"  # preserve existing table
        ordering = ["number"]
        unique_together = [("unit", "number")]

    def __str__(self):
        return f"L{self.number:02d} — {self.title}"

    @property
    def is_empty(self) -> bool:
        return not self.body_md.strip() and self.state == self.State.EMPTY

    @property
    def word_count(self) -> int:
        return len(self.body_md.split()) if self.body_md else 0


# ---- AI contributions -------------------------------------------------
class AIContribution(TimeStampedModel):
    ACTIONS = [
        ("explain", "Explain a concept"),
        ("hint", "Give a hint"),
        ("quiz", "Generate a quiz"),
        ("grade_assist", "Grade assistance"),
        ("outline", "Outline a course"),
        ("curriculum_map", "Map curriculum"),
        ("summarize", "Summarize content"),
        ("translate", "Translate content"),
        ("accessibility", "Accessibility check"),
        ("study_plan", "Build a study plan"),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="education_ai_contributions",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_contributions",
    )
    action = models.CharField(max_length=30, choices=ACTIONS)
    model = models.CharField(max_length=100)
    provider = models.CharField(max_length=100, default="ollama")
    prompt = models.TextField(blank=True)
    body = models.TextField()
    accepted = models.BooleanField(default=False)

    draft_course = models.ForeignKey(
        DraftCourse,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_contributions",
    )
    draft_lesson = models.ForeignKey(
        DraftLesson,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_contributions",
    )

    class Meta:
        ordering = ["-created_at"]


class DraftAssessment(TimeStampedModel):
    """Assessments defined at draft time; carried forward to deployed
    Assessment rows on deploy."""

    course = models.ForeignKey(
        DraftCourse, on_delete=models.CASCADE, related_name="assessments"
    )
    module = models.ForeignKey(
        DraftModule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assessments",
    )
    code = models.CharField(max_length=20)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    kind = models.CharField(
        max_length=20, choices=AssessmentKind.choices, default=AssessmentKind.FORMATIVE
    )
    weight = models.FloatField(default=0.0)
    body_md = models.TextField(blank=True)
    questions = models.JSONField(
        default=list,
        blank=True,
        help_text="list of {prompt, kind, options[], correct, points}",
    )

    class Meta:
        ordering = ["code"]
        unique_together = [("course", "code")]


class DraftAsset(TimeStampedModel):
    """Media, attachments, or generated content for a draft course."""

    course = models.ForeignKey(
        DraftCourse, on_delete=models.CASCADE, related_name="assets"
    )
    name = models.CharField(max_length=200)
    path = models.CharField(
        max_length=400, help_text="Relative path within the deployed course"
    )
    content_type = models.CharField(max_length=100, default="application/octet-stream")
    content = models.BinaryField()
    size_bytes = models.IntegerField(default=0)

    class Meta:
        unique_together = [("course", "path")]
        ordering = ["path"]


# ===========================================================================
# Collaboration (multi-role development)
# ===========================================================================


class CourseContributor(TimeStampedModel):
    """A user with a role on a draft course. Enables the collaboration
    workflow described in the prompt."""

    ROLES = [
        ("professor", "Professor"),
        ("sme", "Subject Matter Expert"),
        ("program_dir", "Program Director"),
        ("designer", "Instructional Designer"),
        ("reviewer", "Reviewer"),
        ("editor", "Editor"),
        ("designer_gfx", "Graphic Designer"),
        ("video", "Video Producer"),
        ("multimedia", "Multimedia Specialist"),
        ("chair", "Department Chair"),
        ("dean", "Dean"),
        ("qa", "Quality Assurance"),
        ("admin", "Platform Administrator"),
    ]
    course = models.ForeignKey(
        DraftCourse, on_delete=models.CASCADE, related_name="contributors"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="draft_contributions",
    )
    role = models.CharField(max_length=20, choices=ROLES, default="editor")
    can_edit = models.BooleanField(default=False)
    can_approve = models.BooleanField(default=False)

    class Meta:
        unique_together = [("course", "user", "role")]
        ordering = ["role", "-created_at"]


class DraftRevision(TimeStampedModel):
    """Snapshot of a draft course at a point in time. Created on every
    save of a DraftLesson or on-demand via the UI's 'Save snapshot' button."""

    course = models.ForeignKey(
        DraftCourse, on_delete=models.CASCADE, related_name="revisions"
    )
    snapshot = models.JSONField(
        default=dict, help_text="{modules: [...], units: [...], lessons: [...]}"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]


class DraftComment(TimeStampedModel):
    """A comment on a specific element of a draft course."""

    course = models.ForeignKey(
        DraftCourse, on_delete=models.CASCADE, related_name="comments"
    )
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    target_type = models.CharField(
        max_length=20,
        choices=[
            ("course", "Course"),
            ("module", "Module"),
            ("unit", "Unit"),
            ("lesson", "Lesson"),
            ("assessment", "Assessment"),
        ],
    )
    target_id = models.UUIDField(null=True, blank=True)
    body = models.TextField()
    resolved = models.BooleanField(default=False)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_comments",
    )

    class Meta:
        ordering = ["-created_at"]


class ApprovalStep(TimeStampedModel):
    """Workflow step: who needs to approve, what they approved, when."""

    STATE_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("skipped", "Skipped"),
    ]
    course = models.ForeignKey(
        DraftCourse, on_delete=models.CASCADE, related_name="approvals"
    )
    step_name = models.CharField(max_length=80)
    approver_role = models.CharField(max_length=20)
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    order = models.IntegerField(default=0)
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default="pending")
    note = models.TextField(blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order"]
        unique_together = [("course", "step_name")]


# ===========================================================================
# Program development
# ===========================================================================


class DraftProgram(TimeStampedModel):
    """A program-in-development. Deployment writes a program.json leaf
    inside a discipline.json folder."""

    class State(models.TextChoices):
        DRAFT = "draft", "Draft"
        IN_REVIEW = "in_review", "In review"
        APPROVED = "approved", "Approved"
        DEPLOYED = "deployed", "Deployed"
        ARCHIVED = "archived", "Archived"

    director = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="draft_programs",
    )
    institution = models.ForeignKey(
        Institution,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="draft_programs",
    )
    parent_node = models.ForeignKey(
        "CatalogNode",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Where in the catalog tree to deploy",
    )

    slug = models.SlugField(unique=True, max_length=180)
    code = models.CharField(max_length=40, blank=True)
    name = models.CharField(max_length=300)
    kind = models.CharField(
        max_length=20, choices=ProgramKind.choices, default=ProgramKind.CERTIFICATE
    )
    tagline = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    degree = models.CharField(max_length=40, blank=True)
    credits = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)
    duration = models.CharField(max_length=80, blank=True)
    icon = models.CharField(max_length=100, blank=True, default="fas fa-graduation-cap")
    color = models.CharField(max_length=7, blank=True, default="#2a6f97")

    admission_requirements = models.TextField(blank=True)
    graduation_requirements = models.TextField(blank=True)

    state = models.CharField(max_length=20, choices=State.choices, default=State.DRAFT)
    deployed_program = models.OneToOneField(
        Program,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="draft_source",
    )

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["director", "state"])]

    def __str__(self):
        return f"[Draft] {self.name}"


class DraftProgramOutcome(TimeStampedModel):
    """A program learning outcome (PLO)."""

    program = models.ForeignKey(
        DraftProgram, on_delete=models.CASCADE, related_name="outcomes"
    )
    code = models.CharField(max_length=20)
    description = models.TextField()
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ["order", "code"]
        unique_together = [("program", "code")]


class ProgramCourse(TimeStampedModel):
    """A course within a program's curriculum, with sequence position."""

    program = models.ForeignKey(
        DraftProgram, on_delete=models.CASCADE, related_name="courses"
    )
    draft_course = models.ForeignKey(
        DraftCourse, on_delete=models.SET_NULL, null=True, blank=True
    )
    deployed_course = models.ForeignKey(
        Course, on_delete=models.SET_NULL, null=True, blank=True
    )
    # External course codes that don't yet have a Course row
    external_code = models.CharField(max_length=40, blank=True)

    sequence = models.IntegerField(default=1)
    is_required = models.BooleanField(default=True)
    term_hint = models.CharField(
        max_length=40, blank=True, help_text="e.g. 'Year 1 Fall', 'Semester 2'"
    )

    class Meta:
        ordering = ["sequence", "external_code"]
        unique_together = [("program", "sequence")]


class CurriculumMap(TimeStampedModel):
    """Mapping from a course in a program to one or more PLOs."""

    program = models.ForeignKey(
        DraftProgram, on_delete=models.CASCADE, related_name="curriculum_maps"
    )
    program_course = models.ForeignKey(
        ProgramCourse, on_delete=models.CASCADE, related_name="outcome_links"
    )
    plo_code = models.CharField(max_length=20)
    strength = models.CharField(
        max_length=10,
        default="introduced",
        choices=[
            ("introduced", "Introduced"),
            ("reinforced", "Reinforced"),
            ("mastered", "Mastered"),
        ],
    )

    class Meta:
        unique_together = [("program_course", "plo_code")]


class ProgramDeployment(TimeStampedModel):
    program = models.ForeignKey(
        DraftProgram, on_delete=models.CASCADE, related_name="deployments"
    )
    deployed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    deployed_at = models.DateTimeField(default=timezone.now)
    target_path = models.CharField(max_length=500)
    state = models.CharField(
        max_length=20,
        default="success",
        choices=[("success", "Success"), ("error", "Error")],
    )
    report = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-deployed_at"]


def _render_markdown_safe(text: str) -> str:
    """Render Markdown to sanitized HTML. Used for the cached
    `content_html` field on Lesson. The deployment path uses its own
    renderer — this is only for admin previews and any code that wants
    to avoid re-rendering."""
    if not text:
        return ""
    try:
        import markdown as md
        import bleach

        html = md.markdown(
            text,
            extensions=["extra", "codehilite", "tables", "sane_lists"],
        )
        allowed_tags = set(bleach.sanitizer.ALLOWED_TAGS) | {
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "p",
            "pre",
            "code",
            "ul",
            "ol",
            "li",
            "blockquote",
            "table",
            "thead",
            "tbody",
            "tr",
            "th",
            "td",
            "img",
            "div",
            "span",
            "details",
            "summary",
            "hr",
            "br",
            "strong",
            "em",
            "a",
            "sub",
            "sup",
        }
        allowed_attrs = {
            "a": ["href", "title", "rel"],
            "img": ["src", "alt", "title"],
            "code": ["class"],
            "pre": ["class"],
        }
        return bleach.clean(
            html,
            tags=allowed_tags,
            attributes=allowed_attrs,
        )
    except Exception:
        return ""
