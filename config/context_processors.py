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
    print(f"trustopen_platform: slug={slug}, current={current}, zones={zones}")
    return {
        "TO_SERVICE_SLUG":    slug,
        "TO_SERVICE_NAME":    "TrustOpen",
        "TO_SERVICE_ACCENT":  current["label"],
        "TO_SERVICE_TAGLINE": current["tagline"],
        "TO_ZONES":           zones,
    }