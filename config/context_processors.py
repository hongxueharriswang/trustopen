"""TrustOpen platform context — brand identity, zone switcher, cross-zone SSO.

Injected into every template render by `config.settings.TEMPLATES`. Reads
`TRUSTOPEN_ZONE` from the process environment (set per systemd unit) to
determine which zone this process is running.
"""
from __future__ import annotations

from accounts.zones import Zone, ZONE_URLS, ZONE_TAGLINES


# Brand identity per zone. `slug` matches Zone; `label` is the display
# name shown after "TrustOpen"; `color` is the accent used for the brand
# mark, buttons, and links on that zone's pages.
ZONE_BRANDS: dict[str, dict[str, str]] = {
    "root": {
        "label": "TrustOpen",
        "accent": "",
        "tagline": "One identity, many zones",
        "color": "#1E3A8A",
    },
    "chat": {
        "label": "Chat",
        "accent": "Chat",
        "tagline": "Private AI chat",
        "color": "#1E3A8A",
    },
    "wisdom": {
        "label": "Wisdom",
        "accent": "Wisdom",
        "tagline": "Human + AI wisdom",
        "color": "#B45309",
    },
    "society": {
        "label": "Society",
        "accent": "Society",
        "tagline": "Civic participation & governance",
        "color": "#15803D",
    },
    "research": {
        "label": "Research",
        "accent": "Research",
        "tagline": "The research lifecycle, human + AI",
        "color": "#4338CA",
    },
    "health": {
        "label": "Health",
        "accent": "Health",
        "tagline": "Care, wellness, prevention",
        "color": "#0891B2",
    },
    "press": {
        "label": "Press",
        "accent": "Press",
        "tagline": "Open publishing for a wider public",
        "color": "#111827",
    },
    "cohort": {
        "label": "Cohort",
        "accent": "Cohort",
        "tagline": "Communities that organize",
        "color": "#7C3AED",
    },
    "education": {
        "label": "Education",
        "accent": "Education",
        "tagline": "Learn, teach, credential",
        "color": "#1F4E8C",
    },
}


def trustopen_platform(request):
    """Template context for every zone's pages.

    Provides:
        TO_SERVICE_SLUG        "wisdom" | "root" | ...
        TO_SERVICE_NAME        "TrustOpen"          (left half of brand)
        TO_SERVICE_ACCENT      "Wisdom" | ""        (right half of brand)
        TO_SERVICE_TAGLINE     "Human + AI wisdom"
        TO_ZONE_COLOR          "#B45309"
        TO_VERSION             "1.0.0"
        TO_HOME_URL            "https://trustopen.org/"
        TO_ZONES               [ {slug, label, url, tagline, is_current,
                                 can_enter}, ... ]   (for the switcher)
    """
    from config.settings import TRUSTOPEN_ZONE
    zone = TRUSTOPEN_ZONE or "root"
    brand = ZONE_BRANDS.get(zone, ZONE_BRANDS["root"])

    user = getattr(request, "user", None)
    zones_for_switcher: list[dict] = []

    for z in Zone:
        if z == Zone.ROOT:
            continue
        can_enter = False
        if user and user.is_authenticated:
            try:
                can_enter = user.zone_role(z.value) is not None
            except Exception:
                can_enter = False
        zones_for_switcher.append({
            "slug":       z.value,
            "label":      z.label,
            "url":        ZONE_URLS.get(z, "#"),
            "tagline":    ZONE_TAGLINES.get(z, ""),
            "is_current": z.value == zone,
            "can_enter":  can_enter,
        })

    return {
        "TO_SERVICE_SLUG":   zone,
        "TO_SERVICE_NAME":   "TrustOpen",
        "TO_SERVICE_ACCENT": brand["accent"],
        "TO_SERVICE_TAGLINE": brand["tagline"],
        "TO_ZONE_COLOR":     brand["color"],
        "TO_VERSION":        "1.0.0",
        "TO_HOME_URL":       ZONE_URLS.get(Zone.ROOT, "/"),
        "TO_ZONES":          zones_for_switcher,
    }