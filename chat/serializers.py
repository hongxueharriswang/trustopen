from rest_framework import serializers
from .models import ChatSession, ChatEntry, Category, AuditLog, ExportJob

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "slug", "name", "description"]

class ChatEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatEntry
        fields = [
            "id", "session", "prompt", "response", "keywords", "timestamp",
            "client_ip", "user_agent", "token_usage", "processing_time",
            "model_name", "edited_by_user", "last_modified", "created_at",
        ]
        read_only_fields = ["client_ip", "user_agent", "processing_time", "model_name"]

class ChatSessionSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    category_slug = serializers.SlugRelatedField(
        source="category", slug_field="slug", queryset=Category.objects.all(),
        allow_null=True, required=False, write_only=True,
    )
    entry_count = serializers.IntegerField(source="entries.count", read_only=True)

    class Meta:
        model = ChatSession
        fields = ["id", "title", "category", "category_slug", "ai_model",
                  "status", "summary", "created_at", "updated_at", "entry_count"]
        read_only_fields = ["created_at", "updated_at"]

class ChatSessionDetailSerializer(ChatSessionSerializer):
    entries = ChatEntrySerializer(many=True, read_only=True)
    class Meta(ChatSessionSerializer.Meta):
        fields = ChatSessionSerializer.Meta.fields + ["entries"]

class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"

class ExportJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExportJob
        fields = ["id", "session_ids", "fmt", "status", "file", "error", "created_at"]
        read_only_fields = ["status", "file", "error"]
