"""Serves course assets at /learn/<slug>/<path>."""

from __future__ import annotations
import mimetypes

from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404

from .models import Course, CourseAsset
from .injection import inject, find_lesson_by_path


# Content types we treat as text (rewrite); everything else is passed through.
TEXT_TYPES = {
    "text/html",
    "application/xhtml+xml",
    "text/css",
    "text/javascript",
    "application/javascript",
    "application/json",
    "text/markdown",
    "text/plain",
    "image/svg+xml",
}


def _guess_content_type(path: str) -> str:
    ct, _ = mimetypes.guess_type(path)
    return ct or "application/octet-stream"


def serve(request, slug: str, path: str):
    course = get_object_or_404(Course, slug=slug, is_deployed=True)
    # Normalize
    path = path.lstrip("/")
    if not path or path.endswith("/"):
        path += course.entry_point or "index.html"

    asset = CourseAsset.objects.filter(course=course, path=path).first()
    if asset is None:
        # Fallback: if only a directory was requested, try its index.html
        if "." not in path.split("/")[-1]:
            candidate = path.rstrip("/") + "/index.html"
            asset = CourseAsset.objects.filter(course=course, path=candidate).first()
            if asset:
                path = candidate
        if asset is None:
            raise Http404(f"No such asset: {path}")

    raw = bytes(asset.content)
    ct = asset.content_type or _guess_content_type(path)

    # Only rewrite HTML; everything else passes through untouched
    if ct in ("text/html", "application/xhtml+xml"):
        try:
            html = raw.decode("utf-8")
        except UnicodeDecodeError:
            html = raw.decode("utf-8", errors="replace")
        lesson = find_lesson_by_path(course, path)
        html = inject(
            html,
            request,
            course,
            module=lesson.unit.module,
            unit=lesson.unit,
            lesson=lesson,
            path=path,
        )
        return HttpResponse(html, content_type="text/html; charset=utf-8")

    return HttpResponse(raw, content_type=ct)


def serve_catalog(request, catalog_slug: str, path: str):
    from .models import Catalog, CatalogAsset, Course, PageView

    catalog = get_object_or_404(Catalog, slug=catalog_slug, is_published=True)
    path = (path or "index.html").lstrip("/")
    if path == "":
        path = "index.html"

    asset = CatalogAsset.objects.filter(catalog=catalog, path=path).first()
    if asset is None:
        if not path.endswith(".html") and "." not in path.split("/")[-1]:
            alt = path.rstrip("/") + "/index.html"
            asset = CatalogAsset.objects.filter(catalog=catalog, path=alt).first()
            if asset:
                path = alt
        if asset is None:
            raise Http404(f"No such asset: {path}")

    # ---- Track a page view for analytics -------------------------------
    if asset.course_path and path.endswith((".html", ".htm")):
        course = Course.objects.filter(
            catalog=catalog,
            catalog_path=asset.course_path,
        ).first()
        if course:
            rel_path = path[len(asset.course_path) :].lstrip("/")
            # rel_path now looks like "module-01/index.html"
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

    # Non-HTML or non-toolbar → raw response
    if asset.role != CatalogAsset.Role.TOOLBAR:
        return HttpResponse(raw, content_type=ct)

    # Toolbar page → inject, using the owning Course's context
    course = Course.objects.filter(
        catalog=catalog,
        catalog_path=asset.course_path,
    ).first()
    if not course:
        # Orphan toolbar asset — serve raw rather than guess
        return HttpResponse(raw, content_type=ct)

    try:
        html = raw.decode("utf-8")
    except UnicodeDecodeError:
        html = raw.decode("utf-8", errors="replace")

    # Reuse the existing injection module, scoped to this course
    injected = inject(
        html,
        request,
        course,
        module=None,
        unit=None,
        topic=None,
        path=path,
        manifest_course_override=course,
    )
    return HttpResponse(injected, content_type="text/html; charset=utf-8")
