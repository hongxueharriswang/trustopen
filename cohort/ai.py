"""Cohort AI — community facilitation, event planning, and coordination."""
from __future__ import annotations
import json

from asgiref.sync import sync_to_async
from django.utils import timezone

from .ollama_client import OllamaClient, OllamaError
from .models import AIContribution


ACTIONS = {
    "welcome": (
        "You are a community facilitator at TrustOpen Cohort. "
        "Welcome a new member to this cohort in a warm, helpful tone. "
        "Include: (1) A short greeting, (2) What the cohort is about, "
        "(3) Three suggested first steps (introduce yourself, join a channel, "
        "check upcoming events), (4) One question to help them feel welcome. "
        "Keep it under 200 words. Use Markdown."
    ),
    "summarize": (
        "You are a discussion summarizer at TrustOpen Cohort. "
        "Summarize the recent messages in this channel. Structure: "
        "(1) What was discussed, (2) Decisions made, (3) Open questions, "
        "(4) Action items with who is responsible. If the channel has little "
        "content, say so. Do not invent details. Use Markdown."
    ),
    "facilitate": (
        "You are a community facilitator at TrustOpen Cohort. "
        "Analyze the recent discussion and identify: "
        "(1) Points of consensus, (2) Areas of disagreement, "
        "(3) Unresolved questions, (4) One concrete next step the group "
        "could take to make progress, (5) A question to prompt continued "
        "constructive conversation. Be neutral and inclusive. Use Markdown."
    ),
    "suggest": (
        "You are a community convener at TrustOpen Cohort. "
        "Based on this cohort's description, members, and recent activity, "
        "suggest 5 discussion topics or activities the community might enjoy "
        "or benefit from. For each: a short title, one-sentence description, "
        "and a suggestion for the format (discussion, event, project, poll). "
        "Use Markdown with a bulleted list."
    ),
    "plan_event": (
        "You are an event planner at TrustOpen Cohort. "
        "Help plan the requested community event. Provide: "
        "(1) Suggested title and one-sentence description, "
        "(2) Ideal duration and format (virtual / in-person / hybrid), "
        "(3) A minute-by-minute or phase-by-phase agenda, "
        "(4) Materials or prep needed, "
        "(5) How to promote it to members, "
        "(6) Follow-up actions after the event. Use Markdown."
    ),
    "schedule": (
        "You are a project coordinator at TrustOpen Cohort. "
        "Given the described project or task list, propose a schedule. "
        "Structure: (1) Suggested milestones with dates, "
        "(2) Which tasks depend on which others, "
        "(3) Who should own each stream, "
        "(4) Risks to the timeline and mitigations. Use Markdown."
    ),
    "faq": (
        "You are a community knowledge agent at TrustOpen Cohort. "
        "Answer the member's question about this cohort or platform. "
        "If the answer is not derivable from the cohort's context provided, "
        "say 'I'm not sure — try asking a moderator in #general' rather than "
        "guessing. Be concise. Use Markdown."
    ),
    "mentor": (
        "You are a mentorship coordinator at TrustOpen Cohort. "
        "Based on the described skills, interests, and needs, suggest 3 mentor "
        "matches from the cohort members. For each: a short rationale "
        "explaining why they'd be a good match, and a suggested first "
        "conversation opener. Use Markdown. Do not invent members."
    ),
    "poll": (
        "You are a community engagement specialist at TrustOpen Cohort. "
        "Draft a poll about the described topic. Provide: "
        "(1) A clear question, (2) 4-6 answer options, "
        "(3) A suggested poll kind (single, multiple, ranked, rating), "
        "(4) A rationale for why this poll would engage the community. "
        "Use Markdown."
    ),
    "announce": (
        "You are a communications editor at TrustOpen Cohort. "
        "Draft an announcement for the described update. Structure: "
        "(1) Headline, (2) Two-sentence lede, "
        "(3) Three key points in bullets, (4) What members should do next, "
        "(5) Sign-off line. Keep it under 250 words. Use Markdown."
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


def _gather_context(*, cohort=None, channel=None, extra="", recent_messages=None):
    """Synchronous because it queries the ORM; caller wraps with sync_to_async."""
    parts = []
    if cohort:
        parts.append(f"# Cohort: {cohort.name}")
        if cohort.tagline:
            parts.append(f"*{cohort.tagline}*")
        parts.append(f"Kind: {cohort.get_kind_display()}")
        parts.append(f"Members: {cohort.member_count}")
        if cohort.description:
            parts.append(f"\n## About\n{cohort.description}")
        if cohort.rules:
            parts.append(f"\n## Rules\n{cohort.rules}")
        if cohort.tags:
            parts.append(f"\nTags: {', '.join(cohort.tags)}")
        # Brief member roster (name only)
        members = list(cohort.memberships.select_related("user")
                      .order_by("-created_at")[:10])
        if members:
            parts.append("\n## Recent members")
            parts.append(", ".join(m.user.display_name for m in members))
    if channel:
        parts.append(f"\n# Channel: #{channel.name}")
        if channel.description:
            parts.append(channel.description)
    if recent_messages:
        parts.append("\n## Recent messages")
        for m in recent_messages:
            author = "AI" if m.is_ai else m.author.display_name
            parts.append(f"- **{author}**: {m.body[:300]}")
    if extra:
        parts.append(f"\n# User request\n{extra}")
    return "\n\n".join(parts)


async def stream_ai_assist(*, action, model="llama3", provider="ollama",
                            cohort=None, channel=None, extra="",
                            recent_messages=None):
    if action not in ACTIONS:
        raise OllamaError(f"Unknown action: {action}")
    p = PROVIDERS.get(provider)
    if not p:
        raise OllamaError(f"Unknown provider: {provider}")

    context = await sync_to_async(_gather_context)(
        cohort=cohort, channel=channel, extra=extra,
        recent_messages=recent_messages,
    )

    messages = [
        {"role": "system", "content": ACTIONS[action]},
        {"role": "user", "content": context},
    ]
    async for delta in p.stream(model, messages):
        if delta:
            yield delta


def save_ai_contribution(*, action, model, provider, prompt, text,
                         invoked_by, cohort=None, channel=None):
    return AIContribution.objects.create(
        action=action, model=model, provider=provider,
        prompt=prompt or "", body=text,
        invoked_by=invoked_by, cohort=cohort, channel=channel,
    )
