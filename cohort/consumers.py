"""WebSocket consumer for chat messages + AI streaming in one channel."""
from __future__ import annotations
import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from .ai import stream_ai_assist, save_ai_contribution
from .models import Channel, ChannelMessage, Membership, Cohort
from .ollama_client import OllamaError
from .reputation import award, POINTS


class CohortConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        u = self.scope.get("user")
        if not u or not u.is_authenticated:
            await self.close(code=4401); return
        self.user = u
        self.subscribed_channels = set()
        await self.accept()

    async def disconnect(self, code):
        for ch in self.subscribed_channels:
            await self.channel_layer.group_discard(
                f"channel_{ch}", self.channel_name)

    async def receive(self, text_data):
        try: p = json.loads(text_data)
        except json.JSONDecodeError: return await self._err("Invalid JSON")
        action = p.get("action")
        if action == "chat.message":
            await self._handle_chat(p)
        elif action == "chat.subscribe":
            await self._handle_subscribe(p)
        elif action == "ai.assist":
            await self._handle_ai(p)
        elif action == "ping":
            await self.send(json.dumps({"type": "pong"}))
        else:
            await self._err("Unknown action")

    async def _err(self, msg):
        await self.send(json.dumps({"type": "error", "message": msg}))

    # ---- Chat ------------------------------------------------------
    async def _handle_subscribe(self, p):
        channel_id = p.get("channel_id")
        if not channel_id: return await self._err("channel_id required")
        ch = await self._get_channel(channel_id)
        if not ch: return await self._err("Channel not found")
        if not await self._is_member(ch.cohort_id):
            return await self._err("Not a member")
        self.subscribed_channels.add(str(ch.id))
        await self.channel_layer.group_add(f"channel_{ch.id}", self.channel_name)
        await self.send(json.dumps({"type": "subscribed", "channel_id": str(ch.id)}))

    async def _handle_chat(self, p):
        channel_id = p.get("channel_id")
        body = (p.get("body") or "").strip()
        if not channel_id or not body:
            return await self._err("channel_id and body required")
        ch = await self._get_channel(channel_id)
        if not ch: return await self._err("Channel not found")
        if not await self._is_member(ch.cohort_id):
            return await self._err("Not a member")
        msg = await self._save_message(ch, body)
        await self.channel_layer.group_send(f"channel_{ch.id}", {
            "type": "chat_message",
            "message_id": str(msg.id),
            "channel_id": str(ch.id),
            "author": self.user.display_name,
            "author_uuid": str(self.user.pk),
            "author_initials": self.user.initials,
            "body": body,
            "created_at": msg.created_at.isoformat(),
        })
        await self._award_message(ch)

    async def chat_message(self, event):
        await self.send(json.dumps({
            "type": "chat.message",
            "message_id": event["message_id"],
            "channel_id": event["channel_id"],
            "author": event["author"],
            "author_uuid": event["author_uuid"],
            "author_initials": event["author_initials"],
            "body": event["body"],
            "created_at": event["created_at"],
        }))

    # ---- AI --------------------------------------------------------
    async def _handle_ai(self, p):
        assist = p.get("assist") or "summarize"
        model = (p.get("model") or "llama3").strip()
        cohort_id = p.get("cohort_id")
        channel_id = p.get("channel_id")
        extra = (p.get("extra") or "").strip()

        cohort = await self._get_cohort(cohort_id) if cohort_id else None
        ch = await self._get_channel(channel_id) if channel_id else None
        recent = await self._recent_messages(ch.id) if ch else []

        chunks = []
        try:
            await self.send(json.dumps({
                "type": "ai.start", "assist": assist, "model": model,
            }))
            async for delta in stream_ai_assist(
                action=assist, model=model, cohort=cohort, channel=ch,
                extra=extra, recent_messages=recent,
            ):
                chunks.append(delta)
                await self.send(json.dumps({"type": "ai.chunk", "delta": delta}))
        except OllamaError as exc:
            return await self._err(f"LLM error: {exc}")
        except Exception as exc:
            return await self._err(f"Unexpected error: {exc}")

        contrib = await self._save_ai(assist, model, extra, "".join(chunks),
                                        cohort, ch)
        await self.send(json.dumps({
            "type": "ai.end",
            "contribution_id": str(contrib.id),
        }))

    # ---- DB helpers -------------------------------------------------
    @database_sync_to_async
    def _get_channel(self, cid):
        if not cid: return None
        return Channel.objects.select_related("cohort").filter(id=cid).first()

    @database_sync_to_async
    def _get_cohort(self, cid):
        if not cid: return None
        return Cohort.objects.filter(id=cid).first()

    @database_sync_to_async
    def _is_member(self, cohort_id):
        return Membership.objects.filter(cohort_id=cohort_id,
                                          user=self.user, is_active=True).exists()

    @database_sync_to_async
    def _save_message(self, ch, body):
        return ChannelMessage.objects.create(channel=ch, author=self.user, body=body)

    @database_sync_to_async
    def _award_message(self, ch):
        award(self.user, POINTS["message_sent"], "message_sent", cohort=ch.cohort)

    @database_sync_to_async
    def _recent_messages(self, channel_id, limit=30):
        qs = ChannelMessage.objects.filter(channel_id=channel_id
            ).select_related("author").order_by("-created_at")[:limit]
        return list(qs)[::-1]

    @database_sync_to_async
    def _save_ai(self, action, model, prompt, text, cohort, channel):
        return save_ai_contribution(
            action=action, model=model, provider="ollama",
            prompt=prompt, text=text, invoked_by=self.user,
            cohort=cohort, channel=channel,
        )


class NoOpConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
        await self.close(code=4004)
