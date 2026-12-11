import asyncio
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum, Q
from django.http import Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone

from accounts.models import User
from .models import (
    Journal, Conference, Publication, PublicationVersion, Format,
    TrustIndicator, ReviewAssignment, ReviewReport, EditorialDecision,
    Citation, ImpactMetric, PublicationKind, PublicationState, TrustKind,
    ImpactCategory, ReviewModel,
)
from .ollama_client import OllamaClient
from .reputation import award, POINTS


RIBBON = [
    # (slug, label, url, accent)
    ("journals",     "Journals",     "/journals/",     "#111827"),
    ("conferences",  "Conferences",  "/conferences/",  "#991B1B"),
    ("news",         "News",         "/news/",         "#111827"),
    ("books",        "Books",        "/books/",        "#991B1B"),
    ("magazines",    "Magazines",    "/magazines/",    "#111827"),
    ("research",     "Research→Public","/dissemination/","#CA8A04"),
    ("education",    "Education",    "/education/",    "#111827"),
    ("creative",     "Creative",     "/creative/",     "#991B1B"),
    ("community",    "Community",    "/community/",    "#111827"),
]

KIND_MAP = {
    "journals":     PublicationKind.JOURNAL_ARTICLE,
    "conferences":  PublicationKind.CONFERENCE_PAPER,
    "news":         PublicationKind.NEWS,
    "books":        PublicationKind.BOOK,
    "magazines":    PublicationKind.MAGAZINE,
    "research":     PublicationKind.RESEARCH_DISSEM,
    "education":    PublicationKind.OER,
    "creative":     PublicationKind.CREATIVE,
    "community":    PublicationKind.COMMUNITY,
}

LABELS = {
    "journals":     "Journals",
    "conferences":  "Conferences",
    "news":         "News &amp; Journalism",
    "books":        "Books",
    "magazines":    "Magazines",
    "research":     "Research Dissemination",
    "education":    "Educational Publishing",
    "creative":     "Creative Writing",
    "community":    "Community Publishing",
}


def _models():
    try: return asyncio.run(OllamaClient().list_model_names())
    except Exception: return ["llama3"]


def _ctx(request, active_slug):
    return {"ribbon": RIBBON, "active_slug": active_slug,
            "models": _models(), "labels": LABELS}


def home(request):
    stats = {
        "publications":  Publication.objects.filter(state="published").count(),
        "journals":      Journal.objects.count(),
        "conferences":   Conference.objects.count(),
        "authors":       User.objects.filter(press_role="author").count(),
    }
    recent = Publication.objects.filter(
        state="published", visibility="public"
    ).select_related("journal").order_by("-publication_date")[:9]
    return render(request, "press/home.html", {
        **_ctx(request, "home"),
        "stats": stats, "recent": recent,
    })


# ---- App landing (per kind) ------------------------------------------
def app_view(request, kind_slug):
    if kind_slug not in KIND_MAP:
        raise Http404
    kind = KIND_MAP[kind_slug]
    qs = Publication.objects.filter(kind=kind, state="published",
                                     visibility="public").select_related("journal","conference")
    if q := request.GET.get("q"):
        qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
    if l := request.GET.get("language"):
        qs = qs.filter(language=l)
    return render(request, "press/app_list.html", {
        **_ctx(request, kind_slug),
        "kind_slug": kind_slug, "kind": kind,
        "label": LABELS[kind_slug], "publications": qs,
        "filter_q": q or "", "filter_language": l or "",
    })


def journal_list(request):
    journals = Journal.objects.annotate(
        n_publications=Count("publications", distinct=True)).order_by("name")
    return render(request, "press/journal_list.html", {
        **_ctx(request, "journals"), "journals": journals,
    })


def journal_detail(request, slug):
    journal = get_object_or_404(Journal, slug=slug)
    pubs = journal.publications.filter(state="published", visibility="public")
    return render(request, "press/journal_detail.html", {
        **_ctx(request, "journals"), "journal": journal, "publications": pubs,
    })


def conference_list(request):
    conferences = Conference.objects.all()
    return render(request, "press/conference_list.html", {
        **_ctx(request, "conferences"), "conferences": conferences,
    })


def conference_detail(request, slug, year):
    conf = get_object_or_404(Conference, slug=slug, year=year)
    pubs = conf.publications.filter(state="published", visibility="public")
    return render(request, "press/conference_detail.html", {
        **_ctx(request, "conferences"), "conference": conf, "publications": pubs,
    })


# ---- Publication detail --------------------------------------------
def publication_detail(request, slug):
    pub = get_object_or_404(Publication, slug=slug)
    if not pub.is_public and (
        not request.user.is_authenticated or
        (request.user != pub.corresponding_author and request.user.role not in ("staff","admin"))
    ):
        raise Http404
    Publication.objects.filter(pk=pub.pk).update(view_count=pub.view_count + 1)

    citations_out = pub.citations_out.select_related("cited")
    citations_in  = pub.citations_in.select_related("citing")
    reviews = []
    if request.user.is_authenticated and (
        request.user == pub.corresponding_author or request.user.role in ("staff","admin")
    ):
        reviews = pub.review_assignments.select_related("reviewer","report")
    decisions = pub.editorial_decisions.select_related("editor")
    impact = pub.impact_metrics.all()
    ai_history = pub.ai_contributions.select_related("invoked_by")[:10]

    return render(request, "press/publication_detail.html", {
        **_ctx(request, "detail"),
        "publication": pub,
        "citations_out": citations_out,
        "citations_in": citations_in,
        "reviews": reviews,
        "decisions": decisions,
        "impact": impact,
        "ai_history": ai_history,
    })


# ---- Authoring ------------------------------------------------------
@login_required
def publication_create(request, kind_slug):
    if kind_slug not in KIND_MAP:
        raise Http404
    kind = KIND_MAP[kind_slug]
    if request.method == "POST":
        authors = [{"name": request.user.display_name,
                    "affiliation": request.user.display_affiliation,
                    "orcid": request.user.orcid, "order": 1}]
        extra_authors = (request.POST.get("co_authors") or "").strip()
        if extra_authors:
            for i, name in enumerate(extra_authors.split(","), start=2):
                name = name.strip()
                if name:
                    authors.append({"name": name, "order": i})
        pub = Publication.objects.create(
            kind=kind,
            title=request.POST.get("title", "").strip(),
            subtitle=request.POST.get("subtitle", "").strip(),
            abstract=request.POST.get("abstract", "").strip(),
            body=request.POST.get("body", "").strip(),
            authors=authors,
            corresponding_author=request.user,
            journal_id=request.POST.get("journal") or None,
            conference_id=request.POST.get("conference") or None,
            language=request.POST.get("language", "en"),
            license=request.POST.get("license", "CC-BY-4.0"),
            keywords=[k.strip().lower() for k in
                      (request.POST.get("keywords") or "").split(",") if k.strip()],
            is_ai_assisted=request.POST.get("is_ai_assisted") == "on",
            ai_disclosure=request.POST.get("ai_disclosure", "").strip(),
            state=PublicationState.DRAFT,
        )
        award(request.user, POINTS["publish"], "publish",
              domain="authoring", target_type="publication", target_id=pub.id)
        return redirect("press-publication-detail", slug=pub.slug)
    return render(request, "press/publication_form.html", {
        **_ctx(request, kind_slug),
        "kind_slug": kind_slug, "kind": kind,
        "label": LABELS[kind_slug],
        "journals": Journal.objects.all(),
        "conferences": Conference.objects.all(),
    })


@login_required
def publication_edit(request, slug):
    pub = get_object_or_404(Publication, slug=slug)
    if request.user != pub.corresponding_author and request.user.role not in ("staff","admin"):
        raise Http404
    if request.method == "POST":
        # Snapshot old version
        if pub.version and pub.body:
            PublicationVersion.objects.get_or_create(
                publication=pub, version=pub.version,
                defaults={"body_snapshot": pub.body, "notes": "Auto-snapshot before edit"},
            )
        pub.title = request.POST.get("title", pub.title).strip()
        pub.subtitle = request.POST.get("subtitle", pub.subtitle).strip()
        pub.abstract = request.POST.get("abstract", pub.abstract).strip()
        pub.body = request.POST.get("body", pub.body).strip()
        pub.language = request.POST.get("language", pub.language)
        pub.license = request.POST.get("license", pub.license)
        pub.keywords = [k.strip().lower() for k in
                        (request.POST.get("keywords") or "").split(",") if k.strip()]
        pub.is_ai_assisted = request.POST.get("is_ai_assisted") == "on"
        pub.ai_disclosure = request.POST.get("ai_disclosure", "").strip()
        # Bump version
        major, _, minor = (pub.version or "1.0").partition(".")
        try: new_minor = int(minor or "0") + 1
        except ValueError: new_minor = 1
        pub.version = f"{major or '1'}.{new_minor}"
        pub.save()
        return redirect("press-publication-detail", slug=pub.slug)
    return render(request, "press/publication_edit.html", {
        **_ctx(request, "detail"), "publication": pub,
    })


# ---- Peer review ----------------------------------------------------
@login_required
def my_reviews(request):
    assigns = ReviewAssignment.objects.filter(reviewer=request.user
        ).select_related("publication")
    return render(request, "press/my_reviews.html", {
        **_ctx(request, "detail"), "assignments": assigns,
    })


@login_required
def review_workspace(request, assignment_id):
    assignment = get_object_or_404(ReviewAssignment, id=assignment_id,
                                     reviewer=request.user)
    if request.method == "POST":
        report, _ = ReviewReport.objects.get_or_create(assignment=assignment)
        report.summary = request.POST.get("summary", "").strip()
        report.strengths = request.POST.get("strengths", "").strip()
        report.weaknesses = request.POST.get("weaknesses", "").strip()
        report.major_concerns = request.POST.get("major_concerns", "").strip()
        report.minor_concerns = request.POST.get("minor_concerns", "").strip()
        report.recommendation = request.POST.get("recommendation", "")
        report.criteria = {
            "novelty": int(request.POST.get("c_novelty") or 3),
            "rigour": int(request.POST.get("c_rigour") or 3),
            "clarity": int(request.POST.get("c_clarity") or 3),
            "significance": int(request.POST.get("c_significance") or 3),
        }
        report.is_ai_assisted = request.POST.get("is_ai_assisted") == "on"
        report.ai_disclosure = request.POST.get("ai_disclosure", "").strip()
        report.submitted_at = timezone.now()
        report.save()
        assignment.state = "completed"
        assignment.save(update_fields=["state","updated_at"])
        award(request.user, POINTS["review_complete"], "review_complete",
              domain="reviewing", target_type="review_report", target_id=report.id)
        return redirect("press-my-reviews")
    report = getattr(assignment, "report", None)
    return render(request, "press/review_workspace.html", {
        **_ctx(request, "detail"),
        "assignment": assignment, "report": report,
    })


# ---- Editorial ------------------------------------------------------
@login_required
def editorial_queue(request):
    if request.user.role not in ("staff","admin") and request.user.press_role != "editor":
        raise Http404
    queue = Publication.objects.filter(
        state__in=[PublicationState.SUBMITTED, PublicationState.UNDER_REVIEW,
                    PublicationState.REVISIONS, PublicationState.ACCEPTED]
    ).select_related("journal","conference")
    return render(request, "press/editorial_queue.html", {
        **_ctx(request, "detail"), "queue": queue,
    })


# ---- AI workbench ---------------------------------------------------
@login_required
def ai_workbench(request):
    recent = AIContribution.objects.filter(
        invoked_by=request.user).order_by("-created_at")[:15]
    return render(request, "press/ai_workbench.html", {
        **_ctx(request, "detail"), "history": recent,
    })


# ---- Impact & analytics --------------------------------------------
def impact_dashboard(request):
    by_cat = list(ImpactMetric.objects.values("category").annotate(
        total=Sum("value"), n=Count("id")).order_by("-total"))
    recent = ImpactMetric.objects.select_related("publication").order_by("-recorded_at")[:20]
    return render(request, "press/impact.html", {
        **_ctx(request, "detail"), "by_category": by_cat, "recent": recent,
    })


def analytics(request):
    stats = {
        "publications":  Publication.objects.filter(state="published").count(),
        "journals":      Journal.objects.count(),
        "conferences":   Conference.objects.count(),
        "authors":       User.objects.filter(press_role="author").count(),
        "reviewers":     User.objects.filter(press_role="reviewer").count(),
        "citations":     Citation.objects.count(),
    }
    by_kind = list(Publication.objects.filter(state="published")
                   .values("kind").annotate(n=Count("id")).order_by("-n"))
    top_publications = Publication.objects.filter(state="published"
        ).order_by("-view_count")[:10]
    return render(request, "press/analytics.html", {
        **_ctx(request, "detail"),
        "stats": stats, "by_kind": by_kind, "top_publications": top_publications,
    })
