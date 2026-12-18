from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, UserRole


class UserRoleInline(admin.TabularInline):
    model = UserRole
    fk_name = "user"
    extra = 0
    fields = (
        "role",
        "status",
        "evidence",
        "approved_by",
        "approved_at",
        "rejection_reason",
    )
    readonly_fields = ("approved_by", "approved_at")
    ordering = ("-created_at",)


@admin.register(User)
class TrustOpenUserAdmin(UserAdmin):
    list_display = (
        "username",
        "email",
        "primary_role",
        "role",
        "is_active",
        "created_at",
    )
    list_filter = ("primary_role", "role", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        (
            "TrustOpen Education",
            {
                "fields": (
                    "email_verified",
                    "role",
                    "primary_role",
                    "display_name",
                    "tagline",
                    "bio",
                    "institution_name",
                ),
            },
        ),
    )
    readonly_fields = ("primary_role",)
    inlines = [UserRoleInline]


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "role",
        "status",
        "approved_by",
        "approved_at",
        "created_at",
    )
    list_filter = ("status", "role")
    search_fields = ("user__username", "user__email", "evidence")
    readonly_fields = ("id", "created_at", "updated_at")
    actions = ["approve_selected", "reject_selected", "revoke_selected"]

    @admin.action(description="Approve selected role requests")
    def approve_selected(self, request, queryset):
        if not request.user.is_superuser and request.user.primary_role != "admin":
            self.message_user(
                request,
                "Only admins can approve roles.",
                level="error",
            )
            return
        n = 0
        for ur in queryset.filter(status=UserRole.Status.PENDING):
            ur.approve(by_user=request.user)
            n += 1
        self.message_user(request, f"Approved {n} role(s).")

    @admin.action(description="Reject selected role requests")
    def reject_selected(self, request, queryset):
        if not request.user.is_superuser and request.user.primary_role != "admin":
            self.message_user(
                request,
                "Only admins can reject roles.",
                level="error",
            )
            return
        n = 0
        for ur in queryset.filter(status=UserRole.Status.PENDING):
            ur.reject(by_user=request.user, reason="Rejected via admin")
            n += 1
        self.message_user(request, f"Rejected {n} role(s).")

    @admin.action(description="Revoke selected approved roles")
    def revoke_selected(self, request, queryset):
        if not request.user.is_superuser and request.user.primary_role != "admin":
            self.message_user(
                request,
                "Only admins can revoke roles.",
                level="error",
            )
            return
        n = 0
        for ur in queryset.filter(status=UserRole.Status.APPROVED):
            ur.revoke(by_user=request.user, reason="Revoked via admin")
            n += 1
        self.message_user(request, f"Revoked {n} role(s).")
