import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

from .zones import (
    Zone, ROLES, effective_role_for_zone, role_requires_approval,
    role_label, role_is_superuser_only,
)


class User(AbstractUser):
    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    email_verified = models.BooleanField(default=False)

    # Django-level access tier. Controls /admin/ access.
    role = models.CharField(
        max_length=20,
        choices=[("admin", "Administrator"),
                 ("staff", "Staff"),
                 ("user", "User")],
        default="user",
    )

    # Highest approved role across all zones. **Cached hint** — the
    # source of truth is `user.user_roles`. Used for the account home
    # to suggest where to redirect, and for a small number of legacy
    # checks. New code should use `user.zone_role(zone)` instead.
    primary_role = models.CharField(
        max_length=40,
        blank=True,
        help_text="Highest approved role across all zones. Computed.",
    )

    display_name = models.CharField(max_length=100, blank=True)
    tagline = models.CharField(max_length=200, blank=True)
    bio = models.TextField(blank=True)
    institution_name = models.CharField(max_length=200, blank=True)
    # The zone this user chose as their default landing target
    home_zone = models.CharField(
        max_length=20, choices=Zone.choices, default=Zone.ROOT,
        help_text="Where to redirect after login. User can change this "
                  "from their profile.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def id(self):
        return self.pk

    @property
    def initials(self):
        name = self.display_name or self.get_full_name() or self.username
        parts = [p for p in name.split() if p]
        return "".join(p[0].upper() for p in parts[:2]) or "?"

    # =====================================================================
    # Zone-aware role accessors
    # =====================================================================
    def zone_role(self, zone: str) -> str | None:
        """Return the highest-level approved role the user has in `zone`.

        Superusers always return "admin" for any zone. Returns None if
        the user has no approved role in that zone.
        """
        if self.is_superuser:
            return "admin"
        if not zone:
            return None
        approved = list(
            self.user_roles.filter(
                zone=zone, status=UserRole.Status.APPROVED,
            ).values_list("role", flat=True)
        )
        return effective_role_for_zone(zone, approved)

    def has_zone_role(self, zone: str, *roles: str) -> bool:
        """True if user has ANY of `roles` (or a higher-level role) in `zone`."""
        if self.is_superuser:
            return True
        current = self.zone_role(zone)
        if not current:
            return False
        if current in roles:
            return True
        # Higher-level roles inherit lower-level capabilities within a zone
        meta_map = ROLES.get(zone, {})
        current_level = meta_map.get(current, {}).get("level", 0)
        return any(
            meta_map.get(r, {}).get("level", 1000) <= current_level
            for r in roles
        )

    def is_zone_admin(self, zone: str) -> bool:
        return self.zone_role(zone) == "admin"

    def is_platform_admin(self) -> bool:
        return self.is_superuser or self.zone_role(Zone.ROOT) == "admin"

    def is_platform_staff(self) -> bool:
        return self.is_platform_admin() or self.zone_role(Zone.ROOT) == "staff"

    # =====================================================================
    # Aggregate role accessors
    # =====================================================================
    @property
    def approved_roles_by_zone(self) -> dict[str, list[str]]:
        """{zone: [role_slug, ...]} for every role the user holds."""
        out: dict[str, list[str]] = {}
        for ur in self.user_roles.filter(status=UserRole.Status.APPROVED):
            out.setdefault(ur.zone, []).append(ur.role)
        if self.is_superuser:
            # Superusers have admin in every zone
            for zone in ROLES:
                roles = out.setdefault(zone, [])
                if "admin" not in roles:
                    roles.append("admin")
        return out

    @property
    def approved_roles(self) -> list[str]:
        """Flat list of all approved role slugs (any zone) + admin for
        superusers. Kept for backward compatibility — new code should
        use `zone_role(zone)` or `has_zone_role(zone, ...)`."""
        flat = list(
            self.user_roles.filter(status=UserRole.Status.APPROVED)
            .values_list("role", flat=True)
        )
        if self.is_superuser and "admin" not in flat:
            flat.append("admin")
        return flat

    @property
    def pending_roles(self) -> list[tuple[str, str]]:
        """[(zone, role), ...] for pending requests."""
        return list(
            self.user_roles.filter(status=UserRole.Status.PENDING)
            .values_list("zone", "role")
        )

    @property
    def active_zones(self) -> list[str]:
        """Zones where the user has at least one approved role (or is a
        superuser). Ordered by zone registration order."""
        zones = set(self.approved_roles_by_zone.keys())
        if self.is_superuser:
            zones = set(ROLES.keys())
        return [z for z in ROLES if z in zones]

    # =====================================================================
    # Primary role computation
    # =====================================================================
    def recompute_primary_role(self, save: bool = True):
        """Recompute the cached `primary_role` field.

        Uses the highest-level role across all zones. The choice between
        "admin" in two different zones is arbitrary — primary_role is
        just a hint for account redirects and legacy checks.
        """
        if self.is_superuser:
            self.primary_role = "admin"
            self.role = "admin"
        else:
            best = ""
            best_level = -1
            for zone, roles in self.approved_roles_by_zone.items():
                meta_map = ROLES.get(zone, {})
                for r in roles:
                    lvl = meta_map.get(r, {}).get("level", 0)
                    if lvl > best_level:
                        best_level = lvl
                        best = r
            self.primary_role = best
            self.role = "staff" if self.is_staff else "user"

        if save:
            self.save(update_fields=["primary_role", "role"])

    # =====================================================================
    # Save
    # =====================================================================
    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = "admin"
            self.primary_role = "admin"
        elif self.is_staff and self.role == "user":
            self.role = "staff"

        if not self.display_name:
            self.display_name = self.get_full_name() or self.username

        super().save(*args, **kwargs)


class UserRole(models.Model):
    """One role claimed by a user within a specific zone.

    A user may hold many UserRole rows — at most one per (zone, role)
    pair. The same role *slug* in different zones represents different
    capabilities (e.g. "admin" in press vs "admin" in health).
    """

    class Status(models.TextChoices):
        PENDING  = "pending",  "Pending approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        REVOKED  = "revoked",  "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="user_roles",
    )
    zone = models.CharField(max_length=20, choices=Zone.choices)
    role = models.CharField(max_length=40)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING,
    )
    evidence = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="role_approvals",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("user", "zone", "role")]
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "zone", "status"]),
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["zone", "status"]),
        ]

    def __str__(self):
        return f"{self.user.username}: {self.zone}/{self.role} ({self.status})"

    @property
    def role_label(self) -> str:
        return role_label(self.zone, self.role)

    @property
    def requires_approval(self) -> bool:
        return role_requires_approval(self.zone, self.role)

    # ---- State transitions ---------------------------------------------
    def approve(self, by_user, *, save: bool = True):
        self.status = self.Status.APPROVED
        self.approved_by = by_user
        self.approved_at = timezone.now()
        self.rejection_reason = ""
        if save:
            self.save()
            self._notify("approved")

    def reject(self, by_user, reason: str = "", *, save: bool = True):
        self.status = self.Status.REJECTED
        self.approved_by = by_user
        self.approved_at = timezone.now()
        self.rejection_reason = reason[:300]
        if save:
            self.save()
            self._notify("rejected")

    def revoke(self, by_user, reason: str = "", *, save: bool = True):
        self.status = self.Status.REVOKED
        self.approved_by = by_user
        self.approved_at = timezone.now()
        self.rejection_reason = reason[:300]
        if save:
            self.save()
            self._notify("revoked")

    def save(self, *args, **kwargs):
        was_approved = False
        if self.pk:
            old = UserRole.objects.filter(pk=self.pk).only("status").first()
            was_approved = bool(old and old.status == self.Status.APPROVED)

        super().save(*args, **kwargs)

        is_approved = self.status == self.Status.APPROVED
        if was_approved != is_approved:
            self.user.recompute_primary_role()

    def _notify(self, action: str):
        try:
            from django.conf import settings as dj_settings
            from django.core.mail import send_mail
            if not self.user.email:
                return
            subject = (f"TrustOpen: your {self.role_label} role "
                       f"in {Zone(self.zone).label} was {action}")
            body = (
                f"Hello {self.user.display_name or self.user.username},\n\n"
                f"Your role request for '{self.role_label}' in the "
                f"{Zone(self.zone).label} zone has been {action}.\n\n"
                f"Manage your roles: "
                f"{dj_settings.BASE_URL if hasattr(dj_settings, 'BASE_URL') else ''}/accounts/roles/\n\n"
                f"— TrustOpen\n"
            )
            send_from = getattr(
                dj_settings, "DEFAULT_FROM_EMAIL",
                "noreply@trustopen.org",
            )
            send_mail(subject, body, send_from, [self.user.email],
                       fail_silently=True)
        except Exception:
            pass