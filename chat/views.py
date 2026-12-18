import asyncio

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from .models import Category, ChatSession
from .ollama_client import OllamaClient


def _models():
    return asyncio.run(OllamaClient().list_model_names())


@login_required
def home(request):
    sessions = ChatSession.objects.filter(user=request.user).exclude(
        status=ChatSession.STATUS_DELETED
    )[:50]
    return render(
        request,
        "chat/home.html",
        {
            "sessions": sessions,
            "models": _models(),
            "categories": Category.objects.all(),
        },
    )


@login_required
def session_detail(request, pk):
    session = get_object_or_404(ChatSession, id=pk, user=request.user)
    return render(
        request,
        "chat/session.html",
        {
            "session": session,
            "entries": session.entries.prefetch_related("attachments").all(),
            "models": _models(),
            "sessions": ChatSession.objects.filter(user=request.user).exclude(
                status=ChatSession.STATUS_DELETED
            )[:50],
            "categories": Category.objects.all(),
            "export_formats": [
                # (slug, label)
                ("json", "JSON"),
                ("md", "Markdown"),
                ("html", "HTML"),
                ("csv", "CSV"),
                ("pdf", "PDF"),
            ],
        },
    )


@login_required
@require_POST
def create_session(request):
    s = ChatSession.objects.create(
        user=request.user,
        title=request.POST.get("title", "New Chat"),
        ai_model=request.POST.get("model", "llama3"),
    )
    return JsonResponse({"id": str(s.id), "title": s.title, "model": s.ai_model})


@login_required
def models_api(request):
    return JsonResponse({"models": _models()})
