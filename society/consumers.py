"""WebSocket consumer for streaming AI governance assistance."""
from __future__ import annotations
import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from .ai import stream_ai_assist, save_ai_contribution
from .models import Proposal, Dispute
from .ollama_client import OllamaError
from .reputation import award, POINTS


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
        proposal_id = p.get("proposal_id")
        dispute_id = p.get("dispute_id")

        proposal = await self._get_proposal(proposal_id) if proposal_id else None
        dispute = await self._get_dispute(dispute_id) if dispute_id else None
        if not (proposal or dispute):
            return await self._err("Target not found")

        chunks = []
        try:
            await self.send(json.dumps({
                "type": "start", "assist": assist_action,
                "model": model, "provider": provider,
                "proposal_id": str(proposal.id) if proposal else None,
                "dispute_id": str(dispute.id) if dispute else None,
            }))
            async for delta in stream_ai_assist(
                proposal=proposal, dispute=dispute, action=assist_action,
                model=model, provider=provider,
            ):
                chunks.append(delta)
                await self.send(json.dumps({"type": "chunk", "delta": delta}))
        except OllamaError as exc:
            return await self._err(f"LLM error: {exc}")
        except Exception as exc:
            return await self._err(f"Unexpected error: {exc}")

        contrib = await self._save(proposal, dispute, assist_action,
                                   model, provider, "".join(chunks))
        await self.send(json.dumps({
            "type": "end",
            "contribution_id": str(contrib.id),
        }))

    async def _err(self, msg):
        await self.send(json.dumps({"type": "error", "message": msg}))

    @database_sync_to_async
    def _get_proposal(self, pid):
        if not pid: return None
        return Proposal.objects.filter(id=pid).exclude(state="deleted").first()

    @database_sync_to_async
    def _get_dispute(self, did):
        if not did: return None
        return Dispute.objects.filter(id=did).first()

    @database_sync_to_async
    def _save(self, proposal, dispute, action, model, provider, text):
        return save_ai_contribution(
            proposal=proposal, dispute=dispute, action=action,
            model=model, provider=provider, text=text,
            invoked_by=self.user,
        )


class NoOpConsumer(AsyncWebsocketConsumer):
    """Swallows any other /ws/ path so stale cross-service tabs stop
    producing 'No route found' tracebacks."""
    async def connect(self):
        await self.accept()
        await self.close(code=4004)
