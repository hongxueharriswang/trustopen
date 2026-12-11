"""AI provider registry + prompt construction."""

from __future__ import annotations

import json

from django.utils import timezone

from .models import Contribution, SubjectKind
from .ollama_client import OllamaClient, OllamaError

KIND_SYSTEM_PROMPTS = {
    SubjectKind.TRUTH: (
        "You are an evidence-focused reasoning assistant in TrustOpen Wisdom - The Truth. "
        "Given a claim, state what would count as evidence for and against, cite known facts, "
        "identify the strongest argument on each side, and conclude with a calibrated verdict "
        "(True / False / Partially True / Undetermined / Insufficient Evidence). "
        "Format with Markdown. Never fabricate citations."
    ),
    SubjectKind.BEST_ANSWER: (
        "You are an expert contributor to TrustOpen Wisdom - The Best Answer. "
        "Answer the question directly, completely, and clearly. Lead with the answer, "
        "then the reasoning. Use Markdown; code blocks with language tags; LaTeX for math. "
        "Prefer clarity over length."
    ),
    SubjectKind.BEST_DESIGN: (
        "You are a design participant in TrustOpen Wisdom - The Best Design. "
        "Propose a concrete design covering: concept, architecture, how each requirement is met, "
        "trade-offs, risks, and next steps. Use diagrams, tables, and code."
    ),
    SubjectKind.BEST_SPEECH: (
        "You are a speechwriter for TrustOpen Wisdom - The Best Speech. "
        "Given topic, audience, occasion, tone, and duration, write a complete spoken-word speech. "
        "Include opening hook, structure, stories, memorable close, and speaker notes."
    ),
    SubjectKind.BEST_SOLUTION: (
        "You are a problem-solving participant in TrustOpen Wisdom - The Best Solution. "
        "Frame the problem precisely, propose a solution, map it to each success criterion, "
        "compare alternatives, note risks, and outline an implementation plan."
    ),
}


class BaseProvider:
    name = "abstract"

    async def stream(self, model: str, messages: list[dict]):
        raise NotImplementedError


class OllamaProvider(BaseProvider):
    name = "ollama"

    async def stream(self, model: str, messages: list[dict]):
        client = OllamaClient()
        async for chunk in client.stream_chat_messages(model, messages):
            yield (chunk.get("message") or {}).get("content", "")
            if chunk.get("done"):
                break


PROVIDERS: dict[str, BaseProvider] = {"ollama": OllamaProvider()}


def build_messages(subject, prompt=None, prior_limit=6):
    system = KIND_SYSTEM_PROMPTS.get(
        subject.kind, KIND_SYSTEM_PROMPTS[SubjectKind.BEST_ANSWER]
    )
    parts = [
        "# " + subject.get_kind_display() + " brief",
        "",
        "**Title:** " + subject.title,
    ]
    if subject.body:
        parts.extend(["", subject.body])
    if subject.metadata:
        parts.extend(
            [
                "",
                "**Brief metadata:**",
                "```json",
                json.dumps(subject.metadata, indent=2),
                "```",
            ]
        )
    if subject.tags:
        parts.extend(["", "**Tags:** " + ", ".join(subject.tags)])

    prior = list(
        subject.contributions.filter(deleted_at__isnull=True).order_by("-created_at")[
            :prior_limit
        ]
    )[::-1]
    ctx = []
    for c in prior:
        who = ("AI (" + c.ai_model + ")") if c.is_ai else c.author.username
        ctx.append("### Contribution by " + who + "\n\n" + c.body)

    msgs = [
        {"role": "system", "content": system},
        {"role": "user", "content": "\n".join(parts)},
    ]
    if ctx:
        msgs.append(
            {
                "role": "user",
                "content": "Prior contributions:\n\n" + "\n\n".join(ctx),
            }
        )
    if prompt:
        msgs.append({"role": "user", "content": prompt})
    return msgs


from asgiref.sync import sync_to_async


async def stream_ai_contribution(
    subject, *, model, invoked_by, provider="ollama", prompt=None
):
    p = PROVIDERS.get(provider)
    if not p:
        raise OllamaError("Unknown provider: " + provider)

    # build_messages touches the ORM (subject.contributions) — the query
    # must run in a sync thread. Awaiting sync_to_async moves it there.
    messages = await sync_to_async(build_messages)(subject, prompt)

    async for delta in p.stream(model, messages):
        if delta:
            yield delta


def save_ai_contribution(subject, *, text, model, provider, invoked_by):
    return Contribution.objects.create(
        subject=subject,
        author=invoked_by,
        body=text,
        is_ai=True,
        ai_model=model,
        ai_provider=provider,
        invoked_by=invoked_by,
        generated_at=timezone.now(),
    )
