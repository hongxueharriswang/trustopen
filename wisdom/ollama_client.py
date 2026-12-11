"""Standalone Ollama REST client — no dependency on trustopen-chat."""
from __future__ import annotations
import json, time
from typing import AsyncIterator
import httpx
from django.conf import settings

class OllamaError(RuntimeError): pass

class OllamaClient:
    def __init__(self, base_url=None, timeout=None):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.timeout = timeout or settings.OLLAMA_REQUEST_TIMEOUT

    async def healthy(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                r = await c.get(f"{self.base_url}/api/tags")
                return r.status_code == 200
        except Exception: return False

    async def list_model_names(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.get(f"{self.base_url}/api/tags")
                r.raise_for_status()
                models = r.json().get("models", [])
                return sorted({m.get("name","").split(":")[0] for m in models if m.get("name")})
        except Exception: return []

    async def stream_chat_messages(self, model: str, messages: list[dict],
                                   *, temperature: float = 0.7,
                                   max_tokens: int | None = None) -> AsyncIterator[dict]:
        payload = {"model": model, "messages": messages, "stream": True,
                   "options": {"temperature": temperature}}
        if max_tokens: payload["options"]["num_predict"] = max_tokens
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as c:
                async with c.stream("POST", f"{self.base_url}/api/chat", json=payload) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line: continue
                        try: yield json.loads(line)
                        except json.JSONDecodeError: continue
        except httpx.HTTPError as exc:
            raise OllamaError(f"stream_chat_messages failed: {exc}") from exc
