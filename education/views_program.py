"""Program director dashboard and editing views."""

import json
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import models
from django.http import Http404, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from .models import (
    DraftProgram,
    DraftProgramOutcome,
    ProgramCourse,
    CurriculumMap,
    DraftCourse,
    Program,
    ProgramOutcome,
    Course,
    CatalogNode,
)
from .program_deployment import deploy_draft_program


@login_required
def program_dashboard(request):
    if request.user.primary_role not in ("program_director", "admin"):
        return render(
            request,
            "education/programs/dashboard.html",
            {
                "not_authorized": True,
            },
        )
    programs = DraftProgram.objects.filter(director=request.user).order_by(
        "-updated_at"
    )
    return render(
        request,
        "education/programs/dashboard.html",
        {
            "programs": programs,
        },
    )


@login_required
@require_POST
def program_create(request):
    if request.user.primary_role not in ("program_director", "admin"):
        return JsonResponse({"error": "not authorized"}, status=403)

    data = request.POST
    name = (data.get("name") or "").strip()
    if not name:
        return JsonResponse({"error": "name required"}, status=400)

    base = slugify(name)[:160] or "draft-program"
    slug = base
    n = 1
    while DraftProgram.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base}-{n}"

    program = DraftProgram.objects.create(
        director=request.user,
        slug=slug,
        name=name,
        code=(data.get("code") or "").strip(),
        kind=data.get("kind") or "certificate",
        tagline=(data.get("tagline") or "").strip(),
        description=(data.get("description") or "").strip(),
    )
    messages.success(request, f"Draft program '{program.name}' created.")
    return redirect("education-program-edit", slug=program.slug)


@login_required
def program_edit(request, slug):
    program = _get_program_or_403(request.user, slug)
    return render(
        request,
        "education/programs/editor.html",
        {
            "program": program,
            "outcomes": program.outcomes.order_by("order", "code"),
            "program_courses": program.courses.select_related(
                "draft_course", "deployed_course"
            ).order_by("sequence"),
            "curriculum_map": program.curriculum_maps.all(),
            "available_courses": DraftCourse.objects.filter(professor=request.user)
            .exclude(id__in=program.courses.values_list("draft_course_id", flat=True))
            .order_by("code")[:50],
        },
    )


@login_required
@require_POST
def program_update(request, slug):
    program = _get_program_or_403(request.user, slug, require_edit=True)
    data = json.loads(request.body or "{}")
    for field in (
        "name",
        "code",
        "tagline",
        "description",
        "degree",
        "duration",
        "icon",
        "color",
        "admission_requirements",
        "graduation_requirements",
    ):
        if field in data:
            setattr(program, field, data[field])
    if "credits" in data:
        try:
            program.credits = float(data["credits"])
        except (TypeError, ValueError):
            pass
    program.save()
    return JsonResponse({"ok": True})


@login_required
@require_POST
def program_add_outcome(request, slug):
    program = _get_program_or_403(request.user, slug, require_edit=True)
    data = json.loads(request.body or "{}")
    n = program.outcomes.count() + 1
    outcome = DraftProgramOutcome.objects.create(
        program=program,
        code=(data.get("code") or f"PLO-{n}").strip(),
        description=(data.get("description") or "").strip(),
        order=n,
    )
    return JsonResponse(
        {
            "id": str(outcome.id),
            "code": outcome.code,
            "description": outcome.description,
        }
    )


@login_required
@require_POST
def program_add_course(request, slug):
    program = _get_program_or_403(request.user, slug, require_edit=True)
    data = json.loads(request.body or "{}")
    next_seq = (
        program.courses.aggregate(models.Max("sequence"))["sequence__max"] or 0
    ) + 1
    pc = ProgramCourse.objects.create(
        program=program,
        draft_course_id=data.get("draft_course_id"),
        external_code=(data.get("external_code") or "").strip(),
        sequence=next_seq,
        is_required=bool(data.get("is_required", True)),
        term_hint=(data.get("term_hint") or "").strip(),
    )
    return JsonResponse({"id": str(pc.id), "sequence": pc.sequence})


@login_required
@require_POST
def program_set_mapping(request, slug, pc_id):
    program = _get_program_or_403(request.user, slug, require_edit=True)
    pc = get_object_or_404(ProgramCourse, id=pc_id, program=program)
    data = json.loads(request.body or "{}")
    plo_codes = data.get("plo_codes") or []
    pc.outcome_links.all().delete()
    for code in plo_codes:
        CurriculumMap.objects.create(
            program=program,
            program_course=pc,
            plo_code=code,
            strength=data.get("strength", "introduced"),
        )
    return JsonResponse({"ok": True, "count": len(plo_codes)})


@login_required
@require_POST
def program_deploy(request, slug):
    program = _get_program_or_403(request.user, slug, require_edit=True)
    if program.director != request.user:
        return JsonResponse({"error": "Only the director can deploy"}, status=403)
    try:
        report = deploy_draft_program(program, deployed_by=request.user)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)
    return JsonResponse({"ok": True, "report": report})


def _get_program_or_403(user, slug, require_edit=False):
    program = get_object_or_404(DraftProgram, slug=slug)
    is_director = program.director_id == user.id
    if require_edit and not (is_director or user.role == "admin"):
        raise Http404
    if not (is_director or user.role == "admin"):
        raise Http404
    return program
