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


# top of file — new import
from django.contrib.messages import get_messages
import re


def _inject_messages_banner(html: str, msgs) -> str:
    """Inject a Django messages banner at the top of a served HTML page.

    The course pages are static HTML files served with the manifest
    injected — they don't go through Django's template system, so the
    standard ``{% if messages %}`` block never runs. We write the same
    markup directly into the response.
    """
    if not msgs:
        return html

    # Gettext-safe: message is already the string to display.
    items = []
    for m in msgs:
        tag = (m.tags or "info").split()[0]  # "error extra" → "error"
        items.append(
            f'<div class="to-msg-banner to-msg-banner--{tag}" role="status">'
            f'<span>{m}</span>'
            f'<button type="button" class="to-msg-banner__close" '
            f'aria-label="Dismiss">×</button>'
            f'</div>'
        )

    banner = (
        '<div id="trustopen-messages" '
        'style="position:fixed;top:12px;left:50%;transform:translateX(-50%);'
        'z-index:2147483646;display:flex;flex-direction:column;gap:6px;'
        'max-width:min(92vw,640px);width:100%;'
        'font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;'
        'font-size:14px;line-height:1.4;pointer-events:none;">'
        + "".join(items)
        + '</div>'
        + '<style>'
        + '.to-msg-banner{display:flex;align-items:center;justify-content:space-between;'
        + 'gap:12px;padding:12px 16px;border-radius:8px;color:#fff;'
        + 'background:#065F46;box-shadow:0 8px 24px rgba(0,0,0,.18);'
        + 'pointer-events:auto;animation:to-msg-in .25s ease-out;}'
        + '.to-msg-banner--error{background:#991B1B;}'
        + '.to-msg-banner--warning{background:#92400E;}'
        + '.to-msg-banner--info{background:#1E3A8A;}'
        + '.to-msg-banner--success{background:#065F46;}'
        + '.to-msg-banner__close{background:none;border:0;color:inherit;'
        + 'font-size:22px;line-height:1;cursor:pointer;padding:0 4px;flex:none;}'
        + '.to-msg-banner__close:hover{opacity:.75;}'
        + '@keyframes to-msg-in{from{transform:translateY(-12px);opacity:0;}'
        + 'to{transform:translateY(0);opacity:1;}}'
        + '</style>'
        + '<script>'
        + '(function(){'
        + '  document.querySelectorAll(".to-msg-banner__close").forEach(function(b){'
        + '    b.addEventListener("click",function(){b.parentElement.remove();});'
        + '  });'
        + '  setTimeout(function(){'
        + '    var wrap=document.getElementById("trustopen-messages");'
        + '    if(wrap){wrap.style.transition="opacity .4s";wrap.style.opacity="0";'
        + '      setTimeout(function(){wrap.remove();},500);}'
        + '  }, 8000);'
        + '})();'
        + '</script>'
    )

    # Insert immediately after <body ...> so the banner is on top.
    m = re.search(r"<body\b[^>]*>", html, re.IGNORECASE)
    if m:
        return html[:m.end()] + banner + html[m.end():]
    return banner + html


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

        # ---- Show any pending Django messages (from enroll, etc.) ----
        pending = list(get_messages(request))
        if pending:
            html = _inject_messages_banner(html, pending)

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