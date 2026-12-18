import asyncio
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.utils.dateparse import parse_datetime, parse_date

from accounts.models import User
from .models import (
    Institution, Discipline, ResearcherProfile, ResearchOpportunity,
    FundingCall, Proposal, Project, LiteratureItem, Dataset, Publication,
    Review, ImpactMetric, Milestone, Deliverable,
    OpportunityKind, ProposalState, ProjectState, LiteratureKind,
    DatasetKind, PublicationKind, PublicationState, ReviewKind, ImpactCategory,
)
from .ollama_client import OllamaClient
from .reputation import award, POINTS


RIBBON = [
    # (slug, label, url, stage)
    ("opportunities", "Opportunities", "/opportunities/", "discover"),
    ("literature",    "Literature",    "/literature/",    "discover"),
    ("funding",       "Funding",       "/funding/",       "discover"),
    ("team",          "Team",          "/team/",          "build"),
    ("proposals",     "Proposals",     "/proposals/",     "build"),
    ("projects",      "Projects",      "/projects/",      "build"),
    ("data",          "Data",          "/data/",          "do"),
    ("ai",            "AI Assistants", "/ai/",            "do"),
    ("integrity",     "Integrity",     "/integrity/",     "do"),
    ("publications",  "Publications",  "/publications/",  "share"),
    ("review",        "Peer Review",   "/review/",        "share"),
    ("impact",        "Impact",        "/impact/",        "share"),
    ("funding_portal","Funding Portal","/portals/funding/","portals"),
    ("admin_portal",  "Admin Portal",  "/portals/admin/", "portals"),
]


def _models():
    try: return asyncio.run(OllamaClient().list_model_names())
    except Exception: return ["llama3"]


def _ctx(request, active_slug):
    return {"ribbon": RIBBON, "active_slug": active_slug, "models": _models()}


def home(request):
    stats = {
        "opportunities":   ResearchOpportunity.objects.count(),
        "proposals":       Proposal.objects.count(),
        "projects":        Project.objects.count(),
        "publications":    Publication.objects.count(),
        "datasets":        Dataset.objects.count(),
    }
    recent_pubs = Publication.objects.select_related("lead_author").order_by("-created_at")[:5]
    recent_opps = ResearchOpportunity.objects.order_by("-created_at")[:5]
    ctx = _ctx(request, "home")
    ctx.update({"stats": stats, "recent_pubs": recent_pubs, "recent_opps": recent_opps})
    return render(request, "research/home.html", ctx)


def analytics(request):
    by_stage = {
        "opportunities": ResearchOpportunity.objects.count(),
        "literature":    LiteratureItem.objects.count(),
        "funding_calls": FundingCall.objects.count(),
        "proposals":     Proposal.objects.count(),
        "projects":      Project.objects.count(),
        "datasets":      Dataset.objects.count(),
        "publications":  Publication.objects.count(),
        "reviews":       Review.objects.count(),
        "impact_metrics":ImpactMetric.objects.count(),
    }
    by_kind = list(Proposal.objects.values("state").annotate(n=Count("id")).order_by("-n"))
    impact_by_cat = list(ImpactMetric.objects.values("category").annotate(
        total=Sum("value"), n=Count("id")).order_by("-total")[:10])
    top_researchers = list(
        User.objects.filter(research_proposals__isnull=False)
        .annotate(n=Count("research_proposals", distinct=True))
        .order_by("-n")[:10]
    )
    ctx = _ctx(request, "analytics")
    ctx.update({
        "by_stage": by_stage, "by_kind": by_kind,
        "impact_by_cat": impact_by_cat, "top_researchers": top_researchers,
    })
    return render(request, "research/analytics.html", ctx)


# ---- Opportunities -----------------------------------------------------
def opportunity_list(request):
    qs = ResearchOpportunity.objects.select_related("discipline","discovered_by")
    if k := request.GET.get("kind"): qs = qs.filter(kind=k)
    if s := request.GET.get("state"): qs = qs.filter(state=s)
    if d := request.GET.get("discipline"): qs = qs.filter(discipline__slug=d)
    if q := request.GET.get("q"):
        qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
    ctx = _ctx(request, "opportunities")
    ctx.update({
        "opportunities": qs, "filter_kind": k or "", "filter_state": s or "",
        "filter_q": q or "", "disciplines": Discipline.objects.all(),
    })
    return render(request, "research/opportunity_list.html", ctx)


def opportunity_detail(request, pk):
    op = get_object_or_404(ResearchOpportunity, id=pk)
    ResearchOpportunity.objects.filter(pk=op.pk).update(views_count=op.views_count + 1)
    ctx = _ctx(request, "opportunities")
    ctx.update({"opportunity": op,
                "literature": op.literature.all()[:20],
                "ai_history": op.literature.filter(is_ai_generated=True)[:5]})
    return render(request, "research/opportunity_detail.html", ctx)


@login_required
def opportunity_create(request):
    if request.method == "POST":
        op = ResearchOpportunity.objects.create(
            kind=request.POST.get("kind", "gap"),
            title=request.POST.get("title", "").strip(),
            body=request.POST.get("body", "").strip(),
            discipline_id=request.POST.get("discipline") or None,
            discovered_by=request.user,
            state="open",
        )
        award(request.user, POINTS["opportunity_create"], "opportunity_create",
              domain="research", target_type="opportunity", target_id=op.id)
        return redirect("research-opportunity-detail", pk=op.id)
    ctx = _ctx(request, "opportunities")
    ctx["disciplines"] = Discipline.objects.all()
    return render(request, "research/opportunity_form.html", ctx)


# ---- Literature --------------------------------------------------------
def literature_list(request):
    qs = LiteratureItem.objects.select_related("added_by","opportunity")
    if k := request.GET.get("kind"): qs = qs.filter(kind=k)
    if q := request.GET.get("q"):
        qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
    ctx = _ctx(request, "literature")
    ctx.update({"literature": qs, "filter_kind": k or "", "filter_q": q or ""})
    return render(request, "research/literature_list.html", ctx)


def literature_detail(request, pk):
    lit = get_object_or_404(LiteratureItem, id=pk)
    ctx = _ctx(request, "literature")
    ctx.update({"item": lit})
    return render(request, "research/literature_detail.html", ctx)


@login_required
def literature_create(request):
    if request.method == "POST":
        lit = LiteratureItem.objects.create(
            kind=request.POST.get("kind", "paper"),
            title=request.POST.get("title", "").strip(),
            abstract=request.POST.get("abstract", "").strip(),
            authors=[a.strip() for a in (request.POST.get("authors") or "").split(",") if a.strip()],
            year=int(request.POST.get("year")) if request.POST.get("year") else None,
            venue=request.POST.get("venue", "").strip(),
            doi=request.POST.get("doi", "").strip(),
            url=request.POST.get("url", "").strip(),
            tags=[t.strip().lower() for t in (request.POST.get("tags") or "").split(",") if t.strip()],
            added_by=request.user,
        )
        return redirect("research-literature-detail", pk=lit.id)
    return render(request, "research/literature_form.html", _ctx(request, "literature"))


# ---- Funding -----------------------------------------------------------
def funding_list(request):
    qs = FundingCall.objects.select_related("institution")
    if s := request.GET.get("state"): qs = qs.filter(state=s)
    ctx = _ctx(request, "funding")
    ctx.update({"calls": qs, "filter_state": s or ""})
    return render(request, "research/funding_list.html", ctx)


def funding_detail(request, pk):
    call = get_object_or_404(FundingCall, id=pk)
    ctx = _ctx(request, "funding")
    ctx.update({"call": call, "proposals": call.proposals.all()[:10]})
    return render(request, "research/funding_detail.html", ctx)


# ---- Team / researchers ------------------------------------------------
def team_list(request):
    qs = ResearcherProfile.objects.filter(is_public=True).select_related("user","affiliation")
    if d := request.GET.get("discipline"):
        qs = qs.filter(disciplines__slug=d)
    if q := request.GET.get("q"):
        qs = qs.filter(Q(user__username__icontains=q) | Q(headline__icontains=q))
    ctx = _ctx(request, "team")
    ctx.update({"researchers": qs, "disciplines": Discipline.objects.all(),
                "filter_discipline": d or "", "filter_q": q or ""})
    return render(request, "research/team_list.html", ctx)


def researcher_detail(request, username):
    user = get_object_or_404(User, username=username)
    profile, _ = ResearcherProfile.objects.get_or_create(user=user)
    ctx = _ctx(request, "team")
    ctx.update({
        "profile_user": user, "profile": profile,
        "publications": Publication.objects.filter(lead_author=user)[:20],
        "projects": Project.objects.filter(lead_researcher=user)[:20],
    })
    return render(request, "research/researcher_detail.html", ctx)


@login_required
def profile_edit(request):
    profile, _ = ResearcherProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        profile.headline = request.POST.get("headline", "").strip()
        profile.affiliation_id = request.POST.get("affiliation") or None
        profile.expertise = [x.strip() for x in (request.POST.get("expertise") or "").split(",") if x.strip()]
        profile.methods = [x.strip() for x in (request.POST.get("methods") or "").split(",") if x.strip()]
        profile.research_interests = [x.strip() for x in (request.POST.get("interests") or "").split(",") if x.strip()]
        profile.orcid = request.POST.get("orcid", "").strip()
        profile.homepage_url = request.POST.get("homepage_url", "").strip()
        profile.google_scholar_url = request.POST.get("google_scholar_url", "").strip()
        profile.is_accepting_collaborators = request.POST.get("is_accepting_collaborators") == "on"
        profile.is_public = request.POST.get("is_public") == "on"
        profile.save()
        return redirect("research-researcher-detail", username=request.user.username)
    ctx = _ctx(request, "team")
    ctx.update({"profile": profile, "institutions": Institution.objects.all()})
    return render(request, "research/profile_form.html", ctx)


# ---- Proposals ---------------------------------------------------------
def proposal_list(request):
    qs = Proposal.objects.select_related("lead_researcher","institution","funding_call")
    if s := request.GET.get("state"): qs = qs.filter(state=s)
    if q := request.GET.get("q"):
        qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
    if request.GET.get("mine") == "1" and request.user.is_authenticated:
        qs = qs.filter(lead_researcher=request.user)
    ctx = _ctx(request, "proposals")
    ctx.update({"proposals": qs, "filter_state": s or "", "filter_q": q or ""})
    return render(request, "research/proposal_list.html", ctx)


def proposal_detail(request, pk):
    prop = get_object_or_404(Proposal, id=pk)
    ctx = _ctx(request, "proposals")
    ctx.update({
        "proposal": prop,
        "collaborators": prop.collaborators.select_related("user"),
        "projects": prop.projects.all(),
        "ai_history": prop.ai_contributions.filter(target_type="proposal",
            target_id=prop.id)[:10] if hasattr(prop, "ai_contributions") else [],
    })
    return render(request, "research/proposal_detail.html", ctx)


@login_required
def proposal_create(request):
    if request.method == "POST":
        p = Proposal.objects.create(
            title=request.POST.get("title", "").strip(),
            abstract=request.POST.get("abstract", "").strip(),
            lead_researcher=request.user,
            institution_id=request.POST.get("institution") or None,
            funding_call_id=request.POST.get("funding_call") or None,
            body=request.POST.get("body", "").strip(),
            edi_plan=request.POST.get("edi_plan", "").strip(),
            km_plan=request.POST.get("km_plan", "").strip(),
            risk_plan=request.POST.get("risk_plan", "").strip(),
            state="draft",
        )
        award(request.user, POINTS["proposal_create"], "proposal_create",
              domain="research", target_type="proposal", target_id=p.id)
        return redirect("research-proposal-detail", pk=p.id)
    ctx = _ctx(request, "proposals")
    ctx.update({"institutions": Institution.objects.all(),
                "funding_calls": FundingCall.objects.filter(state="open")})
    return render(request, "research/proposal_form.html", ctx)


# ---- Projects ----------------------------------------------------------
def project_list(request):
    qs = Project.objects.select_related("lead_researcher","institution","funded_by")
    if s := request.GET.get("state"): qs = qs.filter(state=s)
    ctx = _ctx(request, "projects")
    ctx.update({"projects": qs, "filter_state": s or ""})
    return render(request, "research/project_list.html", ctx)


def project_detail(request, pk):
    proj = get_object_or_404(Project, id=pk)
    ctx = _ctx(request, "projects")
    ctx.update({
        "project": proj,
        "milestones": proj.milestones.all(),
        "deliverables": proj.deliverables.all(),
        "publications": proj.publications.all()[:10],
        "datasets": proj.datasets.all()[:10],
    })
    return render(request, "research/project_detail.html", ctx)


@login_required
def project_create(request):
    if request.method == "POST":
        p = Project.objects.create(
            title=request.POST.get("title", "").strip(),
            abstract=request.POST.get("abstract", "").strip(),
            lead_researcher=request.user,
            institution_id=request.POST.get("institution") or None,
            proposal_id=request.POST.get("proposal") or None,
            start_date=parse_date(request.POST.get("start_date") or "") or None,
            end_date=parse_date(request.POST.get("end_date") or "") or None,
            state="active",
        )
        award(request.user, POINTS["project_create"], "project_create",
              domain="research", target_type="project", target_id=p.id)
        return redirect("research-project-detail", pk=p.id)
    ctx = _ctx(request, "projects")
    ctx.update({"institutions": Institution.objects.all(),
                "proposals": Proposal.objects.filter(lead_researcher=request.user)})
    return render(request, "research/project_form.html", ctx)


# ---- Data --------------------------------------------------------------
def dataset_list(request):
    qs = Dataset.objects.select_related("owner","institution","project")
    if k := request.GET.get("kind"): qs = qs.filter(kind=k)
    if a := request.GET.get("access"): qs = qs.filter(access_level=a)
    ctx = _ctx(request, "data")
    ctx.update({"datasets": qs, "filter_kind": k or "", "filter_access": a or ""})
    return render(request, "research/dataset_list.html", ctx)


def dataset_detail(request, pk):
    ds = get_object_or_404(Dataset, id=pk)
    ctx = _ctx(request, "data")
    ctx.update({"dataset": ds})
    return render(request, "research/dataset_detail.html", ctx)


@login_required
def dataset_create(request):
    if request.method == "POST":
        ds = Dataset.objects.create(
            kind=request.POST.get("kind", "dataset"),
            title=request.POST.get("title", "").strip(),
            description=request.POST.get("description", "").strip(),
            owner=request.user,
            institution_id=request.POST.get("institution") or None,
            doi=request.POST.get("doi", "").strip(),
            url=request.POST.get("url", "").strip(),
            version=request.POST.get("version", "1.0"),
            licence=request.POST.get("licence", "").strip(),
            access_level=request.POST.get("access_level", "public"),
            tags=[t.strip().lower() for t in (request.POST.get("tags") or "").split(",") if t.strip()],
        )
        award(request.user, POINTS["dataset_publish"], "dataset_publish",
              domain="data_sharing", target_type="dataset", target_id=ds.id)
        return redirect("research-dataset-detail", pk=ds.id)
    ctx = _ctx(request, "data")
    ctx["institutions"] = Institution.objects.all()
    return render(request, "research/dataset_form.html", ctx)


# ---- AI workbench ------------------------------------------------------
def ai_workbench(request):
    ctx = _ctx(request, "ai")
    ctx["ai_history"] = []
    return render(request, "research/ai_workbench.html", ctx)


# ---- Integrity ---------------------------------------------------------
def integrity_list(request):
    qs = Review.objects.filter(kind="integrity_check").select_related("reviewer")
    ctx = _ctx(request, "integrity")
    ctx.update({"checks": qs})
    return render(request, "research/integrity_list.html", ctx)


@login_required
def integrity_create(request):
    if request.method == "POST":
        Review.objects.create(
            kind="integrity_check",
            target_type=request.POST.get("target_type", "publication"),
            target_id=request.POST.get("target_id", ""),
            reviewer=request.user,
            criteria={},
            body=request.POST.get("body", "").strip(),
            recommendation="",
            state="in_progress",
        )
        return redirect("research-integrity-list")
    return render(request, "research/integrity_form.html", _ctx(request, "integrity"))


# ---- Publications ------------------------------------------------------
def publication_list(request):
    qs = Publication.objects.select_related("lead_author","project")
    if k := request.GET.get("kind"): qs = qs.filter(kind=k)
    if s := request.GET.get("state"): qs = qs.filter(state=s)
    if q := request.GET.get("q"):
        qs = qs.filter(Q(title__icontains=q) | Q(abstract__icontains=q))
    ctx = _ctx(request, "publications")
    ctx.update({"publications": qs, "filter_kind": k or "",
                "filter_state": s or "", "filter_q": q or ""})
    return render(request, "research/publication_list.html", ctx)


def publication_detail(request, pk):
    pub = get_object_or_404(Publication, id=pk)
    ctx = _ctx(request, "publications")
    ctx.update({
        "publication": pub,
        "reviews": Review.objects.filter(target_type="publication",
            target_id=str(pub.id)).select_related("reviewer"),
        "impact": ImpactMetric.objects.filter(target_type="publication",
            target_id=str(pub.id)),
        "ai_history": [],
    })
    return render(request, "research/publication_detail.html", ctx)


@login_required
def publication_create(request):
    if request.method == "POST":
        pub = Publication.objects.create(
            kind=request.POST.get("kind", "journal_article"),
            title=request.POST.get("title", "").strip(),
            abstract=request.POST.get("abstract", "").strip(),
            authors=[a.strip() for a in (request.POST.get("authors") or "").split(",") if a.strip()],
            lead_author=request.user,
            project_id=request.POST.get("project") or None,
            venue=request.POST.get("venue", "").strip(),
            doi=request.POST.get("doi", "").strip(),
            url=request.POST.get("url", "").strip(),
            year=int(request.POST.get("year")) if request.POST.get("year") else None,
            full_text=request.POST.get("full_text", "").strip(),
            tags=[t.strip().lower() for t in (request.POST.get("tags") or "").split(",") if t.strip()],
            state="draft",
        )
        award(request.user, POINTS["publication_create"], "publication_create",
              domain="publication", target_type="publication", target_id=pub.id)
        return redirect("research-publication-detail", pk=pub.id)
    ctx = _ctx(request, "publications")
    ctx.update({"projects": Project.objects.filter(lead_researcher=request.user)})
    return render(request, "research/publication_form.html", ctx)


# ---- Peer review -------------------------------------------------------
def review_list(request):
    qs = Review.objects.filter(kind="peer_review").select_related("reviewer")
    ctx = _ctx(request, "review")
    ctx.update({"reviews": qs})
    return render(request, "research/review_list.html", ctx)


def review_detail(request, pk):
    rev = get_object_or_404(Review, id=pk)
    ctx = _ctx(request, "review")
    ctx.update({"review": rev})
    return render(request, "research/review_detail.html", ctx)


@login_required
def review_create(request):
    if request.method == "POST":
        rev = Review.objects.create(
            kind="peer_review",
            target_type=request.POST.get("target_type", "publication"),
            target_id=request.POST.get("target_id", ""),
            reviewer=request.user,
            criteria={
                "novelty": int(request.POST.get("c_novelty") or 3),
                "rigour": int(request.POST.get("c_rigour") or 3),
                "reproducibility": int(request.POST.get("c_reproducibility") or 3),
                "significance": int(request.POST.get("c_significance") or 3),
                "impact": int(request.POST.get("c_impact") or 3),
            },
            body=request.POST.get("body", "").strip(),
            recommendation=request.POST.get("recommendation", ""),
            state="completed" if request.POST.get("complete") else "in_progress",
        )
        if rev.state == "completed":
            award(request.user, POINTS["review_completed"], "review_completed",
                  domain="review", target_type="review", target_id=rev.id)
        return redirect("research-review-detail", pk=rev.id)
    return render(request, "research/review_form.html", _ctx(request, "review"))


# ---- Impact ------------------------------------------------------------
def impact_list(request):
    qs = ImpactMetric.objects.all()
    if c := request.GET.get("category"): qs = qs.filter(category=c)
    by_cat = list(ImpactMetric.objects.values("category").annotate(
        total=Sum("value"), n=Count("id")).order_by("-total"))
    ctx = _ctx(request, "impact")
    ctx.update({"metrics": qs[:100], "by_category": by_cat,
                "filter_category": c or ""})
    return render(request, "research/impact_list.html", ctx)


# ---- Portals -----------------------------------------------------------
def funding_portal(request):
    ctx = _ctx(request, "funding_portal")
    ctx.update({
        "calls": FundingCall.objects.select_related("institution"),
        "proposals_pending": Proposal.objects.filter(state__in=("submitted","under_review")),
        "funded": Proposal.objects.filter(state="awarded"),
    })
    return render(request, "research/funding_portal.html", ctx)


def admin_portal(request):
    ctx = _ctx(request, "admin_portal")
    ctx.update({
        "institutions": Institution.objects.annotate(
            n_researchers=Count("researchers", distinct=True),
            n_projects=Count("projects", distinct=True)),
        "integrity_open": Review.objects.filter(kind="integrity_check", state="in_progress"),
        "milestones_at_risk": Milestone.objects.filter(status="at_risk"),
    })
    return render(request, "research/admin_portal.html", ctx)
