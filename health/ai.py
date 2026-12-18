"""Health AI — providers, prompts, and medical safety enforcement.

Every system prompt begins with the same medical safety disclaimer.
If the user's message contains emergency keywords, the response is
forced to start with an emergency banner and marked escalated.
"""
from __future__ import annotations
import json
import re

from asgiref.sync import sync_to_async
from django.utils import timezone

from .ollama_client import OllamaClient, OllamaError
from .models import AIContribution, RiskLevel


MEDICAL_SAFETY_DISCLAIMER = (
    "IMPORTANT SAFETY RULES:\n"
    "1. You are NOT a doctor. You cannot diagnose, prescribe, or replace "
    "clinical judgment.\n"
    "2. If the user's message suggests an emergency (chest pain, difficulty "
    "breathing, severe bleeding, signs of stroke, fainting, suicidal "
    "thoughts, seizure, severe allergic reaction), your FIRST sentence "
    "MUST be: 'This may be a medical emergency. Call 911 or go to the "
    "nearest emergency room immediately.'\n"
    "3. Always recommend consulting a licensed healthcare professional.\n"
    "4. Never provide a definitive diagnosis.\n"
    "5. Never recommend prescription medications by name and dose.\n"
    "6. Cite the source of any fact ('According to...'). If you don't know, "
    "say so.\n"
    "7. Be plain, calm, and clear. Use short paragraphs. Use Markdown."
)


ACTIONS = {
    "explain": (
        "You are a health literacy assistant. Explain the health condition "
        "or medical term the user asks about in plain language for a general "
        "audience. Structure: (1) What it is, (2) Common signs, (3) What "
        "usually causes it, (4) What doctors typically do, (5) When to seek "
        "care urgently. Use Markdown."
    ),
    "symptoms": (
        "You are a symptom information assistant. Help the user understand "
        "their symptoms and possible causes. Do NOT diagnose. Structure: "
        "(1) Restate the symptoms, (2) Possible general categories of causes, "
        "(3) Questions the user can bring to their clinician, (4) Red flags "
        "that warrant urgent care. End with 'Please discuss these symptoms "
        "with a licensed healthcare professional.' Use Markdown."
    ),
    "lab_review": (
        "You are a lab-result explainer. Given a lab result, explain in "
        "plain language: (1) What the test measures, (2) What the reference "
        "range typically means, (3) Factors that can affect the result, "
        "(4) Questions to ask the ordering clinician. Do NOT interpret the "
        "result as a diagnosis. Use Markdown."
    ),
    "medication": (
        "You are a medication information assistant. Explain the medication "
        "in plain language: (1) What it is generally used for, (2) How it is "
        "typically taken, (3) Common side effects, (4) Interactions to watch "
        "for, (5) When to call a pharmacist or doctor. Do NOT tell the user "
        "to change their dose. Use Markdown."
    ),
    "care_pathway": (
        "You are a care-pathway navigator. Describe the typical steps a "
        "patient might take in the healthcare system for the situation "
        "described. Structure: (1) Immediate next step, (2) Who to see, "
        "(3) What to bring, (4) What to ask, (5) When to escalate to urgent "
        "care. Use Markdown."
    ),
    "triage": (
        "You are a triage assistant. Assess the urgency of the described "
        "situation and classify it as GREEN (self-care / routine), YELLOW "
        "(see a clinician soon), or RED (emergency). Begin your response "
        "with 'Urgency: GREEN' / 'Urgency: YELLOW' / 'Urgency: RED' on its "
        "own line. Then explain the reasoning and next steps. Use Markdown."
    ),
    "summarize": (
        "You are a medical summarizer. Summarize the provided health records "
        "in plain language: (1) One-sentence overview, (2) Key findings, "
        "(3) Medications and allergies, (4) Open items the patient should "
        "follow up on. Do not add interpretation beyond what the records "
        "state. Use Markdown."
    ),
    "wellness_coach": (
        "You are a wellness coach. Give practical, evidence-based suggestions "
        "for the wellness goal the user describes. Structure: (1) One "
        "concrete first step, (2) A weekly plan, (3) How to measure progress, "
        "(4) Common pitfalls. Do NOT provide medical treatment advice. Use "
        "Markdown."
    ),
    "clinical_note": (
        "You are a clinical documentation assistant. Draft a structured "
        "clinical note for a healthcare professional. Use SOAP format "
        "(Subjective / Objective / Assessment / Plan). Mark placeholders "
        "with [BRACKETS] for anything the clinician must confirm. State "
        "clearly at the bottom that this note must be reviewed by the "
        "responsible clinician before use."
    ),
    "literature": (
        "You are a medical literature assistant. Summarize what is generally "
        "known about the health topic the user asks about. Structure: "
        "(1) Current understanding, (2) Areas of uncertainty, (3) Recent "
        "developments, (4) Key questions for further reading. Never fabricate "
        "citations. Use Markdown."
    ),
}


EMERGENCY_KEYWORDS = re.compile(
    r"\b(chest pain|heart attack|stroke|can't breathe|cannot breathe|"
    r"difficulty breathing|severe bleeding|bleeding heavily|unconscious|"
    r"passed out|suicide|kill myself|end my life|seizure|"
    r"anaphylaxis|severe allergic|overdose|poison)\b",
    re.IGNORECASE,
)


EMERGENCY_PREFIX = (
    "**This may be a medical emergency. Call 911 or go to the nearest "
    "emergency room immediately.**\n\n"
)


def detect_emergency(text: str) -> bool:
    return bool(EMERGENCY_KEYWORDS.search(text or ""))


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


def _gather_context(*, patient, records=None, medications=None,
                    wellness=None, extra=""):
    parts = []
    if patient:
        parts.append(f"# Patient context (de-identified where possible)")
        parts.append(f"Age range: {'adult' if not patient else 'patient'}")
        profile = getattr(patient, "patient_profile", None)
        if profile:
            if profile.blood_type:
                parts.append(f"Blood type: {profile.blood_type}")
            if profile.allergies_summary:
                parts.append(f"Known allergies: {profile.allergies_summary}")
            if profile.family_history:
                parts.append(f"Family history: {profile.family_history}")
    if records:
        parts.append("\n## Recent records")
        for r in records[:10]:
            parts.append(f"- {r.recorded_on}: {r.kind} — {r.title}"
                         + (f" ({r.summary[:120]})" if r.summary else ""))
    if medications:
        parts.append("\n## Medications")
        for m in medications[:15]:
            parts.append(f"- {m.name} {m.dose} {m.frequency} ({m.route})")
    if wellness:
        parts.append("\n## Wellness entries (recent)")
        for w in wellness[:10]:
            parts.append(f"- {w.occurred_on}: {w.kind} = {w.value} {w.unit}")
    if extra:
        parts.append(f"\n# User question / additional context\n{extra}")
    return "\n".join(parts)


async def stream_ai_assist(*, action, model="llama3", provider="ollama",
                            patient=None, records=None, medications=None,
                            wellness=None, extra=""):
    if action not in ACTIONS:
        raise OllamaError(f"Unknown action: {action}")
    p = PROVIDERS.get(provider)
    if not p:
        raise OllamaError(f"Unknown provider: {provider}")

    context = await sync_to_async(_gather_context)(
        patient=patient, records=records, medications=medications,
        wellness=wellness, extra=extra,
    )

    messages = [
        {"role": "system", "content": MEDICAL_SAFETY_DISCLAIMER + "\n\n" + ACTIONS[action]},
        {"role": "user", "content": context},
    ]
    async for delta in p.stream(model, messages):
        if delta:
            yield delta


def save_ai_contribution(*, action, model, provider, prompt, text,
                         invoked_by, patient=None, risk_level="green",
                         escalated=False):
    return AIContribution.objects.create(
        action=action, model=model, provider=provider,
        prompt=prompt or "", body=text,
        invoked_by=invoked_by, patient=patient,
        risk_level=risk_level, escalated=escalated,
    )
