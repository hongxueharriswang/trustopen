# Research-specialized AI actions and prompt construction.
from __future__ import annotations
import json

from asgiref.sync import sync_to_async
from django.utils import timezone

from .ollama_client import OllamaClient, OllamaError
from .models import (
    Proposal, Publication, LiteratureItem, Project, ResearchOpportunity,
    Dataset, AIContribution,
)


ACTIONS = {
    "literature_review": (
        "You are an expert research synthesis assistant in TrustOpen Research. "
        "Produce a structured literature review on the given topic. "
        "Include: (1) scope and key questions, (2) what is well-established, "
        "(3) areas of active debate, (4) methodological approaches used, "
        "(5) gaps and contradictions, (6) suggested next steps. "
        "Cite sources by [n] when the context provides them. Never fabricate "
        "citations — if you don't know, say so. Use Markdown."
    ),
    "methods": (
        "You are a research methods advisor in TrustOpen Research. "
        "Given a research question or proposal, suggest rigorous methodological "
        "approaches. Structure: (1) Recommended design, (2) Sampling / data "
        "collection, (3) Analysis plan, (4) Validity and threats, "
        "(5) Alternative designs, (6) Reproducibility considerations. "
        "Use Markdown with headers and bullet lists."
    ),
    "grant_draft": (
        "You are a grant-writing assistant in TrustOpen Research. "
        "Draft the requested section of a grant proposal. Sections follow "
        "standard agency conventions (summary, background, objectives, "
        "methodology, EDI, knowledge mobilization, risk). Be specific, "
        "evidence-based, and concrete. Mark [PLACEHOLDER] for facts only "
        "the applicant knows. Use Markdown."
    ),
    "integrity_check": (
        "You are a research integrity auditor in TrustOpen Research. "
        "Analyze the provided work for: (1) statistical consistency and "
        "appropriate tests, (2) missing or unsupported citations, "
        "(3) data transparency issues, (4) protocol compliance, "
        "(5) reproducibility concerns, (6) ethical considerations. "
        "Report findings by severity (critical / major / minor). "
        "Use Markdown."
    ),
    "review_assist": (
        "You are a peer-review assistant in TrustOpen Research. "
        "Help structure a rigorous review. Address: (1) Novelty and significance, "
        "(2) Methodological rigour, (3) Reproducibility, (4) Clarity and "
        "presentation, (5) Ethical and EDI considerations, (6) Specific issues "
        "by section. Provide a calibrated recommendation "
        "(accept / minor / major / reject) with justification. Use Markdown."
    ),
    "summarize": (
        "You are a research summarizer in TrustOpen Research. "
        "Summarize the provided work in three layers: (1) a one-sentence "
        "abstract, (2) a one-paragraph lay summary, (3) a technical summary "
        "of 3-5 sentences. Preserve the original's claims exactly; do not "
        "add interpretation. Use Markdown."
    ),
    "compare": (
        "You are a comparative research analyst in TrustOpen Research. "
        "Compare the provided items (methods, proposals, or publications). "
        "Produce a table of trade-offs across: approach, strengths, "
        "limitations, cost, time, reproducibility. Conclude with which is "
        "strongest under which conditions. Do not advocate. Use Markdown."
    ),
    "translate": (
        "You are a knowledge translation specialist in TrustOpen Research. "
        "Translate the provided research into plain language for a general "
        "audience: (1) What was studied, (2) What was found, (3) Why it "
        "matters, (4) What it does NOT tell us. Avoid jargon; define any "
        "unavoidable technical term. Use Markdown."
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


def _gather_context(*, proposal=None, publication=None, literature=None,
                    project=None, opportunity=None, dataset=None,
                    extra_prompt=""):
    parts = []
    if proposal:
        parts.append(f"# Proposal: {proposal.title}")
        parts.append(f"State: {proposal.get_state_display()}")
        if proposal.abstract: parts.append(f"\n## Abstract\n{proposal.abstract}")
        if proposal.body:     parts.append(f"\n## Body\n{proposal.body}")
        if proposal.budget:
            parts.append(f"\n## Budget\n```json\n{json.dumps(proposal.budget, indent=2)}\n```")
        if proposal.work_packages:
            parts.append(f"\n## Work packages\n```json\n{json.dumps(proposal.work_packages, indent=2)}\n```")
        if proposal.edi_plan: parts.append(f"\n## EDI plan\n{proposal.edi_plan}")
        if proposal.km_plan:  parts.append(f"\n## KM plan\n{proposal.km_plan}")
    if publication:
        parts.append(f"# Publication: {publication.title}")
        if publication.abstract: parts.append(f"\n## Abstract\n{publication.abstract}")
        if publication.full_text: parts.append(f"\n## Full text\n{publication.full_text}")
    if literature:
        parts.append(f"# Literature item: {literature.title}")
        if literature.abstract: parts.append(f"\n## Abstract\n{literature.abstract}")
        if literature.text_extracted: parts.append(f"\n## Extracted\n{literature.text_extracted}")
    if project:
        parts.append(f"# Project: {project.title}")
        if project.abstract: parts.append(f"\n## Abstract\n{project.abstract}")
        parts.append(f"\nState: {project.get_state_display()}")
    if opportunity:
        parts.append(f"# Opportunity: {opportunity.title}")
        if opportunity.body: parts.append(f"\n{opportunity.body}")
    if dataset:
        parts.append(f"# Dataset: {dataset.title}")
        if dataset.description: parts.append(f"\n{dataset.description}")
        if dataset.metadata:
            parts.append(f"\n## Metadata\n```json\n{json.dumps(dataset.metadata, indent=2)}\n```")
    if extra_prompt:
        parts.append(f"\n# Additional input from the researcher\n{extra_prompt}")
    return "\n\n".join(parts)


async def stream_ai_assist(*, action, model="llama3", provider="ollama",
                            proposal=None, publication=None, literature=None,
                            project=None, opportunity=None, dataset=None,
                            extra_prompt=""):
    if action not in ACTIONS:
        raise OllamaError(f"Unknown action: {action}")
    p = PROVIDERS.get(provider)
    if not p:
        raise OllamaError(f"Unknown provider: {provider}")

    context = await sync_to_async(_gather_context)(
        proposal=proposal, publication=publication, literature=literature,
        project=project, opportunity=opportunity, dataset=dataset,
        extra_prompt=extra_prompt,
    )

    messages = [
        {"role": "system", "content": ACTIONS[action]},
        {"role": "user",
         "content": f"Research context:\n\n{context}\n\nProduce the "
                    f"{action.replace('_', ' ')} response now."},
    ]
    async for delta in p.stream(model, messages):
        if delta:
            yield delta


def save_ai_contribution(*, action, model, provider, text, invoked_by,
                          target_type="", target_id=None):
    return AIContribution.objects.create(
        action=action, model=model, provider=provider, body=text,
        invoked_by=invoked_by, generated_at=timezone.now(),
        target_type=target_type, target_id=target_id,
    )
