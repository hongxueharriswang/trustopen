from __future__ import annotations
import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from .ai import stream_ai_assist, save_ai_contribution
from .models import (Proposal, Publication, LiteratureItem, Project,
                     ResearchOpportunity, Dataset)
from .ollama_client import OllamaError


TARGETS = {
    "proposal": Proposal, "publication": Publication,
    "literature": LiteratureItem, "project": Project,
    "opportunity": ResearchOpportunity, "dataset": Dataset,
}


class AIConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        u = self.scope.get("user")
        if not u or not u.is_authenticated:
            await self.close(code=4401); return
        self.user = u
        await self.accept()

    async def receive(self, text_data):
        try: p = json.loads(text_data)
        except json.JSONDecodeError: return await self._err("Invalid JSON")
        action = p.get("action")
        if action != "ai_assist":
            return await self._err("Unknown action")

        assist_action = p.get("assist") or "summarize"
        model = (p.get("model") or "llama3").strip()
        provider = p.get("provider") or "ollama"
        target_type = p.get("target_type") or ""
        target_id = p.get("target_id")
        extra = p.get("extra") or ""

        target_obj = None
        if target_type and target_id:
            target_obj = await self._get_target(target_type, target_id)

        chunks = []
        try:
            await self.send(json.dumps({
                "type": "start", "assist": assist_action,
                "model": model, "provider": provider,
                "target_type": target_type, "target_id": target_id,
            }))
            kwargs = {"action": assist_action, "model": model,
                      "provider": provider, "extra_prompt": extra}
            if target_obj and target_type:
                kwargs[target_type] = target_obj
            async for delta in stream_ai_assist(**kwargs):
                chunks.append(delta)
                await self.send(json.dumps({"type": "chunk", "delta": delta}))
        except OllamaError as exc:
            return await self._err(f"LLM error: {exc}")
        except Exception as exc:
            return await self._err(f"Unexpected error: {exc}")

        contrib = await self._save(assist_action, model, provider,
                                    "".join(chunks), target_type, target_id)
        await self.send(json.dumps({
            "type": "end",
            "contribution_id": str(contrib.id),
        }))

    async def _err(self, msg):
        await self.send(json.dumps({"type": "error", "message": msg}))

    @database_sync_to_async
    def _get_target(self, ttype, tid):
        m = TARGETS.get(ttype)
        if not m: return None
        return m.objects.filter(id=tid).first()

    @database_sync_to_async
    def _save(self, action, model, provider, text, ttype, tid):
        return save_ai_contribution(
            action=action, model=model, provider=provider, text=text,
            invoked_by=self.user, target_type=ttype, target_id=tid,
        )


class NoOpConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
        await self.close(code=4004)
