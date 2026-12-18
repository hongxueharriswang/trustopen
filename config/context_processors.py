# config/context_processors.py
import os

from django.urls import NoReverseMatch, reverse

from accounts.zones import ZONE_TAGLINES, Zone

# Build a flat list of zone records once at import time.
# Zone is a TextChoices enum — iterate it directly.
_ZONES = [
    {
        "slug":    zone.value,
        "label":   zone.label,
        "tagline": ZONE_TAGLINES.get(zone, ""),
    }
    for zone in Zone
]
_ZONE_SLUGS   = frozenset(z["slug"] for z in _ZONES)
_ZONES_BY_SLUG = {z["slug"]: z for z in _ZONES}


def _active_zone_slug(request):
    """
    Derive the active zone from the resolved URL's app_name.

    Every zone app declares app_name in its urls.py, so
    request.resolver_match.app_name equals the zone slug for any
    request routed through that app. Cross-cutting pages
    (/accounts/, /admin/), error pages, and unresolved requests
    fall back to TRUSTOPEN_ZONE (default "root").
    """
    match = getattr(request, "resolver_match", None)
    app_name = match.app_name if match else None
    if app_name in _ZONE_SLUGS:
        return app_name
    return os.environ.get("TRUSTOPEN_ZONE", "root")


def _zone_url(slug):
    """
    URL to enter a zone.

    Uses reverse("<slug>:home") when the zone declares a home URL.
    Falls back to the canonical path (/ for root, /<slug>/ otherwise).
    """
    try:
        return reverse(f"{slug}:home")
    except NoReverseMatch:
        return "/" if slug == "root" else f"/{slug}/"


def trustopen_platform(request):
    slug    = _active_zone_slug(request)
    current = _ZONES_BY_SLUG.get(slug) or _ZONES[0]

    zones = []
    for z in _ZONES:
        can_enter = False
        if request.user.is_authenticated:
            can_enter = request.user.zone_role(z["slug"]) is not None
        zones.append({
            **z,
            "url":        _zone_url(z["slug"]),
            "is_current": z["slug"] == slug,
            "can_enter":  can_enter,
        })

    role_status = (
        _role_status_by_zone(request.user)
        if request.user.is_authenticated
        else []
    )

    current_zone_data = next(
        (z for z in role_status if z["slug"] == slug), None
    )
    current_zone_roles = current_zone_data["roles"] if current_zone_data else []
    current_zone_approved_count = sum(
        1 for r in current_zone_roles if r["status"] == "approved"
    )

    return {
        "TO_SERVICE_SLUG":                slug,
        "TO_SERVICE_NAME":                "TrustOpen",
        "TO_SERVICE_ACCENT":              current["label"],
        "TO_SERVICE_TAGLINE":             current["tagline"],
        "TO_ZONES":                       zones,
        "TO_CURRENT_ZONE_URL":            _zone_url(slug),
        "TO_ROLE_STATUS_BY_ZONE":         role_status,
        "TO_CURRENT_ZONE_ROLES":          current_zone_roles,
        "TO_CURRENT_ZONE_APPROVED_COUNT": current_zone_approved_count,
    }

# config/context_processors.py — additions only
from collections import defaultdict

from accounts.zones import ROLES, ZONE_TAGLINES, Zone


def _role_status_by_zone(user):
    """Per-zone list of roles with their status for the roles dropdown.

    Returns [{slug, label, tagline, roles: [{slug, label, status, approval, level}],
              has_approved, has_pending}, …] — one entry per Zone, ordered as
    Zone.choices declares them. Anonymous users get the "available" list only.
    """
    is_auth = getattr(user, "is_authenticated", False)

    by_zone = defaultdict(lambda: {"approved": set(), "pending": set()})
    if is_auth:
        from accounts.models import UserRole
        for r in UserRole.objects.filter(user=user).values("zone", "role", "status"):
            if r["status"] == "approved":
                by_zone[r["zone"]]["approved"].add(r["role"])
            elif r["status"] == "pending":
                by_zone[r["zone"]]["pending"].add(r["role"])

    status_order = {"approved": 0, "pending": 1, "available": 2}
    out = []
    for zone in Zone:
        slug = zone.value
        zone_roles = ROLES.get(zone, {}) or ROLES.get(slug, {})
        approved = by_zone[slug]["approved"]
        pending  = by_zone[slug]["pending"]

        roles = []
        for rslug, meta in zone_roles.items():
            if rslug in approved:
                status = "approved"
            elif rslug in pending:
                status = "pending"
            else:
                status = "available"
            roles.append({
                "slug":     rslug,
                "label":    meta.get("label", rslug.replace("-", " ").title()),
                "status":   status,
                "approval": meta.get("approval", "admin"),
                "level":    meta.get("level"),
            })
        roles.sort(key=lambda r: (status_order[r["status"]], -(r["level"] or 0)))

        out.append({
            "slug":         slug,
            "label":        zone.label,
            "tagline":      ZONE_TAGLINES.get(zone, ""),
            "roles":        roles,
            "has_approved": bool(approved),
            "has_pending":  bool(pending),
        })
    return out

