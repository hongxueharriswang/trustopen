"""Compile a DraftProgram into the catalog tree."""

import json
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from .models import (
    DraftProgram,
    Program,
    ProgramOutcome,
    Course,
    Institution,
)


def deploy_draft_program(draft: DraftProgram, deployed_by=None) -> dict:
    """Write program.json into the catalog tree and register a Program row."""
    root = Path(settings.CATALOG_ROOT).resolve()

    # Determine deployment path
    if draft.deployed_program:
        program_path = draft.deployed_program.slug
    elif draft.parent_node:
        program_path = f"{draft.parent_node.path}/{draft.slug}"
    else:
        program_path = draft.slug

    target = root / program_path
    target.mkdir(parents=True, exist_ok=True)

    # Build program.json manifest
    manifest = {
        "name": draft.name,
        "slug": draft.slug,
        "code": draft.code,
        "degree": draft.degree,
        "credits": float(draft.credits) if draft.credits else None,
        "duration": draft.duration,
        "tagline": draft.tagline,
        "description": draft.description,
        "icon": draft.icon,
        "color": draft.color,
        "kind": draft.kind,
        "admission_requirements": draft.admission_requirements,
        "graduation_requirements": draft.graduation_requirements,
        "outcomes": [
            {"code": o.code, "description": o.description}
            for o in draft.outcomes.order_by("order", "code")
        ],
        "courses": [
            {
                "sequence": pc.sequence,
                "code": pc.draft_course.code if pc.draft_course else pc.external_code,
                "title": pc.draft_course.title if pc.draft_course else "",
                "required": pc.is_required,
                "term_hint": pc.term_hint,
                "outcomes": [
                    {"plo": m.plo_code, "strength": m.strength}
                    for m in pc.outcome_links.all()
                ],
            }
            for pc in draft.courses.order_by("sequence")
        ],
        "generated_at": timezone.now().isoformat(),
        "generated_by": deployed_by.username if deployed_by else "",
    }
    (target / "program.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Write a landing page
    (target / "index.html").write_text(
        _render_program_landing(manifest), encoding="utf-8"
    )

    # Register Program row
    institution = draft.institution or Institution.objects.first()
    program, _ = Program.objects.update_or_create(
        slug=draft.slug,
        defaults={
            "institution": institution,
            "director": draft.director,
            "name": draft.name,
            "code": draft.code,
            "kind": draft.kind,
            "description": draft.description,
            "mission": draft.tagline,
            "admission_requirements": draft.admission_requirements,
            "graduation_requirements": draft.graduation_requirements,
            "total_credits": draft.credits,
            "is_published": True,
        },
    )

    # Sync outcomes
    program.outcomes.all().delete()
    for o in draft.outcomes.order_by("order", "code"):
        ProgramOutcome.objects.create(
            program=program,
            code=o.code,
            description=o.description,
            order=o.order,
        )

    # Link courses
    for pc in draft.courses.all():
        if pc.draft_course:
            # Ensure the draft course is deployed first
            if pc.draft_course.deployed_course:
                course = pc.draft_course.deployed_course
                course.programs.add(program) if hasattr(course, "programs") else None
                # Fallback: if Course.program is a FK, set it
                if hasattr(course, "program") and not course.program:
                    course.program = program
                    course.save(update_fields=["program"])

    draft.state = DraftProgram.State.DEPLOYED
    if not draft.deployed_program:
        draft.deployed_program = program
    draft.save(update_fields=["state", "deployed_program", "updated_at"])

    return {
        "program_id": str(program.id),
        "program_path": program_path,
        "outcome_count": program.outcomes.count(),
        "course_count": draft.courses.count(),
    }


def _render_program_landing(m: dict) -> str:
    from html import escape

    courses_html = "\n".join(
        f"<li><strong>{escape(c['code'])}</strong> — {escape(c['title'])}"
        f"{' (required)' if c['required'] else ' (elective)'}"
        f"{f' · {escape(c['term_hint'])}' if c.get('term_hint') else ''}</li>"
        for c in m.get("courses", [])
    )
    outcomes_html = "\n".join(
        f"<li><strong>{escape(o['code'])}</strong>: {escape(o['description'])}</li>"
        for o in m.get("outcomes", [])
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escape(m["name"])}</title>
  <link rel="stylesheet" href="/catalog/main/styles.css" />
</head>
<body>
  <header class="topbar"><div class="wrap">
    <a class="brand" href="/catalog/main/">TrustOpen <small>Education</small></a>
  </div></header>
  <section class="hero">
    <div class="wrap">
      <h1>{escape(m["name"])}</h1>
      <p>{escape(m.get("tagline") or "")}</p>
    </div>
  </section>
  <div class="wrap band">
    <div class="card">
      {escape(m.get("description") or "").replace(chr(10), "<br>")}
    </div>
    <div class="card">
      <h2>Program learning outcomes</h2>
      <ul>{outcomes_html}</ul>
    </div>
    <div class="card">
      <h2>Curriculum</h2>
      <ul>{courses_html}</ul>
    </div>
  </div>
</body>
</html>"""
