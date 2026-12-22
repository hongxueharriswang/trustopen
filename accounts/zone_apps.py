"""
Registry of applications per zone, consumed by the top-nav Apps dropdown.

Each zone maps to a list of ``(stage_label, [app, ...])`` tuples. An app:

    {
        "slug":              "portal",             # unique within the zone
        "label":             "My Health",          # display text
        "url":               "/health/me/",        # fallback URL (literal)
        "url_name":          "health:portal",      # optional — preferred (reverse())
        "url_kwargs":        {},                   # optional — passed to reverse()
        "url_template":      "/health/me/",        # optional — format() template with {cohort}
        "cohort_scoped":     False,                # resolve using URL's cohort slug
        "accent":            "#0891B2",            # hex colour
        "icon":              "🩺",                 # emoji, optional
        "description":       "Personal health…",   # tooltip, optional
        "requires_auth":     True,                 # hide from anonymous users
        "requires_role":     "patient",            # one role (string)
        "requires_any_role": ["provider", "clinician"],  # list — any match grants
    }

Role checks use ``user.has_zone_role(<current zone slug>, <role slug>)``.
If a role slug doesn't exist in ``accounts.zones.ROLES`` the check returns
False and the app is hidden — safe default; add the role to ROLES or the
app becomes visible when the user has it.
"""
from django.urls import NoReverseMatch, reverse


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
ZONE_APPS: dict[str, list[tuple[str, list[dict]]]] = {

    # ---- Root -------------------------------------------------------------
    "root": [
        ("Platform", [
            {"slug": "zones",     "label": "Zones",     "url_name": "root:zones",
             "accent": "#1E3A8A", "icon": "🌐"},
            {"slug": "roles",     "label": "Roles",     "url_name": "root:roles",
             "accent": "#1E3A8A", "icon": "🎭"},
            {"slug": "profile",   "label": "Profile",   "url_name": "accounts:profile",
             "accent": "#1E3A8A", "icon": "👤", "requires_auth": True},
            {"slug": "approvals", "label": "Approvals", "url_name": "root:approvals",
             "accent": "#DC2626", "icon": "✅",
             "requires_any_role": ["admin", "platform_admin"]},
        ]),
    ],

    # ---- Chat -------------------------------------------------------------
    "chat": [
        ("Chat", [
            {"slug": "new-chat", "label": "New Chat", "url": "/chat/",
             "accent": "#2563EB", "icon": "✨"},
            {"slug": "sessions", "label": "Sessions", "url": "/chat/sessions/",
             "accent": "#2563EB", "icon": "📋", "requires_auth": True},
        ]),
    ],

    # ---- Education ---------------------------------------------------------
    # TODO: collect and organize the education apps (catalog, learner
    # dashboard, authoring, programs, classroom, credentials …). Leave
    # empty until then — the dropdown auto-hides when the list is empty.
    "education": [],

    # ---- Health ------------------------------------------------------------
    "health": [
        ("Prevent", [
            {"slug": "portal",    "label": "My Health",    "url": "/health/me/",
             "accent": "#0891B2", "icon": "🩺", "requires_auth": True},
            {"slug": "assistant", "label": "AI Assistant", "url": "/health/assistant/",
             "accent": "#059669", "icon": "🤖"},
            {"slug": "wellness",  "label": "Wellness",     "url": "/health/wellness/",
             "accent": "#0891B2", "icon": "🌱"},
        ]),
        ("Care", [
            {"slug": "clinic",       "label": "Virtual Care",      "url": "/health/clinic/",
             "accent": "#0891B2", "icon": "🏥", "requires_auth": True},
            {"slug": "coordination", "label": "Care Coordination", "url": "/health/coordination/",
             "accent": "#059669", "icon": "🤝", "requires_auth": True},
        ]),
        ("Manage", [
            {"slug": "chronic",   "label": "Chronic Care", "url": "/health/chronic/",
             "accent": "#0891B2", "icon": "💊", "requires_auth": True},
            {"slug": "precision", "label": "Precision",    "url": "/health/precision/",
             "accent": "#059669", "icon": "🧬", "requires_auth": True},
        ]),
        ("Support", [
            {"slug": "mental",    "label": "Mental Health", "url": "/health/mental-health/",
             "accent": "#059669", "icon": "🧠"},
            {"slug": "knowledge", "label": "Knowledge",     "url": "/health/knowledge/",
             "accent": "#0891B2", "icon": "📚"},
        ]),
        ("Research", [
            {"slug": "public", "label": "Public Health",   "url": "/health/public-health/",
             "accent": "#0891B2", "icon": "🌍"},
            {"slug": "trials", "label": "Clinical Trials", "url": "/health/trials/",
             "accent": "#059669", "icon": "🔬"},
        ]),
        ("Portal", [
            {"slug": "provider", "label": "Provider Portal", "url": "/health/provider/",
             "accent": "#DC2626", "icon": "🩺",
             "requires_any_role": ["provider", "clinician", "physician"]},
        ]),
    ],

    # ---- Research ----------------------------------------------------------
    "research": [
        ("Discover", [
            {"slug": "opportunities", "label": "Opportunities", "url": "/research/opportunities/",
             "accent": "#EA580C", "icon": "🎯"},
            {"slug": "literature",    "label": "Literature",    "url": "/research/literature/",
             "accent": "#EA580C", "icon": "📖"},
            {"slug": "funding",       "label": "Funding",       "url": "/research/funding/",
             "accent": "#EA580C", "icon": "💰"},
        ]),
        ("Build", [
            {"slug": "team",      "label": "Team",      "url": "/research/team/",
             "accent": "#EA580C", "icon": "👥", "requires_auth": True},
            {"slug": "proposals", "label": "Proposals", "url": "/research/proposals/",
             "accent": "#EA580C", "icon": "📝", "requires_auth": True},
            {"slug": "projects",  "label": "Projects",  "url": "/research/projects/",
             "accent": "#EA580C", "icon": "📁", "requires_auth": True},
        ]),
        ("Do", [
            {"slug": "data",      "label": "Data",          "url": "/research/data/",
             "accent": "#EA580C", "icon": "🗃️", "requires_auth": True},
            {"slug": "ai",        "label": "AI Assistants", "url": "/research/ai/",
             "accent": "#EA580C", "icon": "🤖", "requires_auth": True},
            {"slug": "integrity", "label": "Integrity",     "url": "/research/integrity/",
             "accent": "#EA580C", "icon": "⚖️"},
        ]),
        ("Share", [
            {"slug": "publications", "label": "Publications", "url": "/research/publications/",
             "accent": "#EA580C", "icon": "📄"},
            {"slug": "review",       "label": "Peer Review",  "url": "/research/review/",
             "accent": "#EA580C", "icon": "🔍",
             "requires_any_role": ["reviewer", "researcher"]},
            {"slug": "impact",       "label": "Impact",       "url": "/research/impact/",
             "accent": "#EA580C", "icon": "📈"},
        ]),
        ("Portals", [
            {"slug": "funding_portal", "label": "Funding Portal",
             "url": "/research/portals/funding/",
             "accent": "#EA580C", "icon": "💼",
             "requires_any_role": ["researcher", "funding_admin"]},
            {"slug": "admin_portal",   "label": "Admin Portal",
             "url": "/research/portals/admin/",
             "accent": "#EA580C", "icon": "🔧",
             "requires_any_role": ["admin"]},
        ]),
    ],

    # ---- Press -------------------------------------------------------------
    "press": [
        ("Publishing", [
            {"slug": "journals",    "label": "Journals",    "url": "/press/journals/",
             "accent": "#991B1B", "icon": "📓"},
            {"slug": "conferences", "label": "Conferences", "url": "/press/conferences/",
             "accent": "#991B1B", "icon": "🎤"},
            {"slug": "news",        "label": "News",        "url": "/press/news/",
             "accent": "#111827", "icon": "📰"},
            {"slug": "books",       "label": "Books",       "url": "/press/books/",
             "accent": "#991B1B", "icon": "📚"},
            {"slug": "magazines",   "label": "Magazines",   "url": "/press/magazines/",
             "accent": "#111827", "icon": "📖"},
        ]),
        ("Knowledge", [
            {"slug": "research",  "label": "Research→Public", "url": "/press/dissemination/",
             "accent": "#CA8A04", "icon": "🔬"},
            {"slug": "education", "label": "Education",       "url": "/press/education/",
             "accent": "#111827", "icon": "🎓"},
            {"slug": "creative",  "label": "Creative",        "url": "/press/creative/",
             "accent": "#991B1B", "icon": "🎨"},
            {"slug": "community", "label": "Community",       "url": "/press/community/",
             "accent": "#111827", "icon": "🤝"},
        ]),
    ],

    # ---- Society -----------------------------------------------------------
    "society": [
        ("Civic", [
            {"slug": "consultations", "label": "Consultations", "url": "/society/consultations/",
             "accent": "#15803D", "icon": "💬"},
            {"slug": "policies",      "label": "Policy",        "url": "/society/policies/",
             "accent": "#0369A1", "icon": "📋"},
            {"slug": "legislation",   "label": "Legislation",   "url": "/society/legislation/",
             "accent": "#7C3AED", "icon": "⚖️"},
            {"slug": "budgets",       "label": "Budgets",       "url": "/society/budgets/",
             "accent": "#CA8A04", "icon": "💵"},
        ]),
        ("Institutions", [
            {"slug": "universities",  "label": "Universities",  "url": "/society/universities/",
             "accent": "#0891B2", "icon": "🎓"},
            {"slug": "organizations", "label": "Organizations", "url": "/society/organizations/",
             "accent": "#15803D", "icon": "🏛️"},
        ]),
        ("Accountability", [
            {"slug": "justice",    "label": "Justice",    "url": "/society/justice/",
             "accent": "#B91C1C", "icon": "⚖️"},
            {"slug": "oversight",  "label": "Oversight",  "url": "/society/oversight/",
             "accent": "#0F766E", "icon": "👁️"},
            {"slug": "innovation", "label": "Innovation", "url": "/society/innovation/",
             "accent": "#7C3AED", "icon": "💡"},
        ]),
    ],

    # ---- Cohort ------------------------------------------------------------
    # Cohort-scoped apps resolve from the URL's cohort slug; when the user is
    # not on a cohort page (``/cohort/c/<slug>/…``) they are filtered out and
    # only the two top-level links remain.
    "cohort": [
        ("Cohorts", [
            {"slug": "my-cohorts", "label": "My Cohorts", "url": "/cohort/my/",
             "accent": "#DB2777", "icon": "👥", "requires_auth": True},
            {"slug": "explore",    "label": "Explore",    "url": "/cohort/explore/",
             "accent": "#DB2777", "icon": "🔭"},
        ]),
        ("This Cohort", [
            {"slug": "dashboard", "label": "Dashboard", "url_name": "cohort:cohort-detail",
             "cohort_scoped": True, "accent": "#DB2777", "icon": "📊", "requires_auth": True},
            {"slug": "members",   "label": "Members", "url_name": "cohort:cohort-members",
             "cohort_scoped": True, "accent": "#DB2777", "icon": "👥", "requires_auth": True},
            {"slug": "events",    "label": "Events", "url_name": "cohort:cohort-events",
             "cohort_scoped": True, "accent": "#DB2777", "icon": "📅", "requires_auth": True},
            {"slug": "polls",     "label": "Polls", "url_name": "cohort:cohort-polls",
             "cohort_scoped": True, "accent": "#DB2777", "icon": "🗳️", "requires_auth": True},
            {"slug": "projects",  "label": "Projects", "url_name": "cohort:cohort-projects",
             "cohort_scoped": True, "accent": "#DB2777", "icon": "📁", "requires_auth": True},
            {"slug": "documents", "label": "Docs", "url_name": "cohort:cohort-documents",
             "cohort_scoped": True, "accent": "#DB2777", "icon": "📄", "requires_auth": True},
        ]),
    ],

    # ---- Wisdom ------------------------------------------------------------
    "wisdom": [
        ("Wisdom", [
            {"slug": "truth",     "label": "The Truth",         "url": "/wisdom/truth/",
             "accent": "#7C2D12", "icon": "🔍"},
            {"slug": "answers",   "label": "The Best Answer",   "url": "/wisdom/answers/",
             "accent": "#B45309", "icon": "💡"},
            {"slug": "design",    "label": "The Best Design",   "url": "/wisdom/design/",
             "accent": "#D97706", "icon": "🎨"},
            {"slug": "speeches",  "label": "The Best Speech",   "url": "/wisdom/speeches/",
             "accent": "#8B5CF6", "icon": "🎤"},
            {"slug": "solutions", "label": "The Best Solution", "url": "/solutions/",
             "accent": "#EF4444", "icon": "🔧"},
        ]),
    ],
}


# ---------------------------------------------------------------------------
# Resolution
# ---------------------------------------------------------------------------

def _user_has_any_role(user, zone_slug, roles) -> bool:
    if not (user and user.is_authenticated):
        return False
    return any(user.has_zone_role(zone_slug, r) for r in roles)


def _resolve_app(app, zone_slug, user, cohort_slug=None):
    """Return the app dict with 'url' populated, or None to hide it."""
    out = dict(app)

    # 1. Auth gate
    if out.get("requires_auth") and not (user and user.is_authenticated):
        return None

    # 2. Role gate — requires_any_role (list) or requires_role (string)
    role_list = out.get("requires_any_role")
    if not role_list and out.get("requires_role"):
        role_list = [out["requires_role"]]
    if role_list:
        if not _user_has_any_role(user, zone_slug, role_list):
            return None

    # 3. Cohort-scoped resolution
    if out.get("cohort_scoped"):
        if not cohort_slug:
            return None
        if out.get("url_name"):
            try:
                out["url"] = reverse(out["url_name"], kwargs={"slug": cohort_slug})
                return out
            except NoReverseMatch:
                pass
        if out.get("url_template"):
            out["url"] = out["url_template"].format(cohort=cohort_slug)
            return out
        return None

    # 4. Normal resolution — url_name (preferred), then url (fallback)
    if out.get("url_name"):
        try:
            out["url"] = reverse(
                out["url_name"],
                args=out.get("url_args") or (),
                kwargs=out.get("url_kwargs") or {},
            )
            return out
        except NoReverseMatch:
            pass
    if out.get("url"):
        return out
    return None


def resolve_zone_apps(slug: str, user=None, cohort_slug=None) -> list:
    """Return ``[(stage_label, [app dict]), …]`` with URLs resolved and
    gating applied. Empty stages are dropped."""
    out = []
    for stage, apps in ZONE_APPS.get(slug, []):
        resolved = []
        for app in apps:
            r = _resolve_app(app, slug, user, cohort_slug=cohort_slug)
            if r is not None:
                resolved.append(r)
        if resolved:
            out.append((stage, resolved))
    return out


def mark_current(zone_apps, current_path: str):
    """Tag the app whose URL is the longest prefix of ``current_path`` with
    ``is_current=True``. Returns a new structure."""
    candidates = []
    for _stage, apps in zone_apps:
        for app in apps:
            url = app.get("url", "")
            if not url or url == "#":
                continue
            url_norm = url if url.endswith("/") else url + "/"
            cur_norm = current_path if current_path.endswith("/") else current_path + "/"
            if cur_norm.startswith(url_norm):
                candidates.append((len(url_norm), url))
    best = max(candidates)[1] if candidates else None
    return [
        (stage, [{**a, "is_current": a.get("url") == best} for a in apps])
        for stage, apps in zone_apps
    ]