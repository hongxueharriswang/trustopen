from __future__ import annotations

import json
import json as _json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import AnonymousUser

from .ai import save_ai_contribution, stream_ai_assist
from .models import Course
from .ollama_client import OllamaError

logger = logging.getLogger(__name__)


class ConferenceConsumer(AsyncWebsocketConsumer):
    """WebRTC signaling consumer.

    URL: /ws/conference/<course>/<room>/

    Client → server:
      {"type": "join",   "username": "...", "display": "..."}
      {"type": "signal", "target": "<channel_name>", "data": {...}}
      {"type": "leave"}

    Server → client:
      {"type": "peers",   "peers": [...]}
      {"type": "joined",  "channel_name": ..., "display": ...}
      {"type": "left",    "channel_name": ...}
      {"type": "renamed", "channel_name": ..., "display": ...}
      {"type": "signal",  "from": "<channel_name>", "data": {...}}
      {"type": "error",   "message": "..."}
    """

    # Class-level peer dict — worker-local. Fine for a single-worker dev
    # setup. For multi-worker production, back this with a Redis hash.
    _peers: dict = {}

    async def connect(self):
        self.course = self.scope["url_route"]["kwargs"]["course"]
        self.room = self.scope["url_route"]["kwargs"]["room"]
        self.room_group_name = f"conf_{self.course}_{self.room}"

        user = self.scope.get("user")
        if user and not isinstance(user, AnonymousUser):
            self.username = user.get_username()
            self.display = getattr(user, "display_name", "") or self.username
            # Prefer the Education-specific role field when present
            self.role = getattr(user, "primary_role", "") or getattr(
                user, "role", "visitor"
            )
        else:
            self.username = "visitor"
            self.display = "Visitor"
            self.role = "visitor"

        self._peers.setdefault(self.room_group_name, {})
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

        peers = self._peers[self.room_group_name]
        peers[self.channel_name] = {
            "username": self.username,
            "display": self.display,
            "role": self.role,
        }

        # Send the existing peer list to the newcomer
        await self.send(
            text_data=_json.dumps(
                {
                    "type": "peers",
                    "peers": [
                        {"channel_name": ch, **info}
                        for ch, info in peers.items()
                        if ch != self.channel_name
                    ],
                }
            )
        )

        # Announce the newcomer
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "peer.joined",
                "channel_name": self.channel_name,
                "username": self.username,
                "display": self.display,
                "role": self.role,
            },
        )

        logger.info(
            "Peer %s joined %s as %s (%s)",
            self.channel_name,
            self.room_group_name,
            self.role,
            self.display,
        )

    async def disconnect(self, close_code):
        peers = self._peers.get(self.room_group_name, {})
        peers.pop(self.channel_name, None)

        await self.channel_layer.group_send(
            self.room_group_name,
            {"type": "peer.left", "channel_name": self.channel_name},
        )
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

        if not peers:
            self._peers.pop(self.room_group_name, None)

        logger.info("Peer %s left %s", self.channel_name, self.room_group_name)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = _json.loads(text_data or "{}")
        except _json.JSONDecodeError:
            return await self._send_error("Invalid JSON")

        msg_type = data.get("type")

        if msg_type == "join":
            display = (data.get("display") or self.username).strip()[:40]
            self.display = display
            peers = self._peers.get(self.room_group_name, {})
            if self.channel_name in peers:
                peers[self.channel_name]["display"] = display
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "peer.renamed",
                    "channel_name": self.channel_name,
                    "display": display,
                },
            )

        elif msg_type == "signal":
            target = data.get("target")
            payload = data.get("data")
            if not target or not isinstance(payload, dict):
                return await self._send_error("signal requires 'target' and 'data'")
            await self.channel_layer.send(
                target,
                {
                    "type": "signal.relay",
                    "from": self.channel_name,
                    "data": payload,
                },
            )

        elif msg_type == "leave":
            await self.close()

        else:
            await self._send_error(f"Unknown message type: {msg_type}")

    # ---- channel-layer event handlers ----
    async def peer_joined(self, event):
        await self.send(
            text_data=_json.dumps(
                {
                    "type": "joined",
                    "channel_name": event["channel_name"],
                    "username": event["username"],
                    "display": event["display"],
                    "role": event.get("role", "user"),
                }
            )
        )

    async def peer_left(self, event):
        await self.send(
            text_data=_json.dumps(
                {
                    "type": "left",
                    "channel_name": event["channel_name"],
                }
            )
        )

    async def peer_renamed(self, event):
        await self.send(
            text_data=_json.dumps(
                {
                    "type": "renamed",
                    "channel_name": event["channel_name"],
                    "display": event["display"],
                }
            )
        )

    async def signal_relay(self, event):
        await self.send(
            text_data=_json.dumps(
                {
                    "type": "signal",
                    "from": event["from"],
                    "data": event["data"],
                }
            )
        )

    async def _send_error(self, message):
        await self.send(text_data=_json.dumps({"type": "error", "message": message}))


class AIConsumer(AsyncWebsocketConsumer):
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

        if p.get("action") != "ai_assist":
            return await self._err("Unknown action")

        assist = p.get("assist") or "summarize"
        model = (p.get("model") or "llama3").strip()
        course_id = p.get("course_id")
        draft_course_id = p.get("draft_course_id")
        draft_lesson_id = p.get("draft_lesson_id")
        extra = (p.get("extra") or "").strip()

        course = await self._get_course(course_id) if course_id else None
        draft_course = None
        draft_lesson = None

        if draft_course_id:
            draft_course = await self._get_draft_course(draft_course_id)
            if draft_course and not await self._can_edit(draft_course):
                return await self._err("Not authorized to edit this draft")

        if draft_lesson_id:
            draft_lesson = await self._get_draft_lesson(draft_lesson_id)
            if draft_lesson and not await self._can_edit(
                draft_lesson.unit.module.course
            ):
                return await self._err("Not authorized to edit this lesson")

        chunks = []
        try:
            await self.send(
                json.dumps(
                    {
                        "type": "start",
                        "assist": assist,
                        "model": model,
                    }
                )
            )
            async for delta in stream_ai_assist(
                action=assist,
                model=model,
                course=course,
                draft_course=draft_course,
                draft_lesson=draft_lesson,
                extra=extra,
                user=self.user,
            ):
                chunks.append(delta)
                await self.send(
                    json.dumps(
                        {
                            "type": "chunk",
                            "delta": delta,
                        }
                    )
                )
        except OllamaError as exc:
            return await self._err(f"LLM error: {exc}")
        except Exception as exc:
            return await self._err(f"Unexpected error: {exc}")

        contrib = await self._save(
            assist,
            model,
            extra,
            "".join(chunks),
            draft_course,
            draft_lesson,
        )
        await self.send(
            json.dumps(
                {
                    "type": "end",
                    "contribution_id": str(contrib.id),
                }
            )
        )

    @database_sync_to_async
    def _get_draft_lesson(self, lid):
        from .models import DraftLesson

        if not lid:
            return None
        return (
            DraftLesson.objects.filter(id=lid)
            .select_related("unit__module__course")
            .first()
        )

    @database_sync_to_async
    def _can_edit(self, draft_course):
        return (
            draft_course.professor_id == self.user.id
            or draft_course.contributors.filter(user=self.user, can_edit=True).exists()
            or self.user.role in ("admin", "staff")
        )

    @database_sync_to_async
    def _save(self, action, model, prompt, text, draft_course, draft_lesson):
        from .models import AIContribution

        return AIContribution.objects.create(
            action=action,
            model=model,
            provider="ollama",
            prompt=prompt or "",
            body=text,
            invoked_by=self.user,
            # If AIContribution has course/draft_course fields, set them:
            **(
                {}
                if not hasattr(AIContribution, "course_id")
                else {"course": getattr(draft_course, "deployed_course", None)}
            ),
        )

    async def _err(self, msg):
        await self.send(json.dumps({"type": "error", "message": msg}))

    @database_sync_to_async
    def _get_draft_course(self, cid):
        from .models import DraftCourse

        if not cid:
            return None
        return DraftCourse.objects.filter(id=cid).select_related("professor").first()

    @database_sync_to_async
    def _get_course(self, cid):
        if not cid:
            return None
        return Course.objects.filter(id=cid).first()

    @database_sync_to_async
    def _save(self, action, model, prompt, text, course):
        return save_ai_contribution(
            action=action,
            model=model,
            provider="ollama",
            prompt=prompt,
            text=text,
            user=self.user,
            course=course,
        )


class NoOpConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
        await self.close(code=4004)
