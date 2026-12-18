from pathlib import Path

from asgiref.sync import async_to_sync
from django.db.models import Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status, views, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .extractors import extract_text
from .models import AuditLog, Category, ChatAttachment, ChatEntry, ChatSession
from .ollama_client import OllamaClient
from .serializers import (
    AuditLogSerializer,
    CategorySerializer,
    ChatEntrySerializer,
    ChatSessionDetailSerializer,
    ChatSessionSerializer,
)

MAX_ATTACHMENT_BYTES = 15 * 1024 * 1024  # 15 MB

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
    ".markdown",
    ".rst",
    ".csv",
    ".tsv",
    ".json",
    ".jsonl",
    ".html",
    ".htm",
    ".xml",
    ".py",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".java",
    ".go",
    ".rs",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".cs",
    ".rb",
    ".php",
    ".sql",
    ".sh",
    ".bash",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".log",
    ".css",
    ".scss",
    ".vue",
    ".svelte",
}


class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatAttachment
        fields = [
            "id",
            "original_name",
            "mime_type",
            "size",
            "extraction_error",
            "status",
            "created_at",
        ]
        read_only_fields = fields


class AttachmentUploadView(views.APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def post(self, request):
        f = request.FILES.get("file")
        if not f:
            return Response(
                {"error": "No file supplied (field name must be 'file')."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ext = Path(f.name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            return Response(
                {
                    "error": f"Unsupported file type '{ext or '(none)'}'. "
                    f"Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if f.size > MAX_ATTACHMENT_BYTES:
            return Response(
                {
                    "error": f"File too large ({f.size // 1024} KB). "
                    f"Maximum is {MAX_ATTACHMENT_BYTES // (1024 * 1024)} MB."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        att = ChatAttachment.objects.create(
            uploaded_by=request.user,
            original_name=f.name[:255],
            mime_type=f.content_type or "application/octet-stream",
            size=f.size,
            file=f,
        )

        # Extract text synchronously. For very large PDFs move to Celery.
        try:
            extracted, err = extract_text(
                att.file.path, att.mime_type, att.original_name
            )
        except Exception as exc:
            extracted, err = "", f"{type(exc).__name__}: {exc}"

        att.extracted_text = extracted
        att.extraction_error = err[:500] if err else ""
        att.status = ChatAttachment.Status.ERROR if err else ChatAttachment.Status.READY
        att.save(update_fields=["extracted_text", "extraction_error", "status"])

        return Response(
            {
                "id": str(att.id),
                "name": att.original_name,
                "size": att.size,
                "mime": att.mime_type,
                "chars": len(att.extracted_text),
                "preview": att.extracted_text[:400],
                "error": att.extraction_error,
                "status": att.status,
            },
            status=status.HTTP_201_CREATED,
        )


class AttachmentDetailView(views.APIView):
    """Download or preview an attachment owned by the caller."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        att = get_object_or_404(ChatAttachment, id=pk, uploaded_by=request.user)
        resp = FileResponse(
            att.file.open("rb"),
            as_attachment=bool(request.query_params.get("download")),
            filename=att.original_name,
        )
        resp["Content-Type"] = att.mime_type or "application/octet-stream"
        return resp


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class ChatSessionViewSet(viewsets.ModelViewSet):
    serializer_class = ChatSessionSerializer

    def get_queryset(self):
        qs = ChatSession.objects.filter(user=self.request.user)
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(
                Q(title__icontains=q)
                | Q(summary__icontains=q)
                | Q(entries__prompt__icontains=q)
                | Q(entries__response__icontains=q)
            ).distinct()
        if s := self.request.query_params.get("status"):
            qs = qs.filter(status=s)
        else:
            qs = qs.exclude(status=ChatSession.STATUS_DELETED)
        if c := self.request.query_params.get("category"):
            qs = qs.filter(category__slug=c)
        if m := self.request.query_params.get("model"):
            qs = qs.filter(ai_model=m)
        return qs

    def get_serializer_class(self):
        return (
            ChatSessionDetailSerializer
            if self.action == "retrieve"
            else ChatSessionSerializer
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def perform_destroy(self, instance):
        instance.soft_delete()

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        s = self.get_object()
        s.status = ChatSession.STATUS_ARCHIVED
        s.save(update_fields=["status", "updated_at"])
        return Response({"status": s.status})

    @action(detail=True, methods=["get"], url_path="export")
    def export(self, request, pk=None):
        from .exports import EXPORTERS, _sanitize_filename

        fmt = request.query_params.get("fmt", "json")
        if fmt not in EXPORTERS:
            return Response({"error": "Unsupported format"}, status=400)
        exporter, mime, ext = EXPORTERS[fmt]
        session = self.get_object()
        data = exporter(session)
        resp = HttpResponse(data, content_type=mime)
        resp["Content-Disposition"] = (
            f'attachment; filename="{_sanitize_filename(session.title)}.{ext}"'
        )
        return resp

    def perform_update(self, serializer):
        original = self.get_object()
        changes = {}

        # Plain scalar fields
        for field in ("title", "summary", "ai_model"):
            if field not in serializer.validated_data:
                continue
            old = getattr(original, field)
            new = serializer.validated_data[field]
            if new != old:
                changes[field] = {"old": old, "new": new}

        # Category (comes through as `category` in validated_data
        # because `category_slug` has source="category")
        if "category" in serializer.validated_data:
            old_cat = original.category.slug if original.category else None
            new_cat_obj = serializer.validated_data["category"]
            new_cat = new_cat_obj.slug if new_cat_obj else None
            if new_cat != old_cat:
                changes["category"] = {"old": old_cat, "new": new_cat}

        instance = serializer.save()

        if changes:
            AuditLog.objects.create(
                user=self.request.user,
                action="update_session",
                target_type="chat_session",
                target_id=instance.id,
                original_value={k: v["old"] for k, v in changes.items()},
                modified_value={k: v["new"] for k, v in changes.items()},
                ip_address=self.request.META.get("REMOTE_ADDR"),
            )


class ChatEntryViewSet(viewsets.ModelViewSet):
    serializer_class = ChatEntrySerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return ChatEntry.objects.filter(session__user=self.request.user)

    def perform_update(self, serializer):
        original = self.get_object()
        changes = {}

        for field in ("response", "keywords"):
            if field not in serializer.validated_data:
                continue
            old = getattr(original, field)
            new = serializer.validated_data[field]
            if new != old:
                changes[field] = {"old": old, "new": new}

        instance = serializer.save(edited_by_user=True)

        if changes:
            AuditLog.objects.create(
                user=self.request.user,
                action="update_entry",
                target_type="chat_entry",
                target_id=instance.id,
                original_value={k: v["old"] for k, v in changes.items()},
                modified_value={k: v["new"] for k, v in changes.items()},
                ip_address=self.request.META.get("REMOTE_ADDR"),
            )

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        entry = self.get_object()
        logs = AuditLog.objects.filter(
            target_type="chat_entry",
            target_id=entry.id,
        ).order_by("-created_at")[:20]
        return Response(
            [
                {
                    "id": str(log.id),
                    "action": log.action,
                    "at": log.created_at.isoformat(),
                    "original": log.original_value,
                    "modified": log.modified_value,
                }
                for log in logs
            ]
        )


class ModelListView(views.APIView):
    def get(self, request):
        client = OllamaClient()
        return Response({"models": async_to_sync(client.list_model_names)()})


class HealthView(views.APIView):
    permission_classes = []
    authentication_classes = []

    def get(self, request):
        client = OllamaClient()
        ok = async_to_sync(client.healthy)()
        return Response({"ollama": ok, "status": "ok" if ok else "degraded"})
