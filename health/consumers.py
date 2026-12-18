"""WebSocket consumer for health AI assistance with safety escalation."""
from __future__ import annotations
import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from .ai import (stream_ai_assist, save_ai_contribution,
                  detect_emergency, EMERGENCY_PREFIX)
from .models import HealthRecord, Medication, WellnessEntry, AIContribution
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
        action = p.get("action")
        if action != "ai_assist":
            return await self._err("Unknown action")

        assist = p.get("assist") or "explain"
        model = (p.get("model") or "llama3").strip()
        provider = p.get("provider") or "ollama"
        extra = (p.get("extra") or "").strip()

        # Emergency detection — runs on the raw input BEFORE inference
        emergency = detect_emergency(extra)
        risk = "red" if emergency else "green"

        # Pull patient's own context (only their own data, by definition
        # of `self.user` here — never another user's records).
        ctx = await self._gather_context()

        chunks = []
        try:
            await self.send(json.dumps({
                "type": "start",
                "assist": assist, "model": model, "provider": provider,
                "emergency": emergency,
                "prefix": EMERGENCY_PREFIX if emergency else "",
            }))
            if emergency:
                chunks.append(EMERGENCY_PREFIX)
                await self.send(json.dumps({
                    "type": "chunk", "delta": EMERGENCY_PREFIX,
                }))

            async for delta in stream_ai_assist(
                action=assist, model=model, provider=provider,
                patient=self.user,
                records=ctx["records"], medications=ctx["meds"],
                wellness=ctx["wellness"], extra=extra,
            ):
                chunks.append(delta)
                await self.send(json.dumps({"type": "chunk", "delta": delta}))
        except OllamaError as exc:
            return await self._err(f"LLM error: {exc}")
        except Exception as exc:
            return await self._err(f"Unexpected error: {exc}")

        contrib = await self._save(
            assist, model, provider, extra, "".join(chunks),
            patient=self.user, risk_level=risk, escalated=emergency,
        )
        await self.send(json.dumps({
            "type": "end",
            "contribution_id": str(contrib.id),
            "risk_level": risk,
            "emergency": emergency,
        }))

    async def _err(self, msg):
        await self.send(json.dumps({"type": "error", "message": msg}))

    @database_sync_to_async
    def _gather_context(self):
        records = list(HealthRecord.objects.filter(patient=self.user)
                       .exclude(visibility="private")[:10])
        meds = list(Medication.objects.filter(patient=self.user)[:15])
        wellness = list(WellnessEntry.objects.filter(patient=self.user)[:10])
        return {"records": records, "meds": meds, "wellness": wellness}

    @database_sync_to_async
    def _save(self, action, model, provider, prompt, text,
              patient, risk_level, escalated):
        return save_ai_contribution(
            action=action, model=model, provider=provider,
            prompt=prompt, text=text, invoked_by=self.user,
            patient=patient, risk_level=risk_level, escalated=escalated,
        )


class NoOpConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
        await self.close(code=4004)
