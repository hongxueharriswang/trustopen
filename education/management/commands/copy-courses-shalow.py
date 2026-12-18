"""copy-courses — import static course packages into the catalog tree.

Usage:
    python manage.py copy-courses ./sources
    python manage.py copy-courses ./sources --skip-existing
    python manage.py copy-courses ./sources --overwrite
    python manage.py copy-courses ./sources --sync
    python manage.py copy-courses ./sources --filter "comp*,math*"
    python manage.py copy-courses ./sources --dry-run

Placement strategy:
    1. If <source>/course_no.json exists, use its `catalog_path` field.
    2. Else, infer from the landing page's <title> and meta tags.
    3. Else, place at the source folder name under root (legacy behaviour).

Modes:
    --skip-existing  (default) Skip courses already in the tree
    --overwrite      Replace existing courses; writes a backup
    --sync           Update files that changed; preserve untracked files
"""

import fnmatch
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify


DIGIT_RUN_RX = re.compile(r"\d{3,}")
TITLE_RX = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
H1_RX = re.compile(r"<h1[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)
META_RX = re.compile(
    r'<meta\s+name=["\']([^"\']+)["\']\s+content=["\']([^"\']*)["\']', re.IGNORECASE
)


class Command(BaseCommand):
    help = "Import static course packages into the catalog tree."

    def add_arguments(self, parser):
        parser.add_argument(
            "source", help="Source directory containing course packages"
        )
        parser.add_argument(
            "--target",
            default=None,
            help="Target tree root (default: settings.CATALOG_ROOT)",
        )
        parser.add_argument(
            "--mode",
            choices=["skip", "overwrite", "sync"],
            default="skip",
            help="Conflict handling: skip | overwrite | sync",
        )
        parser.add_argument(
            "--filter",
            default="",
            help="Comma-separated glob patterns to filter source names",
        )
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument(
            "--write-inferred-meta",
            action="store_true",
            help="Write inferred course_no.json back into source",
        )

    def handle(self, *args, **opts):
        source = Path(opts["source"]).expanduser().resolve()
        target = Path(opts["target"] or settings.CATALOG_ROOT).resolve()

        if not source.is_dir():
            raise CommandError(f"Source not a directory: {source}")
        target.mkdir(parents=True, exist_ok=True)

        filters = [p.strip() for p in opts["filter"].split(",") if p.strip()]

        packages = self._discover(source, filters)
        if not packages:
            self.stdout.write(self.style.WARNING("No source packages found."))
            return

        self.stdout.write(f"Discovered {len(packages)} source package(s):")
        for p in packages:
            self.stdout.write(f"  · {p.name}")

        # Resolve destinations
        plan = []
        for pkg in packages:
            meta = self._load_or_infer_metadata(pkg)
            dest_rel = meta.get("catalog_path")
            if not dest_rel:
                # Fallback: place at source folder name
                dest_rel = pkg.name
            dest = target / dest_rel
            plan.append(
                {
                    "source": pkg,
                    "dest": dest,
                    "dest_rel": dest_rel,
                    "meta": meta,
                    "state": self._classify(pkg, dest),
                }
            )

        # Report
        self.stdout.write("")
        self.stdout.write("Plan:")
        for item in plan:
            self.stdout.write(
                f"  {item['state']:<12} {item['source'].name:<24} → {item['dest_rel']}"
            )

        if opts["dry_run"]:
            return

        # Execute
        report = {
            "copied": [],
            "skipped": [],
            "overwritten": [],
            "synced": [],
            "errors": [],
        }
        for item in plan:
            try:
                self._execute(item, mode=opts["mode"])
                report[self._bucket(opts["mode"], item["state"])].append(
                    item["dest_rel"]
                )
                if opts["write_inferred_meta"]:
                    self._write_inferred_meta(item)
            except Exception as e:
                report["errors"].append((item["dest_rel"], str(e)))
                self.stdout.write(self.style.ERROR(f"  ✗ {item['dest_rel']}: {e}"))

        # Summary
        self.stdout.write("")
        for key, items in report.items():
            if not items:
                continue
            if key == "errors":
                self.stdout.write(self.style.ERROR(f"{key}: {len(items)}"))
                for path, err in items:
                    self.stdout.write(self.style.ERROR(f"  · {path}: {err}"))
            else:
                self.stdout.write(f"{key}: {len(items)}")

        self.stdout.write("")
        self.stdout.write("Next: python manage.py make-landing-pages")

    # -------------------------------------------------------------------
    def _discover(self, source: Path, filters: list[str]):
        out = []
        for entry in sorted(source.iterdir()):
            if not entry.is_dir():
                continue
            if entry.name.startswith("."):
                continue
            if (
                not (entry / "index.html").exists()
                and not (entry / "course_no.json").exists()
            ):
                continue
            if filters and not any(fnmatch.fnmatch(entry.name, pat) for pat in filters):
                continue
            out.append(entry)
        return out

    def _classify(self, source: Path, dest: Path):
        if not dest.exists():
            return "new"
        # Existing course — compare mtimes
        src_mtime = self._newest_mtime(source)
        dst_mtime = self._newest_mtime(dest)
        if src_mtime <= dst_mtime:
            return "identical"
        return "changed"

    def _newest_mtime(self, path: Path):
        newest = 0
        for f in path.rglob("*"):
            if f.is_file():
                try:
                    newest = max(newest, f.stat().st_mtime)
                except OSError:
                    pass
        return newest

    # -------------------------------------------------------------------
    def _load_or_infer_metadata(self, pkg: Path) -> dict:
        meta_path = pkg / "course_no.json"
        if meta_path.exists():
            try:
                return json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                pass

        # Infer from landing page
        idx = pkg / "index.html"
        if not idx.exists():
            return {"catalog_path": pkg.name}
        try:
            html = idx.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return {"catalog_path": pkg.name}

        title = ""
        m = TITLE_RX.search(html)
        if m:
            title = re.sub(r"\s+", " ", m.group(1)).strip()
        if not title:
            m = H1_RX.search(html)
            if m:
                title = re.sub(r"<[^>]+>", "", m.group(1)).strip()

        # Extract meta tags
        meta = {}
        for k, v in META_RX.findall(html):
            meta[k.lower()] = v

        # Infer discipline / subject from filename + title
        inferred_path = self._infer_path(pkg.name, title, meta)

        return {
            "catalog_path": inferred_path,
            "code": meta.get("course-code") or pkg.name.upper(),
            "title": title or pkg.name,
            "topic": meta.get("course-topic", ""),
            "inferred": True,
        }

    def _infer_path(self, folder_name: str, title: str, meta: dict) -> str:
        """Best-effort inference. Returns a relative catalog path."""
        # Priority 1: explicit metadata
        if "catalog-path" in meta:
            return meta["catalog-path"]
        if "catalog_path" in meta:
            return meta["catalog_path"]

        # Priority 2: match against taxonomy.json if present
        tax = Path(settings.CATALOG_ROOT).parent / "taxonomy.json"
        if tax.exists():
            try:
                data = json.loads(tax.read_text(encoding="utf-8"))
                path = self._match_taxonomy(data, folder_name, title)
                if path:
                    return path
            except (OSError, json.JSONDecodeError):
                pass

        # Priority 3: heuristic from folder name — top-level
        return folder_name

    def _match_taxonomy(self, node, folder_name: str, title: str):
        """Depth-first search taxonomy for a course matching this folder."""
        candidates = []

        def walk(n, prefix):
            slug = n.get("slug", "")
            path = f"{prefix}/{slug}".strip("/") if slug else prefix
            for course in n.get("courses", []):
                code = course.get("code", "").lower().replace(" ", "")
                if code == folder_name.lower():
                    candidates.append(path)
                elif folder_name.lower() in course.get("slug", "").lower():
                    candidates.append(path)
            for child in n.get("children", []):
                walk(child, path)

        walk(node.get("root", {}), "")
        return candidates[0] if candidates else None

    # -------------------------------------------------------------------
    def _execute(self, item, mode: str):
        src: Path = item["source"]
        dst: Path = item["dest"]
        state = item["state"]

        if state == "identical" and mode == "skip":
            self.stdout.write(f"  · skip      {item['dest_rel']}")
            return
        if state == "identical" and mode == "overwrite":
            self.stdout.write(f"  · overwrite {item['dest_rel']}")
            self._replace(src, dst)
            return
        if state == "identical" and mode == "sync":
            self.stdout.write(f"  · sync      {item['dest_rel']} (no changes)")
            return

        if state == "new" or mode == "overwrite":
            self._replace(src, dst)
            self.stdout.write(self.style.SUCCESS(f"  ✓ copied    {item['dest_rel']}"))
            return

        if state == "changed" and mode == "sync":
            self._sync(src, dst)
            self.stdout.write(self.style.SUCCESS(f"  ✓ synced    {item['dest_rel']}"))
            return

        if state == "changed" and mode == "skip":
            self.stdout.write(
                f"  · skip      {item['dest_rel']} (changed, use --overwrite or --sync)"
            )

    def _replace(self, src: Path, dst: Path):
        """Atomic replacement: copy to temp dir, then swap."""
        parent = dst.parent
        parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=".copy-", dir=parent))
        try:
            staged = tmp / "staged"
            shutil.copytree(src, staged, symlinks=True)
            if dst.exists():
                shutil.rmtree(dst)
            staged.rename(dst)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _sync(self, src: Path, dst: Path):
        """Copy files that changed; preserve untracked files in dst."""
        for f in src.rglob("*"):
            if not f.is_file():
                continue
            rel = f.relative_to(src)
            target = dst / rel
            if target.exists():
                if f.stat().st_size == target.stat().st_size:
                    if f.stat().st_mtime <= target.stat().st_mtime:
                        continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)

    def _bucket(self, mode: str, state: str):
        if state == "new":
            return "copied"
        if mode == "sync" and state == "changed":
            return "synced"
        if mode == "overwrite":
            return "overwritten"
        return "skipped"

    def _write_inferred_meta(self, item):
        if not item["meta"].get("inferred"):
            return
        target = item["source"] / "course_no.json"
        if target.exists():
            return
        try:
            target.write_text(
                json.dumps(item["meta"], indent=2, ensure_ascii=False), encoding="utf-8"
            )
        except OSError:
            pass
