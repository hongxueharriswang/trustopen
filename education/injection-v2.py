"""
Server-side HTML post-processor for served course pages.

Two responsibilities:
  1. Rewrite root-relative links (href="/foo") to be course-relative
     (/education/course/<code>/foo) so authored HTML that assumes
     it lives at "/" still works.
  2. Inject the TrustOpen toolbar bootstrap: a JSON context block plus
     the toolbar CSS/JS. The toolbar reads the JSON at boot and
     renders the app dock with per-course links.
"""
import json
import re

from django.conf import settings
from django.middleware.csrf import get_token
from django.urls import NoReverseMatch, reverse

# ---------------------------------------------------------------------------
# Toolbar apps — order matters, it's the render order in the dock.
# Each entry: (id, label, icon, url_name, kwargs_builder)
#   url_name: a URL name that resolves via reverse() — omitted if absent.
#   kwargs_builder: fn(course) → dict of URL kwargs. Return {} for no args.
# ---------------------------------------------------------------------------
_TOOLBAR_APPS = [
    ("ai-tutor",     "AI Tutor",    "🤖", "education:ai_tutor",         lambda c: {}),
    ("forum",        "Forum",       "💬", "education:forum_list",      lambda c: {}),
    ("classroom",    "Classroom",   "🎥", "education:classroom_home",  lambda c: {}),
    ("assignments",  "Assignments", "📝", "education:assignments_home", lambda c: {}),
    ("peer-review",  "Peer Review", "🔍", "education:peer_review_home", lambda c: {}),
    ("advising",     "Advising",    "🎓", "education:advising_home",   lambda c: {}),
    ("progress",     "My Progress", "📊", "education:learner_dashboard", lambda c: {}),
]


def _try_reverse(name, kwargs=None):
    try:
        return reverse(name, kwargs=kwargs or {})
    except NoReverseMatch:
        return ""


def _build_apps(course):
    """Return the list of app links the current course can reach."""
    apps = []
    for app_id, label, icon, url_name, kwargs_fn in _TOOLBAR_APPS:
        url = _try_reverse(url_name, kwargs_fn(course))
        if not url:
            continue
        # Append ?course=<code> so the destination view knows which
        # course the user came from. Simple apps ignore the extra param;
        # course-scoped views (forum, assignments) use it as the anchor.
        sep = "&" if "?" in url else "?"
        apps.append({
            "id":    app_id,
            "label": label,
            "icon":  icon,
            "url":   f"{url}{sep}course={course.code}",
        })
    return apps


def build_toolbar_context(request, course):
    """Build the JSON-serialisable context the toolbar reads at boot."""
    user = request.user
    return {
        "course": {
            "code":  course.code,
            "title": course.title,
        },
        "user": {
            "authenticated": user.is_authenticated,
            "id":            user.pk if user.is_authenticated else None,
            "username":      user.get_username() if user.is_authenticated else None,
        },
        "apps":      _build_apps(course),
        "csrf":      get_token(request),
        "staticUrl": settings.STATIC_URL.rstrip("/") + "/",
        "urls": {
            "ai_chat_ws": _try_reverse("education:ai_tutor_ws") or "",
            "ai_chat_api": _try_reverse("education:ai_tutor_chat") or "",
        },
        "debug": settings.DEBUG,
    }


def _rewrite_root_relative(html, course_prefix):
    """
    Convert root-relative href="/foo" into course-relative
    href="/education/course/<code>/foo". Leaves alone:
      - http:// / https:// / //  (external)
      - data: / mailto: / javascript: / #  (in-page / inline)
      - /education/...  (explicitly absolute — author intent)
      - anything already prefixed with course_prefix
      - relative paths (browser resolves against current URL)
    """
    def repl(match):
        attr, quote, target = match.groups()
        if not target or target.startswith("#"):
            return match.group(0)
        low = target.lower()
        if low.startswith(("http://", "https://", "//", "data:", "mailto:", "javascript:")):
            return match.group(0)
        if target.startswith(course_prefix):
            return match.group(0)
        if target.startswith("/education/"):
            return match.group(0)
        if target.startswith("/"):
            return f'{attr}={quote}{course_prefix}{target.lstrip("/")}{quote}'
        return match.group(0)

    return re.sub(
        r'(href|src)=(["\'])([^"\']*?)\2',
        repl,
        html,
        flags=re.IGNORECASE,
    )


def _inject_toolbar(html, context):
    """Insert the bootstrap JSON + toolbar assets before </body>. Idempotent."""
    if "trustopen-toolbar-bootstrap" in html:
        return html

    payload = (
        f'<script id="trustopen-toolbar-bootstrap" '
        f'type="application/json">{json.dumps(context)}</script>\n'
        f'<link rel="stylesheet" '
        f'href="{context["staticUrl"]}css/toolbar.css">\n'
        f'<script defer '
        f'src="{context["staticUrl"]}js/toolbar.js"></script>\n'
    )

    # Prefer </body>; fall back to end of document.
    m = re.search(r"</body\s*>", html, re.IGNORECASE)
    if m:
        return html[:m.start()] + payload + html[m.start():]
    return html + payload


def transform_html(raw_html, request, course, path):
    """Main entry: rewrite links + inject toolbar. Returns a str."""
    course_prefix = f"/education/course/{course.code}/"
    html = _rewrite_root_relative(raw_html, course_prefix)
    context = build_toolbar_context(request, course)
    html = _inject_toolbar(html, context)
    return html