"""build-tree — materialise taxonomy.json into the catalog folder tree.

Reads taxonomy.json and creates:
    · Container folders with discipline.json
    · Program leaves with program.json
    · Course folders with placeholder index.html

Idempotent: existing metadata and placeholders are preserved unless the
file would change or --force is passed. Reports orphans (filesystem
entries not in taxonomy) at the end.

Usage:
    python manage.py build-tree
    python manage.py build-tree --tree
    python manage.py build-tree --dry-run
    python manage.py build-tree --force
    python manage.py build-tree -f taxonomy.json --root ./catalog-root
"""

import json
import os
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


DIGIT_RUN_RX = re.compile(r"\d{3,}")
META_FIELDS = ("name", "icon", "color", "tagline", "description")
PROGRAM_FIELDS = (
    "name",
    "code",
    "degree",
    "credits",
    "duration",
    "tagline",
    "description",
    "icon",
    "color",
    "core_courses",
    "electives",
    "requirements",
)
SKIP_DIRS = {
    ".git",
    ".github",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "dist",
    "build",
    "_build",
    "assets",
    "img",
    "images",
    "css",
    "js",
    "static",
    "templates",
}


class Command(BaseCommand):
    help = "Materialise taxonomy.json into the catalog folder tree."

    def add_arguments(self, parser):
        parser.add_argument(
            "-f",
            "--taxonomy",
            "--file",
            dest="taxonomy",
            default=None,
            help="Path to taxonomy.json (default: BASE_DIR/taxonomy.json)",
        )
        parser.add_argument(
            "--root",
            default=None,
            help="Target tree root (default: settings.CATALOG_ROOT)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show the plan without writing anything to disk",
        )
        parser.add_argument(
            "--tree",
            action="store_true",
            help="Print the taxonomy tree and exit (no writes)",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Overwrite existing placeholders and metadata",
        )

    # =================================================================
    # Entry point
    # =================================================================
    def handle(self, *args, **opts):
        tax_path = self._locate_taxonomy(opts["taxonomy"])
        root = Path(opts["root"] or settings.CATALOG_ROOT).expanduser().resolve()

        if not tax_path.exists():
            raise CommandError(f"taxonomy.json not found: {tax_path}")

        try:
            data = json.loads(tax_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise CommandError(f"Invalid taxonomy: {e}")

        tree = data.get("root", {})
        if not tree:
            raise CommandError("taxonomy.json has no 'root' key")

        if opts["tree"]:
            self._print_tree(tree, is_root=True)
            return

        prefix = "[dry-run] " if opts["dry_run"] else ""
        self.stdout.write(f"{prefix}Reading {tax_path}")
        self.stdout.write(f"{prefix}Target root: {root}")

        if not opts["dry_run"]:
            root.mkdir(parents=True, exist_ok=True)

        stats = _Stats()

        # Walk top-level children
        for child in tree.get("children", []):
            if child.get("type") == "program":
                self._build_program(
                    root,
                    child,
                    stats,
                    dry_run=opts["dry_run"],
                    force=opts["force"],
                )
            else:
                self._build_node(
                    root,
                    child,
                    stats,
                    inherited_color=None,
                    dry_run=opts["dry_run"],
                    force=opts["force"],
                )

        # Root-level courses (e.g. general_study entries)
        for course in tree.get("courses", []):
            self._build_course(
                root,
                course,
                stats,
                dry_run=opts["dry_run"],
                force=opts["force"],
            )

        self._summary(stats, root, opts["dry_run"])
        self._report_orphans(root, tree)

    # =================================================================
    # Taxonomy resolution
    # =================================================================
    def _locate_taxonomy(self, override: str | None) -> Path:
        if override:
            p = Path(override).expanduser()
            if not p.is_absolute():
                for base in (Path(settings.BASE_DIR), Path.cwd()):
                    cand = base / p
                    if cand.exists():
                        return cand
            return p
        for base in (Path(settings.BASE_DIR), Path.cwd()):
            for name in ("taxonomy.json", "catalogue.json"):
                cand = base / name
                if cand.exists():
                    return cand
        return Path(settings.BASE_DIR) / "taxonomy.json"

    # =================================================================
    # Container building
    # =================================================================
    def _build_node(
        self,
        parent_dir: Path,
        node: dict,
        stats: "_Stats",
        inherited_color: str | None,
        dry_run: bool,
        force: bool,
    ):
        slug = node.get("slug", "")
        if not slug:
            return

        node_dir = parent_dir / slug
        if not dry_run:
            node_dir.mkdir(exist_ok=True)

        effective_color = node.get("color") or inherited_color
        result = self._write_discipline(
            node_dir,
            node,
            effective_color,
            dry_run=dry_run,
            force=force,
        )
        if result == "written":
            stats.discipline_written += 1
        elif result == "unchanged":
            stats.discipline_unchanged += 1
        stats.nodes += 1

        for child in node.get("children", []):
            if child.get("type") == "program":
                self._build_program(
                    node_dir,
                    child,
                    stats,
                    dry_run=dry_run,
                    force=force,
                )
            else:
                self._build_node(
                    node_dir,
                    child,
                    stats,
                    inherited_color=effective_color,
                    dry_run=dry_run,
                    force=force,
                )

        for course in node.get("courses", []):
            self._build_course(
                node_dir,
                course,
                stats,
                dry_run=dry_run,
                force=force,
            )

    # =================================================================
    # Program building
    # =================================================================
    def _build_program(
        self,
        parent_dir: Path,
        program: dict,
        stats: "_Stats",
        dry_run: bool,
        force: bool,
    ):
        slug = program.get("slug")
        if not slug:
            return

        prog_dir = parent_dir / slug
        if not dry_run:
            prog_dir.mkdir(exist_ok=True)

        result = self._write_program(
            prog_dir,
            program,
            dry_run=dry_run,
            force=force,
        )
        if result == "written":
            stats.programs_written += 1
        elif result == "unchanged":
            stats.programs_unchanged += 1
        stats.programs += 1

    # =================================================================
    # Course building
    # =================================================================
    def _build_course(
        self,
        parent_dir: Path,
        course: dict,
        stats: "_Stats",
        dry_run: bool,
        force: bool,
    ):
        if not course.get("code"):
            return

        slug = course.get("slug") or re.sub(r"\s+", "", course["code"].lower())
        course_dir = parent_dir / slug
        idx = course_dir / "index.html"

        already_exists = idx.exists() and not force

        if not dry_run:
            course_dir.mkdir(exist_ok=True)
            if not already_exists:
                idx.write_text(
                    self._placeholder_html(course),
                    encoding="utf-8",
                )

        if already_exists:
            stats.placeholders_kept += 1
        else:
            stats.placeholders_created += 1
        stats.courses += 1

    # =================================================================
    # Metadata writers — return "written" | "unchanged" | "skipped"
    # =================================================================
    def _write_discipline(
        self,
        node_dir: Path,
        node: dict,
        inherited_color: str | None,
        dry_run: bool,
        force: bool,
    ) -> str:
        meta = {k: node[k] for k in META_FIELDS if k in node}
        if inherited_color and "color" not in meta:
            meta["color"] = inherited_color
        if not meta:
            return "skipped"

        path = node_dir / "discipline.json"
        content = json.dumps(meta, indent=2, ensure_ascii=False) + "\n"

        if path.exists() and not force:
            try:
                if path.read_text(encoding="utf-8") == content:
                    return "unchanged"
            except OSError:
                pass

        if not dry_run:
            path.write_text(content, encoding="utf-8")
        return "written"

    def _write_program(
        self,
        prog_dir: Path,
        program: dict,
        dry_run: bool,
        force: bool,
    ) -> str:
        """Merge program.json. Taxonomy fields override; any extra fields
        already on disk (e.g. generated_at from a DraftProgram deploy) are
        preserved."""
        path = prog_dir / "program.json"

        existing = {}
        if path.exists():
            try:
                existing = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                existing = {}

        manifest = dict(existing)
        for k in PROGRAM_FIELDS:
            if k in program:
                manifest[k] = program[k]
        if "slug" in program:
            manifest["slug"] = program["slug"]

        content = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"

        if path.exists() and not force:
            try:
                if path.read_text(encoding="utf-8") == content:
                    return "unchanged"
            except OSError:
                pass

        if not dry_run:
            path.write_text(content, encoding="utf-8")
        return "written"

    # =================================================================
    # Placeholder HTML
    # =================================================================
    def _placeholder_html(self, course: dict) -> str:
        from html import escape

        code = escape(course["code"])
        title = escape(course["title"])
        topic = escape(course.get("topic", ""))
        desc = escape(
            course.get("description", f"{course['code']} — {course['title']}.")
        )
        topic_meta = (
            f'\n<meta name="course-topic" content="{topic}" />' if topic else ""
        )
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{code} — {title}</title>
<meta name="course-code" content="{code}" />
<meta name="course-title" content="{title}" />{topic_meta}
<meta name="description" content="{desc}" />
</head>
<body>
<main class="wrap">
<h1>{code} — {title}</h1>
<p>Replace this placeholder with the real course landing page content.</p>
</main>
</body>
</html>
"""

    # =================================================================
    # Tree printer (matches original script's output)
    # =================================================================
    def _print_tree(
        self,
        node: dict,
        prefix: str = "",
        is_last: bool = True,
        is_root: bool = False,
    ):
        if is_root:
            self.stdout.write("Catalogue")
            entries = list(node.get("children", [])) + list(node.get("courses", []))
            for i, item in enumerate(entries):
                self._print_tree(item, is_last=(i == len(entries) - 1))
            return

        if node.get("type") == "program":
            glyph = "└── " if is_last else "├── "
            self.stdout.write(
                f"{prefix}{glyph}🎓 {node.get('name', node.get('slug', ''))}"
                f"  [{node.get('slug', '')}/] (program)"
            )
            return

        if "code" in node:
            glyph = "└── " if is_last else "├── "
            self.stdout.write(
                f"{prefix}{glyph}{node['code']} — {node.get('title', '')}"
            )
            return

        glyph = "└── " if is_last else "├── "
        self.stdout.write(
            f"{prefix}{glyph}{node.get('name', node.get('slug', ''))}"
            f"  [{node.get('slug', '')}/]"
        )

        entries = list(node.get("children", [])) + list(node.get("courses", []))
        ext = "    " if is_last else "│   "
        for i, item in enumerate(entries):
            self._print_tree(item, prefix + ext, is_last=(i == len(entries) - 1))

    # =================================================================
    # Orphan detection
    # =================================================================
    def _report_orphans(self, root: Path, tree: dict):
        expected = self._collect_expected_paths(tree)
        orphans = self._find_orphans(root, expected)

        if not orphans:
            return

        self.stdout.write("")
        self.stdout.write(
            self.style.WARNING(
                f"Note: {len(orphans)} node(s) exist on disk but not in taxonomy:"
            )
        )
        for path, kind in orphans[:20]:
            marker = "🎓" if kind == "program" else "  "
            self.stdout.write(f"    {marker} {path}/")
        if len(orphans) > 20:
            self.stdout.write(f"    … and {len(orphans) - 20} more")
        self.stdout.write(
            "  (These will still render in the catalogue. "
            "Add them to taxonomy or delete them to silence this.)"
        )

    def _collect_expected_paths(self, tree: dict) -> set[str]:
        expected: set[str] = set()

        def walk(node: dict, parent: str):
            slug = node.get("slug", "")
            here = os.path.join(parent, slug) if parent else slug

            for course in node.get("courses", []):
                cslug = course.get("slug") or re.sub(r"\s+", "", course["code"].lower())
                expected.add(os.path.normpath(os.path.join(here, cslug)))

            for child in node.get("children", []):
                if child.get("type") == "program":
                    expected.add(os.path.normpath(os.path.join(here, child["slug"])))
                else:
                    walk(child, here)

        walk(tree, "")
        return expected

    def _find_orphans(self, root: Path, expected: set[str]):
        orphans = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [
                d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS
            ]
            name = os.path.basename(dirpath)
            rel = os.path.relpath(dirpath, root)
            if rel == ".":
                continue

            is_program = "program.json" in filenames
            is_course = DIGIT_RUN_RX.search(name) and "index.html" in filenames

            if is_program:
                if os.path.normpath(rel) not in expected:
                    orphans.append((rel, "program"))
                continue

            if not is_course:
                continue

            # Skip course-like folders that have descendant courses
            if any(DIGIT_RUN_RX.search(d) for d in dirnames):
                continue

            if os.path.normpath(rel) not in expected:
                orphans.append((rel, "course"))

        return orphans

    # =================================================================
    # Summary
    # =================================================================
    def _summary(self, stats: "_Stats", root: Path, dry_run: bool):
        prefix = "[dry-run] " if dry_run else ""
        self.stdout.write("")
        self.stdout.write(f"{prefix}Tree built at {root}:")
        self.stdout.write(f"  Nodes:                {stats.nodes}")
        self.stdout.write(f"  Courses:              {stats.courses}")
        self.stdout.write(f"  Programs:             {stats.programs}")
        self.stdout.write(f"  Placeholders created: {stats.placeholders_created}")
        self.stdout.write(f"  Placeholders kept:    {stats.placeholders_kept}")
        self.stdout.write(
            f"  discipline.json:      {stats.discipline_written} written, "
            f"{stats.discipline_unchanged} unchanged"
        )
        self.stdout.write(
            f"  program.json:         {stats.programs_written} written, "
            f"{stats.programs_unchanged} unchanged"
        )
        self.stdout.write("")
        self.stdout.write("Next: python manage.py make-landing-pages")


class _Stats:
    """Simple counter bag for the summary."""

    def __init__(self):
        self.nodes = 0
        self.courses = 0
        self.programs = 0
        self.placeholders_created = 0
        self.placeholders_kept = 0
        self.discipline_written = 0
        self.discipline_unchanged = 0
        self.programs_written = 0
        self.programs_unchanged = 0
