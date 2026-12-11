"""In-browser editing of taxonomy.json (for dashboards)."""

import json
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST


def _taxonomy_path() -> Path:
    return Path(settings.BASE_DIR) / "taxonomy.json"


def _require_author(user):
    if user.primary_role not in ("program_director", "admin"):
        raise Http404


@login_required
def taxonomy_editor(request):
    _require_author(request.user)
    p = _taxonomy_path()
    if not p.exists():
        return render(
            request,
            "education/taxonomy/editor.html",
            {
                "taxonomy_json": json.dumps(
                    {"version": 1, "root": {"children": []}}, indent=2
                ),
                "source": "(new)",
            },
        )
    data = p.read_text(encoding="utf-8")
    return render(
        request,
        "education/taxonomy/editor.html",
        {
            "taxonomy_json": data,
            "source": str(p),
        },
    )


@login_required
@require_POST
def taxonomy_save(request):
    _require_author(request.user)
    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError as e:
        return JsonResponse({"error": f"Invalid JSON: {e}"}, status=400)

    p = _taxonomy_path()
    p.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    messages.success(
        request,
        "taxonomy.json updated. Run build-tree and make-landing-pages to apply.",
    )
    return JsonResponse({"ok": True, "path": str(p)})


# education/views_taxonomy.py — add this view
from django.core.management import call_command
from django.http import JsonResponse
from django.views.decorators.http import require_POST


@login_required
@require_POST
def taxonomy_apply(request):
    """Called by the dashboard's "Apply taxonomy" button.

    Rebuilds the tree, regenerates landing pages, then re-ingests into the
    DB — the same three-step pipeline a developer would run manually.
    """
    _require_author(request.user)
    try:
        call_command("build-tree", stdout=open(os.devnull, "w"))
        call_command(
            "make-landing-pages",
            root=settings.CATALOG_ROOT,
            stdout=open(os.devnull, "w"),
        )
        call_command(
            "deploy-catalog",
            settings.CATALOG_ROOT,
            slug="main",
            institution="trustopen",
            no_pipeline=True,
            publish=True,
            stdout=open(os.devnull, "w"),
        )
        return JsonResponse({"ok": True})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)
