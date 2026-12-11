"""Professor-facing authoring views: create, edit, collaborate, deploy."""

import json
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from .models import (
    DraftCourse,
    DraftModule,
    DraftUnit,
    DraftLesson,
    DraftAssessment,
    DraftAsset,
    CourseContributor,
    DraftComment,
    DraftRevision,
    ApprovalStep,
    Course,
    Program,
)
from .deployment import deploy_draft_course

from accounts.zones import Zone

# =========================================================================
# Dashboard
# =========================================================================
@login_required
def authoring_dashboard(request):
    if not request.user.has_zone_role(
        Zone.EDUCATION, "professor", "program_director", "admin"):
        return render(
            request,
            "education/authoring/dashboard.html",
            {
                "not_authorized": True,
            },
        )

    my_courses = DraftCourse.objects.filter(professor=request.user).order_by(
        "-updated_at"
    )
    contributing = (
        DraftCourse.objects.filter(
            contributors__user=request.user,
        )
        .exclude(professor=request.user)
        .distinct()
    )

    return render(
        request,
        "education/authoring/dashboard.html",
        {
            "my_courses": my_courses,
            "contributing": contributing,
        },
    )


@login_required
@require_POST
def authoring_create(request):
    if not request.user.has_zone_role(
        Zone.EDUCATION, "professor", "program_director", "admin"):
        return JsonResponse({"error": "not authorized"}, status=403)

    data = request.POST
    code = (data.get("code") or "").strip()
    title = (data.get("title") or "").strip()
    if not code or not title:
        return JsonResponse({"error": "code and title required"}, status=400)

    base_slug = slugify(f"{code}-{title}")[:160] or "draft-course"
    slug = base_slug
    n = 1
    while DraftCourse.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base_slug}-{n}"

    course = DraftCourse.objects.create(
        professor=request.user,
        slug=slug,
        code=code,
        title=title,
        tagline=(data.get("tagline") or "").strip(),
        description=(data.get("description") or "").strip(),
        difficulty=data.get("difficulty") or "intermediate",
        cover_emoji=(data.get("cover_emoji") or "📘")[:8],
    )

    messages.success(request, f"Draft course '{course.title}' created.")
    return redirect("education-authoring-edit", slug=course.slug)


# =========================================================================
# Editor
# =========================================================================
@login_required
def authoring_edit(request, slug):
    course = _get_draft_or_403(request.user, slug)
    return render(
        request,
        "education/authoring/editor.html",
        {
            "course": course,
            "modules": course.modules.prefetch_related("units__lessons"),
            "assessments": course.assessments.all(),
            "contributors": course.contributors.select_related("user"),
            "comments": course.comments.select_related("author").filter(resolved=False)[
                :20
            ],
        },
    )


@login_required
@require_POST
def authoring_update_course(request, slug):
    course = _get_draft_or_403(request.user, slug, require_edit=True)
    data = json.loads(request.body or "{}")

    for field in (
        "title",
        "tagline",
        "description",
        "learning_outcomes",
        "difficulty",
        "cover_emoji",
        "license",
        "discipline",
        "subject",
    ):
        if field in data:
            setattr(course, field, data[field])
    if "tags" in data and isinstance(data["tags"], list):
        course.tags = data["tags"]
    course.save()

    return JsonResponse({"ok": True, "updated_at": course.updated_at.isoformat()})


# =========================================================================
# Modules / Units / Lessons
# =========================================================================
@login_required
@require_POST
def authoring_add_module(request, slug):
    course = _get_draft_or_403(request.user, slug, require_edit=True)
    data = json.loads(request.body or "{}")
    n = (course.modules.aggregate(models.Max("number"))["number__max"] or 0) + 1
    module = DraftModule.objects.create(
        course=course,
        number=n,
        title=(data.get("title") or f"Module {n}").strip(),
        description=(data.get("description") or "").strip(),
    )
    return JsonResponse(_serialize_module(module))


@login_required
@require_POST
def authoring_update_module(request, slug, module_id):
    course = _get_draft_or_403(request.user, slug, require_edit=True)
    module = get_object_or_404(DraftModule, id=module_id, course=course)
    data = json.loads(request.body or "{}")
    for f in ("title", "description"):
        if f in data:
            setattr(module, f, data[f])
    module.save()
    return JsonResponse(_serialize_module(module))


@login_required
@require_POST
def authoring_add_unit(request, slug, module_id):
    course = _get_draft_or_403(request.user, slug, require_edit=True)
    module = get_object_or_404(DraftModule, id=module_id, course=course)
    data = json.loads(request.body or "{}")
    n = (module.units.aggregate(models.Max("number"))["number__max"] or 0) + 1
    unit = DraftUnit.objects.create(
        module=module,
        number=n,
        title=(data.get("title") or f"Unit {module.number}.{n}").strip(),
    )
    return JsonResponse(_serialize_unit(unit))


@login_required
@require_POST
def authoring_add_lesson(request, slug, unit_id):
    course = _get_draft_or_403(request.user, slug, require_edit=True)
    unit = get_object_or_404(DraftUnit, id=unit_id, module__course=course)
    data = json.loads(request.body or "{}")
    n = (unit.lessons.aggregate(models.Max("number"))["number__max"] or 0) + 1
    lesson = DraftLesson.objects.create(
        unit=unit,
        number=n,
        title=(data.get("title") or f"Lesson {n}").strip(),
        body_md=(data.get("body_md") or ""),
    )
    return JsonResponse(_serialize_lesson(lesson))


@login_required
@require_POST
def authoring_update_lesson(request, slug, lesson_id):
    course = _get_draft_or_403(request.user, slug, require_edit=True)
    lesson = get_object_or_404(DraftLesson, id=lesson_id, unit__module__course=course)
    data = json.loads(request.body or "{}")
    for f in ("title", "body_md", "description"):
        if f in data:
            setattr(lesson, f, data[f])
    lesson.save()
    return JsonResponse(_serialize_lesson(lesson))


# =========================================================================
# Deployment
# =========================================================================
@login_required
@require_POST
def authoring_deploy(request, slug):
    course = _get_draft_or_403(request.user, slug, require_edit=True)
    if course.professor != request.user:
        return JsonResponse({"error": "Only the professor can deploy"}, status=403)

    try:
        report = deploy_draft_course(course, deployed_by=request.user)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"ok": True, "report": report})


# =========================================================================
# Helpers
# =========================================================================
def _get_draft_or_403(user, slug, require_edit=False):
    course = get_object_or_404(DraftCourse, slug=slug)
    is_owner = course.professor_id == user.id
    is_contributor = course.contributors.filter(user=user).exists()
    if require_edit:
        can_edit = (
            is_owner or course.contributors.filter(user=user, can_edit=True).exists()
        )
        if not can_edit and user.role != "admin":
            raise Http404
    else:
        if not (is_owner or is_contributor or user.role == "admin"):
            raise Http404
    return course


def _serialize_module(m):
    return {
        "id": str(m.id),
        "number": m.number,
        "title": m.title,
        "description": m.description,
        "units": [],
    }


def _serialize_unit(u):
    return {"id": str(u.id), "number": u.number, "title": u.title, "lessons": []}


def _serialize_lesson(t):
    return {
        "id": str(t.id),
        "number": t.number,
        "title": t.title,
        "body_md": t.body_md,
        "description": t.description,
    }


@login_required
def authoring_lesson_edit(request, slug, lesson_id):
    """Full-page editor for a single lesson."""
    from .models import DraftLesson

    course = _get_draft_or_403(request.user, slug)
    lesson = get_object_or_404(DraftLesson, id=lesson_id, unit__module__course=course)

    return render(
        request,
        "education/authoring/lesson_editor.html",
        {
            "course": course,
            "lesson": lesson,
            "unit": lesson.unit,
            "module": lesson.unit.module,
            "can_edit": _can_edit(request.user, course),
        },
    )


@login_required
@require_POST
def authoring_lesson_save(request, slug, lesson_id):
    """Persist lesson fields. Body accepts Markdown."""
    import markdown as md_lib
    import bleach

    from .models import DraftLesson

    course = _get_draft_or_403(request.user, slug, require_edit=True)
    lesson = get_object_or_404(DraftLesson, id=lesson_id, unit__module__course=course)

    data = json.loads(request.body or "{}")

    if "title" in data:
        lesson.title = (data["title"] or "").strip()[:200]
    if "description" in data:
        lesson.description = (data["description"] or "").strip()[:300]
    if "body_md" in data:
        lesson.body_md = data["body_md"] or ""
    if "learning_objectives" in data and isinstance(data["learning_objectives"], list):
        lesson.learning_objectives = [
            str(o).strip() for o in data["learning_objectives"] if o
        ]
    if "readings" in data and isinstance(data["readings"], list):
        lesson.readings = data["readings"]
    if "activities" in data and isinstance(data["activities"], list):
        lesson.activities = data["activities"]
    if "estimated_minutes" in data:
        try:
            lesson.estimated_minutes = int(data["estimated_minutes"] or 0) or None
        except (TypeError, ValueError):
            pass
    if "author_notes" in data:
        lesson.author_notes = data["author_notes"] or ""
    if "ai_assisted" in data and data["ai_assisted"]:
        lesson.is_ai_assisted = True
    if "ai_disclosure" in data:
        lesson.ai_disclosure = (data["ai_disclosure"] or "").strip()

    # Auto state transitions
    if lesson.body_md.strip() and lesson.state == DraftLesson.State.EMPTY:
        lesson.state = DraftLesson.State.DRAFTING

    lesson.last_edited_by = request.user
    lesson.version += 1
    lesson.save()

    return JsonResponse(
        {
            "ok": True,
            "version": lesson.version,
            "state": lesson.state,
            "word_count": lesson.word_count,
        }
    )


@login_required
@require_POST
def authoring_lesson_state(request, slug, lesson_id):
    """Move a lesson through the workflow: drafting → complete →
    in_review → approved."""
    from .models import DraftLesson

    course = _get_draft_or_403(request.user, slug, require_edit=True)
    lesson = get_object_or_404(DraftLesson, id=lesson_id, unit__module__course=course)

    data = json.loads(request.body or "{}")
    new_state = data.get("state")
    if new_state not in dict(DraftLesson.State.choices):
        return JsonResponse({"error": f"invalid state: {new_state}"}, status=400)

    # Only owners can approve; contributors can move to in_review
    if new_state == DraftLesson.State.APPROVED:
        if course.professor_id != request.user.id and request.user.role != "admin":
            return JsonResponse({"error": "only the professor can approve"}, status=403)

    lesson.state = new_state
    lesson.last_edited_by = request.user
    lesson.save(update_fields=["state", "last_edited_by", "updated_at"])
    return JsonResponse({"ok": True, "state": lesson.state})
