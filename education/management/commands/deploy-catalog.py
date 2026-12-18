"""deploy-catalog — build + ingest a taxonomy-driven catalog tree.

Pipeline (in order):
    1. build_tree      — folder tree + placeholders + discipline.json
    2. copy_courses    — migrate depth-1 sources into the tree
    3. make_landing_pages — landing pages + chrome + search

Falls back to the standalone scripts (build_tree_with_program.py,
copy_courses.py, make-landing-pages.py) if any of the commands are
not yet installed, so the pipeline keeps working during migration.

Then ingests the resulting tree as CatalogNode + Course + CatalogAsset rows.

Usage:
    python manage.py deploy-catalog ./catalog-root \\
        --slug main --name "TrustOpen Catalogue" \\
        --institution trustopen \\
        --run-pipeline --clean-source \\
        --enable ai_tutor,forum,analytics,video \\
        --publish
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.core.management import call_command, get_commands
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from education.models import (
    Catalog,
    CatalogAsset,
    CatalogNode,
    Course,
    Institution,
    Lesson,
    Module,
    ServiceConfig,
    ServiceKind,
    ServiceScope,
    Unit,
)

DIGIT_RUN_RX = re.compile(r"\d{3,}")
CODE_RX = re.compile(r"^[A-Za-z]+\s*\d{3,}[A-Za-z0-9]*$")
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
    help = "Build + ingest a taxonomy-driven catalog tree."

    # =====================================================================
    # Argument parsing
    # =====================================================================
    def add_arguments(self, parser):
        parser.add_argument("source", help="Path to catalog root")

        parser.add_argument(
            "--slug", default=None, help="Catalog slug (default: slugified name)"
        )
        parser.add_argument(
            "--name", default=None, help="Catalog name (default: source basename)"
        )
        parser.add_argument("--institution", default=None, help="Institution slug")
        parser.add_argument("--description", default="")

        # Pipeline controls
        g = parser.add_mutually_exclusive_group()
        g.add_argument(
            "--run-pipeline",
            action="store_true",
            help="Run build-tree → copy-courses → make-landing-pages",
        )
        g.add_argument(
            "--only-landing", action="store_true", help="Run only make-landing-pages"
        )
        g.add_argument(
            "--no-pipeline",
            action="store_true",
            help="Skip all pipeline steps (assume tree is built)",
        )

        # Legacy script paths (used only when the commands aren't installed)
        parser.add_argument(
            "--build-tree-script",
            default="build_tree_with_program.py",
            help="Legacy script fallback if the build-tree command is missing",
        )
        parser.add_argument(
            "--copy-script",
            default="copy_courses.py",
            help="Legacy script fallback if the copy-courses command is missing",
        )
        parser.add_argument(
            "--landing-script",
            default="make-landing-pages.py",
            help="Legacy script fallback if the make-landing-pages command is missing",
        )
        parser.add_argument("--taxonomy", default=None, help="Path to taxonomy.json")

        # Options
        parser.add_argument("--clean-source", action="store_true")
        parser.add_argument(
            "--enable",
            default="",
            help="Comma-separated services to enable catalog-wide",
        )
        parser.add_argument("--publish", action="store_true")
        parser.add_argument(
            "--replace",
            action="store_true",
            help="Delete and re-ingest existing catalog. "
            "WARNING: this SET_NULLs Course.catalog and orphans any seed "
            "data attached to existing Course rows.",
        )

    # =====================================================================
    # Main handler
    # =====================================================================
    def handle(self, *args, **opts):
        src = Path(opts["source"]).expanduser().resolve()
        if not src.is_dir():
            raise CommandError(f"Not a directory: {src}")

        name = opts["name"] or src.name
        slug = opts["slug"] or slugify(name)[:180]

        # ---- Resolve institution ---------------------------------------
        institution = None
        if opts["institution"]:
            institution = Institution.objects.filter(slug=opts["institution"]).first()
            if not institution:
                raise CommandError(
                    f"Institution not found: {opts['institution']}. "
                    f"Create it first:\n"
                    f'  python manage.py shell -c "'
                    f"from education.models import Institution, InstitutionKind; "
                    f"Institution.objects.get_or_create(slug='{opts['institution']}', "
                    f"defaults={{'name': 'TrustOpen Education', "
                    f"'kind': InstitutionKind.UNIVERSITY}})\""
                )

        # =================================================================
        # 1. Run the pipeline
        # =================================================================
        if opts["run_pipeline"]:
            self._run_full_pipeline(src, opts)
        elif opts["only_landing"]:
            self._run_landing_step(src, opts)
        else:
            self.stdout.write(
                self.style.WARNING("Skipping pipeline. Ingesting existing tree as-is.")
            )

        # =================================================================
        # 2. Load taxonomy snapshot (for reference + drift detection)
        # =================================================================
        taxonomy = {}
        taxonomy_path = self._locate_taxonomy(src, opts["taxonomy"])
        if taxonomy_path and taxonomy_path.exists():
            try:
                taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as e:
                self.stdout.write(self.style.WARNING(f"Could not parse taxonomy: {e}"))

        # =================================================================
        # 3. Ingest
        # =================================================================
        with transaction.atomic():
            if opts["replace"]:
                Catalog.objects.filter(slug=slug).delete()

            catalog, created = Catalog.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "description": opts["description"],
                    "institution": institution,
                    "source_root": str(src),
                    "deployed_at": timezone.now(),
                    "is_published": opts["publish"],
                    "taxonomy": taxonomy,
                },
            )
            self.stdout.write(
                f"  Catalog: {catalog.name} ({'created' if created else 'updated'})"
            )

            n_nodes, n_courses, n_assets = self._ingest_tree(
                catalog, src, institution, publish=opts["publish"]
            )

            self.stdout.write(self.style.SUCCESS(f"  Container nodes: {n_nodes}"))
            self.stdout.write(self.style.SUCCESS(f"  Course leaves:   {n_courses}"))
            self.stdout.write(self.style.SUCCESS(f"  Assets:          {n_assets}"))

            services = [s.strip() for s in opts["enable"].split(",") if s.strip()]
            if services:
                valid = {k for k, _ in ServiceKind.choices}
                unknown = set(services) - valid
                if unknown:
                    raise CommandError(f"Unknown services: {unknown}")
                for svc in services:
                    ServiceConfig.objects.update_or_create(
                        scope_type=ServiceScope.COURSE,
                        scope_id=catalog.id,
                        service=svc,
                        defaults={"enabled": True},
                    )
                self.stdout.write(
                    self.style.SUCCESS(f"  Services enabled: {', '.join(services)}")
                )

            catalog.search_index = self._extract_search_index(src)
            catalog.save(update_fields=["search_index"])
            self.stdout.write(f"  Search index: {len(catalog.search_index)} entries")

        print()
        print(f"  Browse: http://127.0.0.1:8007/catalog/{catalog.slug}/")
        print(
            f"  Admin:  http://127.0.0.1:8007/admin/education/catalog/{catalog.id}/change/"
        )
        print()

    # =====================================================================
    # Pipeline orchestration — prefer call_command, fall back to scripts
    # =====================================================================
    def _run_full_pipeline(self, src: Path, opts: dict):
        taxonomy_path = self._locate_taxonomy(src, opts["taxonomy"])
        if taxonomy_path is None:
            raise CommandError(
                f"taxonomy.json not found. Looked in:\n"
                f"  {src}\n  {settings.BASE_DIR}\n  {Path.cwd()}\n"
                f"Pass --taxonomy PATH to override."
            )

        # get_commands() returns keys with underscores, not hyphens.
        available = get_commands()

        # ---- Step 1: build-tree ----------------------------------------
        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("[1/3] Building tree"))
        if "build_tree" in available:
            self._call_build_tree(src, taxonomy_path)
        else:
            self.stdout.write(
                self.style.WARNING(
                    "  build_tree command not installed — using legacy script"
                )
            )
            self._run_script(
                opts["build_tree_script"],
                ["-f", str(taxonomy_path)],
                cwd=src,
            )

        # ---- Step 2: copy-courses --------------------------------------
        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("[2/3] Importing course sources"))
        if "copy_courses" in available:
            self._call_copy_courses(src, clean_source=opts.get("clean_source", False))
        else:
            self.stdout.write(
                self.style.WARNING(
                    "  copy_courses command not installed — using legacy script"
                )
            )
            copy_args = ["-r", str(src), "-y", "--verify"]
            if opts.get("clean_source"):
                copy_args.append("--clean-source")
            self._run_script(opts["copy_script"], copy_args, cwd=src)

        # ---- Step 3: make-landing-pages --------------------------------
        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("[3/3] Generating landing pages"))
        if "make_landing_pages" in available:
            self._call_make_landing_pages(src)
        else:
            self.stdout.write(
                self.style.WARNING(
                    "  make_landing_pages command not installed — using legacy script"
                )
            )
            self._run_script(opts["landing_script"], [], cwd=src)

    def _run_landing_step(self, src: Path, opts: dict):
        if "make_landing_pages" in get_commands():
            self._call_make_landing_pages(src)
        else:
            self._run_script(opts["landing_script"], [], cwd=src)

    # ---- Command wrappers ----------------------------------------------
    def _call_build_tree(self, src: Path, taxonomy_path: Path | None):
        kwargs = {
            "root": str(src),
            "stdout": self.stdout,
            "stderr": self.stderr,
        }
        if taxonomy_path is not None:
            kwargs["taxonomy"] = str(taxonomy_path)
        try:
            call_command("build_tree", **kwargs)
        except CommandError:
            raise
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"  build_tree failed: {e}"))
            raise CommandError(f"build_tree failed: {e}") from e

    def _call_copy_courses(self, src: Path, clean_source: bool = False):
        """Invoke copy_courses with standard pipeline flags. If the installed
        command doesn't support --clean-source yet, retry without it."""
        base_kwargs = {
            "source": str(src),
            "mode": "skip",
            "dry_run": False,
            "stdout": self.stdout,
            "stderr": self.stderr,
        }
        if clean_source:
            try:
                call_command("copy_courses", **base_kwargs, clean_source=True)
                return
            except TypeError as e:
                self.stdout.write(
                    self.style.WARNING(
                        f"  copy_courses does not support --clean-source "
                        f"({e}) — retrying without it"
                    )
                )
        call_command("copy_courses", **base_kwargs)

    def _call_make_landing_pages(self, src: Path):
        call_command(
            "make_landing_pages",
            root=str(src),
            stdout=self.stdout,
            stderr=self.stderr,
        )

    # ---- Legacy script fallback ----------------------------------------
    def _run_script(self, script: str, args: list[str], cwd: Path):
        """Run a standalone script. Only used when the management command
        isn't installed."""
        p = Path(script).expanduser()
        candidates = (
            [p]
            if p.is_absolute()
            else [
                Path(settings.BASE_DIR) / p,
                Path.cwd() / p,
                cwd / p,
            ]
        )
        path = next((c for c in candidates if c.exists()), None)
        if not path:
            raise CommandError(
                f"Script not found: {script}. Tried:\n"
                + "\n".join(f"  {c}" for c in candidates)
            )

        cmd = [sys.executable, str(path)] + args
        self.stdout.write(f"  → {' '.join(cmd)}")
        result = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
        for line in (result.stdout or "").splitlines():
            self.stdout.write(f"    {line}")
        if result.returncode != 0:
            self.stdout.write(self.style.ERROR(result.stderr or ""))
            raise CommandError(f"Script failed: {script}")

    # =====================================================================
    # Taxonomy resolution
    # =====================================================================
    def _locate_taxonomy(self, src: Path, override: str | None) -> Path | None:
        """Find taxonomy.json. Search order:
        1. Explicit --taxonomy (relative to src, BASE_DIR, or cwd)
        2. src/taxonomy.json
        3. BASE_DIR/taxonomy.json  (project root)
        4. cwd/taxonomy.json
        """
        if override:
            p = Path(override).expanduser()
            if p.is_absolute():
                return p
            for base in (src, Path(settings.BASE_DIR), Path.cwd()):
                candidate = base / p
                if candidate.exists():
                    return candidate
            return src / p

        for base in (src, Path(settings.BASE_DIR), Path.cwd()):
            for name in ("taxonomy.json", "catalogue.json"):
                candidate = base / name
                if candidate.exists():
                    return candidate
        return None

    # =====================================================================
    # Tree ingestion
    # =====================================================================
    def _ingest_tree(self, catalog, src: Path, institution, publish: bool):
        """Walk the tree in three passes:
             1. Create/update CatalogNode rows (discipline.json folders)
             2. Create/update Course rows (leaf course folders)
             3. Ingest every file as CatalogAsset (update-or-create)

        Idempotent: safe to run on an existing catalog. No `--replace`
        required for incremental updates.
        """
        n_assets = 0
        nodes: dict[str, CatalogNode] = {}
        courses: dict[str, Course] = {}

        # ==== Pass 1: containers and courses =============================
        for dirpath, dirnames, filenames in os.walk(src):
            dirnames[:] = sorted(
                d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS
            )
            rel = os.path.relpath(dirpath, src).replace(os.sep, "/")
            if rel == ".":
                continue

            is_container = "discipline.json" in filenames
            is_course_name = bool(DIGIT_RUN_RX.search(os.path.basename(rel)))
            has_index = "index.html" in filenames
            has_descendant = self._has_descendant_course(Path(dirpath))

            if is_container:
                parent_path = "/".join(rel.split("/")[:-1]) or None
                parent = nodes.get(parent_path) if parent_path else None
                if parent_path and not parent:
                    parent = CatalogNode.objects.filter(
                        catalog=catalog, path=parent_path
                    ).first()

                meta = self._read_json(Path(dirpath) / "discipline.json")
                node, _ = CatalogNode.objects.update_or_create(
                    catalog=catalog,
                    path=rel,
                    defaults={
                        "slug": os.path.basename(rel),
                        "name": (
                            meta.get("name") or self._display_name(rel.split("/")[-1])
                        ),
                        "icon": meta.get("icon") or "",
                        "color": meta.get("color") or "",
                        "tagline": meta.get("tagline") or "",
                        "description": meta.get("description") or "",
                        "parent": parent,
                        "depth": rel.count("/"),
                    },
                )
                nodes[rel] = node

            if is_course_name and has_index and not has_descendant and not is_container:
                parent_path = "/".join(rel.split("/")[:-1]) or None
                parent_node = nodes.get(parent_path) if parent_path else None
                if parent_path and not parent_node:
                    parent_node = CatalogNode.objects.filter(
                        catalog=catalog, path=parent_path
                    ).first()

                course = self._create_course(
                    catalog,
                    Path(dirpath),
                    rel,
                    parent_node=parent_node,
                    institution=institution,
                    publish=publish,
                )
                courses[rel] = course

        # ==== Pass 2: every file → CatalogAsset ==========================
        course_paths = set(courses.keys())
        for f in src.rglob("*"):
            if not f.is_file():
                continue
            parts = f.relative_to(src).parts
            if any(p in SKIP_DIRS or p.startswith(".") for p in parts):
                continue

            rel = f.relative_to(src).as_posix()
            role, course_path = self._classify(rel, course_paths)

            try:
                content = f.read_bytes()
            except OSError as e:
                self.stdout.write(self.style.WARNING(f"    read failed {rel}: {e}"))
                continue

            ct, _ = mimetypes.guess_type(f.name)
            ct = ct or "application/octet-stream"

            CatalogAsset.objects.update_or_create(
                catalog=catalog,
                path=rel,
                defaults={
                    "content_type": ct,
                    "content": content,
                    "size_bytes": len(content),
                    "role": role,
                    "course_path": course_path,
                },
            )
            n_assets += 1

        # ==== Pass 3: detect module / unit / lesson per course ==========
        for rel, course in courses.items():
            self._detect_structure(course, src / rel)
            course.asset_count = CatalogAsset.objects.filter(
                catalog=catalog, course_path=rel
            ).count()
            course.save(update_fields=["asset_count"])

        # ==== Cleanup: remove stale assets no longer on disk ============
        live_paths = set()
        for f in src.rglob("*"):
            if f.is_file():
                parts = f.relative_to(src).parts
                if not any(p in SKIP_DIRS or p.startswith(".") for p in parts):
                    live_paths.add(f.relative_to(src).as_posix())

        stale_assets = (
            CatalogAsset.objects.filter(catalog=catalog)
            .exclude(path__in=live_paths)
            .count()
        )
        if stale_assets:
            CatalogAsset.objects.filter(catalog=catalog).exclude(
                path__in=live_paths
            ).delete()
            self.stdout.write(
                self.style.WARNING(f"  Removed {stale_assets} stale asset(s)")
            )

        return len(nodes), len(courses), n_assets

    def _has_descendant_course(self, path: Path) -> bool:
        try:
            entries = list(path.iterdir())
        except OSError:
            return False
        for e in entries:
            if not e.is_dir():
                continue
            if e.name in SKIP_DIRS or e.name.startswith("."):
                continue
            has_discipline = (e / "discipline.json").exists()
            has_index = (e / "index.html").exists()
            if DIGIT_RUN_RX.search(e.name) and has_index and not has_discipline:
                return True
            if self._has_descendant_course(e):
                return True
        return False

    def _classify(self, rel: str, course_paths: set[str]) -> tuple[str, str]:
        """Return (role, course_path)."""
        course_path = ""
        for cp in course_paths:
            if rel == cp or rel.startswith(cp + "/"):
                if len(cp) > len(course_path):
                    course_path = cp
        is_html = rel.endswith((".html", ".htm"))
        if course_path:
            if is_html:
                return (CatalogAsset.Role.TOOLBAR, course_path)
            return (CatalogAsset.Role.SHARED, course_path)
        if is_html and rel.endswith("index.html"):
            return (CatalogAsset.Role.CONTAINER, "")
        return (CatalogAsset.Role.SHARED, "")

    # =====================================================================
    # Course creation
    # =====================================================================
    def _create_course(
        self,
        catalog,
        course_dir: Path,
        rel: str,
        parent_node,
        institution,
        publish: bool,
    ) -> Course:
        meta = self._parse_course_html(course_dir / "index.html")
        code = meta.get("code") or os.path.basename(rel).upper()
        title = meta.get("title") or code
        topic = meta.get("topic") or ""
        color = meta.get("color") or (parent_node.color if parent_node else "#1f4e8c")
        course, _ = Course.objects.update_or_create(
            catalog=catalog,
            catalog_path=rel,
            defaults={
                "code": code,
                "title": title,
                "slug": self._unique_slug(catalog, rel),
                "institution": institution,
                "catalog_depth": rel.count("/"),
                "discipline": topic,
                "is_deployed": True,
                "deployed_at": timezone.now(),
                "is_published": publish,
                "cover_emoji": "📘",
            },
        )
        return course

    def _parse_course_html(self, index_html: Path) -> dict:
        if not index_html.exists():
            return {}
        try:
            html = index_html.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return {}

        def meta_tag(name):
            for pat in [
                rf'<meta\s+name=["\']{re.escape(name)}["\']\s+'
                rf'content=["\']([^"\']*)["\']',
                rf'<meta\s+content=["\']([^"\']*)["\']\s+'
                rf'name=["\']{re.escape(name)}["\']',
            ]:
                m = re.search(pat, html, re.IGNORECASE)
                if m:
                    return m.group(1).strip()
            return None

        def title_tag():
            m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
            if not m:
                return None
            text = re.sub(r"\s+", " ", m.group(1)).strip()
            parts = re.split(r"\s+[|\u2014\u2013\u00b7]\s+", text, maxsplit=1)
            if len(parts) == 2:
                if CODE_RX.match(parts[0]):
                    text = parts[1].strip()
                elif CODE_RX.match(parts[1]):
                    text = parts[0].strip()
            return text or None

        def h1_tag():
            m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.IGNORECASE | re.DOTALL)
            if not m:
                return None
            t = re.sub(r"<[^>]+>", "", m.group(1))
            return re.sub(r"\s+", " ", t).strip() or None

        return {
            "code": meta_tag("course-code") or "",
            "title": meta_tag("course-title") or title_tag() or h1_tag() or "",
            "topic": meta_tag("course-topic") or "",
            "color": meta_tag("course-color") or "",
        }

    def _unique_slug(self, catalog, rel: str) -> str:
        base = slugify(f"{catalog.slug}-{rel.replace('/', '-')}")[:180]
        candidate, n = base, 1
        while (
            Course.objects.filter(slug=candidate)
            .exclude(catalog=catalog, catalog_path=rel)
            .exists()
        ):
            n += 1
            candidate = f"{base}-{n}"
        return candidate

    # =====================================================================
    # Structure detection (module-NN / unit-NN-NN / lesson-N.html)
    # =====================================================================
    def _detect_structure(self, course: Course, course_dir: Path):
        """Detect `module-NN / unit-NN-NN / lesson-N.html` structure.

        Supports legacy `topic-N.html` files for backward compatibility —
        both are ingested as `Lesson` rows. On re-deployment, the authoring
        pipeline writes `lesson-N.html`, so old `topic-*.html` files
        naturally get replaced as the deployed course is rebuilt.
        """
        if not course_dir.is_dir():
            return

        for mod_dir in sorted(course_dir.glob("module-*")):
            if not mod_dir.is_dir():
                continue
            m = re.match(r"module-(\d+)", mod_dir.name)
            if not m:
                continue
            mod_num = int(m.group(1))
            module, _ = Module.objects.update_or_create(
                course=course,
                number=mod_num,
                defaults={
                    "title": self._parse_course_html(mod_dir / "index.html").get(
                        "title"
                    )
                    or f"Module {mod_num}"
                },
            )

            for unit_dir in sorted(mod_dir.glob("unit-*")):
                if not unit_dir.is_dir():
                    continue
                um = re.match(r"unit-(\d+)-(\d+)", unit_dir.name)
                if not um:
                    continue
                unit_num = int(um.group(2))
                unit, _ = Unit.objects.update_or_create(
                    module=module,
                    number=unit_num,
                    defaults={
                        "title": self._parse_course_html(unit_dir / "index.html").get(
                            "title"
                        )
                        or f"Unit {mod_num}.{unit_num}",
                        "entry_path": f"{mod_dir.name}/{unit_dir.name}/index.html",
                    },
                )

                # Lesson files — primary convention is `lesson-N.html`,
                # but `topic-N.html` is accepted for legacy compatibility.
                lesson_files = sorted(
                    list(unit_dir.glob("lesson-*.html"))
                    + list(unit_dir.glob("topic-*.html"))
                )
                for lesson_file in lesson_files:
                    lm = re.match(r"(lesson|topic)-(\d+)", lesson_file.name)
                    if not lm:
                        continue
                    lesson_num = int(lm.group(2))
                    Lesson.objects.update_or_create(
                        unit=unit,
                        number=lesson_num,
                        defaults={
                            "title": self._parse_course_html(lesson_file).get("title")
                            or f"Lesson {lesson_num}",
                            "asset_path": (
                                f"{mod_dir.name}/{unit_dir.name}/{lesson_file.name}"
                            ),
                        },
                    )

    # =====================================================================
    # Search index
    # =====================================================================
    def _extract_search_index(self, src: Path) -> list:
        candidates = [src / "index.html"] + list(src.glob("*/index.html"))
        for idx in candidates:
            if not idx.exists():
                continue
            try:
                html = idx.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            m = re.search(r"var\s+TO_SEARCH_INDEX\s*=\s*(\[.*?\]);", html, re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(1))
                except json.JSONDecodeError:
                    continue
        return []

    # =====================================================================
    # Utilities
    # =====================================================================
    @staticmethod
    def _read_json(path: Path) -> dict:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    @staticmethod
    def _display_name(slug: str) -> str:
        return " ".join(p.capitalize() for p in re.split(r"[-_]", slug))
