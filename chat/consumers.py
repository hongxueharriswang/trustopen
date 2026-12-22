"""WebSocket consumer for streaming chat with full session context."""

from __future__ import annotations

import asyncio
import json
import time

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.conf import settings

from .models import ChatEntry, ChatSession
from .ollama_client import OllamaClient, OllamaError
from .keywords import extract_keywords, classify_session, fallback_summary


DEFAULT_SYSTEM_PROMPT = (
    "You are TrustOpen Chat, a helpful, accurate AI assistant. "
    "You are part of the TrustOpen suite — open, auditable, privacy-first "
    "services. Answer in well-structured Markdown when it helps the reader: "
    "use headings for sections, bullet lists for enumerations, fenced code "
    "blocks with language tags, tables for comparisons, and LaTeX math "
    "between $…$ for inline or $$…$$ for display. "
    "Refer back to the earlier turns in this conversation when the user's "
    "question depends on them. Be concise unless asked for detail. "
    "Never fabricate citations, file paths, or code that won't run."
)


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.user = user
        self.room_group = f"user_{user.pk}"
        await self.accept()
        await self.channel_layer.group_add(self.room_group, self.channel_name)

    async def disconnect(self, code):
        if hasattr(self, "room_group"):
            await self.channel_layer.group_discard(self.room_group, self.channel_name)

    # ------------------------------------------------------------------
    async def receive(self, text_data):
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            return await self.send_error("Invalid JSON")

        action = payload.get("action")
        if action == "send_message":
            await self._handle_message(payload)
        elif action == "regenerate":
            await self._handle_regenerate(payload)
        elif action == "ping":
            await self.send(json.dumps({"type": "pong"}))
        else:
            await self.send_error(f"Unknown action: {action!r}")

    # ------------------------------------------------------------------
    async def _handle_message(self, payload):
        session_id = payload.get("session_id")
        prompt = (payload.get("prompt") or "").strip()
        model = payload.get("model")
        attachment_ids = payload.get("attachment_ids") or []

        if not prompt and not attachment_ids:
            return await self.send_error("Empty prompt and no attachments")

        session = await self._get_session(session_id)
        if not session:
            return await self.send_error("Session not found")
        model = model or session.ai_model

        attachments = await self._load_attachments(attachment_ids)
        entry = await self._create_entry(
            session, prompt or "(attached documents)", model
        )
        if attachments:
            await self._link_attachments(attachments, entry)

        # ---- THIS is the multi-turn fix ----
        history = await self._load_history(session.id, exclude_entry_id=entry.id)
        messages = self._build_messages(
            current_prompt=prompt or "(attached documents)",
            history_entries=history,
            attachments=attachments,
        )

        client = OllamaClient()
        chunks, started = [], time.monotonic()
        try:
            await self.send(
                json.dumps(
                    {
                        "type": "stream_start",
                        "entry_id": str(entry.id),
                        "session_id": str(session.id),
                        "model": model,
                        "history_turns": len(history),
                        "attachments": [
                            {"id": str(a.id), "name": a.original_name, "size": a.size}
                            for a in attachments
                        ],
                    }
                )
            )
            async for chunk in client.stream_chat_messages(model, messages):
                piece = (chunk.get("message") or {}).get("content", "")
                if piece:
                    chunks.append(piece)
                    await self.send(
                        json.dumps(
                            {
                                "type": "stream_chunk",
                                "entry_id": str(entry.id),
                                "delta": piece,
                            }
                        )
                    )
                if chunk.get("done"):
                    break
        except OllamaError as exc:
            await self.send_error(f"LLM error: {exc}")
        except Exception as exc:
            await self.send_error(f"Unexpected error: {exc}")

        elapsed = time.monotonic() - started
        await self._finalize_entry(entry, "".join(chunks), elapsed)
        asyncio.create_task(self._post_process(session.id, prompt, "".join(chunks)))
        await self.send(
            json.dumps(
                {
                    "type": "stream_end",
                    "entry_id": str(entry.id),
                    "processing_time": round(elapsed, 3),
                }
            )
        )

    # ------------------------------------------------------------------
    async def _handle_regenerate(self, payload):
        entry_id = payload.get("entry_id")
        model = payload.get("model")
        if not entry_id:
            return await self.send_error("entry_id required")

        entry = await self._get_entry(entry_id)
        if not entry:
            return await self.send_error("Entry not found")
        model = model or entry.model_name or "llama3"

        attachments = await self._get_entry_attachments(entry_id)

        # Regenerate: rebuild history as of *just before* this entry
        history = await self._load_history(
            entry.session_id,
            exclude_entry_id=entry.id,
            only_before=entry.timestamp,
        )
        messages = self._build_messages(
            current_prompt=entry.prompt,
            history_entries=history,
            attachments=attachments,
        )

        await self._clear_entry_response(entry)

        client = OllamaClient()
        chunks, started = [], time.monotonic()
        try:
            await self.send(
                json.dumps(
                    {
                        "type": "regenerate_start",
                        "entry_id": str(entry.id),
                        "model": model,
                        "history_turns": len(history),
                    }
                )
            )
            async for chunk in client.stream_chat_messages(model, messages):
                piece = (chunk.get("message") or {}).get("content", "")
                if piece:
                    chunks.append(piece)
                    await self.send(
                        json.dumps(
                            {
                                "type": "stream_chunk",
                                "entry_id": str(entry.id),
                                "delta": piece,
                            }
                        )
                    )
                if chunk.get("done"):
                    break
        except OllamaError as exc:
            await self.send_error(f"LLM error: {exc}")
        except Exception as exc:
            await self.send_error(f"Regenerate failed: {exc}")

        elapsed = time.monotonic() - started
        await self._finalize_entry(entry, "".join(chunks), elapsed, edited=True)
        await self.send(
            json.dumps(
                {
                    "type": "stream_end",
                    "entry_id": str(entry.id),
                    "processing_time": round(elapsed, 3),
                }
            )
        )

    # ------------------------------------------------------------------
    # Message construction
    # ------------------------------------------------------------------
    def _build_messages(
        self,
        *,
        current_prompt: str,
        history_entries: list,
        attachments: list,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    ) -> list[dict]:
        """Assemble the messages array sent to Ollama's /api/chat.

        Order:
          1. system
          2. past user/assistant pairs (oldest → newest)
          3. current user turn (with attachment bodies inlined)

        History is trimmed from the *oldest* end if it would exceed the
        char budget, so the most recent context always survives.
        """
        budget = settings.OLLAMA_CONTEXT_CHAR_BUDGET
        current_content = self._build_augmented_prompt(current_prompt, attachments)

        # Collect (user, assistant) tuples newest-first so trimming is O(n)
        turns: list[tuple[str, str]] = []
        used = len(system_prompt) + len(current_content)

        for e in reversed(history_entries):
            turn_chars = len(e.prompt or "") + len(e.response or "")
            if used + turn_chars > budget:
                break
            turns.append((e.prompt or "", e.response or ""))
            used += turn_chars

        turns.reverse()  # restore chronological order

        messages: list[dict] = [{"role": "system", "content": system_prompt}]
        for user_text, assistant_text in turns:
            messages.append({"role": "user", "content": user_text})
            if assistant_text.strip():
                messages.append({"role": "assistant", "content": assistant_text})
        messages.append({"role": "user", "content": current_content})
        return messages

    @staticmethod
    def _build_augmented_prompt(
        prompt: str, attachments, max_chars: int = 60_000
    ) -> str:
        if not attachments:
            return prompt or "Please analyze the attached documents."

        parts = ["# Attached documents\n"]
        used = 0
        for att in attachments:
            header = f"\n## File: {att.original_name}  ({att.size} bytes)\n"
            if not att.extracted_text:
                parts.append(header + "(No text could be extracted from this file.)\n")
                continue
            remaining = max_chars - used
            if remaining <= 0:
                parts.append(
                    header + "(Content omitted — attachment context limit reached.)\n"
                )
                continue
            text = att.extracted_text[:remaining]
            if len(text) < len(att.extracted_text):
                text += "\n\n[… truncated to fit context window …]"
            used += len(text)
            parts.append(header + "```\n" + text + "\n```\n")

        parts.append("\n# User request\n")
        parts.append(
            prompt
            or "Please analyze the attached documents and summarize the key points."
        )
        return "".join(parts)

    # ------------------------------------------------------------------
    # DB helpers
    # ------------------------------------------------------------------
    @database_sync_to_async
    def _get_session(self, session_id):
        if not session_id:
            return None
        try:
            return ChatSession.objects.get(
                id=session_id,
                user=self.user,
                status=ChatSession.STATUS_ACTIVE,
            )
        except ChatSession.DoesNotExist:
            return None

    @database_sync_to_async
    def _load_history(
        self,
        session_id,
        *,
        exclude_entry_id=None,
        only_before=None,
        max_entries: int = 30,
    ):
        """Return this session's prior turns as ChatEntry objects,
        chronological order. Empty responses (in-flight or failed) are skipped."""
        qs = ChatEntry.objects.filter(session_id=session_id).exclude(response="")
        if exclude_entry_id:
            qs = qs.exclude(id=exclude_entry_id)
        if only_before:
            qs = qs.filter(timestamp__lt=only_before)
        return list(qs.order_by("-timestamp")[:max_entries])[::-1]

    @database_sync_to_async
    def _load_attachments(self, ids):
        if not ids:
            return []
        from .models import ChatAttachment

        atts = list(
            ChatAttachment.objects.filter(
                id__in=ids,
                uploaded_by=self.user,
                status=ChatAttachment.Status.READY,
            )
        )
        by_id = {str(a.id): a for a in atts}
        return [by_id[str(i)] for i in ids if str(i) in by_id]

    @database_sync_to_async
    def _link_attachments(self, attachments, entry):
        from .models import ChatAttachment

        ChatAttachment.objects.filter(
            id__in=[a.id for a in attachments],
            uploaded_by=self.user,
        ).update(entry=entry)

    @database_sync_to_async
    def _get_entry(self, entry_id):
        try:
            return ChatEntry.objects.get(id=entry_id, session__user=self.user)
        except ChatEntry.DoesNotExist:
            return None

    @database_sync_to_async
    def _get_entry_attachments(self, entry_id):
        return list(ChatEntry.objects.get(id=entry_id).attachments.all())

    @database_sync_to_async
    def _clear_entry_response(self, entry):
        entry.response = ""
        entry.save(update_fields=["response", "last_modified"])

    @database_sync_to_async
    def _create_entry(self, session, prompt, model):
        ip = self.scope.get("client")[0] if self.scope.get("client") else None
        ua = ""
        for header, value in self.scope.get("headers", []):
            if header == b"user-agent":
                ua = value.decode("utf-8", "ignore")[:512]
                break
        return ChatEntry.objects.create(
            session=session,
            prompt=prompt,
            model_name=model,
            client_ip=ip,
            user_agent=ua,
        )

    @database_sync_to_async
    def _finalize_entry(self, entry, text, elapsed, edited=False):
        entry.response = text
        entry.processing_time = elapsed
        if edited:
            entry.edited_by_user = True
        entry.save(
            update_fields=[
                "response",
                "processing_time",
                "last_modified",
                "edited_by_user",
            ]
        )
        entry.session.save(update_fields=["updated_at"])

    async def send_error(self, message: str):
        await self.send(json.dumps({"type": "error", "message": message}))

    async def _post_process(self, session_id, prompt, response):
        try:
            kw = await extract_keywords(f"{prompt}\n\n{response}")
            cat = await classify_session(f"{prompt}\n\n{response}")
            await self._save_post(session_id, kw, cat, prompt, response)
        except Exception:
            pass

    @database_sync_to_async
    def _save_post(self, session_id, keywords, category_slug, prompt, response):
        from .models import Category

        session = ChatSession.objects.filter(id=session_id).first()
        if not session:
            return
        entry = session.entries.order_by("-timestamp").first()
        if entry:
            entry.keywords = keywords
            entry.save(update_fields=["keywords"])
        if not session.summary:
            session.summary = fallback_summary(prompt + " " + response)
        cat = Category.objects.filter(slug=category_slug).first()
        if cat and session.category is None:
            session.category = cat
        session.save(update_fields=["summary", "category", "updated_at"])
