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

ZONE_URLS_LOCAL = {
    Zone.ROOT:      "http://127.0.0.1:8080/",
    Zone.CHAT:      "http://127.0.0.1:8080/chat/",
    Zone.EDUCATION: "http://127.0.0.1:8080/education/",
    Zone.HEALTH:    "http://127.0.0.1:8080/health/",
    Zone.RESEARCH:  "http://127.0.0.1:8080/research/",
    Zone.PRESS:     "http://127.0.0.1:8080/press/",
    Zone.WISDOM:    "http://127.0.0.1:8080/wisdom/",
    Zone.SOCIETY:   "http://127.0.0.1:8080/society/",
    Zone.COHORT:    "http://127.0.0.1:8080/cohort/",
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

# Zones whose roles are NOT offered at signup. The root zone's two roles
# (admin, staff) are either superuser-only or require an existing admin to
# grant, so they never appear in the picker.
SIGNUP_EXCLUDED_ZONES = {Zone.ROOT}


def signup_zones() -> list[dict]:
    """Everything the signup form needs, per zone, in canonical order.

    Each entry:
        {
          "slug":         zone slug (e.g. "education"),
          "label":        zone label ("Education"),
          "tagline":      one-liner ("Learn, teach, credential."),
          "url":          canonical subdomain URL,
          "roles":        [ {slug, label, description, requires_approval, level}, ...],
          "default_role": the lowest-privilege auto role — pre-selected
        }

    Skips SIGNUP_EXCLUDED_ZONES and any zone with no signup-eligible roles.
    """
    out = []
    for zone in Zone:
        if zone in SIGNUP_EXCLUDED_ZONES:
            continue
        roles = signup_roles(zone)
        if not roles:
            continue
        out.append({
            "slug":         zone.value,
            "label":        zone.label,
            "tagline":      ZONE_TAGLINES.get(zone, ""),
            "url":          ZONE_URLS.get(zone, "#"),
            "roles":        roles,
            "default_role": default_signup_role(zone),
        })
    return out


def all_signup_role_slugs(zone: str) -> set[str]:
    """Every role slug a user may request in `zone` (excludes superuser-only)."""
    return {r["slug"] for r in signup_roles(zone)}
