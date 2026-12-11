"""Build the manifest and injection snippet for a course page."""

from __future__ import annotations
import json

from django.templatetags.static import static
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
    back to its Lesson record (if it exists)."""
    lesson = Lesson.objects.filter(unit__module__course=course, asset_path=path).first()
    if lesson:
        return lesson, lesson.unit, lesson.unit.module
    unit = Unit.objects.filter(module__course=course, entry_path=path).first()
    if unit:
        return None, unit, unit.module
    return None, None, None


def build_manifest(request, course, *, module=None, unit=None, topic=None, path=None):
    services = effective_services(course, module=module, unit=unit, topic=topic)
    enrollment = None
    if request.user.is_authenticated:
        enrollment = (
            Enrollment.objects.filter(
                offering__course=course,
                user=request.user,
            )
            .order_by("-enrolled_at")
            .first()
        )

    user_payload = None

    if request.user.is_authenticated:
        user_payload = {
            "id": str(request.user.pk),
            "name": request.user.display_name,
            "initials": request.user.initials,
            "primary_role": request.user.primary_role,
        }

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
            "enrollment": {
                "enrolled": bool(enrollment),
                "status": enrollment.status if enrollment else None,
                "enrollment_id": str(enrollment.id) if enrollment else None,
            }
            if request.user.is_authenticated
            else {"enrolled": False},
            "api_base": "/api/v1/learn/",
            "services_api_base": "/api/v1/services/",
            "csrf_token": request.META.get("CSRF_COOKIE", ""),
        }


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
    """Inject manifest + toolbar into a course HTML page."""
    effective_course = manifest_course_override or course
    manifest = build_manifest(
        request, effective_course, module=module, unit=unit, topic=lesson, path=path
    )
    # JSON for JS — escape </script> in strings to be safe
    manifest_json = json.dumps(manifest, ensure_ascii=False).replace("</", "<\\/")

    head_injection = f"""
<script id="trustopen-manifest" type="application/json">{manifest_json}</script>
<link rel="stylesheet" href="{static("css/toolbar.css")}">
"""
    body_injection = f"""
<script src="{static("js/toolbar.js")}" defer></script>
"""

    # Insert head injection before </head>, body injection before </body>
    if "</head>" in html:
        html = html.replace("</head>", head_injection + "</head>", 1)
    else:
        # Fallback: prepend
        html = head_injection + html
    if "</body>" in html:
        html = html.replace("</body>", body_injection + "</body>", 1)
    else:
        html = html + body_injection

    return html
