# config/context_processors.py
import os

from django.urls import NoReverseMatch, reverse

from accounts.zones import ZONE_TAGLINES, Zone

# config/context_processors.py — additions only
from collections import defaultdict

from accounts.zones import ROLES, ZONE_TAGLINES, Zone
from accounts.zone_apps import mark_current, resolve_zone_apps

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



def _extract_cohort_slug(request):
    """Cohort slug from the URL, when we're inside a cohort page."""
    match = getattr(request, "resolver_match", None)
    if not match:
        return None
    if match.app_name == "cohort":
        return match.kwargs.get("slug")
    return None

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
    # ---- Zone apps dropdown data ----
    zone_apps = mark_current(
        resolve_zone_apps(slug, user=request.user),
        request.path,
    )

    cohort_slug = _extract_cohort_slug(request)
    zone_apps = mark_current(
        resolve_zone_apps(slug, user=request.user, cohort_slug=cohort_slug),
        request.path,
    )
        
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

    current_zone_data  = next((z for z in role_status if z["slug"] == slug), None)
    current_zone_roles = current_zone_data["roles"] if current_zone_data else []
    # Root (or any zone without roles) → empty. Expose a flag so the
    # template can render a helpful hint instead of a blank panel.
    current_zone_approved_count = sum(
        1 for r in current_zone_roles if r["status"] == "approved"
    )
    
    current_zone_has_roles = bool(current_zone_roles)

    return {
        "TO_SERVICE_SLUG":                slug,
        "TO_SERVICE_NAME":                "TrustOpen",
        "TO_SERVICE_ACCENT":              current["label"],
        "TO_SERVICE_TAGLINE":             current["tagline"],
        "TO_ZONES":                       zones,
        "TO_ROLE_STATUS_BY_ZONE":         role_status,
        "TO_CURRENT_ZONE_ROLES":          current_zone_roles,
        "TO_CURRENT_ZONE_HAS_ROLES":      current_zone_has_roles,
        "TO_CURRENT_ZONE_APPROVED_COUNT": current_zone_approved_count,
        "TO_ZONE_APPS":                   zone_apps,
    }


def _zone_roles_for(zone):
    """Return the roles dict for a zone, tolerating every key form ROLES
    might use: the enum member, its .value, its .name, or a case-folded
    variant. Empty dict if none match."""
    from accounts.zones import ROLES

    candidates = [zone, zone.value, zone.name,
                  zone.value.lower(), zone.name.lower(),
                  zone.label, zone.label.lower()]
    for key in candidates:
        roles = ROLES.get(key)
        if roles:
            return roles

    # Flat structure fallback: ROLES = {role_slug: {..., "zone": "health"}}
    # or {role_slug: {..., "zone": Zone.HEALTH}}.
    flat = {}
    for role_slug, meta in (ROLES or {}).items():
        if not isinstance(meta, dict):
            continue
        mz = meta.get("zone")
        mz_val = mz.value if hasattr(mz, "value") else (mz or "")
        if mz_val == zone.value or mz_val == zone.name or mz == zone:
            flat[role_slug] = meta
    return flat


def _role_status_by_zone(user):
    """Per-zone role list with status for the roles dropdown."""
    from collections import defaultdict
    from accounts.models import UserRole

    is_auth = getattr(user, "is_authenticated", False)

    by_zone = defaultdict(lambda: {"approved": set(), "pending": set()})
    if is_auth:
        for r in UserRole.objects.filter(user=user).values("zone", "role", "status"):
            if r["status"] == "approved":
                by_zone[r["zone"]]["approved"].add(r["role"])
            elif r["status"] == "pending":
                by_zone[r["zone"]]["pending"].add(r["role"])

    status_order = {"approved": 0, "pending": 1, "available": 2}
    out = []
    for zone in Zone:
        zone_roles = _zone_roles_for(zone)
        approved = by_zone[zone.value]["approved"]
        pending  = by_zone[zone.value]["pending"]

        roles = []
        for rslug, meta in zone_roles.items():
            if not isinstance(meta, dict):
                # tolerate tuple/list values: (label, approval, level)
                try:
                    meta = {
                        "label":    meta[0] if len(meta) > 0 else rslug,
                        "approval": meta[1] if len(meta) > 1 else "admin",
                        "level":    meta[2] if len(meta) > 2 else None,
                    }
                except (TypeError, IndexError):
                    meta = {"label": rslug, "approval": "admin", "level": None}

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
            "slug":         zone.value,
            "label":        zone.label,
            "tagline":      ZONE_TAGLINES.get(zone, ""),
            "roles":        roles,
            "has_approved": bool(approved),
            "has_pending":  bool(pending),
        })
    return out

