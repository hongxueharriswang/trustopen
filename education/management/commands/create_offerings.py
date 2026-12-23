"""Create a default ClassOffering for every published Course that has none.

Automatically finds or creates required FK prerequisites (Term, Institution,
Program, …) recursively before building the offerings.

Use --dry-run to preview: the entire run happens inside a transaction that
is rolled back at the end — every FK is resolved for real, every default
is validated, but nothing persists.
"""

from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.db import models, transaction
from django.utils import timezone

from education.models import Course, Enrollment


def _must_set(field):
    """True if a value must be supplied for this field on save."""
    if field.name in ("id", "pk"):
        return False
    if getattr(field, "auto_created", False):
        return False
    if field.null:
        return False
    if field.has_default():
        return False
    if isinstance(field, models.AutoField):
        return False
    if getattr(field, "auto_now", False) or getattr(field, "auto_now_add", False):
        return False
    return True


class Command(BaseCommand):
    help = "Create a default offering for every published course that has none."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true",
                            help="Validate without persisting (rolls back).")
        parser.add_argument("--term-name", default=None,
                            help="Name for the auto-created Term.")
        parser.add_argument("--term-starts", default=None,
                            help="Term start date (YYYY-MM-DD). Default: today.")
        parser.add_argument("--term-ends", default=None,
                            help="Term end date (YYYY-MM-DD). Default: today+120d.")
        parser.add_argument("--institution-name", default="TrustOpen",
                            help="Name for the auto-created Institution.")

    def handle(self, *args, **options):
        OfferingModel = Enrollment._meta.get_field("offering").related_model
        self.stdout.write(self.style.MIGRATE_HEADING(
            f"=== Offering model: {OfferingModel.__name__} ==="
        ))

        if options["dry_run"]:
            self.stdout.write(self.style.WARNING(
                "Dry run — will roll back at the end."
            ))

        try:
            with transaction.atomic():
                self._run(OfferingModel, options)
                if options["dry_run"]:
                    transaction.set_rollback(True)
                    self.stdout.write(self.style.WARNING(
                        "\nRolled back — nothing was persisted."
                    ))
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"\n✗ Aborted: {exc}"))

    # ------------------------------------------------------------------

    def _run(self, OfferingModel, options):
        # 1. Required FK fields on the offering model.
        required_fks = [
            f for f in OfferingModel._meta.fields
            if isinstance(f, models.ForeignKey) and _must_set(f)
        ]
        self.stdout.write("Required FK fields:")
        for f in required_fks:
            self.stdout.write(f"  {f.name:20} → {f.related_model.__name__}")

        # 2. Resolve each required FK EXCEPT `course` (per-offering).
        fk_values = {}
        for f in required_fks:
            if f.name == "course" or f.related_model.__name__ == "Course":
                continue
            self.stdout.write(
                f"\nResolving {f.name} → {f.related_model.__name__}:"
            )
            fk_values[f.name] = self._ensure_instance(f.related_model, options, depth=0)

        # 3. Create an offering per course if it has none.
        courses = list(Course.objects.filter(is_published=True))
        self.stdout.write(f"\nProcessing {len(courses)} course(s)…")
        created = skipped = failed = 0

        for course in courses:
            if OfferingModel.objects.filter(course=course).exists():
                skipped += 1
                continue

            defaults = {"course": course, **fk_values}
            bad_field = self._fill_scalars(OfferingModel, course, defaults)
            if bad_field:
                self.stderr.write(self.style.ERROR(
                    f"  ✗ {course.code}: cannot infer required field {bad_field!r}"
                ))
                failed += 1
                continue

            try:
                OfferingModel.objects.create(**defaults)
                created += 1
                self.stdout.write(self.style.SUCCESS(f"  ✓ {course.code}"))
            except Exception as exc:
                failed += 1
                self.stderr.write(self.style.ERROR(f"  ✗ {course.code}: {exc}"))

        self.stdout.write(self.style.SUCCESS(
            f"\nDone. {created} created, {skipped} skipped, {failed} failed."
        ))

    # ------------------------------------------------------------------

    def _ensure_instance(self, model, options, depth=0):
        """Find or create an instance of `model`, recursively resolving
        required FKs on it. Raises RuntimeError on failure."""
        if depth > 6:
            raise RuntimeError(f"recursion too deep at {model.__name__}")

        # 1. Existing in DB (visible inside the transaction)?
        existing = model.objects.first()
        if existing:
            self.stdout.write(
                f"  {model.__name__:16} → using existing: {existing}"
            )
            return existing

        # 2. Scalar defaults.
        defaults = self._prereq_scalar_defaults(model, options)
        if defaults is None:
            self._dump_required(model)
            raise RuntimeError(
                f"cannot auto-create {model.__name__}: unknown required field"
            )

        # 3. Required FKs on this prereq — resolve recursively.
        for f in model._meta.fields:
            if not isinstance(f, models.ForeignKey):
                continue
            if not _must_set(f):
                continue
            if f.name in defaults:
                continue
            self.stdout.write(
                f"    {model.__name__}.{f.name} → {f.related_model.__name__}"
            )
            defaults[f.name] = self._ensure_instance(
                f.related_model, options, depth + 1
            )

        # 4. Create.
        obj = model.objects.create(**defaults)
        self.stdout.write(self.style.SUCCESS(
            f"  {model.__name__:16} → created: {obj}"
        ))
        return obj

    # ------------------------------------------------------------------

    def _prereq_scalar_defaults(self, model, options):
        """Return a dict of scalar defaults for a prerequisite model, or
        None if a required non-FK field can't be inferred."""
        now = timezone.now()
        field_names = {f.name for f in model._meta.fields}
        model_name = model.__name__

        # Parse CLI date overrides.
        def _d(val, fallback):
            if not val:
                return fallback
            if isinstance(val, date):
                return val
            try:
                return date.fromisoformat(str(val))
            except ValueError:
                return fallback

        starts_on  = _d(options.get("term_starts"), now.date())
        ends_on    = _d(options.get("term_ends"),
                        (now + timedelta(days=120)).date())
        starts_at  = now
        ends_at    = now + timedelta(days=120)

        if model_name == "Term":
            term_name = options["term_name"] or f"{now.year} Current"
            candidates = {
                "name":       term_name,
                "title":      term_name,
                "code":       f"{now.year}-current",
                "slug":       f"{now.year}-current",
                "year":       now.year,
                "season":     "Fall",
                "semester":   "Fall",
                "starts_on":  starts_on,
                "starts_at":  starts_at,
                "start_date": starts_on,
                "ends_on":    ends_on,
                "ends_at":    ends_at,
                "end_date":   ends_on,
                "is_active":  True,
                "active":     True,
            }
        elif model_name == "Institution":
            inst_name = options["institution_name"]
            candidates = {
                "name":      inst_name,
                "title":     inst_name,
                "code":      "trustopen",
                "slug":      "trustopen",
                "is_active": True,
                "active":    True,
            }
        elif model_name == "Program":
            candidates = {
                "name":      "General",
                "title":     "General",
                "code":      "general",
                "slug":      "general",
                "is_active": True,
                "active":    True,
            }
        else:
            candidates = {}

        defaults = {k: v for k, v in candidates.items() if k in field_names}

        # Fill remaining required non-FK fields by type.
        for f in model._meta.fields:
            if not _must_set(f):
                continue
            if isinstance(f, models.ForeignKey):
                continue  # handled by _ensure_instance
            if f.name in defaults:
                continue
            val = self._type_default(f)
            if val is None:
                return None
            defaults[f.name] = val

        return defaults

    # ------------------------------------------------------------------

    def _fill_scalars(self, model, course, defaults):
        """Fill remaining required scalar fields on the offering model.
        Returns the name of an unfillable field, or None on success."""
        for f in model._meta.fields:
            if not _must_set(f):
                continue
            if isinstance(f, models.ForeignKey):
                continue
            if f.name in defaults:
                continue

            fname = f.name
            if fname in ("code", "slug"):
                defaults[fname] = course.code;  continue
            if fname in ("name", "title"):
                defaults[fname] = f"{course.code} — current offering";  continue
            if fname in ("is_active", "active", "published", "is_published"):
                defaults[fname] = True;  continue
            if fname in ("starts_on", "start_date"):
                defaults[fname] = timezone.now().date();  continue
            if fname in ("ends_on", "end_date"):
                defaults[fname] = (timezone.now() + timedelta(days=120)).date();  continue
            if fname in ("starts_at", "opens_at"):
                defaults[fname] = timezone.now();  continue
            if fname in ("ends_at", "closes_at"):
                defaults[fname] = timezone.now() + timedelta(days=120);  continue
            if fname in ("capacity", "max_students", "enrollment_limit"):
                defaults[fname] = 999;  continue
            if fname == "year":
                defaults[fname] = timezone.now().year;  continue
            if fname in ("season", "semester"):
                defaults[fname] = "Fall";  continue
            if fname == "section":
                defaults[fname] = "001";  continue

            val = self._type_default(f)
            if val is None:
                return fname
            defaults[fname] = val

        return None

    # ------------------------------------------------------------------

    def _type_default(self, field):
        cls = field.__class__.__name__
        if cls in ("CharField", "SlugField", "TextField",
                   "EmailField", "URLField"):
            return ""
        if cls in ("IntegerField", "BigIntegerField",
                   "PositiveIntegerField", "SmallIntegerField"):
            return 0
        if cls in ("DecimalField", "FloatField"):
            return 0.0
        if cls == "BooleanField":
            return False
        if cls == "DateTimeField":
            return timezone.now()
        if cls == "DateField":
            return timezone.now().date()
        return None

    def _dump_required(self, model):
        self.stderr.write(f"    {model.__name__} required fields:")
        for f in model._meta.fields:
            if not _must_set(f):
                continue
            kind = (f"FK → {f.related_model.__name__}"
                    if isinstance(f, models.ForeignKey)
                    else f.__class__.__name__)
            self.stderr.write(f"      {f.name:20} {kind}")