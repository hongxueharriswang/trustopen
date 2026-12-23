"""Build the manifest and injection snippet for a course page."""

from __future__ import annotations
import json
import re

from django.middleware.csrf import get_token
from django.templatetags.static import static
from django.urls import NoReverseMatch, reverse

from .models import (
    Course,
    Module,
    Unit,
    Lesson,
    ServiceConfig,
    ServiceKind,
    ServiceScope,
    Enrollment,
)


# Priority order: most-specific first
SCOPE_RESOLUTION = [
    ServiceScope.LESSON,
    ServiceScope.UNIT,
    ServiceScope.MODULE,
    ServiceScope.COURSE,
    ServiceScope.PROGRAM,
]


def _lookup_enabled(course, scope_ids, service):
    """Return the most specific enabled value for `service`."""
    for scope_type in SCOPE_RESOLUTION:
        sid = scope_ids.get(scope_type)
        if sid is None:
            continue
        cfg = ServiceConfig.objects.filter(
            scope_type=scope_type,
            scope_id=sid,
            service=service,
        ).first()
        if cfg is not None:
            return cfg.enabled, cfg.config
    return False, {}


def effective_services(course, *, module=None, unit=None, topic=None):
    """Return {service_slug: {enabled: bool, config: {}}} for every
    ServiceKind, resolved via hierarchy."""
    scope_ids = {
        "program": course.program_id,
        "course": course.id,
        "module": module.id if module else None,
        "unit": unit.id if unit else None,
        "lesson": topic.id if topic else None,
    }
    result = {}
    for kind, _label in ServiceKind.choices:
        enabled, cfg = _lookup_enabled(course, scope_ids, kind)
        result[kind] = {"enabled": bool(enabled), "config": cfg}
    return result


def find_lesson_by_path(course, path):
    """Resolve a path like 'module-01/unit-1-1/lesson-1.html'
    back to its Lesson record (if it exists).

    Returns (lesson, unit, module) — a 3-tuple. Callers must unpack.
    """
    lesson = Lesson.objects.filter(
        unit__module__course=course, asset_path=path
    ).first()
    if lesson:
        return lesson, lesson.unit, lesson.unit.module
    unit = Unit.objects.filter(
        module__course=course, entry_path=path
    ).first()
    if unit:
        return None, unit, unit.module
    return None, None, None


def _user_payload(user):
    """Best-effort user payload — falls back gracefully if attrs are absent."""
    return {
        "id": str(user.pk),
        "name": (
            getattr(user, "display_name", None)
            or user.get_full_name()
            or user.get_username()
        ),
        "initials": (
            getattr(user, "initials", None)
            or (user.get_username()[:2].upper() if user.get_username() else "?")
        ),
        "primary_role": getattr(user, "primary_role", None),
    }


def build_manifest(request, course, *, module=None, unit=None, topic=None, path=None):
    """Build the JSON manifest the toolbar reads on boot.

    Always returns a dict — anonymous visitors get user=None,
    enrollment={enrolled: False}.
    """
    services = effective_services(course, module=module, unit=unit, topic=topic)

    is_auth = request.user.is_authenticated

    user_payload = _user_payload(request.user) if is_auth else None

    enrollment = None
    if is_auth:
        enrollment = (
            Enrollment.objects.filter(
                offering__course=course,
                user=request.user,
            )
            .order_by("-enrolled_at")
            .first()
        )

    try:
        enroll_url = reverse("course-enroll", kwargs={"slug": course.slug})
    except NoReverseMatch:
        enroll_url = f"/courses/{course.slug}/enroll/"

    return {
        "course": {
            "id": str(course.id),
            "slug": course.slug,
            "code": course.code,
            "title": course.title,
            "entry_point": course.entry_point,
        },
        "catalog": (
            {
                "slug": course.catalog.slug,
                "name": course.catalog.name,
                "course_path": course.catalog_path,
            }
            if course.catalog_id
            else None
        ),
        "path": path or "",
        "context": {
            "module_id": str(module.id) if module else None,
            "unit_id": str(unit.id) if unit else None,
            "topic_id": str(topic.id) if topic else None,
        },
        "services": services,
        "user": user_payload,
        "enrollment": (
            {
                "enrolled": bool(enrollment),
                "status": enrollment.status if enrollment else None,
                "enrollment_id": str(enrollment.id) if enrollment else None,
            }
            if is_auth
            else {"enrolled": False}
        ),
        "enroll_url": enroll_url,          # ← new
        "api_base": "/api/v1/learn/",
        "services_api_base": "/api/v1/services/",
        "csrf_token": get_token(request),
    }


# ---------------------------------------------------------------------------
# URL prefix resolution
# ---------------------------------------------------------------------------

def _course_url_prefix(course) -> str:
    """Return the URL prefix for a course's pages, ending with '/'.

    Prefers reverse() against the registered course view so the prefix
    always matches the URLconf. Falls back to /education/learn/<slug>/
    if neither URL name is registered yet.
    """
    for name, kwargs in (
        ("education:course-home", {"slug": course.slug}),
        ("education:course-serve", {"slug": course.slug, "path": ""}),
    ):
        try:
            url = reverse(name, kwargs=kwargs)
            return url if url.endswith("/") else url + "/"
        except NoReverseMatch:
            continue
    return f"/education/learn/{course.slug}/"


# ---------------------------------------------------------------------------
# HTML rewriting
# ---------------------------------------------------------------------------

_BASE_TAG_RE = re.compile(r"<base\s[^>]*>", re.IGNORECASE)
_LINK_ATTR_RE = re.compile(
    r'(href|src|action)=(["\'])([^"\']*?)\2',
    re.IGNORECASE,
)
_UP_PREFIX_RE = re.compile(r"^(?:\.\./)+")

# Paths that must not be rewritten — our own assets and site-absolute links.
_PRESERVE_PREFIXES = (
    "/static/",
    "/media/",
    "/education/",
    "/learn/",
    "/accounts/",
    "/admin/",
    "/api/",
)


def _rewrite_base(html: str, prefix: str) -> str:
    """If the HTML has any <base href="..."> tag, point it at the course root.

    Authoring tools often inject <base href="../"> or <base href="/education/learn/">
    so that relative href="styles.css" resolves consistently at any depth. When we
    serve the course at a different path than the author assumed, that base is
    wrong — it resolves one level above where the file actually is. Rewriting the
    base to the course root makes every page-relative link (href="styles.css")
    resolve correctly regardless of page depth.
    """
    if not _BASE_TAG_RE.search(html):
        return html
    return _BASE_TAG_RE.sub(f'<base href="{prefix}">', html)


def _rewrite_links(html: str, prefix: str) -> str:
    """Rewrite href/src/action URLs inside authored HTML.

    Cases handled:
      - href="/foo"              → href="<prefix>foo"  (root-relative → course-scoped)
      - href="../foo"            → href="<prefix>foo"  (up-relative → course root)
      - href="../../foo"         → href="<prefix>foo"  (up-relative → course root)

    Left alone:
      - external URLs (http://, https://, //)
      - inline schemes (data:, mailto:, javascript:, tel:, blob:)
      - fragment-only (#...)
      - already prefixed with <prefix>
      - site-absolute paths (/static/, /media/, /education/, /learn/, etc.)
      - page-relative paths (href="foo") — browser resolves against page URL or <base>
    """
    def repl(match):
        attr, quote, target = match.groups()
        if not target or target.startswith("#"):
            return match.group(0)

        low = target.lower()
        if low.startswith((
            "http://", "https://", "//", "data:", "mailto:",
            "javascript:", "tel:", "blob:",
        )):
            return match.group(0)

        # Already inside this course.
        if target.startswith(prefix):
            return match.group(0)

        # Site-absolute — respect the author's intent.
        for keep in _PRESERVE_PREFIXES:
            if target.startswith(keep):
                return match.group(0)

        # Root-relative → prepend course prefix.
        if target.startswith("/"):
            return f'{attr}={quote}{prefix}{target.lstrip("/")}{quote}'

        # Up-relative (one or more ../) → strip all and prepend course prefix.
        stripped = _UP_PREFIX_RE.sub("", target)
        if stripped != target:
            return f'{attr}={quote}{prefix}{stripped}{quote}'

        # Page-relative (href="styles.css") — leave alone; browser resolves
        # it against the page URL or the rewritten <base>.
        return match.group(0)

    return _LINK_ATTR_RE.sub(repl, html)


# ---------------------------------------------------------------------------
# Injection
# ---------------------------------------------------------------------------

def inject(
    html: str,
    request,
    course,
    *,
    module=None,
    unit=None,
    lesson=None,
    path=None,
    manifest_course_override=None,
) -> str:
    """Inject manifest + toolbar into a course HTML page.

    Order of operations matters:
      1. Build manifest from the original HTML (does not depend on it)
      2. Rewrite <base> tag to course root
      3. Rewrite href/src URLs (root-relative and ../)
      4. Append manifest script + toolbar assets (after rewriting so our
         static() URLs are never touched)
    """
    effective_course = manifest_course_override or course

    # 1. Manifest — from the original, untouched HTML.
    manifest = build_manifest(
        request,
        effective_course,
        module=module,
        unit=unit,
        topic=lesson,
        path=path,
    )
    manifest_json = json.dumps(manifest, ensure_ascii=False).replace("</", "<\\/")

    prefix = _course_url_prefix(effective_course)

    # 2. Rewrite <base> to course root — makes page-relative href="foo"
    #    resolve correctly from any depth.
    html = _rewrite_base(html, prefix)

    # 3. Rewrite root-relative and up-relative hrefs — makes absolute-path
    #    and ../-path references work.
    html = _rewrite_links(html, prefix)

    # 4. Inject the manifest + toolbar assets last, so our URLs are not
    #    rewritten by step 3.
    head_injection = (
        f'<script id="trustopen-manifest" type="application/json">'
        f"{manifest_json}</script>\n"
        f'<link rel="stylesheet" href="{static("css/toolbar.css")}">\n'
    )
    body_injection = f'<script src="{static("js/toolbar.js")}" defer></script>\n'

    if "</head>" in html:
        html = html.replace("</head>", head_injection + "</head>", 1)
    else:
        html = head_injection + html

    if "</body>" in html:
        html = html.replace("</body>", body_injection + "</body>", 1)
    else:
        html = html + body_injection

    return html


# Compat alias — in case any caller still imports the old name.
def transform_html(raw_html, request, course, path=""):
    """Deprecated alias for inject(). Prefer inject()."""
    return inject(raw_html, request, course, path=path)