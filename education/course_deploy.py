"""
Shared Course-row creation for directory-based deployment commands.

Both ``deploy-course`` and ``copy-courses`` need the same row shape so
that a course created by either path looks identical in the catalog.
Structure/asset ingestion lives in ``deploy-course`` only.
"""
import re
from html import unescape
from pathlib import Path

from django.utils import timezone

from .models import Course

_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)


def detect_title(src: Path) -> str:
    """Fallback title: <title> or <h1> from index.html, else empty."""
    index = src / "index.html"
    if not index.exists():
        return ""
    text = index.read_text(encoding="utf-8", errors="ignore")
    for rx in (_TITLE_RE, _H1_RE):
        m = rx.search(text)
        if m:
            return unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()[:200]
    return ""


def create_course_row(
    src: Path,
    *,
    code: str,
    title: str = "",
    tagline: str = "",
    discipline: str = "",
    subject: str = "",
    institution=None,
    professor=None,
    entry_point: str = "index.html",
    is_published: bool = True,
):
    """Create or update a Course row from a directory.

    Returns (course, created), matching Course.objects.update_or_create().
    """
    if not title:
        title = detect_title(src) or code.replace("-", " ").replace("_", " ").title()

    return Course.objects.update_or_create(
        code=code,
        defaults={
            "title": title,
            "tagline": tagline,
            "discipline": discipline,
            "subject": subject,
            "institution": institution,
            "professor": professor,
            "is_deployed": True,
            "deployed_at": timezone.now(),
            "entry_point": entry_point,
            "is_published": is_published,
        },
    )