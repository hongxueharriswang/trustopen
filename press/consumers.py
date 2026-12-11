from __future__ import annotations
import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from .ai import stream_ai_assist, save_ai_contribution
from .models import Publication
from .ollama_client import OllamaError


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
        if p.get("action") != "ai_assist":
            return await self._err("Unknown action")

        assist = p.get("assist") or "summarize"
        model = (p.get("model") or "llama3").strip()
        provider = p.get("provider") or "ollama"
        pub_id = p.get("publication_id")
        extra = (p.get("extra") or "").strip()
        language = (p.get("language") or "").strip()

        pub = await self._get_publication(pub_id) if pub_id else None

        chunks = []
        try:
            await self.send(json.dumps({
                "type": "start",
                "assist": assist, "model": model, "provider": provider,
            }))
            async for delta in stream_ai_assist(
                action=assist, model=model, provider=provider,
                publication=pub, extra=extra, language=language,
            ):
                chunks.append(delta)
                await self.send(json.dumps({"type": "chunk", "delta": delta}))
        except OllamaError as exc:
            return await self._err(f"LLM error: {exc}")
        except Exception as exc:
            return await self._err(f"Unexpected error: {exc}")

        contrib = await self._save(assist, model, provider, extra,
                                    "".join(chunks), pub, language)
        await self.send(json.dumps({
            "type": "end", "contribution_id": str(contrib.id),
        }))

    async def _err(self, msg):
        await self.send(json.dumps({"type": "error", "message": msg}))

    @database_sync_to_async
    def _get_publication(self, pid):
        if not pid: return None
        return Publication.objects.filter(id=pid).first()

    @database_sync_to_async
    def _save(self, action, model, provider, prompt, text, pub, language):
        return save_ai_contribution(
            action=action, model=model, provider=provider,
            prompt=prompt, text=text, invoked_by=self.user,
            publication=pub, language=language,
        )


class NoOpConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
        await self.close(code=4004)
