# education/management/commands/create_service_configs.py
"""Enable services (AI tutor, forum, dropbox, …) for courses.

Each ServiceConfig row is (scope_type, scope_id, service) → enabled + config.
effective_services() resolves the most-specific row, so seeding at COURSE
scope turns the service on for that course (unless a more specific row at
MODULE / UNIT / LESSON scope overrides it).

Run once per deployment; safe to re-run (uses get_or_create).
"""
from django.core.management.base import BaseCommand
from django.db import models, transaction

from education.models import Course, ServiceConfig, ServiceKind, ServiceScope


class Command(BaseCommand):
    help = "Enable services for every published course (or a single one)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--course", default=None,
            help="Course code or slug. Omit to seed every published course.",
        )
        parser.add_argument(
            "--services", default=None,
            help="Comma-separated ServiceKind values to enable "
                 "(default: all). Example: ai_tutor,forum,dropbox",
        )
        parser.add_argument(
            "--scope", choices=["course", "program"], default="course",
            help="Scope at which to create the config (default: course).",
        )
        parser.add_argument(
            "--disable", action="store_true",
            help="Set enabled=False instead of True.",
        )
        parser.add_argument(
            "--override", action="store_true",
            help="Update existing rows (default: skip them).",
        )
        parser.add_argument(
            "--dry-run", action="store_true",
            help="Print what would change without writing.",
        )

    def handle(self, *args, **options):
        all_services = [v for v, _ in ServiceKind.choices]
        wanted = set(all_services)
        if options["services"]:
            wanted = {s.strip() for s in options["services"].split(",") if s.strip()}
            unknown = wanted - set(all_services)
            if unknown:
                self.stderr.write(f"Unknown services: {sorted(unknown)}")
                self.stderr.write(f"Available: {sorted(all_services)}")
                return

        scope_map = {
            "course":  ServiceScope.COURSE,
            "program": ServiceScope.PROGRAM,
        }
        scope_type = scope_map[options["scope"]]

        # Discover the field type for scope_id — handle UUID or CharField.
        scope_id_field = ServiceConfig._meta.get_field("scope_id")
        sid_is_uuid = isinstance(scope_id_field, models.UUIDField)

        courses_qs = Course.objects.filter(is_published=True)
        if options["course"]:
            courses_qs = courses_qs.filter(
                models.Q(code=options["course"]) | models.Q(slug=options["course"])
            )
            if not courses_qs.exists():
                self.stderr.write(f"Course not found: {options['course']}")
                return

        enabled   = not options["disable"]
        override  = options["override"]
        dry       = options["dry_run"]

        created = updated = skipped = failed = 0

        for course in courses_qs:
            target = course.program if scope_type == ServiceScope.PROGRAM else course
            if target is None:
                self.stderr.write(
                    f"  ✗ {course.code}: no program (can't seed at program scope)"
                )
                failed += 1
                continue
            sid = target.id if sid_is_uuid else str(target.id)

            for svc in sorted(wanted):
                existing = ServiceConfig.objects.filter(
                    scope_type=scope_type,
                    scope_id=sid,
                    service=svc,
                ).first()

                if existing:
                    if override and existing.enabled != enabled:
                        if dry:
                            self.stdout.write(
                                f"  would update {course.code:20} {svc:20} "
                                f"{existing.enabled} → {enabled}"
                            )
                        else:
                            existing.enabled = enabled
                            existing.save(update_fields=["enabled"])
                        updated += 1
                    else:
                        skipped += 1
                    continue

                if dry:
                    self.stdout.write(
                        f"  would create {course.code:20} {svc:20} "
                        f"enabled={enabled}"
                    )
                else:
                    ServiceConfig.objects.create(
                        scope_type=scope_type,
                        scope_id=sid,
                        service=svc,
                        enabled=enabled,
                        config={},
                    )
                created += 1

        tag = " (dry run)" if dry else ""
        self.stdout.write(self.style.SUCCESS(
            f"\nDone. {created} created, {updated} updated, "
            f"{skipped} skipped, {failed} failed{tag}."
        ))
        