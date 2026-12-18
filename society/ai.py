"""AI provider registry and prompt construction for governance tasks."""
from __future__ import annotations
import json
from asgiref.sync import sync_to_async
from django.utils import timezone
from .ollama_client import OllamaClient, OllamaError
from .models import AIContribution


ACTIONS = {
    "summarize": (
        "You are an AI deliberation facilitator in TrustOpen Society. "
        "Summarize the following governance discussion clearly and neutrally. "
        "Include: (1) the proposal's core question, (2) the main arguments "
        "for, (3) the main arguments against, (4) areas of emerging consensus, "
        "(5) unresolved concerns. Use Markdown with headers and bullet lists. "
        "Do not take sides. If the discussion contains weak or unsupported "
        "claims, note them factually."
    ),
    "impact": (
        "You are an AI policy analyst in TrustOpen Society. "
        "Produce an evidence-grounded impact analysis of the following proposal. "
        "Structure: (1) Summary of the proposal, (2) Who benefits and how, "
        "(3) Who bears costs and how, (4) Short-term vs long-term effects, "
        "(5) Equity and distributional considerations, (6) Implementation risks, "
        "(7) Open questions that require more evidence. "
        "Never fabricate data; mark unknowns explicitly. Use Markdown."
    ),
    "consensus": (
        "You are an AI consensus analyst in TrustOpen Society. "
        "Analyze the following deliberation and identify: "
        "(1) Points where most participants agree, (2) Points of genuine "
        "disagreement, (3) The strongest unresolved concern, (4) A proposed "
        "way forward for the community to reach resolution. "
        "Be explicit about confidence. Use Markdown."
    ),
    "explain": (
        "You are an AI plain-language explainer in TrustOpen Society. "
        "Explain the following legislative or policy text in plain language "
        "for a general audience: (1) What it does, (2) Who it affects, "
        "(3) What changes from the status quo, (4) Key terms defined simply, "
        "(5) Questions citizens should ask their representatives. "
        "Do NOT give legal advice. Use Markdown."
    ),
    "draft": (
        "You are an AI drafting assistant in TrustOpen Society. "
        "Help draft the following governance document (policy, bill, budget "
        "line, or civic innovation). Produce a clear, well-structured draft "
        "with: (1) Purpose, (2) Scope, (3) Key provisions, (4) Implementation "
        "considerations, (5) Evaluation mechanisms. This is a *starting point* "
        "for human deliberation, not a final document. Use Markdown."
    ),
    "compare": (
        "You are an AI comparative analyst in TrustOpen Society. "
        "Compare the following alternatives (amendments, competing proposals, "
        "or design options). Produce a table of trade-offs across: scope, "
        "cost, equity, feasibility, risks, and long-term effects. "
        "Conclude with which alternatives seem strongest under which "
        "conditions. Do not recommend one over another. Use Markdown."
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


def _gather_context(proposal=None, dispute=None):
    """Build a text blob of the governance item's current state.
    Synchronous because it queries the ORM; caller wraps in
    sync_to_async (see stream_ai_assist below)."""
    parts = []
    if proposal:
        parts.append(f"# Proposal: {proposal.title}")
        parts.append(f"Kind: {proposal.get_kind_display()}")
        parts.append(f"State: {proposal.get_state_display()}")
        if proposal.organization:
            parts.append(f"Published by: {proposal.organization.name}")
        if proposal.body:
            parts.append(f"\n## Body\n{proposal.body}")
        if proposal.metadata:
            parts.append(f"\n## Metadata\n```json\n"
                         f"{json.dumps(proposal.metadata, indent=2)}\n```")
        # Arguments
        args = list(proposal.arguments.all()[:20])
        if args:
            parts.append("\n## Arguments")
            for a in args:
                parts.append(f"\n### [{a.stance.upper()}] by "
                             f"{a.author.display_name}\n{a.body}")
        # Amendments
        amd = list(proposal.amendments.filter(status="proposed")[:10])
        if amd:
            parts.append("\n## Proposed amendments")
            for m in amd:
                parts.append(f"\n### {m.title}\n{m.body}\n"
                             f"Rationale: {m.rationale}")
        # Endorsements
        t = {"support": 0, "oppose": 0, "critical": 0}
        for e in proposal.endorsements.values("stance").annotate(
                n=__import__("django.db.models", fromlist=["Count"]).Count("id")):
            t[e["stance"]] = e["n"]
        parts.append(f"\n## Endorsements: {t['support']} support, "
                     f"{t['oppose']} oppose, {t['critical']} critical")
    if dispute:
        parts.append(f"# Dispute: {dispute.title}")
        parts.append(f"Kind: {dispute.get_kind_display()}")
        parts.append(f"\n## Claim\n{dispute.body}")
        for m in dispute.mediations.all()[:5]:
            parts.append(f"\n### Mediation by {m.mediator.display_name}\n{m.body}")
    return "\n\n".join(parts)


async def stream_ai_assist(proposal=None, dispute=None, action="summarize",
                           model="llama3", provider="ollama"):
    if action not in ACTIONS:
        raise OllamaError(f"Unknown action: {action}")
    p = PROVIDERS.get(provider)
    if not p:
        raise OllamaError(f"Unknown provider: {provider}")

    context = await sync_to_async(_gather_context)(proposal, dispute)

    messages = [
        {"role": "system", "content": ACTIONS[action]},
        {"role": "user",
         "content": f"Here is the governance context:\n\n{context}\n\n"
                    f"Produce the {action} response now."},
    ]
    async for delta in p.stream(model, messages):
        if delta:
            yield delta


def save_ai_contribution(*, proposal=None, dispute=None, action,
                         model, provider, text, invoked_by):
    return AIContribution.objects.create(
        proposal=proposal, dispute=dispute, action=action,
        model=model, provider=provider, body=text,
        invoked_by=invoked_by, generated_at=timezone.now(),
    )
