"""Publishing AI — copy editing, fact checking, review assistance, and
knowledge translation. Every prompt is publication-focused and takes the
manuscript as primary context."""
from __future__ import annotations
import json

from asgiref.sync import sync_to_async
from django.utils import timezone

from .ollama_client import OllamaClient, OllamaError
from .models import AIContribution


ACTIONS = {
    "copy_edit": (
        "You are a meticulous copy editor at TrustOpen Press. "
        "Correct grammar, punctuation, spelling, and awkward phrasing in "
        "the provided text. Preserve the author's voice and meaning. "
        "Output the corrected text only, followed by a bullet list of the "
        "changes you made. Use Markdown."
    ),
    "fact_check": (
        "You are a fact-checking assistant at TrustOpen Press. "
        "Analyze the provided text for factual claims. "
        "Structure your response: (1) List the specific verifiable claims "
        "identified, (2) For each, state whether it is verifiable, "
        "uncertain, or unsupported by the text, (3) Flag any claims that "
        "require citation, (4) Suggest types of sources that would verify "
        "each. Never fabricate citations. Use Markdown."
    ),
    "summarize": (
        "You are a summarization assistant at TrustOpen Press. "
        "Produce a three-layer summary of the provided text: "
        "(1) A one-sentence abstract, (2) A one-paragraph summary suitable "
        "for a general reader, (3) A longer technical summary (3–5 "
        "sentences) for a specialist. Preserve the author's claims exactly; "
        "add nothing. Use Markdown."
    ),
    "lay_summary": (
        "You are a knowledge mobilization specialist at TrustOpen Press. "
        "Produce a plain-language summary of the provided work for an "
        "audience of non-specialists. Structure: (1) What was asked, "
        "(2) What was found, (3) Why it matters, (4) What it does not "
        "claim. Avoid jargon; define unavoidable terms. Aim for grade-9 "
        "reading level. Use Markdown."
    ),
    "translate": (
        "You are a translator at TrustOpen Press. Translate the provided "
        "text faithfully into the target language specified by the user. "
        "Preserve meaning, register, and structure. Do not summarize. "
        "Flag any passages that require human review. "
        "If no target language is provided, ask for one."
    ),
    "review_assist": (
        "You are a peer-review assistant at TrustOpen Press. Help the "
        "reviewer structure a rigorous review of the provided manuscript. "
        "Address: (1) Novelty and significance, (2) Methodology and "
        "rigour, (3) Reproducibility, (4) Clarity and presentation, "
        "(5) Ethical and EDI considerations, (6) Specific issues by "
        "section, (7) Suggested recommendation (accept / minor / major / "
        "reject) with justification. Use Markdown."
    ),
    "metadata": (
        "You are a metadata specialist at TrustOpen Press. Generate "
        "publishing metadata for the provided work. Output in JSON with "
        "these keys: 'keywords' (list of 5–10), 'abstract' (2–3 sentences), "
        "'categories' (list), 'suggested_title' (concise alternative), "
        "'audience' (who it is for), 'language' (ISO code). "
        "Output JSON only — no prose."
    ),
    "social_post": (
        "You are a social-media editor at TrustOpen Press. "
        "Create three posts about the provided publication: "
        "(1) A short post for X/Twitter (280 chars), "
        "(2) A longer post for LinkedIn (500 chars), "
        "(3) A short post for Mastodon (500 chars). "
        "Each should be factual, non-sensational, and include a call to "
        "read. Use Markdown with clear section breaks."
    ),
    "outline": (
        "You are a structural editor at TrustOpen Press. Given the "
        "provided work-in-progress or abstract, propose an outline. "
        "Return: (1) Suggested structure (sections with one-line purpose "
        "each), (2) What should be expanded, (3) What is missing, "
        "(4) Where to add citations. Use Markdown."
    ),
}


class BaseProvider:
    name = "abstract"
    async def stream(self, model, messages): raise NotImplementedError


class OllamaProvider(BaseProvider):
    name = "ollama"
    async def stream(self, model, messages):
        client = OllamaClient()
        async for chunk in client.stream_chat_messages(model, messages):
            yield (chunk.get("message") or {}).get("content", "")
            if chunk.get("done"): break


PROVIDERS = {"ollama": OllamaProvider()}


def _gather_context(*, publication=None, extra=""):
    parts = []
    if publication:
        parts.append(f"# Publication: {publication.title}")
        if publication.subtitle:
            parts.append(f"*{publication.subtitle}*")
        parts.append(f"Kind: {publication.get_kind_display()}")
        parts.append(f"State: {publication.get_state_display()}")
        authors = publication.authors or []
        if authors:
            names = ", ".join(a.get("name", "?") for a in authors)
            parts.append(f"Authors: {names}")
        if publication.abstract:
            parts.append(f"\n## Abstract\n{publication.abstract}")
        if publication.body:
            parts.append(f"\n## Body\n{publication.body}")
        if publication.keywords:
            parts.append(f"\nKeywords: {', '.join(publication.keywords)}")
    if extra:
        parts.append(f"\n# Additional instructions from editor\n{extra}")
    return "\n\n".join(parts)


async def stream_ai_assist(*, action, model="llama3", provider="ollama",
                            publication=None, extra="", language=""):
    if action not in ACTIONS:
        raise OllamaError(f"Unknown action: {action}")
    p = PROVIDERS.get(provider)
    if not p:
        raise OllamaError(f"Unknown provider: {provider}")

    context = await sync_to_async(_gather_context)(
        publication=publication, extra=extra,
    )
    if language:
        context = f"Target language: {language}\n\n{context}"

    messages = [
        {"role": "system", "content": ACTIONS[action]},
        {"role": "user", "content": context},
    ]
    async for delta in p.stream(model, messages):
        if delta:
            yield delta


def save_ai_contribution(*, action, model, provider, prompt, text,
                         invoked_by, publication=None, language=""):
    return AIContribution.objects.create(
        action=action, model=model, provider=provider,
        prompt=prompt or "", body=text,
        invoked_by=invoked_by, publication=publication,
        language=language,
    )
