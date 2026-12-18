"""WebSocket consumer for AI contribution streaming."""

from __future__ import annotations
import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from .ai import stream_ai_contribution, save_ai_contribution
from .models import WisdomSubject
from .reputation import award, POINTS
from .ollama_client import OllamaError


class ContributionAIConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        u = self.scope.get("user")
        if not u or not u.is_authenticated:
            await self.close(code=4401)
            return
        self.user = u
        await self.accept()

    async def receive(self, text_data):
        try:
            p = json.loads(text_data)
        except json.JSONDecodeError:
            return await self._err("Invalid JSON")
        if p.get("action") != "generate":
            return await self._err("Unknown action")
        subject_id = p.get("subject_id")
        model = (p.get("model") or "llama3").strip()
        provider = p.get("provider") or "ollama"
        prompt = p.get("prompt") or None
        subject = await self._get_subject(subject_id)
        if not subject:
            return await self._err("Subject not found")
        chunks = []
        try:
            await self.send(
                json.dumps(
                    {
                        "type": "start",
                        "subject_id": str(subject.id),
                        "model": model,
                        "provider": provider,
                    }
                )
            )
            async for delta in stream_ai_contribution(
                subject,
                model=model,
                invoked_by=self.user,
                provider=provider,
                prompt=prompt,
            ):
                chunks.append(delta)
                await self.send(json.dumps({"type": "chunk", "delta": delta}))
        except OllamaError as exc:
            return await self._err(f"LLM error: {exc}")
        except Exception as exc:
            return await self._err(f"Unexpected error: {exc}")
        contrib = await self._save(subject, "".join(chunks), model, provider)
        await self._award(subject, contrib)
        await self.send(
            json.dumps(
                {
                    "type": "end",
                    "contribution_id": str(contrib.id),
                    "subject_id": str(subject.id),
                }
            )
        )

    async def _err(self, msg):
        await self.send(json.dumps({"type": "error", "message": msg}))

    @database_sync_to_async
    def _get_subject(self, sid):
        if not sid:
            return None
        return WisdomSubject.objects.filter(id=sid).exclude(state="deleted").first()

    @database_sync_to_async
    def _save(self, subject, text, model, provider):
        return save_ai_contribution(
            subject, text=text, model=model, provider=provider, invoked_by=self.user
        )

    @database_sync_to_async
    def _award(self, subject, contrib):
        award(
            self.user,
            POINTS["contribution_create"],
            "contribution_create",
            subject_kind=subject.kind,
            target_type="contribution",
            target_id=contrib.id,
        )


class NoOpConsumer(AsyncWebsocketConsumer):
    """Accept then immediately close. Used as a catch-all for any WebSocket
    path we don't recognize (e.g. a stale chat tab reconnecting to /ws/chat/
    while the chat app is not running). Keeps the log clean and the browser
    stops hammering the server."""

    async def connect(self):
        await self.accept()
        await self.close(code=4004)  # 4004 = "not found, don't retry"
