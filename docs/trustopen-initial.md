# Root zone — platform layer for the TrustOpen ecosystem

## 1. Role inventory across all zones

Before designing root, here's every role that exists across the zones built so far. This is the input to the registry.

| Zone | Role slug | Label | Approval | Level | Notes |
|---|---|---|---|---|---|
| **root** | `admin` | Platform Admin | superuser-grant | 100 | Full ecosystem access, Django admin |
| **root** | `staff` | Platform Staff | by admin | 80 | Can approve roles across all zones |
| **chat** | `admin` | Chat Admin | superuser-grant | 100 | |
| **chat** | `user` | User | auto | 20 | Can use chat |
| **education** | `admin` | Education Admin | superuser-grant | 100 | |
| **education** | `program_director` | Program Director | **by admin** | 80 | Directs academic programs |
| **education** | `professor` | Professor | **by admin** | 60 | Owns courses |
| **education** | `instructor` | Instructor | **by admin** | 50 | Delivers classes |
| **education** | `tutor` | Tutor | auto | 40 | Marks, moderates |
| **education** | `educational_designer` | Educational Designer | auto | 35 | Curriculum |
| **education** | `media_producer` | Media Producer | auto | 30 | Video/graphics |
| **education** | `learner` | Learner | auto | 10 | Baseline |
| **health** | `admin` | Health Admin | superuser-grant | 100 | |
| **health** | `physician` | Physician | **by admin** | 60 | License verification |
| **health** | `nurse` | Nurse | **by admin** | 55 | |
| **health** | `pharmacist` | Pharmacist | **by admin** | 55 | |
| **health** | `physiotherapist` | Physiotherapist | **by admin** | 55 | |
| **health** | `psychologist` | Psychologist | **by admin** | 55 | |
| **health** | `dietitian` | Dietitian | **by admin** | 55 | |
| **health** | `social_worker` | Social Worker | **by admin** | 55 | |
| **health** | `researcher` | Health Researcher | **by admin** | 50 | |
| **health** | `caregiver` | Caregiver | auto | 20 | Delegated by patient |
| **health** | `patient` | Patient | auto | 10 | |
| **research** | `admin` | Research Admin | superuser-grant | 100 | |
| **research** | `program_director` | Research Director | **by admin** | 80 | |
| **research** | `reviewer` | Peer Reviewer | auto | 50 | |
| **research** | `researcher` | Researcher | auto | 30 | |
| **research** | `student` | Student Researcher | auto | 20 | |
| **press** | `admin` | Press Admin | superuser-grant | 100 | |
| **press** | `publisher` | Publisher | **by admin** | 80 | |
| **press** | `editor` | Editor | **by admin** | 60 | |
| **press** | `reviewer` | Reviewer | auto | 40 | |
| **press** | `author` | Author | auto | 30 | |
| **press** | `reader` | Reader | auto | 10 | |
| **wisdom** | `admin` | Wisdom Admin | superuser-grant | 100 | |
| **wisdom** | `editor` | Editor | **by admin** | 60 | |
| **wisdom** | `reviewer` | Reviewer | auto | 40 | |
| **wisdom** | `contributor` | Contributor | auto | 20 | |
| **wisdom** | `reader` | Reader | auto | 10 | |
| **society** | `admin` | Society Admin | superuser-grant | 100 | |
| **society** | `official` | Official | **by admin** | 80 | Government/institution |
| **society** | `moderator` | Moderator | **by admin** | 50 | |
| **society** | `member` | Citizen | auto | 20 | |
| **cohort** | `owner` | Cohort Owner | auto | 90 | Per-cohort, not per-platform |
| **cohort** | `admin` | Cohort Admin | **by admin** | 80 | |
| **cohort** | `moderator` | Moderator | **by admin** | 50 | |
| **cohort** | `member` | Member | auto | 20 | |

**Key observation:** the same role *name* (`admin`, `moderator`, `reviewer`, `program_director`) exists in multiple zones with different scope and different approval requirements. This is why `UserRole` needs a **`zone` field** — a "reviewer" in Press is a different capability from a "reviewer" in Wisdom, even though the string is the same.

---

## 2. Architecture

```
trustopen.org/                          ← root zone (platform layer)
├── accounts/                           ← SHARED APP — owns User, UserRole
│   ├── zones.py                        ← role registry for ALL zones
│   ├── models.py                       ← User + UserRole (zone-scoped)
│   ├── views.py                        ← login, signup, profile, roles
│   └── ...
├── root/                               ← ROOT ZONE APP
│   ├── views.py                        ← landing, zone switcher, dashboard
│   ├── urls.py
│   └── ...
├── education/                          ← zone app (imports accounts)
├── health/                             ← zone app (imports accounts)
├── research/                           ← zone app (imports accounts)
├── press/                              ← zone app (imports accounts)
├── wisdom/                             ← zone app (imports accounts)
├── society/                            ← zone app (imports accounts)
├── cohort/                             ← zone app (imports accounts)
├── chat/                               ← zone app (imports accounts)
└── config/                             ← Django project (settings, urls, asgi)
```

Every zone app imports from `accounts`:

```python
from accounts.models import UserRole
from accounts.zones import Zone, role_label

def my_view(request):
    if request.user.zone_role(Zone.EDUCATION) != "professor":
        raise Http404
```

One database, one `accounts.User`, one `UserRole` table with N rows per user (one per zone they hold a role in).

---

## 3. New file — `accounts/zones.py`

The single source of truth for every role in every zone.

```python
"""Zone and role registry for the TrustOpen ecosystem.

This is the ONLY place role names, approval rules, and per-zone hierarchies
should be defined. Every other module — accounts, root, education, health,
research, press, wisdom, society, cohort, chat — imports from here.
"""
from __future__ import annotations

from django.db import models


# =========================================================================
# Zones
# =========================================================================

class Zone(models.TextChoices):
    ROOT      = "root",      "TrustOpen"          # platform home
    CHAT      = "chat",      "Chat"
    EDUCATION = "education", "Education"
    HEALTH    = "health",    "Health"
    RESEARCH  = "research",  "Research"
    PRESS     = "press",     "Press"
    WISDOM    = "wisdom",    "Wisdom"
    SOCIETY   = "society",   "Society"
    COHORT    = "cohort",    "Cohort"


ZONE_URLS = {
    Zone.ROOT:      "https://trustopen.org/",
    Zone.CHAT:      "https://chat.trustopen.org/",
    Zone.EDUCATION: "https://education.trustopen.org/",
    Zone.HEALTH:    "https://health.trustopen.org/",
    Zone.RESEARCH:  "https://research.trustopen.org/",
    Zone.PRESS:     "https://press.trustopen.org/",
    Zone.WISDOM:    "https://wisdom.trustopen.org/",
    Zone.SOCIETY:   "https://society.trustopen.org/",
    Zone.COHORT:    "https://cohort.trustopen.org/",
}

ZONE_TAGLINES = {
    Zone.ROOT:      "One identity across everything.",
    Zone.CHAT:      "Private AI chat.",
    Zone.EDUCATION: "Learn, teach, credential.",
    Zone.HEALTH:    "Care, wellness, prevention.",
    Zone.RESEARCH:  "The research lifecycle, human + AI.",
    Zone.PRESS:     "Open publishing.",
    Zone.WISDOM:    "Human + AI wisdom.",
    Zone.SOCIETY:   "Civic participation.",
    Zone.COHORT:    "Communities that organize.",
}


# =========================================================================
# Role registry
# =========================================================================
# Shape: { zone: { role_slug: { label, approval, level, description } } }
#
#   approval = "auto" | "admin" | "superuser"
#     · "auto"       — self-service, approved immediately on request
#     · "admin"      — requires zone admin (or platform staff) approval
#     · "superuser"  — only grantable by a Django superuser
#
#   level — integer used to compute the "effective role" within a zone
#           (higher wins). Used by zone_role() to return the most
#           privileged role a user holds in that zone.

ROLES: dict[str, dict[str, dict]] = {
    Zone.ROOT: {
        "admin": {
            "label": "Platform Admin", "approval": "superuser", "level": 100,
            "description": "Full access to the entire TrustOpen ecosystem "
                           "and the Django admin.",
        },
        "staff": {
            "label": "Platform Staff", "approval": "admin", "level": 80,
            "description": "Approves role requests across all zones; "
                           "helps moderate platform-wide settings.",
        },
    },

    Zone.CHAT: {
        "admin": {
            "label": "Chat Admin", "approval": "superuser", "level": 100,
            "description": "Administer the chat service.",
        },
        "user": {
            "label": "Chat User", "approval": "auto", "level": 20,
            "description": "Use chat sessions and AI tutors.",
        },
    },

    Zone.EDUCATION: {
        "admin": {
            "label": "Education Admin", "approval": "superuser", "level": 100,
            "description": "Administer the education service.",
        },
        "program_director": {
            "label": "Program Director", "approval": "admin", "level": 80,
            "description": "Design and deploy academic programs.",
        },
        "professor": {
            "label": "Professor", "approval": "admin", "level": 60,
            "description": "Author and own courses; approve grades.",
        },
        "instructor": {
            "label": "Instructor", "approval": "admin", "level": 50,
            "description": "Deliver classes; grade assessments.",
        },
        "tutor": {
            "label": "Tutor", "approval": "auto", "level": 40,
            "description": "Support learners; mark assignments.",
        },
        "educational_designer": {
            "label": "Educational Designer", "approval": "auto", "level": 35,
            "description": "Design learning activities and curriculum.",
        },
        "media_producer": {
            "label": "Media Producer", "approval": "auto", "level": 30,
            "description": "Produce video, graphics, and multimedia.",
        },
        "learner": {
            "label": "Learner", "approval": "auto", "level": 10,
            "description": "Enroll in courses and take assessments.",
        },
    },

    Zone.HEALTH: {
        "admin": {
            "label": "Health Admin", "approval": "superuser", "level": 100,
            "description": "Administer the health service.",
        },
        "physician": {
            "label": "Physician", "approval": "admin", "level": 60,
            "description": "Deliver virtual care; verify licensure.",
        },
        "nurse": {
            "label": "Nurse", "approval": "admin", "level": 55,
            "description": "Clinical care coordination.",
        },
        "pharmacist": {
            "label": "Pharmacist", "approval": "admin", "level": 55,
            "description": "Medication review and advice.",
        },
        "physiotherapist": {
            "label": "Physiotherapist", "approval": "admin", "level": 55,
            "description": "Rehabilitation services.",
        },
        "psychologist": {
            "label": "Psychologist", "approval": "admin", "level": 55,
            "description": "Mental health assessment and therapy.",
        },
        "dietitian": {
            "label": "Dietitian", "approval": "admin", "level": 55,
            "description": "Nutrition assessment and counselling.",
        },
        "social_worker": {
            "label": "Social Worker", "approval": "admin", "level": 55,
            "description": "Care coordination and psychosocial support.",
        },
        "researcher": {
            "label": "Health Researcher", "approval": "admin", "level": 50,
            "description": "Conduct health research with patient consent.",
        },
        "caregiver": {
            "label": "Caregiver", "approval": "auto", "level": 20,
            "description": "Support a patient you are linked to.",
        },
        "patient": {
            "label": "Patient", "approval": "auto", "level": 10,
            "description": "Manage your own health records and care.",
        },
    },

    Zone.RESEARCH: {
        "admin": {
            "label": "Research Admin", "approval": "superuser", "level": 100,
            "description": "Administer the research service.",
        },
        "program_director": {
            "label": "Research Director", "approval": "admin", "level": 80,
            "description": "Direct research programs.",
        },
        "reviewer": {
            "label": "Peer Reviewer", "approval": "auto", "level": 50,
            "description": "Review proposals and publications.",
        },
        "researcher": {
            "label": "Researcher", "approval": "auto", "level": 30,
            "description": "Lead and participate in research projects.",
        },
        "student": {
            "label": "Student Researcher", "approval": "auto", "level": 20,
            "description": "Contribute to research as a student.",
        },
    },

    Zone.PRESS: {
        "admin": {
            "label": "Press Admin", "approval": "superuser", "level": 100,
            "description": "Administer the press service.",
        },
        "publisher": {
            "label": "Publisher", "approval": "admin", "level": 80,
            "description": "Manage journals, conferences, and catalogues.",
        },
        "editor": {
            "label": "Editor", "approval": "admin", "level": 60,
            "description": "Manage editorial workflows.",
        },
        "reviewer": {
            "label": "Reviewer", "approval": "auto", "level": 40,
            "description": "Peer review publications.",
        },
        "author": {
            "label": "Author", "approval": "auto", "level": 30,
            "description": "Submit manuscripts for publication.",
        },
        "reader": {
            "label": "Reader", "approval": "auto", "level": 10,
            "description": "Read published works.",
        },
    },

    Zone.WISDOM: {
        "admin": {
            "label": "Wisdom Admin", "approval": "superuser", "level": 100,
            "description": "Administer the wisdom service.",
        },
        "editor": {
            "label": "Editor", "approval": "admin", "level": 60,
            "description": "Curate wisdom content.",
        },
        "reviewer": {
            "label": "Reviewer", "approval": "auto", "level": 40,
            "description": "Evaluate claims and contributions.",
        },
        "contributor": {
            "label": "Contributor", "approval": "auto", "level": 20,
            "description": "Contribute claims, evidence, and evaluations.",
        },
        "reader": {
            "label": "Reader", "approval": "auto", "level": 10,
            "description": "Read collective wisdom.",
        },
    },

    Zone.SOCIETY: {
        "admin": {
            "label": "Society Admin", "approval": "superuser", "level": 100,
            "description": "Administer the society service.",
        },
        "official": {
            "label": "Official", "approval": "admin", "level": 80,
            "description": "Verified government or institutional official.",
        },
        "moderator": {
            "label": "Moderator", "approval": "admin", "level": 50,
            "description": "Moderate civic discussions.",
        },
        "member": {
            "label": "Citizen", "approval": "auto", "level": 20,
            "description": "Participate in civic consultations and voting.",
        },
    },

    Zone.COHORT: {
        "admin": {
            "label": "Cohort Admin", "approval": "admin", "level": 80,
            "description": "Administer cohort communities.",
        },
        "moderator": {
            "label": "Cohort Moderator", "approval": "admin", "level": 50,
            "description": "Moderate cohort discussions.",
        },
        "member": {
            "label": "Cohort Member", "approval": "auto", "level": 20,
            "description": "Join and participate in cohort communities.",
        },
    },
}


# Roles that NEVER need approval — auto-granted on any request.
# This is a derived convenience; the source of truth is the "approval"
# field per role.
AUTO_APPROVE = {
    slug for zone_roles in ROLES.values()
    for slug, meta in zone_roles.items() if meta["approval"] == "auto"
}


# =========================================================================
# Helpers
# =========================================================================

def valid_role(zone: str, role: str) -> bool:
    """Is `role` a defined role within `zone`?"""
    return zone in ROLES and role in ROLES[zone]


def role_label(zone: str, role: str) -> str:
    meta = ROLES.get(zone, {}).get(role)
    return meta["label"] if meta else role.replace("_", " ").title()


def role_description(zone: str, role: str) -> str:
    meta = ROLES.get(zone, {}).get(role)
    return meta["description"] if meta else ""


def role_requires_approval(zone: str, role: str) -> bool:
    """True if this role needs an admin to sign off before taking effect."""
    meta = ROLES.get(zone, {}).get(role)
    if not meta:
        return False
    return meta["approval"] in ("admin", "superuser")


def role_is_superuser_only(zone: str, role: str) -> bool:
    """True if this role is grantable only by a superuser."""
    meta = ROLES.get(zone, {}).get(role)
    return bool(meta and meta["approval"] == "superuser")


def effective_role_for_zone(zone: str, approved_role_slugs: list[str]) -> str | None:
    """From a set of approved role slugs in `zone`, return the highest-level
    one. `None` if none match."""
    meta_map = ROLES.get(zone, {})
    ranked = sorted(
        (r for r in approved_role_slugs if r in meta_map),
        key=lambda r: meta_map[r]["level"],
        reverse=True,
    )
    return ranked[0] if ranked else None


def signup_roles(zone: str) -> list[dict]:
    """Roles a user can request at signup or from the roles page.
    Excludes superuser-only roles."""
    out = []
    for slug, meta in ROLES.get(zone, {}).items():
        if meta["approval"] == "superuser":
            continue
        out.append({
            "slug": slug,
            "label": meta["label"],
            "description": meta["description"],
            "requires_approval": meta["approval"] == "admin",
            "level": meta["level"],
        })
    return sorted(out, key=lambda r: -r["level"])


def default_signup_role(zone: str) -> str:
    """The lowest-privilege role in a zone — the one new users get by default.
    Usually `learner`, `patient`, `reader`, `member`, `user`, etc."""
    meta_map = ROLES.get(zone, {})
    auto = [
        (slug, m) for slug, m in meta_map.items()
        if m["approval"] == "auto"
    ]
    if not auto:
        return "member"
    return min(auto, key=lambda pair: pair[1]["level"])[0]
```

---

## 4. Rewritten `accounts/models.py`

```python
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
```

---

## 5. Migration — `accounts/migrations/0003_userrole_zone.py`

```python
from django.db import migrations, models


def assign_existing_to_education(apps, schema_editor):
    """Existing UserRole rows were created before zones existed. Give
    them all zone='education' — that's where they came from — except
    admin roles, which go to zone='root'."""
    UserRole = apps.get_model("accounts", "UserRole")
    User = apps.get_model("accounts", "User")

    # Anything without a zone gets 'education' as a default
    UserRole.objects.filter(zone="").update(zone="education")

    # Existing 'admin' roles → root, and add an explicit education admin too
    for ur in UserRole.objects.filter(role="admin"):
        ur.zone = "root"
        ur.save()
        UserRole.objects.get_or_create(
            user=ur.user, zone="education", role="admin",
            defaults={
                "status": ur.status,
                "approved_at": ur.approved_at,
                "approved_by": ur.approved_by,
            },
        )

    # Superusers get an explicit root/admin row for audit clarity
    from django.utils import timezone
    for user in User.objects.filter(is_superuser=True):
        UserRole.objects.get_or_create(
            user=user, zone="root", role="admin",
            defaults={
                "status": "approved",
                "approved_at": timezone.now(),
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_alter_user_primary_role_userrole"),
    ]

    operations = [
        # Step 1 — add zone column, backfilled with a sentinel
        migrations.AddField(
            model_name="userrole",
            name="zone",
            field=models.CharField(
                max_length=20, default="", choices=[
                    ("root", "TrustOpen"),
                    ("chat", "Chat"),
                    ("education", "Education"),
                    ("health", "Health"),
                    ("research", "Research"),
                    ("press", "Press"),
                    ("wisdom", "Wisdom"),
                    ("society", "Society"),
                    ("cohort", "Cohort"),
                ],
            ),
            preserve_default=False,
        ),

        # Step 2 — add home_zone to User
        migrations.AddField(
            model_name="user",
            name="home_zone",
            field=models.CharField(
                max_length=20, default="root", choices=[
                    ("root", "TrustOpen"),
                    ("chat", "Chat"),
                    ("education", "Education"),
                    ("health", "Health"),
                    ("research", "Research"),
                    ("press", "Press"),
                    ("wisdom", "Wisdom"),
                    ("society", "Society"),
                    ("cohort", "Cohort"),
                ],
            ),
        ),

        # Step 3 — update unique_together and primary_role max_length
        migrations.AlterUniqueTogether(
            name="userrole",
            unique_together={("user", "zone", "role")},
        ),
        migrations.AlterField(
            model_name="user",
            name="primary_role",
            field=models.CharField(
                max_length=40, blank=True,
                help_text="Highest approved role across all zones. Computed.",
            ),
        ),

        # Step 4 — backfill
        migrations.RunPython(assign_existing_to_education,
                             migrations.RunPython.noop),

        # Step 5 — drop the sentinel default now that all rows have zones
        migrations.AlterField(
            model_name="userrole",
            name="zone",
            field=models.CharField(
                max_length=20, choices=[
                    ("root", "TrustOpen"),
                    ("chat", "Chat"),
                    ("education", "Education"),
                    ("health", "Health"),
                    ("research", "Research"),
                    ("press", "Press"),
                    ("wisdom", "Wisdom"),
                    ("society", "Society"),
                    ("cohort", "Cohort"),
                ],
            ),
        ),
    ]
```

Run:

```bash
python manage.py makemigrations accounts
# Confirm it matches the pattern above, adjust if needed
python manage.py migrate accounts
```

---

## 6. Root zone — new Django app

### `root/apps.py`

```python
from django.apps import AppConfig


class RootConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "root"
    verbose_name = "TrustOpen Platform"
```

### `root/views.py`

```python
"""Root zone views — the TrustOpen platform home."""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import models as db_models
from django.http import JsonResponse
from django.shortcuts import redirect, render, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import UserRole
from accounts.zones import (
    Zone, ZONE_URLS, ZONE_TAGLINES, ROLES, role_label, role_description,
    role_requires_approval, role_is_superuser_only, signup_roles,
)


# =========================================================================
# Public landing page
# =========================================================================

def home(request):
    """The trustopen.org landing page. Shows:
      · Hero + tagline
      · All zone cards with live previews of what's inside
      · Live stats from the DB (courses, papers, sessions, etc.)
      · Sign-in / Sign-up or profile/zone switcher if logged in
    """
    zones_info = _build_zone_cards(request.user)

    # Pull a light stat from each zone if the corresponding model is
    # available. All lookups are wrapped in try/except so the landing
    # page never fails if a zone app isn't installed.
    stats = _collect_stats()

    return render(request, "root/home.html", {
        "zones": zones_info,
        "stats": stats,
        "is_authenticated": request.user.is_authenticated,
        "user": request.user if request.user.is_authenticated else None,
    })


def _build_zone_cards(user):
    cards = []
    for zone, label in Zone.choices:
        slug = zone.value if hasattr(zone, "value") else zone
        meta = {
            "slug": slug,
            "name": label,
            "url": ZONE_URLS.get(slug, "#"),
            "tagline": ZONE_TAGLINES.get(slug, ""),
            "current_role": None,
            "can_enter": False,
            "n_roles": len(ROLES.get(slug, {})),
        }
        if user and user.is_authenticated:
            role = user.zone_role(slug)
            meta["current_role"] = role_label(slug, role) if role else None
            meta["can_enter"] = role is not None
        cards.append(meta)
    return cards


def _collect_stats():
    stats = {}
    try:
        from education.models import Course, Program
        stats["courses"] = Course.objects.filter(is_published=True).count()
        stats["programs"] = Program.objects.filter(is_published=True).count()
    except Exception:
        pass
    try:
        from press.models import Publication
        stats["publications"] = Publication.objects.filter(
            state="published").count()
    except Exception:
        pass
    try:
        from society.models import Proposal
        stats["proposals"] = Proposal.objects.count()
    except Exception:
        pass
    try:
        from research.models import Project
        stats["research_projects"] = Project.objects.count()
    except Exception:
        pass
    try:
        from cohort.models import Cohort
        stats["cohorts"] = Cohort.objects.count()
    except Exception:
        pass
    try:
        stats["members"] = UserRole.objects.values("user").distinct().count()
    except Exception:
        pass
    return stats


# =========================================================================
# Zone chooser
# =========================================================================

@login_required
def zones(request):
    """The user's zone switcher — shows every zone they can enter."""
    cards = []
    for zone, label in Zone.choices:
        slug = zone.value if hasattr(zone, "value") else zone
        role = request.user.zone_role(slug)
        cards.append({
            "slug": slug,
            "name": label,
            "url": ZONE_URLS.get(slug, "#"),
            "tagline": ZONE_TAGLINES.get(slug, ""),
            "current_role": role_label(slug, role) if role else None,
            "can_enter": role is not None,
            "all_roles": list(ROLES.get(slug, {}).keys()),
        })
    return render(request, "root/zones.html", {
        "zones": cards,
    })


@login_required
@require_POST
def set_home_zone(request):
    zone = (request.POST.get("zone") or "").strip()
    if zone not in ROLES:
        messages.error(request, "Unknown zone.")
        return redirect("root-zones")
    request.user.home_zone = zone
    request.user.save(update_fields=["home_zone"])
    messages.success(request, f"Default zone set to {Zone(zone).label}.")
    return redirect("root-zones")


# =========================================================================
# Profile
# =========================================================================

@login_required
def profile(request):
    """User profile — edit display_name, bio, institution, home zone."""
    if request.method == "POST":
        u = request.user
        u.display_name = (request.POST.get("display_name") or "").strip()[:100]
        u.tagline = (request.POST.get("tagline") or "").strip()[:200]
        u.bio = (request.POST.get("bio") or "").strip()
        u.institution_name = (request.POST.get("institution_name") or "").strip()[:200]
        u.save()
        messages.success(request, "Profile saved.")
        return redirect("root-profile")

    roles_by_zone = request.user.approved_roles_by_zone
    zone_roles = [
        {
            "zone": zone,
            "zone_label": Zone(zone).label,
            "roles": [role_label(zone, r) for r in roles],
        }
        for zone, roles in roles_by_zone.items()
        if roles
    ]

    return render(request, "root/profile.html", {
        "zone_roles": zone_roles,
        "home_zone": request.user.home_zone,
        "zones": Zone.choices,
    })


# =========================================================================
# Role management (self-service)
# =========================================================================

@login_required
def roles(request):
    """Every role the user has, plus what they can request in every zone."""
    by_zone = {}
    for zone, label in Zone.choices:
        slug = zone.value if hasattr(zone, "value") else zone
        my_approved = [
            ur for ur in request.user.user_roles.filter(
                zone=slug, status=UserRole.Status.APPROVED,
            )
        ]
        my_pending = [
            ur for ur in request.user.user_roles.filter(
                zone=slug, status=UserRole.Status.PENDING,
            )
        ]
        my_held_slugs = {ur.role for ur in my_approved + my_pending}
        available = [
            r for r in signup_roles(slug)
            if r["slug"] not in my_held_slugs
        ]
        by_zone[slug] = {
            "zone_label": label,
            "approved": my_approved,
            "pending": my_pending,
            "available": available,
            "url": ZONE_URLS.get(slug, "#"),
        }

    return render(request, "root/roles.html", {
        "by_zone": by_zone,
    })


@login_required
@require_POST
def request_role(request):
    zone = (request.POST.get("zone") or "").strip()
    role = (request.POST.get("role") or "").strip()
    evidence = (request.POST.get("evidence") or "").strip()

    if zone not in ROLES or role not in ROLES[zone]:
        messages.error(request, "Unknown role.")
        return redirect("root-roles")

    if role_is_superuser_only(zone, role):
        messages.error(
            request,
            f"'{role_label(zone, role)}' can only be granted by a superuser.",
        )
        return redirect("root-roles")

    if request.user.user_roles.filter(zone=zone, role=role).exists():
        messages.warning(
            request, "You already have or requested this role.",
        )
        return redirect("root-roles")

    needs_approval = role_requires_approval(zone, role)
    UserRole.objects.create(
        user=request.user,
        zone=zone, role=role,
        status=(
            UserRole.Status.PENDING if needs_approval
            else UserRole.Status.APPROVED
        ),
        evidence=evidence if needs_approval else "",
    )

    if needs_approval:
        messages.info(
            request,
            f"Role '{role_label(zone, role)}' requested. An administrator "
            f"will review it.",
        )
    else:
        messages.success(
            request, f"Role '{role_label(zone, role)}' activated.",
        )
    return redirect("root-roles")


# =========================================================================
# Role approval queue
# =========================================================================

def _can_approve(approver, target_zone: str, target_role: str) -> bool:
    if not approver.is_authenticated:
        return False
    if approver.is_superuser:
        return True
    # Platform staff can approve anything except superuser-only roles
    if approver.is_platform_staff():
        return not role_is_superuser_only(target_zone, target_role)
    # Zone admin can approve roles in their own zone
    if approver.zone_role(target_zone) == "admin":
        return not role_is_superuser_only(target_zone, target_role)
    return False


@login_required
def approvals(request):
    if not (request.user.is_platform_staff()
            or any(request.user.zone_role(z) == "admin" for z in ROLES)):
        from django.http import Http404
        raise Http404

    pending = UserRole.objects.filter(
        status=UserRole.Status.PENDING,
    ).select_related("user").order_by("-created_at")

    visible = [
        ur for ur in pending
        if _can_approve(request.user, ur.zone, ur.role)
    ]

    # Group by zone for the template
    grouped = {}
    for ur in visible:
        grouped.setdefault(ur.zone, []).append(ur)

    return render(request, "root/approvals.html", {
        "grouped": grouped,
        "zone_labels": dict(Zone.choices),
    })


@login_required
@require_POST
def role_action(request, role_id, action):
    ur = get_object_or_404(UserRole, id=role_id)

    if not _can_approve(request.user, ur.zone, ur.role):
        return JsonResponse({"error": "not authorized"}, status=403)

    action = action.lower()
    if action == "approve":
        ur.approve(by_user=request.user)
        messages.success(request, f"Approved '{ur.role_label}'.")
    elif action == "reject":
        reason = (request.POST.get("reason") or "").strip()
        ur.reject(by_user=request.user, reason=reason)
        messages.success(request, f"Rejected '{ur.role_label}'.")
    elif action == "revoke":
        reason = (request.POST.get("reason") or "").strip()
        ur.revoke(by_user=request.user, reason=reason)
        messages.success(request, f"Revoked '{ur.role_label}'.")
    else:
        messages.error(request, f"Unknown action: {action}")

    return redirect("root-approvals")
```

### `root/urls.py`

```python
from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="root-home"),
    path("zones/", views.zones, name="root-zones"),
    path("zones/home/", views.set_home_zone, name="root-set-home-zone"),
    path("profile/", views.profile, name="root-profile"),
    path("roles/", views.roles, name="root-roles"),
    path("roles/request/", views.request_role, name="root-request-role"),
    path("approvals/", views.approvals, name="root-approvals"),
    path("approvals/<uuid:role_id>/<str:action>/",
         views.role_action, name="root-role-action"),
]
```

### `config/urls.py` — wire root in

```python
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("root.urls")),              # root zone at /
    path("education/", include("education.urls")),   # if consolidating
    # path("health/", include("health.urls")),
    # path("research/", include("research.urls")),
    # path("press/", include("press.urls")),
    # path("wisdom/", include("wisdom.urls")),
    # path("society/", include("society.urls")),
    # path("cohort/", include("cohort.urls")),
    # path("chat/", include("chat.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

Add `"root"` to `INSTALLED_APPS`:

```python
INSTALLED_APPS = [
    # ...
    "accounts",
    "root",
    "education",
    # "health", "research", ...
]
```

---

## 7. Root zone templates

### `templates/root/home.html`

```html
{% extends "base.html" %}
{% load static %}
{% block title %}TrustOpen — one identity, many zones{% endblock %}
{% block content %}

<section class="root-hero">
  <div class="container root-hero__inner">
    <div>
      <p class="root-hero__eyebrow">
        <span class="dot"></span>TrustOpen Platform
      </p>
      <h1 class="root-hero__title">
        One identity.<br>
        <span class="root-hero__accent">Nine zones.</span>
      </h1>
      <p class="root-hero__sub">
        A unified account across chat, education, health, research,
        press, wisdom, society, and cohort. Pick the roles you need in
        each — our admins verify the ones that require credentials.
      </p>
      <div class="root-hero__actions">
        {% if user.is_authenticated %}
          <a class="btn btn--primary" href="{% url 'root-zones' %}">
            Go to your zones
          </a>
          <a class="btn btn--outline" href="{% url 'root-roles' %}">
            Manage roles
          </a>
        {% else %}
          <a class="btn btn--primary" href="{% url 'register' %}">
            Create account
          </a>
          <a class="btn btn--outline" href="{% url 'login' %}">
            Sign in
          </a>
        {% endif %}
      </div>
      {% if stats %}
      <div class="root-hero__stats">
        {% if stats.members %}
          <div><strong>{{ stats.members }}</strong><span>members</span></div>
        {% endif %}
        {% if stats.courses %}
          <div><strong>{{ stats.courses }}</strong><span>courses</span></div>
        {% endif %}
        {% if stats.publications %}
          <div><strong>{{ stats.publications }}</strong><span>publications</span></div>
        {% endif %}
        {% if stats.proposals %}
          <div><strong>{{ stats.proposals }}</strong><span>civic proposals</span></div>
        {% endif %}
      </div>
      {% endif %}
    </div>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="section__head">
      <p class="section__eyebrow">Zones</p>
      <h2 class="section__title">Enter a service</h2>
      <p class="section__lead">
        Each zone has its own role vocabulary. You choose what to hold
        — role requests are reviewed where they need to be.
      </p>
    </div>

    <div class="root-zone-grid">
      {% for zone in zones %}
      {% if zone.slug != 'root' %}
      <article class="root-zone-card {% if zone.can_enter %}is-available{% endif %}">
        <header class="root-zone-card__head">
          <span class="root-zone-card__slug">{{ zone.slug }}</span>
          {% if zone.current_role %}
            <span class="badge badge--accent">{{ zone.current_role }}</span>
          {% elif zone.can_enter %}
            <span class="badge">Entered</span>
          {% endif %}
        </header>
        <h3 class="root-zone-card__title">{{ zone.name }}</h3>
        <p class="root-zone-card__tagline">{{ zone.tagline }}</p>
        <footer class="root-zone-card__foot">
          <span class="root-zone-card__meta">{{ zone.n_roles }} roles</span>
          <a class="btn btn--outline btn--sm"
             href="{{ zone.url }}"
             {% if not zone.can_enter %}aria-disabled="true"{% endif %}>
            {% if zone.can_enter %}Enter →{% else %}Explore{% endif %}
          </a>
        </footer>
      </article>
      {% endif %}
      {% endfor %}
    </div>
  </div>
</section>

<style>
  .root-hero {
    padding: clamp(2.5rem, 6vw, 5rem) 0 clamp(2rem, 4vw, 3rem);
    background:
      radial-gradient(60ch 40ch at 15% 20%, rgba(124,58,237,.10), transparent 70%),
      radial-gradient(46ch 34ch at 85% 30%, rgba(8,145,178,.08), transparent 70%),
      radial-gradient(38ch 30ch at 60% 90%, rgba(245,158,11,.06), transparent 70%);
  }
  .root-hero__inner { display: grid; grid-template-columns: 1fr; }
  .root-hero__eyebrow {
    display: inline-flex; align-items: center; gap: .55rem;
    padding: .35rem .85rem; font-size: .78rem; font-weight: 650;
    letter-spacing: .04em; color: var(--text-muted);
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 999px; margin-bottom: var(--space-md);
  }
  .root-hero__eyebrow .dot {
    width: 8px; height: 8px; border-radius: 50%;
    background: var(--secondary);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--secondary) 22%, transparent);
  }
  .root-hero__title {
    font-size: clamp(2.2rem, 6vw, 4.2rem);
    line-height: 1.05; letter-spacing: -.035em;
    margin: 0 0 var(--space-md);
  }
  .root-hero__accent { color: var(--primary); }
  .root-hero__sub {
    font-size: clamp(1rem, 1.4vw, 1.15rem);
    color: var(--text-muted); max-width: 52ch;
    margin: 0 0 var(--space-lg);
  }
  .root-hero__actions {
    display: flex; gap: var(--space-sm); flex-wrap: wrap;
    margin-bottom: var(--space-xl);
  }
  .root-hero__stats {
    display: flex; flex-wrap: wrap;
    gap: var(--space-md) var(--space-2xl);
    padding-top: var(--space-lg);
    border-top: 1px solid var(--border);
  }
  .root-hero__stats > div {
    display: flex; flex-direction: column;
    line-height: 1.1;
  }
  .root-hero__stats strong {
    font-size: var(--step-3); font-weight: 800; color: var(--primary);
    letter-spacing: -.03em; font-variant-numeric: tabular-nums;
  }
  .root-hero__stats span {
    font-size: .78rem; font-weight: 650;
    letter-spacing: .08em; text-transform: uppercase;
    color: var(--text-subtle); margin-top: .25rem;
  }

  .root-zone-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
    gap: var(--space-md);
  }
  .root-zone-card {
    display: flex; flex-direction: column;
    padding: var(--space-lg);
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    transition: transform .15s, box-shadow .15s, border-color .15s;
  }
  .root-zone-card.is-available {
    border-color: color-mix(in srgb, var(--primary) 30%, var(--border));
  }
  .root-zone-card:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-md);
  }
  .root-zone-card__head {
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: var(--space-sm);
  }
  .root-zone-card__slug {
    font-family: var(--font-mono);
    font-size: .7rem; letter-spacing: .1em; text-transform: uppercase;
    color: var(--text-subtle);
  }
  .root-zone-card__title {
    font-size: var(--step-1); margin: 0 0 .35rem;
  }
  .root-zone-card__tagline {
    font-size: .9rem; color: var(--text-muted);
    margin: 0 0 var(--space-md); flex: 1;
  }
  .root-zone-card__foot {
    display: flex; align-items: center; justify-content: space-between;
    padding-top: var(--space-sm);
    border-top: 1px solid var(--border);
  }
  .root-zone-card__meta {
    font-size: .78rem; color: var(--text-subtle);
  }
</style>
{% endblock %}
```

### `templates/root/zones.html`

```html
{% extends "base.html" %}
{% block title %}Your zones · TrustOpen{% endblock %}
{% block content %}
<div class="container" style="padding-block:var(--space-xl)">
  <div class="edu-section-head">
    <p class="edu-kicker">Platform</p>
    <h1>Your zones</h1>
    <p class="edu-lead">
      Every zone you can enter. Set one as your default landing after login.
    </p>
  </div>

  <div class="root-zone-grid" style="margin-top:var(--space-lg)">
    {% for zone in zones %}
    {% if zone.slug != 'root' %}
    <article class="root-zone-card {% if zone.can_enter %}is-available{% endif %}">
      <header class="root-zone-card__head">
        <span class="root-zone-card__slug">{{ zone.slug }}</span>
        {% if zone.current_role %}
          <span class="badge badge--accent">{{ zone.current_role }}</span>
        {% endif %}
      </header>
      <h3 class="root-zone-card__title">{{ zone.name }}</h3>
      <p class="root-zone-card__tagline">{{ zone.tagline }}</p>
      <footer class="root-zone-card__foot" style="flex-wrap:wrap;gap:.35rem">
        {% if zone.can_enter %}
          <a class="btn btn--primary btn--sm" href="{{ zone.url }}">
            Open
          </a>
          <form method="post" action="{% url 'root-set-home-zone' %}"
                style="margin:0">
            {% csrf_token %}
            <input type="hidden" name="zone" value="{{ zone.slug }}">
            <button class="btn btn--ghost btn--sm" type="submit">
              Set as default
            </button>
          </form>
        {% else %}
          <a class="btn btn--outline btn--sm" href="{% url 'root-roles' %}">
            Request a role →
          </a>
        {% endif %}
      </footer>
    </article>
    {% endif %}
    {% endfor %}
  </div>
</div>

<style>
  .root-zone-grid { display: grid;
    grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
    gap: var(--space-md); }
  .root-zone-card { display: flex; flex-direction: column;
    padding: var(--space-lg); background: var(--surface);
    border: 1px solid var(--border); border-radius: var(--radius-lg); }
  .root-zone-card.is-available {
    border-color: color-mix(in srgb, var(--primary) 30%, var(--border)); }
  .root-zone-card__head { display: flex; justify-content: space-between;
    align-items: center; margin-bottom: var(--space-sm); }
  .root-zone-card__slug { font-family: var(--font-mono);
    font-size: .7rem; letter-spacing: .1em; text-transform: uppercase;
    color: var(--text-subtle); }
  .root-zone-card__title { font-size: var(--step-1); margin: 0 0 .35rem; }
  .root-zone-card__tagline { font-size: .9rem; color: var(--text-muted);
    margin: 0 0 var(--space-md); flex: 1; }
  .root-zone-card__foot { padding-top: var(--space-sm);
    border-top: 1px solid var(--border); display: flex; }
</style>
{% endblock %}
```

### `templates/root/roles.html`

```html
{% extends "base.html" %}
{% block title %}Manage roles · TrustOpen{% endblock %}
{% block content %}
<div class="container" style="padding-block:var(--space-xl);max-width:920px">
  <div class="edu-section-head">
    <p class="edu-kicker">Account</p>
    <h1>Roles across TrustOpen</h1>
    <p class="edu-lead">
      Every role you hold, plus what you can request. Roles marked
      <span class="badge badge--accent">requires approval</span>
      go through an admin review.
    </p>
  </div>

  {% for zone_slug, zone_data in by_zone.items %}
  {% if zone_slug != "root" %}
  <section style="margin-top:var(--space-xl)">
    <header style="display:flex;align-items:center;gap:.75rem;margin-bottom:var(--space-sm)">
      <h2 style="margin:0;font-size:var(--step-2)">{{ zone_data.zone_label }}</h2>
      <a href="{{ zone_data.url }}" class="btn btn--ghost btn--sm">Visit →</a>
    </header>

    {% if zone_data.approved %}
    <h3 style="font-size:.82rem;text-transform:uppercase;letter-spacing:.08em;color:var(--text-subtle);margin:.5rem 0">Active</h3>
    <ul class="member-list">
      {% for ur in zone_data.approved %}
      <li class="member">
        <div>
          <strong>{{ ur.role_label }}</strong>
          <span class="muted">· approved {{ ur.approved_at|date:"M j, Y" }}</span>
        </div>
      </li>
      {% endfor %}
    </ul>
    {% endif %}

    {% if zone_data.pending %}
    <h3 style="font-size:.82rem;text-transform:uppercase;letter-spacing:.08em;color:var(--text-subtle);margin:.75rem 0">Pending</h3>
    <ul class="member-list">
      {% for ur in zone_data.pending %}
      <li class="member">
        <div>
          <strong>{{ ur.role_label }}</strong>
          <span class="muted">· requested {{ ur.created_at|timesince }} ago</span>
        </div>
        <span class="badge badge--accent">Pending</span>
      </li>
      {% endfor %}
    </ul>
    {% endif %}

    {% if zone_data.available %}
    <details style="margin-top:var(--space-md)">
      <summary style="cursor:pointer;font-weight:600;font-size:.9rem">
        Request additional roles
      </summary>
      <form method="post" action="{% url 'root-request-role' %}"
            style="display:grid;gap:.5rem;margin-top:var(--space-sm);max-width:520px">
        {% csrf_token %}
        <input type="hidden" name="zone" value="{{ zone_slug }}">
        <div class="form-field">
          <label>Role</label>
          <select name="role" required>
            {% for r in zone_data.available %}
            <option value="{{ r.slug }}">
              {{ r.label }}{% if r.requires_approval %} (requires approval){% endif %}
            </option>
            {% endfor %}
          </select>
        </div>
        <div class="form-field">
          <label>Evidence (optional)</label>
          <textarea name="evidence" rows="2"
                    placeholder="Credentials, background, rationale…"></textarea>
        </div>
        <button class="btn btn--primary btn--sm" type="submit">
          Request role
        </button>
      </form>
    </details>
    {% endif %}
  </section>
  {% endif %}
  {% endfor %}
</div>
{% endblock %}
```

### `templates/root/approvals.html`

```html
{% extends "base.html" %}
{% block title %}Role approvals · TrustOpen{% endblock %}
{% block content %}
<div class="container" style="padding-block:var(--space-xl);max-width:920px">
  <div class="edu-section-head">
    <p class="edu-kicker">Admin</p>
    <h1>Role approvals</h1>
    <p class="edu-lead">
      Pending role requests across the platform. You see requests you're
      authorized to approve.
    </p>
  </div>

  {% if not grouped %}
    <div class="empty-state">No pending role requests.</div>
  {% endif %}

  {% for zone_slug, requests in grouped.items %}
  <section style="margin-top:var(--space-xl)">
    <h2 style="font-size:var(--step-2);margin-bottom:var(--space-sm)">
      {{ zone_slug|title }}
      <span class="badge">{{ requests|length }}</span>
    </h2>
    <ul class="card-list">
      {% for ur in requests %}
      <li class="card">
        <h3 class="card__title">{{ ur.user.display_name }} — {{ ur.role_label }}</h3>
        <p class="card__meta">
          Requested {{ ur.created_at|timesince }} ago ·
          member since {{ ur.user.created_at|date:"M j, Y" }}
        </p>
        {% if ur.evidence %}
        <p style="margin-top:.5rem">
          <strong>Evidence:</strong> {{ ur.evidence }}
        </p>
        {% endif %}
        <div style="display:flex;gap:.5rem;margin-top:1rem;flex-wrap:wrap">
          <form method="post" action="{% url 'root-role-action' ur.id 'approve' %}" style="margin:0">
            {% csrf_token %}
            <button class="btn btn--primary btn--sm" type="submit">Approve</button>
          </form>
          <form method="post" action="{% url 'root-role-action' ur.id 'reject' %}" style="margin:0;display:flex;gap:.35rem">
            {% csrf_token %}
            <input type="text" name="reason" placeholder="Reason (optional)"
                   style="width:auto;min-width:14rem">
            <button class="btn btn--outline btn--sm" type="submit">Reject</button>
          </form>
        </div>
      </li>
      {% endfor %}
    </ul>
  </section>
  {% endfor %}
</div>
{% endblock %}
```

### `templates/root/profile.html`

```html
{% extends "base.html" %}
{% block title %}Profile · TrustOpen{% endblock %}
{% block content %}
<div class="container" style="padding-block:var(--space-xl);max-width:720px">
  <div class="edu-section-head">
    <p class="edu-kicker">Account</p>
    <h1>Your profile</h1>
  </div>

  <form method="post" class="form-stack">
    {% csrf_token %}
    <div class="form-field">
      <label>Display name</label>
      <input name="display_name" value="{{ user.display_name }}" maxlength="100">
    </div>
    <div class="form-field">
      <label>Tagline</label>
      <input name="tagline" value="{{ user.tagline }}" maxlength="200"
             placeholder="One line about you">
    </div>
    <div class="form-field">
      <label>Institution</label>
      <input name="institution_name" value="{{ user.institution_name }}" maxlength="200">
    </div>
    <div class="form-field">
      <label>Bio</label>
      <textarea name="bio" rows="4">{{ user.bio }}</textarea>
    </div>
    <div class="form-field">
      <label>Default zone after login</label>
      <select name="home_zone">
        {% for slug, label in zones %}
        <option value="{{ slug }}" {% if home_zone == slug %}selected{% endif %}>{{ label }}</option>
        {% endfor %}
      </select>
    </div>
    <div class="form-actions">
      <button class="btn btn--primary" type="submit">Save</button>
      <a class="btn btn--ghost" href="{% url 'root-roles' %}">Manage roles</a>
    </div>
  </form>

  <h2 style="margin-top:var(--space-xl)">Your roles</h2>
  {% if zone_roles %}
  <ul class="member-list">
    {% for zr in zone_roles %}
    <li class="member">
      <strong>{{ zr.zone_label }}</strong>
      <span class="muted">{{ zr.roles|join:", " }}</span>
    </li>
    {% endfor %}
  </ul>
  {% else %}
  <div class="empty-state">No roles held yet.</div>
  {% endif %}
</div>
{% endblock %}
```

---

## 8. How other zones adapt

Two-line change per zone view. Replace any `if request.user.primary_role == "professor"` with the zone-scoped check:

```python
# BEFORE
if request.user.primary_role not in ("professor", "program_director", "admin"):
    raise Http404

# AFTER
from accounts.zones import Zone
if not request.user.has_zone_role(
        Zone.EDUCATION, "professor", "program_director", "admin"):
    raise Http404
```

`has_zone_role()` handles:
- Superusers (always True)
- Multi-role (True if any of the listed roles match)
- Inheritance (a professor inherits instructor capabilities)

The education project's existing `primary_role` checks keep working with a smaller fallback — `recompute_primary_role()` still maintains it — but zone-scoped checks are the correct long-term pattern. Migrate each view incrementally; there's no urgency because both paths agree on single-role users.

Migration of the `AIContribution`-style tables in the education app — no change. Those reference `settings.AUTH_USER_MODEL` by FK; the shared `accounts.User` is now the model.

If the education app is deployed as a separate project today, the migration is:

1. Copy `accounts/` and `root/` into the education project
2. Move education URLs under `/education/`
3. Register every zone in `INSTALLED_APPS` and `urlpatterns`
4. Run migrations — `0003_userrole_zone` backfills the `zone` field

For a phased rollout, do §1–§5 now (roles + models), leave the other zones at their existing hosts, and consolidate the URLs later once you're confident nothing else depends on the old URLs.

---

## 9. Verification

```bash
cd ~/Dev/trustopen-education
source .venv/bin/activate

# 1. Compile the new files
python -m py_compile accounts/zones.py
python -m py_compile accounts/models.py
python -m py_compile accounts/views.py
python -m py_compile root/views.py
echo "compiles OK"

# 2. Migration
python manage.py makemigrations accounts
python manage.py migrate accounts

# 3. Boot
python manage.py runserver 9007
```

Then:

| URL | Expected |
|---|---|
| `/` | Root landing page with all 8 service zones + live stats |
| `/zones/` | User's zone switcher (requires sign-in) |
| `/roles/` | Every zone, all roles, request flow |
| `/approvals/` | Admin approval queue (visible only to platform staff/admins) |
| `/profile/` | Edit display name, bio, institution, home zone |

Test the multi-zone role flow:

1. **Sign up** as a new user — pick any zones, select roles.
2. **Sign in** — lands at `/` (root landing).
3. **Open `/roles/`** — sees approved roles + pending requests.
4. **As `lord`** (superuser) — open `/approvals/` and approve a pending education request.
5. **Verify** with:
   ```bash
   python manage.py shell -c "
   from accounts.models import User
   from accounts.zones import Zone
   u = User.objects.get(username='testuser')
   print('education role:', u.zone_role(Zone.EDUCATION))
   print('health role:', u.zone_role(Zone.HEALTH))
   print('is_platform_staff:', u.is_platform_staff())
   print('active_zones:', u.active_zones)
   "
   ```

For `lord` specifically:

```bash
python manage.py shell -c "
from accounts.models import User
from accounts.zones import Zone
u = User.objects.get(username='lord')
for z in Zone:
    print(f'{z.value:12} {u.zone_role(z.value)}')
"
```

Expected — superuser bypass gives admin everywhere:

```
root         admin
chat         admin
education    admin
health       admin
research     admin
press        admin
wisdom       admin
society      admin
cohort       admin
```

That's the complete picture. Root owns accounts. Every zone imports from `accounts.zones`. The `UserRole.zone` field disambiguates the same role name across zones. `zone_role(zone)` and `has_zone_role(zone, *roles)` replace `primary_role` checks incrementally without breaking the existing education app.