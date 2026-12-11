"""Role definitions for TrustOpen services.

This module is the single source of truth for:
  · What roles exist
  · Which roles require admin approval
  · The hierarchy used to compute a user's `primary_role`

Anything that needs to know "is this role privileged?" or "does this
role need approval?" should import from here, not hardcode strings.
"""

from django.db import models


class Role(models.TextChoices):
    LEARNER = "learner", "Learner"
    TUTOR = "tutor", "Tutor"
    MEDIA_PRODUCER = "media_producer", "Media Producer"
    EDUCATIONAL_DESIGNER = "educational_designer", "Educational Designer"
    INSTRUCTOR = "instructor", "Instructor"
    PROFESSOR = "professor", "Professor"
    PROGRAM_DIRECTOR = "program_director", "Program Director"
    ADMIN = "admin", "Administrator"


# ---- Roles available at signup / self-service request --------------------
# ADMIN is deliberately excluded — only grantable by an existing admin.
SIGNUP_ROLES = [
    Role.LEARNER,
    Role.TUTOR,
    Role.MEDIA_PRODUCER,
    Role.EDUCATIONAL_DESIGNER,
    Role.INSTRUCTOR,
    Role.PROFESSOR,
    Role.PROGRAM_DIRECTOR,
]


# ---- Roles that require admin approval before taking effect --------------
ROLES_REQUIRING_APPROVAL = {
    Role.INSTRUCTOR,
    Role.PROFESSOR,
    Role.PROGRAM_DIRECTOR,
}

ROLES_AUTO_APPROVED = set(SIGNUP_ROLES) - ROLES_REQUIRING_APPROVAL


# ---- Highest-privilege hierarchy ----------------------------------------
# When a user holds multiple approved roles, `primary_role` is set to
# the first role in this list they possess. Higher roles inherit the
# capabilities of lower roles.
ROLE_HIERARCHY = [
    Role.ADMIN,
    Role.PROGRAM_DIRECTOR,
    Role.PROFESSOR,
    Role.INSTRUCTOR,
    Role.TUTOR,
    Role.EDUCATIONAL_DESIGNER,
    Role.MEDIA_PRODUCER,
    Role.LEARNER,
]


# ---- Human-readable descriptions (used in signup form) ------------------
ROLE_DESCRIPTIONS = {
    Role.LEARNER: "Enroll in courses, take assessments, use the AI tutor.",
    Role.TUTOR: "Support learners, moderate discussions, mark assignments.",
    Role.MEDIA_PRODUCER: "Produce video, graphics, and multimedia for courses.",
    Role.EDUCATIONAL_DESIGNER: "Design learning activities and curriculum.",
    Role.INSTRUCTOR: "Deliver classes and grade assessments. (Requires approval.)",
    Role.PROFESSOR: "Author and own courses, approve grades. (Requires approval.)",
    Role.PROGRAM_DIRECTOR: "Lead academic programs and curricula. (Requires approval.)",
    Role.ADMIN: "Administrator with full platform access.",
}


# ---- Helpers ------------------------------------------------------------


def role_requires_approval(role: str) -> bool:
    """True if `role` must be approved by an admin before taking effect."""
    return role in ROLES_REQUIRING_APPROVAL


def effective_primary_role(role_list: list[str]) -> str:
    """Return the highest-privilege role from `role_list`, or LEARNER if
    the list is empty."""
    approved = set(role_list)
    for role in ROLE_HIERARCHY:
        if role in approved:
            return role
    return Role.LEARNER
