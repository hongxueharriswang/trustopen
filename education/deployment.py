"""Compile a DraftCourse to a static course site in CATALOG_ROOT."""

import io
import json
import os
import re
import shutil
from pathlib import Path

import bleach
import markdown as md
from django.conf import settings
from django.utils import timezone

from .models import (
    Course,
    DraftCourse,
    DraftModule,
    DraftUnit,
    DraftLesson,
    CourseOutcome,
    Module,
    Unit,
    Lesson,
    Assessment,
    AssessmentQuestion,
    ServiceConfig,
    ServiceScope,
    ServiceKind,
    Term,
    ClassOffering,
)


DEFAULT_STYLES_CSS = """
/* TrustOpen Education — generated course stylesheet */
:root {
  --ink: #16191f; --ink-soft: #333a45; --muted: #5b6472;
  --line: #dfe3e9; --line-soft: #eef1f5; --bg: #f4f6f9;
  --bg-alt: #ffffff; --card: #ffffff;
  --accent: #1f4e8c; --accent-dk: #13375f; --accent-lt: #2f6db8;
  --accent-soft: #eaf1fa; --accent-line: #cfdff2;
  --teal: #0f7b6c; --gold: #9a6b12;
  --radius-sm: 8px; --radius: 10px;
  --maxw: 68rem; --maxw-narrow: 46rem;
}
*, *::before, *::after { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--ink);
       font-family:"Segoe UI",-apple-system,sans-serif;
       font-size:16px; line-height:1.65; }
.wrap { max-width:var(--maxw); margin:0 auto; padding:0 1.5rem; }
.wrap-narrow { max-width:var(--maxw-narrow); }
.topbar { background:#fff; border-bottom:1px solid var(--line);
          padding:.75rem 0; position:sticky; top:0; z-index:100; }
.topbar .wrap { display:flex; align-items:center; gap:1rem; }
.brand { font-weight:800; color:var(--accent-dk); text-decoration:none; }
.brand small { display:block; font-size:.72rem; color:var(--muted); }
.hero { background:linear-gradient(150deg,#0d2745,#1f4e8c);
        color:#fff; padding:3rem 0; }
.hero h1 { color:#fff; margin:0; font-size:2.4rem; }
.hero p { color:#d6e5f6; margin:.5rem 0 0; }
.band { padding:2rem 0; }
.card { background:#fff; border:1px solid var(--line);
        border-radius:var(--radius); padding:1.5rem; margin-bottom:1rem; }
h1, h2, h3, h4 { margin:0 0 .5rem; letter-spacing:-.01em; }
h1 { font-size:2rem; } h2 { font-size:1.5rem; } h3 { font-size:1.15rem; }
pre { background:#0f1b2b; color:#e5edf7; padding:1rem;
      border-radius:8px; overflow-x:auto; font-size:.85rem; }
code { font-family:monospace; }
a { color:var(--accent); }
.btn { display:inline-block; padding:.6rem 1.2rem; background:var(--accent);
       color:#fff; text-decoration:none; border-radius:6px; font-weight:600; }
ul, ol { padding-left:1.4rem; }
li { margin-bottom:.35rem; }
"""


def deploy_draft_course(draft: DraftCourse, deployed_by=None) -> dict:
    """Compile `draft` into a static site under CATALOG_ROOT and register
    a Course row.

    Returns a report dict.
    """
    root = Path(settings.CATALOG_ROOT).resolve()
    if not root.is_dir():
        raise RuntimeError(f"CATALOG_ROOT not a directory: {root}")

    # Determine target path
    target_rel = (
        draft.deployed_course.catalog_path if draft.deployed_course else draft.slug
    )
    if not target_rel:
        target_rel = draft.slug

    target = root / target_rel
    target.parent.mkdir(parents=True, exist_ok=True)

    # Write into a temp dir first; swap on success
    tmp = target.parent / f".{target.name}.deploy-{int(timezone.now().timestamp())}"
    tmp.mkdir(parents=True, exist_ok=True)

    try:
        _write_styles(tmp, draft)
        _write_index(tmp, draft)
        for module in draft.modules.order_by("number"):
            module_dir = tmp / f"module-{module.number:02d}"
            module_dir.mkdir(exist_ok=True)
            _write_module_index(module_dir, module)
            for unit in module.units.order_by("number"):
                unit_dir = module_dir / f"unit-{module.number}-{unit.number}"
                unit_dir.mkdir(exist_ok=True)
                _write_unit_index(unit_dir, unit)
                for lesson in unit.lessons.order_by("number"):
                    _write_lesson(unit_dir, lesson)

        # Write attachments/assets
        for asset in draft.assets.all():
            asset_path = tmp / asset.path
            asset_path.parent.mkdir(parents=True, exist_ok=True)
            asset_path.write_bytes(bytes(asset.content))

        # Write course_no.json for future sync
        (tmp / "course_no.json").write_text(
            json.dumps(
                {
                    "code": draft.code,
                    "title": draft.title,
                    "lesson": draft.discipline,
                    "catalog_path": target_rel,
                    "generated_at": timezone.now().isoformat(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        # Swap
        if target.exists():
            backup = target.parent / f".{target.name}.backup"
            if backup.exists():
                shutil.rmtree(backup)
            target.rename(backup)
        tmp.rename(target)
    except Exception:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
        raise

    # Register Course row
    course, created = Course.objects.update_or_create(
        catalog=draft.deployed_course.catalog if draft.deployed_course else None,
        catalog_path=target_rel,
        defaults={
            "code": draft.code,
            "title": draft.title,
            "slug": draft.slug,
            "tagline": draft.tagline,
            "description": draft.description,
            "discipline": draft.discipline,
            "subject": draft.subject,
            "difficulty": draft.difficulty,
            "cover_emoji": draft.cover_emoji,
            "tags": draft.tags,
            "license": draft.license,
            "learning_outcomes": draft.learning_outcomes,
            "professor": draft.professor,
            "institution": draft.program.institution if draft.program else None,
            "is_deployed": True,
            "deployed_at": timezone.now(),
            "is_published": True,
            "asset_count": sum(1 for _ in target.rglob("*") if _.is_file()),
        },
    )

    # Propagate modules/units/lessons to Course structure
    _sync_structure(draft, course)

    # Propagate assessments
    _sync_assessments(draft, course)

    # Link draft to course
    if not draft.deployed_course:
        draft.deployed_course = course
    draft.state = DraftCourse.State.DEPLOYED
    draft.save(update_fields=["deployed_course", "state", "updated_at"])

    # Enable default services at course level
    if course.catalog:
        for svc in [ServiceKind.AI_TUTOR, ServiceKind.FORUM, ServiceKind.ANALYTICS]:
            ServiceConfig.objects.update_or_create(
                scope_type=ServiceScope.COURSE,
                scope_id=course.catalog.id,
                service=svc,
                defaults={"enabled": True},
            )

    # Ensure a ClassOffering exists
    if not course.offerings.exists() and course.institution:
        term, _ = Term.objects.get_or_create(
            institution=course.institution,
            code="2026W1",
            defaults={
                "name": "2026 Winter",
                "starts_on": timezone.now().date(),
                "ends_on": (
                    timezone.now() + __import__("datetime").timedelta(days=120)
                ).date(),
            },
        )
        ClassOffering.objects.get_or_create(
            course=course,
            term=term,
            section="A",
            defaults={"instructor": draft.professor, "enrollment_open": True},
        )

    return {
        "course_id": str(course.id),
        "catalog_path": target_rel,
        "module_count": draft.modules.count(),
        "unit_count": sum(m.units.count() for m in draft.modules.all()),
        "lesson_count": sum(
            u.lessons.count() for m in draft.modules.all() for u in m.units.all()
        ),
        "assessment_count": draft.assessments.count(),
        "files_written": sum(1 for _ in target.rglob("*") if _.is_file()),
    }


# ---------------------------------------------------------------------------
# HTML generation
# ---------------------------------------------------------------------------
def _write_styles(target: Path, draft: DraftCourse):
    (target / "styles.css").write_text(DEFAULT_STYLES_CSS, encoding="utf-8")


def _write_index(target: Path, draft: DraftCourse):
    html = _render_page(
        title=f"{draft.code} — {draft.title}",
        body=_course_landing_body(draft),
        breadcrumb="",
        draft=draft,
    )
    (target / "index.html").write_text(html, encoding="utf-8")


def _write_module_index(target: Path, module: DraftModule):
    body_parts = [
        f"<h1>Module {module.number} — {_e(module.title)}</h1>",
        f"<p>{_e(module.description)}</p>" if module.description else "",
        "<h2>Units</h2><ul>",
    ]
    for unit in module.units.order_by("number"):
        body_parts.append(
            f'<li><a href="unit-{module.number}-{unit.number}/index.html">'
            f"Unit {unit.number} — {_e(unit.title)}</a></li>"
        )
    body_parts.append("</ul>")
    html = _render_page(
        title=f"{module.title} — M{module.number:02d}",
        body="\n".join(body_parts),
        breadcrumb=f'<a href="../index.html">Course</a> / Module {module.number}',
        draft=None,
    )
    (target / "index.html").write_text(html, encoding="utf-8")


def _write_unit_index(target: Path, unit: DraftUnit):
    body_parts = [f"<h1>Unit {unit.number} — {_e(unit.title)}</h1>"]
    if unit.description:
        body_parts.append(f"<p>{_e(unit.description)}</p>")
    body_parts.append("<h2>Lessons</h2><ul>")
    for lesson in unit.lessons.order_by("number"):
        body_parts.append(
            f'<li><a href="lesson-{lesson.number}.html">{_e(lesson.title)}</a></li>'
        )
    body_parts.append("</ul>")
    html = _render_page(
        title=unit.title,
        body="\n".join(body_parts),
        breadcrumb=f'<a href="../../index.html">Course</a> / '
        f'<a href="../index.html">Module</a> / '
        f"Unit {unit.number}",
        draft=None,
    )
    (target / "index.html").write_text(html, encoding="utf-8")


def _write_lesson(target: Path, lesson: DraftLesson):
    """Render a lesson to `lesson-N.html`."""
    objectives_html = ""
    if lesson.learning_objectives:
        objectives_html = (
            "<h2>Learning Objectives</h2><ul>"
            + "".join(f"<li>{_e(o)}</li>" for o in lesson.learning_objectives)
            + "</ul>"
        )

    body_html = _markdown_to_html(lesson.body_md)

    readings_html = ""
    if lesson.readings:
        items = []
        for r in lesson.readings:
            title = _e(r.get("title", "Untitled"))
            url = r.get("url", "")
            kind = r.get("kind", "")
            if url:
                items.append(
                    f'<li><a href="{_e(url)}" target="_blank" rel="noopener">'
                    f"{title}</a>{f' <em>({_e(kind)})</em>' if kind else ''}</li>"
                )
            else:
                items.append(f"<li>{title}</li>")
        readings_html = "<h2>Readings</h2><ul>" + "".join(items) + "</ul>"

    activities_html = ""
    if lesson.activities:
        items = []
        for a in lesson.activities:
            kind = _e(a.get("kind", ""))
            prompt = _e(a.get("prompt", ""))
            minutes = a.get("minutes")
            meta = f" <small>({minutes} min)</small>" if minutes else ""
            items.append(f"<li><strong>{kind.title()}:</strong> {prompt}{meta}</li>")
        activities_html = "<h2>Activities</h2><ul>" + "".join(items) + "</ul>"

    ai_disclosure_html = ""
    if lesson.is_ai_assisted and lesson.ai_disclosure:
        ai_disclosure_html = (
            '<div class="ai-disclosure" style="margin-top:2rem;'
            "padding:.75rem 1rem;background:#fef3c7;"
            "border-left:4px solid #fcd34d;border-radius:6px;"
            'font-size:.9rem">'
            "<strong>AI disclosure:</strong> "
            f"{_e(lesson.ai_disclosure)}"
            "</div>"
        )

    full_body = (
        f"<h1>{_e(lesson.title)}</h1>"
        f"{objectives_html}"
        f"{body_html}"
        f"{readings_html}"
        f"{activities_html}"
        f"{ai_disclosure_html}"
    )

    html = _render_page(
        title=lesson.title,
        body=full_body,
        breadcrumb="<a href='../../index.html'>Course</a> / "
        "<a href='../index.html'>Unit</a> / "
        f"{_e(lesson.title)}",
        draft=None,
    )
    (target / f"lesson-{lesson.number}.html").write_text(html, encoding="utf-8")


def _sync_structure(draft: DraftCourse, course: Course):
    """Create/update Module, Unit, Lesson rows on the deployed Course."""
    for dm in draft.modules.all():
        module, _ = Module.objects.update_or_create(
            course=course,
            number=dm.number,
            defaults={
                "title": dm.title,
                "description": dm.description,
            },
        )
        for du in dm.units.all():
            unit, _ = Unit.objects.update_or_create(
                module=module,
                number=du.number,
                defaults={
                    "title": du.title,
                    "description": du.description,
                    "entry_path": f"module-{dm.number:02d}/"
                    f"unit-{dm.number}-{du.number}/index.html",
                },
            )
            for dl in du.lessons.all():
                # Copy content from DraftLesson → Lesson
                Lesson.objects.update_or_create(
                    unit=unit,
                    number=dl.number,
                    defaults={
                        "title": dl.title,
                        "description": dl.description,
                        "body_md": dl.body_md,
                        "learning_objectives": dl.learning_objectives,
                        "readings": dl.readings,
                        "activities": dl.activities,
                        "estimated_minutes": dl.estimated_minutes,
                        "asset_path": (
                            f"module-{dm.number:02d}/"
                            f"unit-{dm.number}-{du.number}/"
                            f"lesson-{dl.number}.html"
                        ),
                        "is_published": True,
                        "last_edited_by": dl.last_edited_by,
                        "is_ai_assisted": dl.is_ai_assisted,
                        "ai_disclosure": dl.ai_disclosure,
                    },
                )


def _course_landing_body(draft: DraftCourse) -> str:
    parts = [
        f'<section class="hero"><div class="wrap">',
        f"<h1>{_e(draft.title)}</h1>",
        f"<p>{_e(draft.tagline)}</p>" if draft.tagline else "",
        "</div></section>",
        '<div class="wrap band">',
    ]
    if draft.description:
        parts.append(f'<div class="card">{_markdown_to_html(draft.description)}</div>')
    if draft.learning_outcomes:
        parts.append('<div class="card"><h2>Learning outcomes</h2>')
        parts.append(_markdown_to_html(draft.learning_outcomes))
        parts.append("</div>")
    parts.append("<h2>Modules</h2>")
    for m in draft.modules.order_by("number"):
        parts.append(f'<div class="card">')
        parts.append(
            f'<h3><a href="module-{m.number:02d}/index.html">'
            f"Module {m.number} — {_e(m.title)}</a></h3>"
        )
        parts.append(f"<p>{_e(m.description)}</p>" if m.description else "")
        parts.append("</div>")
    parts.append("</div>")
    return "\n".join(p for p in parts if p)


def _render_page(title: str, body: str, breadcrumb: str, draft) -> str:
    breadcrumb_html = ""
    if breadcrumb:
        breadcrumb_html = (
            f'<div class="wrap" style="padding:.75rem 0">'
            f'<nav class="breadcrumb">{breadcrumb}</nav></div>'
        )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_e(title)}</title>
  <link rel="stylesheet" href="/catalog/main/styles.css" />
</head>
<body>
  <header class="topbar"><div class="wrap">
    <a class="brand" href="/catalog/main/">TrustOpen <small>Education</small></a>
  </div></header>
  {breadcrumb_html}
  <main>{body}</main>
</body>
</html>"""


def _markdown_to_html(text: str) -> str:
    """Render Markdown safely."""
    html = md.markdown(text or "", extensions=["extra", "codehilite", "tables"])
    allowed = set(bleach.sanitizer.ALLOWED_TAGS) | {
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "p",
        "pre",
        "code",
        "ul",
        "ol",
        "li",
        "blockquote",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "img",
        "div",
        "span",
        "a",
    }
    return bleach.clean(
        html,
        tags=allowed,
        attributes={"a": ["href", "title", "rel"], "img": ["src", "alt", "title"]},
    )


def _e(s) -> str:
    """Escape HTML."""
    from html import escape

    return escape(s or "")


# ---------------------------------------------------------------------------
# Course-structure sync
# ---------------------------------------------------------------------------
def _sync_structure(draft: DraftCourse, course: Course):
    """Create/update Module, Unit, Lesson rows on the deployed Course."""
    for dm in draft.modules.all():
        module, _ = Module.objects.update_or_create(
            course=course,
            number=dm.number,
            defaults={"title": dm.title, "description": dm.description},
        )
        for du in dm.units.all():
            unit, _ = Unit.objects.update_or_create(
                module=module,
                number=du.number,
                defaults={
                    "title": du.title,
                    "description": du.description,
                    "entry_path": f"module-{dm.number:02d}/"
                    f"unit-{dm.number}-{du.number}/index.html",
                },
            )
            for dt in du.lessons.all():
                Lesson.objects.update_or_create(
                    unit=unit,
                    number=dt.number,
                    defaults={
                        "title": dt.title,
                        "asset_path": f"module-{dm.number:02d}/"
                        f"unit-{dm.number}-{du.number}/"
                        f"lesson-{dt.number}.html",
                    },
                )


def _sync_assessments(draft: DraftCourse, course: Course):
    for da in draft.assessments.all():
        assessment, _ = Assessment.objects.update_or_create(
            course=course,
            code=da.code,
            defaults={
                "title": da.title,
                "description": da.description,
                "kind": da.kind,
                "weight": da.weight,
                "is_published": True,
                "body": da.body_md,
            },
        )
        # Sync questions
        assessment.questions.all().delete()
        for i, q in enumerate(da.questions or []):
            AssessmentQuestion.objects.create(
                assessment=assessment,
                order=i,
                prompt=q.get("prompt", ""),
                kind=q.get("kind", "multiple_choice"),
                options=q.get("options", []),
                correct_answer=str(q.get("correct", "")),
                points=q.get("points", 1),
            )
