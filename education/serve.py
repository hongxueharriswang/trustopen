"""Serves course assets at /education/learn/<slug>/<path>.

Reads files from MEDIA_ROOT/course_assets/<course.code>/ first, then
falls back to MEDIA_ROOT/course_assets/ (shared assets at the root,
e.g. styles.css and _trustopen-chrome.css copied by copy-courses).
"""

from __future__ import annotations
import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404

from .models import Course
from .injection import inject, find_lesson_by_path

_HTML_TYPES = {"text/html", "application/xhtml+xml"}


def course_root(course) -> Path:
    """Filesystem root for a course's static files."""
    return (Path(settings.MEDIA_ROOT) / "course_assets" / course.code).resolve()


def shared_root() -> Path:
    """Filesystem root for shared assets (CSS, chrome, etc.)."""
    return (Path(settings.MEDIA_ROOT) / "course_assets").resolve()


def _guess_content_type(path: str) -> str:
    ct, _ = mimetypes.guess_type(path)
    return ct or "application/octet-stream"


def _safe_join(root: Path, path: str) -> Path | None:
    """Join path under root; return None if traversal escapes."""
    candidate = (root / path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def _resolve_file(
    root: Path,
    path: str,
    shared: Path | None = None,
) -> tuple[Path, str]:
    """Resolve a URL path to an on-disk file.

    Order:
      1. ``root / path``  (per-course file — wins if present)
      2. ``shared / path`` (shared file at the course_assets root)
      3. Directory index.html under root
      4. Directory index.html under shared
    """
    # 1. Per-course file
    candidate = _safe_join(root, path)
    if candidate and candidate.is_file():
        return candidate, path

    # 2. Shared file (fallback)
    if shared is not None:
        shared_candidate = _safe_join(shared, path)
        if shared_candidate and shared_candidate.is_file():
            return shared_candidate, path

    # 3. Per-course directory → index.html
    if candidate and candidate.is_dir():
        idx = candidate / "index.html"
        if idx.is_file():
            return idx, (path.rstrip("/") + "/index.html").lstrip("/")

    # 4. Shared directory → index.html
    if shared is not None:
        shared_candidate = _safe_join(shared, path)
        if shared_candidate and shared_candidate.is_dir():
            idx = shared_candidate / "index.html"
            if idx.is_file():
                return idx, (path.rstrip("/") + "/index.html").lstrip("/")

    raise Http404(f"File not found: {path}")


def serve(request, slug: str, path: str = ""):
    """Serve a course page or asset by URL slug."""
    course = get_object_or_404(Course, slug=slug, is_deployed=True)

    root = course_root(course)
    shared = shared_root()

    path = (path or "").lstrip("/")
    if not path or path.endswith("/"):
        entry = course.entry_point or "index.html"
        path = (path + entry).lstrip("/")

    file_path, effective_path = _resolve_file(root, path, shared=shared)
    ct = _guess_content_type(effective_path)

    if ct in _HTML_TYPES:
        html = file_path.read_text(encoding="utf-8", errors="replace")
        lesson_obj, unit_obj, module_obj = find_lesson_by_path(
            course, effective_path
        )
        html = inject(
            html,
            request,
            course,
            module=module_obj,
            unit=unit_obj,
            lesson=lesson_obj,
            path=effective_path,
        )
        return HttpResponse(html, content_type="text/html; charset=utf-8")

    return FileResponse(open(file_path, "rb"), content_type=ct)


# ---------------------------------------------------------------------------
# Catalog serving — unchanged, included for completeness
# ---------------------------------------------------------------------------

def _serve_catalog_asset(request, catalog, asset, path):
    """Serve a DB-backed CatalogAsset (with toolbar injection for toolbar
    role assets)."""
    from .models import Course, PageView

    if asset.course_path and path.endswith((".html", ".htm")):
        course = Course.objects.filter(
            catalog=catalog, catalog_path=asset.course_path
        ).first()
        if course:
            rel_path = path[len(asset.course_path):].lstrip("/")
            try:
                PageView.objects.create(
                    course=course,
                    user=request.user if request.user.is_authenticated else None,
                    topic_path=rel_path,
                )
            except Exception:
                pass

    raw = bytes(asset.content)
    ct = asset.content_type or _guess_content_type(path)

    if asset.role != asset.Role.TOOLBAR:
        return HttpResponse(raw, content_type=ct)

    course = Course.objects.filter(
        catalog=catalog, catalog_path=asset.course_path
    ).first()
    if not course:
        return HttpResponse(raw, content_type=ct)

    try:
        html = raw.decode("utf-8")
    except UnicodeDecodeError:
        html = raw.decode("utf-8", errors="replace")

    injected = inject(
        html,
        request,
        course,
        path=path,
        manifest_course_override=course,
    )
    return HttpResponse(injected, content_type="text/html; charset=utf-8")


def serve_catalog(request, catalog_slug: str, path: str = ""):
    """Serve a catalog landing page."""
    from .models import Catalog, CatalogAsset

    catalog = get_object_or_404(Catalog, slug=catalog_slug, is_published=True)

    path = (path or "index.html").lstrip("/")
    if path == "":
        path = "index.html"

    asset = CatalogAsset.objects.filter(catalog=catalog, path=path).first()
    if asset is None and "." not in path.split("/")[-1] and not path.endswith(".html"):
        alt = path.rstrip("/") + "/index.html"
        asset = CatalogAsset.objects.filter(catalog=catalog, path=alt).first()
        if asset:
            path = alt

    if asset:
        return _serve_catalog_asset(request, catalog, asset, path)

    catalog_root = (Path(settings.CATALOG_ROOT) / catalog_slug).resolve()
    if not catalog_root.is_dir():
        raise Http404(f"Catalog directory not found: {catalog_slug}")

    if path.endswith("/"):
        path += "index.html"

    file_path, effective_path = _resolve_file(catalog_root, path)
    ct = _guess_content_type(effective_path)

    if ct in _HTML_TYPES:
        html = file_path.read_text(encoding="utf-8", errors="replace")
        return HttpResponse(html, content_type="text/html; charset=utf-8")

    return FileResponse(open(file_path, "rb"), content_type=ct)