"""
Copy course bundles from a source directory tree into
``MEDIA_ROOT/course_assets/`` and register each course in the DB.

Layout of the source tree (``source``):

    source/
    ├── styles.css                ← shared CSS (copied to target root)
    ├── _trustopen-chrome.css     ← shared CSS (copied to target root)
    ├── agis001/                  ← one course per folder
    │   ├── index.html
    │   └── lessons/…
    ├── agis002/
    │   └── …
    └── …

Layout of the target (``MEDIA_ROOT/course_assets/``):

    course_assets/
    ├── styles.css                ← shared CSS at root
    ├── _trustopen-chrome.css
    ├── agis001/                  ← per-course files
    │   ├── index.html
    │   └── lessons/…
    └── agis002/
        └── …

Shared CSS is copied once to the root and NOT duplicated inside each
course folder. ``serve.py`` falls back to the root when a file isn't
found under ``<code>/`` — so ``/education/learn/<slug>/styles.css``
resolves to the shared copy.
"""

import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from education.course_deploy import create_course_row
from education.models import Institution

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
        "register each course in the Course table. "
        "Shared CSS at the source root is copied once to the target root."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "source",
            help="Path to the directory containing one subfolder per course.",
        )
        parser.add_argument(
            "--target",
            default=None,
            help="Destination directory. Defaults to MEDIA_ROOT/course_assets.",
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
            help="Show what would be copied without writing anything.",
        )
        parser.add_argument(
            "--write-inferred-meta",
            action="store_true",
            help=(
                "If a course has index.html but no course.json, write an "
                "inferred course.json next to the copied files."
            ),
        )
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
            help="Create Course rows with is_published=False.",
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

        # ---- Resolve DB options before copying anything ----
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

        # ---- Detect shared CSS at the source root ----
        # Any *.css file directly under `source` (not inside a course
        # subfolder) is treated as shared across all courses.
        shared_css_files = sorted(
            p for p in source.iterdir()
            if p.is_file() and p.suffix.lower() == ".css"
        )
        shared_css_names = {p.name for p in shared_css_files}

        if shared_css_files:
            self.stdout.write(self.style.MIGRATE_HEADING(
                f"Shared CSS ({len(shared_css_files)}): "
                + ", ".join(p.name for p in shared_css_files)
            ))
            copied = 0
            for src_file in shared_css_files:
                dst_file = target / src_file.name
                if mode == "skip" and dst_file.exists():
                    continue
                if mode in ("overwrite", "sync") and dst_file.exists():
                    if src_file.read_bytes() == dst_file.read_bytes():
                        continue
                if dry_run:
                    self.stdout.write(f"  shared: {src_file.name} -> {dst_file}")
                else:
                    shutil.copy2(src_file, dst_file)
                    copied += 1
            if not dry_run:
                self.stdout.write(
                    f"  shared CSS: {copied} copied to {target}"
                )

        # ---- Enumerate course folders ----
        course_dirs = sorted(
            p for p in source.iterdir()
            if p.is_dir() and p.name not in SKIP_NAMES
        )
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
                shared_css_names=shared_css_names,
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

    # ------------------------------------------------------------------
    def _copy_course(
        self,
        course_dir: Path,
        target_root: Path,
        mode: str,
        dry_run: bool,
        write_meta: bool,
        shared_css_names: set = None,
    ):
        """Copy one course's files. Skips any file whose name is in
        ``shared_css_names`` (those were already copied to the target
        root and are served via the shared fallback)."""
        shared_css_names = shared_css_names or set()
        dest = target_root / course_dir.name

        # Gather files, skipping junk AND shared CSS names.
        source_files = []
        for p in course_dir.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(course_dir)
            if _should_skip(rel):
                continue
            # Skip CSS files whose name matches a shared CSS at the
            # source root — those live at the target root now.
            if (
                p.suffix.lower() == ".css"
                and p.name in shared_css_names
            ):
                continue
            source_files.append(p)

        copied = skipped = deleted = 0
        bytes_copied = 0

        if not dry_run:
            dest.mkdir(parents=True, exist_ok=True)

        # sync: delete target files not in source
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

        # Copy every source file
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

        if write_meta and not dry_run:
            meta_path = dest / "course.json"
            index_path = dest / "index.html"
            if index_path.exists() and not meta_path.exists():
                meta_path.write_text(
                    '{"title": "' + course_dir.name + '", "source": "inferred"}',
                    encoding="utf-8",
                )

        return copied, skipped, deleted, bytes_copied