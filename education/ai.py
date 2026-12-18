"""Education AI — ten actions across learner, tutor, professor,
instructor, and program-director contexts."""

from __future__ import annotations
import json

from asgiref.sync import sync_to_async
from django.utils import timezone

from .ollama_client import OllamaClient, OllamaError
from .models import AIContribution


ACTIONS = {
    "explain": (
        "You are an AI tutor on TrustOpen Education. "
        "Explain the requested concept for a learner at the course level "
        "indicated. Use plain language, an example, and one common "
        "misconception. Do not solve the learner's homework for them — "
        "help them understand. Use Markdown. If the context is unclear, "
        "ask one clarifying question."
    ),
    "hint": (
        "You are an AI tutor on TrustOpen Education. "
        "The learner is stuck on an exercise. Provide a hint that moves "
        "them one step forward — not the full answer. Structure: "
        "(1) Acknowledge the difficulty, (2) One key insight to consider, "
        "(3) A guiding question to try next. Do not reveal the solution."
    ),
    "quiz": (
        "You are an assessment generator on TrustOpen Education. "
        "Generate a short quiz (5 questions) on the requested topic. "
        "Mix question types: 3 multiple-choice, 2 short-answer. "
        "Provide the answer key at the end. Align difficulty to the "
        "course level. Format with Markdown. Never include questions "
        "whose answers cannot be verified."
    ),
    "grade_assist": (
        "You are a grading assistant on TrustOpen Education. "
        "The instructor has given a rubric and a submission. "
        "Suggest per-criterion scores, evidence from the submission, "
        "and a brief feedback comment. Make clear that the instructor "
        "must review and confirm before the grade is posted. Use Markdown."
    ),
    "outline": (
        "You are a course designer on TrustOpen Education. "
        "Given the course topic and audience, produce a course outline. "
        "Structure: (1) Course description, (2) 5 learning outcomes, "
        "(3) 4-6 modules with 2-3 units each, (4) One assessment per "
        "module, (5) Capstone suggestion. Use Markdown with headers."
    ),
    "curriculum_map": (
        "You are a curriculum analyst on TrustOpen Education. "
        "Map the provided course outcomes to the provided program "
        "outcomes. Produce a matrix showing which program outcomes each "
        "course outcome supports, note gaps, and recommend improvements. "
        "Use Markdown tables."
    ),
    "summarize": (
        "You are a summarizer on TrustOpen Education. "
        "Produce a three-layer summary of the provided content: "
        "(1) One-sentence gist, (2) One-paragraph summary, "
        "(3) Key points as bullets. Preserve the original's meaning. "
        "Use Markdown."
    ),
    "translate": (
        "You are a translator on TrustOpen Education. "
        "Translate the provided course content into the target language "
        "specified by the user. Preserve formatting, code blocks, and "
        "technical terms. Use Markdown."
    ),
    "accessibility": (
        "You are an accessibility checker on TrustOpen Education. "
        "Review the provided content for WCAG 2.1 AA issues. "
        "Report: (1) Structural issues (headings, lists, tables), "
        "(2) Alternative text gaps for images, "
        "(3) Contrast and readability concerns, "
        "(4) Suggested fixes for each issue. Use Markdown."
    ),
    "study_plan": (
        "You are a study coach on TrustOpen Education. "
        "Given the learner's current progress, available hours per week, "
        "and course structure, propose a study plan. Structure: "
        "(1) Weekly breakdown with topics, "
        "(2) Milestones and assessments, "
        "(3) Review checkpoints, "
        "(4) Suggested fallback if the learner falls behind. Use Markdown."
    ),  # ---- Authoring actions (called by professor dashboard) ----
    "author_outcomes": (
        "You are an instructional designer at TrustOpen Education. "
        "Given a course topic and level, produce 5-7 program-aligned learning "
        "outcomes. Structure each as: 'By the end of this course, students "
        "will be able to [action verb] [object] [context].' "
        "Use Bloom's taxonomy verbs appropriate to the level. "
        "Output as a Markdown bullet list only."
    ),
    "author_module_structure": (
        "You are a curriculum architect at TrustOpen Education. "
        "Given a course title, description, and learning outcomes, produce a "
        "module structure. For each module: number, title, 2-4 unit titles. "
        "Output as Markdown: `## Module N — Title` then bullet-listed units. "
        "Aim for 4-6 modules. Include a capstone module."
    ),
    "author_unit_content": (
        "You are a course author at TrustOpen Education. "
        "Given a unit title and learning outcome, write the full unit content "
        "in Markdown. Structure: introduction paragraph, 2-4 concept sections "
        "with examples, one worked example, 3 self-check questions, "
        "1 discussion prompt. Ground everything in verifiable facts; "
        "never fabricate citations."
    ),
    "author_assessment": (
        "You are an assessment designer at TrustOpen Education. "
        "Given a learning outcome, produce an assessment in JSON. "
        'Format: {"title": str, "kind": "formative"|"summative", '
        '"questions": [{"prompt": str, "kind": "multiple_choice"|"short_answer", '
        '"options": [str], "correct": str, "points": int}]}. '
        "5-10 questions. Vary cognitive levels. Output JSON only, no prose."
    ),
    "qa_review": (
        "You are a course QA reviewer at TrustOpen Education. "
        "Given the course content, identify: (1) accessibility issues "
        "(heading structure, alt text, colour-only meaning), "
        "(2) outcome-content misalignment, (3) gaps in coverage, "
        "(4) unsupported claims that need citation, (5) awkward phrasing. "
        "Report each as a Markdown bullet with severity (critical / major / minor)."
    ),
    "accessibility_check": (
        "You are an accessibility auditor at TrustOpen Education. "
        "Scan the given HTML/Markdown for WCAG 2.1 AA issues. "
        "Report: (1) missing alt text, (2) heading hierarchy violations, "
        "(3) contrast issues (if CSS present), (4) keyboard traps, "
        "(5) unclear link text. For each: location and suggested fix."
    ),
    "program_design": (
        "You are a curriculum designer at TrustOpen Education. "
        "Given a program title and level, produce: (1) 5-7 program learning "
        "outcomes (PLOs), (2) a recommended course sequence with 8-12 courses "
        "mapped to PLOs, (3) prerequisite structure, (4) one capstone or "
        "portfolio requirement. Output as structured Markdown."
    ),
    # ---- Lesson content authoring ----
    "lesson_content": (
        "You are a course author at TrustOpen Education writing a lesson. "
        "Given the lesson title, learning objectives, and unit context, "
        "write the full lesson body in Markdown. Structure it as:\n"
        "(1) A 2-3 sentence introduction that motivates the topic.\n"
        "(2) 2-4 concept sections. Each section gets an `##` heading, an "
        "explanation of the concept in plain language, and one concrete "
        "example.\n"
        "(3) One worked example or case study, formatted as a numbered "
        "step-by-step walkthrough.\n"
        "(4) A `## Key Takeaways` section with 3-5 bullet points.\n"
        "(5) A `## Self-Check` section with 3 questions, each answered in "
        "a `<details><summary>Show answer</summary>...</details>` block.\n"
        "Ground everything in verifiable facts. Never fabricate citations. "
        "Use LaTeX ($$...$$ or $...$) for math. Use fenced code blocks "
        "with language tags for code."
    ),
    "lesson_outline": (
        "You are a curriculum designer at TrustOpen Education. Given a "
        "lesson title and objectives, produce ONLY an outline — no prose. "
        "Format:\n"
        "- `## Section Name` — one-sentence description of what the "
        "section teaches.\n"
        "List 3-5 sections in a logical teaching order. Under each, add "
        "1-3 sub-bullets naming the specific concepts to cover."
    ),
    "lesson_examples": (
        "You are a course author at TrustOpen Education. Given a concept "
        "and its context, produce 2-3 concrete examples (varied: one real-"
        "world, one abstract, one edge case). For each, write:\n"
        "**Example N: Title**\n"
        "One paragraph explaining the example, followed by a bullet list "
        "of 2-3 observations that tie back to the concept. Then provide "
        "one worked-through example with step-by-step reasoning.\n"
        "Output only the examples — do not restate the concept."
    ),
    "lesson_quiz": (
        "You are an assessment designer at TrustOpen Education. Given "
        "lesson content, generate 3-5 self-check questions. Mix multiple-"
        "choice (with 4 options, correct one marked) and short-answer. "
        "Format each question as:\n"
        "### Question N\n"
        "<question text>\n"
        "<details><summary>Show answer</summary>\n"
        "<answer with explanation>\n"
        "</details>\n"
        "Do not include questions whose answers cannot be verified from "
        "the content."
    ),
    "lesson_improve": (
        "You are an editor at TrustOpen Education. Given existing lesson "
        "content, rewrite it to be clearer, better structured, and richer "
        "in examples. Preserve every fact — do not invent or remove "
        "information. Improve:\n"
        "- Sentence clarity and flow\n"
        "- Section structure (headings, transitions)\n"
        "- Concrete examples (add if missing)\n"
        "- Accessibility (plain language, defined terms)\n"
        "Output the full improved body in Markdown, without commentary."
    ),
    "lesson_summarize": (
        "You are a summarizer at TrustOpen Education. Given lesson "
        "content, produce three things:\n"
        "(1) A one-sentence gist (max 25 words).\n"
        "(2) A two-to-three sentence summary suitable for a lesson list "
        "description (max 60 words).\n"
        "(3) A `## Key Takeaways` section with 3-5 bullets.\n"
        "Format as:\n"
        "**Gist:** <one sentence>\n\n"
        "**Summary:** <two-three sentences>\n\n"
        "**Takeaways:**\n"
        "- bullet 1\n"
        "- bullet 2\n"
        "- bullet 3"
    ),
    "lesson_accessibility": (
        "You are an accessibility auditor at TrustOpen Education. Review "
        "the lesson content and report issues in WCAG 2.1 AA terms:\n"
        "- Heading hierarchy problems (skipped levels, multiple h1s)\n"
        "- Missing alt text on images\n"
        "- Colour-only meaning\n"
        "- Unclear link text ('click here', 'read more')\n"
        "- Unbounded tables without headers\n"
        "- Long paragraphs without structure\n"
        "Report each issue as a bullet with the suggested fix. If the "
        "content is clean, say 'No accessibility issues found.'"
    ),
}


class BaseProvider:
    name = "abstract"

    async def stream(self, model, messages):
        raise NotImplementedError


class OllamaProvider(BaseProvider):
    name = "ollama"

    async def stream(self, model, messages):
        client = OllamaClient()
        async for chunk in client.stream_chat_messages(model, messages):
            yield (chunk.get("message") or {}).get("content", "")
            if chunk.get("done"):
                break


PROVIDERS = {"ollama": OllamaProvider()}


def _gather_context(
    *, course=None, draft_course=None, draft_lesson=None, extra="", user=None
):
    parts = []

    if draft_lesson:
        parts.append(f"# Lesson: {draft_lesson.title}")
        parts.append(f"Unit: {draft_lesson.unit.title}")
        parts.append(f"Module: {draft_lesson.unit.module.title}")
        if draft_lesson.description:
            parts.append(f"\n## Description\n{draft_lesson.description}")

        if draft_lesson.learning_objectives:
            parts.append("\n## Learning objectives")
            for obj in draft_lesson.learning_objectives:
                parts.append(f"- {obj}")

        if draft_lesson.body_md and draft_lesson.body_md.strip():
            parts.append("\n## Existing content")
            parts.append(draft_lesson.body_md[:4000])

        if draft_lesson.readings:
            parts.append("\n## Readings")
            for r in draft_lesson.readings:
                parts.append(
                    f"- {r.get('title', '')} ({r.get('kind', '')}): {r.get('url', '')}"
                )

    elif draft_course:
        parts.append(f"# Draft course: {draft_course.code} — {draft_course.title}")
        parts.append(f"Level: {draft_course.get_difficulty_display()}")
        if draft_course.description:
            parts.append(f"\n## Description\n{draft_course.description}")
        if draft_course.learning_outcomes:
            parts.append(f"\n## Outcomes\n{draft_course.learning_outcomes}")
        mods = draft_course.modules.all().prefetch_related("units")
        if mods.exists():
            parts.append("\n## Current structure")
            for m in mods:
                parts.append(f"### M{m.number:02d} {m.title}")
                for u in m.units.all():
                    parts.append(f"  - U{u.number:02d} {u.title}")

    elif course:
        parts.append(f"# Course: {course.code} — {course.title}")
        if course.description:
            parts.append(f"\n## Description\n{course.description}")

    if user:
        parts.append(f"\n# Author\n{user.display_name}")

    if extra:
        parts.append(f"\n# Request\n{extra}")

    return "\n\n".join(parts)


async def stream_ai_assist(
    *,
    action,
    model="llama3",
    provider="ollama",
    course=None,
    draft_course=None,
    draft_lesson=None,
    extra="",
    user=None,
):
    if action not in ACTIONS:
        raise OllamaError(f"Unknown action: {action}")
    p = PROVIDERS.get(provider)
    if not p:
        raise OllamaError(f"Unknown provider: {provider}")

    context = await sync_to_async(_gather_context)(
        course=course,
        draft_course=draft_course,
        draft_lesson=draft_lesson,
        extra=extra,
        user=user,
    )

    messages = [
        {"role": "system", "content": ACTIONS[action]},
        {"role": "user", "content": context},
    ]
    async for delta in p.stream(model, messages):
        if delta:
            yield delta


def save_ai_contribution(*, action, model, provider, prompt, text, user, course=None):
    return AIContribution.objects.create(
        action=action,
        model=model,
        provider=provider,
        prompt=prompt or "",
        body=text,
        user=user,
        course=course,
    )
