"""
Copy course bundles from a source directory tree into the TrustOpen
Education media tree, and register each course in the database.

Each direct subfolder of ``source`` is one course. Every file inside that
subfolder (HTML, JSON, images, CSS, PDFs, video posters, etc.) is copied
recursively to ``<target>/<course-slug>/<relative-path>``. After copying,
a ``Course`` row is created or updated via
``education.course_deploy.create_course_row`` so the course appears in
``/education/catalog`` and in the education home page's course count.
"""
import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from education.course_deploy import create_course_row
from education.models import Institution

# Files and folders that should never be copied even if present in a
# source course bundle. Add to this list as new editors/tools join the
# project.
SKIP_NAMES = {
    "__pycache__",
    ".DS_Store",
    "Thumbs.db",
    ".git",
    ".svn",
    ".hg",
    ".idea",
    ".vscode",
    ".pytest_cache",
    "node_modules",
}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def _should_skip(path: Path) -> bool:
    if any(part in SKIP_NAMES for part in path.parts):
        return True
    if path.suffix.lower() in SKIP_SUFFIXES:
        return True
    return False


class Command(BaseCommand):
    help = (
        "Copy course bundles (all files) into media/course_assets/ and "
        "register each course in the Course table."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "source",
            help="Path to the directory containing one subfolder per course.",
        )
        parser.add_argument(
            "--target",
            default=None,
            help=(
                "Destination directory. Defaults to "
                "MEDIA_ROOT/course_assets."
            ),
        )
        parser.add_argument(
            "--mode",
            choices=["skip", "overwrite", "sync"],
            default="skip",
            help=(
                "skip: leave existing files alone; "
                "overwrite: replace files that differ; "
                "sync: overwrite AND delete target files not present in source."
            ),
        )
        parser.add_argument(
            "--filter",
            default=None,
            help="Only process course folders whose name contains this substring.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show what would be copied without writing anything "
                 "(also skips DB registration).",
        )
        parser.add_argument(
            "--write-inferred-meta",
            action="store_true",
            help=(
                "If a course has index.html but no course.json, write an "
                "inferred course.json next to the copied files."
            ),
        )

        # ---- DB registration options ----
        parser.add_argument(
            "--no-db",
            action="store_true",
            help="Skip creating/updating Course rows (file copy only).",
        )
        parser.add_argument(
            "--institution",
            default=None,
            help="Institution slug to attach to every created Course row.",
        )
        parser.add_argument(
            "--professor",
            default=None,
            help="Username of the professor to attach to every Course row.",
        )
        parser.add_argument(
            "--discipline",
            default="",
            help="Default discipline for created Course rows.",
        )
        parser.add_argument(
            "--subject",
            default="",
            help="Default subject for created Course rows.",
        )
        parser.add_argument(
            "--no-publish",
            action="store_true",
            help="Create Course rows with is_published=False "
                 "(hidden from catalog).",
        )

    def handle(self, *args, **options):
        source = Path(options["source"]).expanduser().resolve()
        if not source.is_dir():
            raise CommandError(f"Source directory does not exist: {source}")

        target = (
            Path(options["target"]).expanduser().resolve()
            if options["target"]
            else Path(settings.MEDIA_ROOT) / "course_assets"
        )
        target.mkdir(parents=True, exist_ok=True)

        mode       = options["mode"]
        flt        = options["filter"]
        dry_run    = options["dry_run"]
        write_meta = options["write_inferred_meta"]
        do_db      = not (options["no_db"] or dry_run)

        # ---- Resolve DB-related options up-front so a typo fails before
        #      copying thousands of files.
        institution = None
        if options["institution"]:
            institution = Institution.objects.filter(
                slug=options["institution"]
            ).first()
            if not institution:
                raise CommandError(
                    f"Institution not found: {options['institution']}"
                )

        professor = None
        if options["professor"]:
            professor = User.objects.filter(
                username=options["professor"]
            ).first()
            if not professor:
                raise CommandError(
                    f"Professor not found: {options['professor']}"
                )

        course_dirs = sorted(p for p in source.iterdir() if p.is_dir())
        if flt:
            course_dirs = [p for p in course_dirs if flt in p.name]

        if not course_dirs:
            self.stdout.write(self.style.WARNING(
                f"No course folders found under {source}"
            ))
            return

        total_files   = 0
        total_bytes   = 0
        total_created = 0
        total_updated = 0
        failed        = []

        for course_dir in course_dirs:
            copied, skipped, deleted, nbytes = self._copy_course(
                course_dir, target, mode, dry_run, write_meta,
            )
            total_files += copied
            total_bytes += nbytes
            verb = "would copy" if dry_run else "copied"
            self.stdout.write(
                f"{course_dir.name:40} "
                f"{verb} {copied:4d} files ({nbytes / 1024:,.0f} KB)"
                + (f", skipped {skipped}" if skipped else "")
                + (f", deleted {deleted}" if deleted else "")
            )

            # ---- DB registration ----
            if do_db:
                dest = target / course_dir.name
                try:
                    course, created = create_course_row(
                        dest,
                        code=course_dir.name,
                        discipline=options["discipline"],
                        subject=options["subject"],
                        institution=institution,
                        professor=professor,
                        is_published=not options["no_publish"],
                    )
                    if created:
                        total_created += 1
                        self.stdout.write(
                            f"  DB: created Course code={course.code}"
                        )
                    else:
                        total_updated += 1
                        self.stdout.write(
                            f"  DB: updated Course code={course.code}"
                        )
                except Exception as exc:
                    failed.append((course_dir.name, str(exc)))
                    self.stderr.write(self.style.ERROR(
                        f"  DB: FAILED for {course_dir.name}: {exc}"
                    ))

        self.stdout.write(self.style.SUCCESS(
            f"Done. {total_files} files, "
            f"{total_bytes / 1024 / 1024:.2f} MB -> {target}"
        ))

        if do_db:
            self.stdout.write(
                f"DB: {total_created} created, {total_updated} updated"
                + (f", {len(failed)} failed" if failed else "")
            )
            if failed:
                self.stderr.write(self.style.WARNING("Failed courses:"))
                for name, err in failed:
                    self.stderr.write(f"  {name}: {err}")
        elif dry_run and not options["no_db"]:
            self.stdout.write(self.style.WARNING(
                "DB registration skipped (--dry-run)."
            ))

    # ------------------------------------------------------------------
    # File copy routine — unchanged
    # ------------------------------------------------------------------
    def _copy_course(self, course_dir: Path, target_root: Path,
                     mode: str, dry_run: bool, write_meta: bool):
        dest = target_root / course_dir.name

        source_files = [
            p for p in course_dir.rglob("*")
            if p.is_file() and not _should_skip(p.relative_to(course_dir))
        ]

        copied = skipped = deleted = 0
        bytes_copied = 0

        if not dry_run:
            dest.mkdir(parents=True, exist_ok=True)

        # ----- 1. sync: delete target files not in source -----
        if mode == "sync" and dest.exists():
            existing = {
                p.relative_to(dest)
                for p in dest.rglob("*")
                if p.is_file()
            }
            source_rels = {p.relative_to(course_dir) for p in source_files}
            for extra in existing - source_rels:
                if dry_run:
                    self.stdout.write(f"  would delete {dest / extra}")
                else:
                    (dest / extra).unlink(missing_ok=True)
                deleted += 1
            if not dry_run:
                for d in sorted(
                    (p for p in dest.rglob("*") if p.is_dir()),
                    key=lambda p: len(p.parts),
                    reverse=True,
                ):
                    try:
                        d.rmdir()
                    except OSError:
                        pass

        # ----- 2. copy every source file -----
        for src_file in source_files:
            rel = src_file.relative_to(course_dir)
            dst_file = dest / rel
            size = src_file.stat().st_size

            if mode == "skip" and dst_file.exists():
                skipped += 1
                continue

            if (
                dst_file.exists()
                and mode in ("overwrite", "sync")
                and dst_file.stat().st_size == size
            ):
                if src_file.read_bytes() == dst_file.read_bytes():
                    skipped += 1
                    continue

            if dry_run:
                self.stdout.write(f"  copy {rel}")
            else:
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_file, dst_file)
            copied += 1
            bytes_copied += size

        # ----- 3. optionally write an inferred course.json -----
        if write_meta and not dry_run:
            meta_path = dest / "course.json"
            index_path = dest / "index.html"
            if index_path.exists() and not meta_path.exists():
                meta_path.write_text(
                    '{"title": "' + course_dir.name + '", "source": "inferred"}',
                    encoding="utf-8",
                )

        return copied, skipped, deleted, bytes_copied