from celery import shared_task


@shared_task
def generate_session_summary(session_id: str):
    import asyncio

    from .keywords import fallback_summary
    from .models import ChatSession
    from .ollama_client import OllamaClient

    s = ChatSession.objects.filter(id=session_id).first()
    if not s:
        return
    text = "\n\n".join(
        f"Q: {e.prompt}\nA: {e.response[:500]}" for e in s.entries.all()[:10]
    )
    if not text:
        return

    async def run():
        client = OllamaClient()
        if await client.healthy():
            r = await client.generate(s.ai_model, f"Summarise briefly:\n\n{text}")
            return r.get("text") or fallback_summary(text)
        return fallback_summary(text)

    s.summary = asyncio.run(run())
    s.save(update_fields=["summary", "updated_at"])


@shared_task
def purge_deleted_sessions(days: int = 30):
    from datetime import timedelta

    from django.utils import timezone

    from .models import ChatSession

    cutoff = timezone.now() - timedelta(days=days)
    ChatSession.objects.filter(
        status=ChatSession.STATUS_DELETED, deleted_at__lt=cutoff
    ).delete()


@shared_task
def purge_orphan_attachments(hours: int = 1):
    """Delete attachments that were uploaded but never attached to a message."""
    from datetime import timedelta

    from django.utils import timezone

    from .models import ChatAttachment

    cutoff = timezone.now() - timedelta(hours=hours)
    qs = ChatAttachment.objects.filter(entry__isnull=True, created_at__lt=cutoff)
    count = qs.count()
    for att in qs:
        try:
            att.file.delete(save=False)
        except Exception:
            pass
    qs.delete()
    return count
