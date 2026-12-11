"""deploy-course — ingest a static course site and register it with
TrustOpen Education.

Usage:
    python manage.py deploy-course COMP4660 \
        --source ./course_site \
        --discipline Computing \
        --subject FullStackWebDevelopment \
        --mode self-paced \
        --enable ai_tutor,forum,dropbox,assessment,virtual_classroom,analytics

Or use the installed wrapper:
    deploy-course COMP4660 --source ./course_site ...
"""
from __future__ import annotations
import hashlib
import mimetypes
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from education.models import (
    Course, Module, Unit, Topic, CourseAsset, CourseDeployment,
    ServiceConfig, ServiceKind, ServiceScope, DeliveryMode, Term,
    ClassOffering, Institution,
)


VALID_SERVICES = {kind for kind, _ in ServiceKind.choices}


class Command(BaseCommand):
    help = "Deploy a static course site to TrustOpen Education."

    def add_arguments(self, parser):
        parser.add_argument("course_code", type=str,
                             help="Course code, e.g. COMP4660")
        parser.add_argument("--source", required=True,
                             help="Path to the static course site directory")
        parser.add_argument("--title", default=None,
                             help="Course title (defaults to detecting from index.html)")
        parser.add_argument("--tagline", default="")
        parser.add_argument("--discipline", default="")
        parser.add_argument("--subject", default="")
        parser.add_argument("--mode", default="self_paced",
                             choices=[m.value for m in DeliveryMode])
        parser.add_argument("--enable", default="",
                             help="Comma-separated list of services to enable")
        parser.add_argument("--institution", default=None,
                             help="Institution slug (optional)")
        parser.add_argument("--professor", default=None,
                             help="Professor username (optional)")
        parser.add_argument("--entry", default=None,
                             help="Override entry point (default: index.html)")
        parser.add_argument("--publish", action="store_true",
                             help="Mark the course as published immediately")
        parser.add_argument("--skip-assets", action="store_true",
                             help="Skip asset upload (useful for re-running metadata updates)")

    def handle(self, *args, **opts):
        src = Path(opts["source"]).expanduser().resolve()
        if not src.exists() or not src.is_dir():
            raise CommandError(f"Source not found: {src}")

        code = opts["course_code"].strip()
        if not code:
            raise CommandError("Course code is required")

        # Validate enable flags
        requested_services = [s.strip() for s in opts["enable"].split(",") if s.strip()]
        unknown = set(requested_services) - VALID_SERVICES
        if unknown:
            raise CommandError(f"Unknown services: {unknown}. "
                               f"Valid: {sorted(VALID_SERVICES)}")

        mode = opts["mode"]
        institution = None
        if opts["institution"]:
            institution = Institution.objects.filter(
                slug=opts["institution"]).first()
            if not institution:
                raise CommandError(f"Institution not found: {opts['institution']}")

        professor = None
        if opts["professor"]:
            from accounts.models import User
            professor = User.objects.filter(username=opts["professor"]).first()
            if not professor:
                raise CommandError(f"Professor not found: {opts['professor']}")

        self.stdout.write(self.style.MIGRATE_HEADING(
            f"=== Deploying {code} from {src} ==="))

        with transaction.atomic():
            # 1. Find or create the Course
            title = opts["title"]
            if not title:
                title = self._detect_title(src) or code
            course, created = Course.objects.update_or_create(
                code=code,
                defaults={
                    "title": title,
                    "tagline": opts["tagline"],
                    "discipline": opts["discipline"],
                    "subject": opts["subject"],
                    "institution": institution,
                    "professor": professor,
                    "is_deployed": True,
                    "deployed_at": timezone.now(),
                    "entry_point": opts["entry"] or "index.html",
                    "is_published": opts["publish"],
                },
            )
            self.stdout.write(f"  Course: {course} ({'created' if created else 'updated'})")

            # 2. Ingest all files
            if not opts["skip_assets"]:
                n_assets = self._ingest_assets(course, src)
                course.asset_count = n_assets
                course.save(update_fields=["asset_count"])
                self.stdout.write(self.style.SUCCESS(f"  Ingested {n_assets} assets"))

            # 3. Detect styles.css
            css_path = self._detect_styles(src)
            if css_path:
                course.styles_css_path = css_path
                course.save(update_fields=["styles_css_path"])
                self.stdout.write(f"  Stylesheet: {css_path}")

            # 4. Detect structure
            if not opts["skip_assets"]:
                n_mod, n_unit, n_topic = self._detect_structure(course, src)
                self.stdout.write(f"  Structure: {n_mod} modules, "
                                  f"{n_unit} units, {n_topic} topics")

            # 5. Configure services
            if requested_services:
                self._set_course_services(course, requested_services)
                self.stdout.write(self.style.SUCCESS(
                    f"  Services enabled: {', '.join(requested_services)}"))

            # 6. Create a default term + class offering if none exists
            offering = self._ensure_offering(course, mode)
            self.stdout.write(f"  Class offering: {offering}")

            # 7. Record deployment
            CourseDeployment.objects.create(
                course=course,
                deployed_by=professor,
                source_path=str(src),
                mode=mode,
                enable_flags=requested_services,
                asset_count=course.asset_count,
                state="success",
            )

        self.stdout.write(self.style.SUCCESS("=== Deployment complete ==="))
        self.stdout.write("")
        self.stdout.write(f"  Preview:  http://127.0.0.1:8007/learn/{course.slug}/")
        self.stdout.write(f"  Catalog:  http://127.0.0.1:8007/courses/{course.slug}/")
        self.stdout.write(f"  Admin:    http://127.0.0.1:8007/admin/education/course/{course.id}/change/")
        self.stdout.write("")
        return f"{code} deployed"

    # ---- Helpers -------------------------------------------------------
    def _detect_title(self, src: Path) -> str | None:
        idx = src / "index.html"
        if not idx.exists(): return None
        html = idx.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).strip()[:300]
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.IGNORECASE | re.DOTALL)
        if h1:
            return re.sub(r"\s+", " ", h1.group(1)).strip()[:300]
        return None

    def _detect_styles(self, src: Path) -> str:
        for name in ("styles.css", "style.css", "main.css"):
            p = src / name
            if p.exists():
                return name
        return ""

    def _iter_files(self, src: Path):
        skip = {".git", ".venv", "node_modules", "__pycache__", ".DS_Store"}
        for p in sorted(src.rglob("*")):
            if p.is_dir(): continue
            if any(part in skip for part in p.parts): continue
            yield p

    def _ingest_assets(self, course: Course, src: Path) -> int:
        n = 0
        for f in self._iter_files(src):
            rel = str(f.relative_to(src)).replace("\\", "/")
            content = f.read_bytes()
            ct, _ = mimetypes.guess_type(f.name)
            ct = ct or "application/octet-stream"
            sha = hashlib.sha256(content).hexdigest()
            CourseAsset.objects.update_or_create(
                course=course, path=rel,
                defaults={
                    "content_type": ct,
                    "content": content,
                    "size_bytes": len(content),
                    "sha256": sha,
                },
            )
            n += 1
        return n

    def _detect_structure(self, course: Course, src: Path):
        """Create Module / Unit / Topic records from a conventional
        directory layout:

            module-01/          -> Module 1
              index.html
              unit-1-1/         -> Unit 1.1
                index.html
                topic-1.html    -> Topic 1.1.1
                topic-2.html    -> Topic 1.1.2
                ...
        """
        n_mod = n_unit = n_topic = 0
        for mod_dir in sorted(src.glob("module-*")):
            if not mod_dir.is_dir(): continue
            m = re.search(r"module-(\d+)", mod_dir.name)
            if not m: continue
            mod_num = int(m.group(1))
            mod_title = self._title_from_index(mod_dir) or f"Module {mod_num}"
            module, _ = Module.objects.update_or_create(
                course=course, number=mod_num,
                defaults={"title": mod_title},
            )
            n_mod += 1

            for unit_dir in sorted(mod_dir.glob("unit-*")):
                if not unit_dir.is_dir(): continue
                um = re.search(r"unit-(\d+)-(\d+)", unit_dir.name)
                if not um: continue
                unit_num = int(um.group(2))
                unit_title = self._title_from_index(unit_dir) or f"Unit {mod_num}.{unit_num}"
                unit_entry = f"{mod_dir.name}/{unit_dir.name}/index.html"
                unit, _ = Unit.objects.update_or_create(
                    module=module, number=unit_num,
                    defaults={"title": unit_title,
                              "entry_path": unit_entry},
                )
                n_unit += 1

                for topic_file in sorted(unit_dir.glob("topic-*.html")):
                    tm = re.search(r"topic-(\d+)", topic_file.name)
                    if not tm: continue
                    topic_num = int(tm.group(1))
                    topic_title = self._title_from_index_html(topic_file) or f"Topic {topic_num}"
                    topic_path = f"{mod_dir.name}/{unit_dir.name}/{topic_file.name}"
                    Topic.objects.update_or_create(
                        unit=unit, number=topic_num,
                        defaults={"title": topic_title,
                                  "asset_path": topic_path},
                    )
                    n_topic += 1
        return n_mod, n_unit, n_topic

    def _title_from_index(self, dir_path: Path) -> str | None:
        idx = dir_path / "index.html"
        if not idx.exists(): return None
        return self._title_from_index_html(idx)

    def _title_from_index_html(self, path: Path) -> str | None:
        try:
            html = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return None
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).strip()[:200]
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.IGNORECASE | re.DOTALL)
        if h1:
            return re.sub(r"<[^>]+>", "", h1.group(1)).strip()[:200]
        return None

    def _set_course_services(self, course: Course, services: list[str]):
        for svc in services:
            ServiceConfig.objects.update_or_create(
                scope_type=ServiceScope.COURSE, scope_id=course.id,
                service=svc, defaults={"enabled": True},
            )

    def _ensure_offering(self, course: Course, mode: str) -> ClassOffering:
        from datetime import date, timedelta
        today = date.today()
        term_code = f"{today.year}{'W' if today.month >= 9 else 'S'}"
        term, _ = Term.objects.get_or_create(
            institution=course.institution or self._default_inst(),
            code=term_code,
            defaults={
                "name": f"{term_code} term",
                "starts_on": today,
                "ends_on": today + timedelta(days=120),
            },
        )
        offering, _ = ClassOffering.objects.get_or_create(
            course=course, term=term, section="A",
            defaults={"mode": mode, "instructor": course.professor},
        )
        return offering

    def _default_inst(self):
        inst = Institution.objects.filter(kind="university").first()
        if inst: return inst
        inst, _ = Institution.objects.get_or_create(
            slug="trustopen",
            defaults={"name": "TrustOpen Education",
                      "kind": InstitutionKind.UNIVERSITY},
        )
        return inst
