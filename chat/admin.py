from django.contrib import admin

from .models import (
    AuditLog,
    Category,
    ChatAttachment,
    ChatEntry,
    ChatSession,
    ExportJob,
    UserPreference,
)


@admin.register(ChatAttachment)
class ChatAttachmentAdmin(admin.ModelAdmin):
    list_display = (
        "original_name",
        "uploaded_by",
        "size",
        "status",
        "entry",
        "created_at",
    )
    list_filter = ("status", "mime_type")
    search_fields = ("original_name", "uploaded_by__username")
    readonly_fields = ("id", "created_at", "updated_at", "extracted_text")


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "ai_model", "category", "status", "updated_at")
    list_filter = ("status", "ai_model", "category")
    search_fields = ("title", "summary", "user__username")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ChatEntry)
class ChatEntryAdmin(admin.ModelAdmin):
    list_display = (
        "session",
        "model_name",
        "timestamp",
        "processing_time",
        "edited_by_user",
    )
    search_fields = ("prompt", "response")
    readonly_fields = ("id", "created_at", "updated_at", "last_modified")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "user", "created_at", "ip_address")
    readonly_fields = [f.name for f in AuditLog._meta.fields]


admin.site.register(UserPreference)
admin.site.register(ExportJob)
