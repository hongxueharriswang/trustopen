"""Keyword extraction and session classification."""
from __future__ import annotations
import re
from collections import Counter
from .ollama_client import OllamaClient

_STOPWORDS = {
    "the","a","an","and","or","but","if","then","else","for","of","to","in","on",
    "at","by","with","about","as","is","are","was","were","be","been","being",
    "this","that","these","those","it","its","from","i","you","he","she","we",
    "they","them","their","our","your","my","me","us","do","does","did","have",
    "has","had","will","would","should","could","can","may","might","must","not",
    "so","than","too","very","just","now","also","into","over","under","more",
    "most","some","any","all","each","other","such","no","yes","how","what",
    "why","when","where","which","who","whom","while","up","down","out","off",
}
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-]{2,}")

def _fallback_extract(text: str, limit: int = 8) -> list[str]:
    words = [w.lower() for w in _WORD_RE.findall(text or "")]
    counts = Counter(w for w in words if w not in _STOPWORDS and len(w) > 3)
    return [w for w, _ in counts.most_common(limit)]

async def extract_keywords(text: str, model: str | None = None, limit: int = 8) -> list[str]:
    if not text or not text.strip():
        return []
    client = OllamaClient()
    if not await client.healthy():
        return _fallback_extract(text, limit)
    prompt = ("Extract 3-8 short keywords from the following text. "
              "Return ONLY a comma-separated list.\n\n"
              f"TEXT:\n{text[:4000]}\n\nKEYWORDS:")
    try:
        result = await client.generate(model or "llama3", prompt, temperature=0.1)
        raw = (result.get("text") or "").strip()
        first_line = raw.splitlines()[0] if raw else ""
        kws = [k.strip().strip(".,;\"'") for k in first_line.split(",")]
        kws = [k for k in kws if 2 <= len(k) <= 40][:limit]
        return kws or _fallback_extract(text, limit)
    except Exception:
        return _fallback_extract(text, limit)

async def classify_session(text: str, model: str | None = None) -> str:
    cats = ["software-development","education","research","cybersecurity",
            "data-science","healthcare","business","general-discussion","other"]
    client = OllamaClient()
    if not await client.healthy():
        return "general-discussion"
    prompt = ("Classify into ONE of: " + ", ".join(cats) +
              "\nReply with ONLY the slug.\n\nCONVERSATION:\n"
              f"{text[:4000]}\n\nCATEGORY:")
    try:
        result = await client.generate(model or "llama3", prompt, temperature=0)
        ans = (result.get("text") or "").strip().lower().split()[0].strip(".,")
        return ans if ans in cats else "general-discussion"
    except Exception:
        return "general-discussion"

def fallback_summary(text: str, limit: int = 220) -> str:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if len(clean) <= limit: return clean
    return clean[: limit - 1].rsplit(" ", 1)[0] + "\u2026"
