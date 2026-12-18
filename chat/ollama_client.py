"""Async Ollama REST client."""

from __future__ import annotations
import json
import time
from typing import AsyncIterator
import httpx
from django.conf import settings


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str | None = None, timeout: float | None = None):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.timeout = timeout or settings.OLLAMA_REQUEST_TIMEOUT

    async def healthy(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                r = await c.get(f"{self.base_url}/api/tags")
                return r.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[dict]:
        try:
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.get(f"{self.base_url}/api/tags")
                r.raise_for_status()
                return r.json().get("models", [])
        except Exception as exc:
            raise OllamaError(f"list_models failed: {exc}") from exc

    async def list_model_names(self) -> list[str]:
        try:
            models = await self.list_models()
            return sorted(
                {m.get("name", "").split(":")[0] for m in models if m.get("name")}
            )
        except OllamaError:
            return []

    async def stream_chat(
        self,
        model: str,
        prompt: str,
        *,
        system: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> AsyncIterator[dict]:
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": temperature},
        }
        if system:
            payload["system"] = system
        if max_tokens:
            payload["options"]["num_predict"] = max_tokens
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as c:
                async with c.stream(
                    "POST", f"{self.base_url}/api/generate", json=payload
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        try:
                            yield json.loads(line)
                        except json.JSONDecodeError:
                            continue
        except httpx.HTTPError as exc:
            raise OllamaError(f"stream_chat failed: {exc}") from exc

    async def stream_chat_messages(
        self,
        model: str,
        messages: list[dict],
        *,
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> AsyncIterator[dict]:
        """Multi-turn streaming chat via /api/chat.

        `messages` is a list of {"role": "system"|"user"|"assistant",
        "content": "..."} — identical in shape to the OpenAI API.
        Each yielded chunk is Ollama's JSON line:
            {"message": {"role": "assistant", "content": "..."}, "done": false}
        """
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "options": {"temperature": temperature},
        }
        if max_tokens:
            payload["options"]["num_predict"] = max_tokens

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as c:
                async with c.stream(
                    "POST", f"{self.base_url}/api/chat", json=payload
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        try:
                            yield json.loads(line)
                        except json.JSONDecodeError:
                            continue
        except httpx.HTTPError as exc:
            raise OllamaError(f"stream_chat_messages failed: {exc}") from exc

    async def generate(self, model: str, prompt: str, **kwargs) -> dict:
        start = time.monotonic()
        chunks, meta = [], {}
        async for payload in self.stream_chat(model, prompt, **kwargs):
            if "response" in payload:
                chunks.append(payload["response"])
            if payload.get("done"):
                meta = payload
        meta["elapsed"] = time.monotonic() - start
        meta["text"] = "".join(chunks)
        return meta
