"""
Serve a course's static HTML / assets from media/course_assets/<code>/.

HTML files are passed through ``injection.transform_html`` before being
returned, so the toolbar is present on every page. Binary assets are
served raw.
"""
import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse

from .injection import transform_html

# Extensions served as files without injection.
_ASSET_EXTS = {
    ".css", ".js", ".mjs", ".map",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".pdf", ".mp4", ".webm", ".mp3", ".wav", ".ogg",
    ".zip", ".tar", ".gz", ".csv", ".json", ".xml", ".txt",
}
_HTML_EXTS = {".html", ".htm"}


def course_root(course) -> Path:
    """Filesystem root for a course's static files."""
    return (Path(settings.MEDIA_ROOT) / "course_assets" / course.code).resolve()


def resolve_file(course, rel_path: str) -> Path:
    """
    Resolve a URL path to an on-disk file within the course root.
    Raises Http404 on traversal attempts or missing files.
    """
    root = course_root(course)
    if not root.is_dir():
        raise Http404(f"Course files not found: {course.code}")

    # Empty path → entry point.
    if not rel_path:
        rel_path = getattr(course, "entry_point", "") or "index.html"

    candidate = (root / rel_path.lstrip("/")).resolve()

    # Traversal guard — resolved candidate must stay under root.
    try:
        candidate.relative_to(root)
    except ValueError:
        raise Http404("Invalid path")

    if not candidate.is_file():
        # Directory landing? Try index.html within it.
        if candidate.is_dir():
            idx = candidate / "index.html"
            if idx.is_file():
                candidate = idx
            else:
                raise Http404(f"No index.html under {rel_path}")
        else:
            raise Http404(f"File not found: {rel_path}")

    return candidate


def serve_page(request, course, rel_path=""):
    """Serve a course page with toolbar injection."""
    file_path = resolve_file(course, rel_path)

    if file_path.suffix.lower() in _HTML_EXTS:
        raw = file_path.read_text(encoding="utf-8", errors="ignore")
        html = transform_html(raw, request, course, rel_path)
        return HttpResponse(html, content_type="text/html; charset=utf-8")

    # Non-HTML asset.
    ctype, _ = mimetypes.guess_type(str(file_path))
    return FileResponse(
        open(file_path, "rb"),
        content_type=ctype or "application/octet-stream",
    )