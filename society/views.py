import asyncio
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import render, get_object_or_404, redirect

from .models import (
    Organization, Proposal, ProposalKind, ProposalState, Deliberation,
    Argument, Evidence, Endorsement, Amendment, Ballot, BallotOption,
    Dispute, OversightRequest, OrgKind,
)
from .ollama_client import OllamaClient
from .reputation import award, POINTS


# URL slug → human label + backing kind (or None for special apps)
APP_MAP = {
    "consultations": {"label": "Public Consultations",
                      "kind": ProposalKind.CONSULTATION,
                      "accent": "#15803D"},
    "policies":      {"label": "Policy Development",
                      "kind": ProposalKind.POLICY,
                      "accent": "#0369A1"},
    "legislation":   {"label": "Legislative Participation",
                      "kind": ProposalKind.LEGISLATION,
                      "accent": "#7C3AED"},
    "budgets":       {"label": "Participatory Budgeting",
                      "kind": ProposalKind.BUDGET,
                      "accent": "#CA8A04"},
    "universities":  {"label": "University Governance",
                      "kind": None, "org_kind": OrgKind.UNIVERSITY,
                      "accent": "#0891B2"},
    "organizations": {"label": "Organizational Governance",
                      "kind": None, "org_kind": None,
                      "accent": "#15803D"},
    "justice":       {"label": "Law & Justice",
                      "kind": None, "special": "dispute",
                      "accent": "#B91C1C"},
    "oversight":     {"label": "Public Oversight",
                      "kind": None, "special": "oversight",
                      "accent": "#0F766E"},
    "innovation":    {"label": "Civic Innovation Lab",
                      "kind": ProposalKind.INNOVATION,
                      "accent": "#7C3AED"},
}


def _models():
    try: return asyncio.run(OllamaClient().list_model_names())
    except Exception: return ["llama3"]


def home(request):
    stats = {
        "organizations": Organization.objects.count(),
        "proposals": Proposal.objects.exclude(state="deleted").count(),
        "arguments": Argument.objects.count(),
        "disputes": Dispute.objects.filter(state="open").count(),
    }
    return render(request, "society/home.html", {
        "stats": stats, "apps": APP_MAP,
    })


def app_view(request, kind_slug):
    if kind_slug not in APP_MAP:
        raise Http404
    app = APP_MAP[kind_slug]
    if app.get("special") == "dispute":
        return _dispute_list(request, app, kind_slug)
    if app.get("special") == "oversight":
        return _oversight_list(request, app, kind_slug)
    if app.get("org_kind") is not None or (app.get("kind") is None and not app.get("org_kind")):
        return _org_or_proposal_list(request, app, kind_slug)
    return _proposal_list(request, app, kind_slug)


def _proposal_list(request, app, kind_slug):
    qs = Proposal.objects.filter(kind=app["kind"]).exclude(state="deleted")
    if q := request.GET.get("q"):
        qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
    if s := request.GET.get("state"):
        qs = qs.filter(state=s)
    if o := request.GET.get("org"):
        qs = qs.filter(organization__slug=o)
    qs = qs.select_related("author","organization").annotate(
        n_args=Count("arguments"),
        n_amd=Count("amendments", distinct=True),
    )
    return render(request, "society/proposal_list.html", {
        "kind_slug": kind_slug, "app": app,
        "proposals": qs, "filter_q": q or "", "filter_state": s or "",
        "orgs": Organization.objects.all(),
    })


def _org_or_proposal_list(request, app, kind_slug):
    org_kind = app.get("org_kind")
    qs = Organization.objects.all()
    if org_kind:
        qs = qs.filter(kind=org_kind)
    if q := request.GET.get("q"):
        qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
    orgs = list(qs)
    proposals = Proposal.objects.filter(
        organization__in=orgs
    ).exclude(state="deleted").select_related("author","organization")[:50] \
        if orgs else Proposal.objects.none()
    return render(request, "society/organization_list.html", {
        "kind_slug": kind_slug, "app": app,
        "organizations": orgs, "proposals": proposals,
        "filter_q": q or "",
    })


def _dispute_list(request, app, kind_slug):
    qs = Dispute.objects.all()
    if s := request.GET.get("state"):
        qs = qs.filter(state=s)
    return render(request, "society/dispute_list.html", {
        "kind_slug": kind_slug, "app": app,
        "disputes": qs, "filter_state": s or "",
    })


def _oversight_list(request, app, kind_slug):
    qs = OversightRequest.objects.select_related("organization","author")
    if s := request.GET.get("state"):
        qs = qs.filter(state=s)
    return render(request, "society/oversight_list.html", {
        "kind_slug": kind_slug, "app": app,
        "requests": qs, "filter_state": s or "",
    })


def organization_detail(request, slug):
    org = get_object_or_404(Organization, slug=slug)
    proposals = org.proposals.exclude(state="deleted").select_related("author")
    return render(request, "society/organization_detail.html", {
        "org": org, "proposals": proposals,
        "members": org.memberships.select_related("user")[:20],
        "is_member": request.user.is_authenticated and
                     org.memberships.filter(user=request.user).exists(),
    })


def proposal_detail(request, pk):
    proposal = get_object_or_404(Proposal, id=pk)
    if proposal.state == "deleted":
        raise Http404
    Proposal.objects.filter(pk=proposal.pk).update(
        views_count=proposal.views_count + 1)
    arguments = proposal.arguments.select_related("author").prefetch_related("votes")
    by_stance = {"for": [], "against": [], "evidence": [], "question": []}
    for a in arguments:
        by_stance[a.stance].append(a)
    ballots = proposal.ballots.prefetch_related("options","votes")
    amds = proposal.amendments.select_related("author")
    evidence = proposal.evidence.select_related("author")[:20]
    endorsements = proposal.endorsements.select_related("user")
    my_endorsement = None
    if request.user.is_authenticated:
        my_endorsement = endorsements.filter(user=request.user).first()
    ai_history = proposal.ai_contributions.select_related("invoked_by")[:10]
    return render(request, "society/proposal_detail.html", {
        "proposal": proposal,
        "arguments_by_stance": by_stance,
        "ballots": ballots,
        "amendments": amds,
        "evidence": evidence,
        "endorsements": endorsements,
        "my_endorsement": my_endorsement,
        "tally": proposal.endorsement_tally,
        "ai_history": ai_history,
        "models": _models(),
        "app": APP_MAP.get(_kind_to_slug(proposal.kind), {}),
        "kind_slug": _kind_to_slug(proposal.kind),
    })


def _kind_to_slug(kind):
    rev = {
        ProposalKind.CONSULTATION: "consultations",
        ProposalKind.POLICY: "policies",
        ProposalKind.LEGISLATION: "legislation",
        ProposalKind.BUDGET: "budgets",
        ProposalKind.INNOVATION: "innovation",
    }
    return rev.get(kind, "consultations")


@login_required
def proposal_create(request, kind_slug):
    if kind_slug not in APP_MAP or not APP_MAP[kind_slug].get("kind"):
        raise Http404
    app = APP_MAP[kind_slug]
    kind = app["kind"]
    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()
        body = (request.POST.get("body") or "").strip()
        if not title:
            return render(request, "society/proposal_form.html", {
                "error": "Title is required.", "kind_slug": kind_slug,
                "app": app, "form_data": request.POST,
                "orgs": Organization.objects.all(),
            })
        org_id = request.POST.get("organization") or None
        deadline = request.POST.get("deadline") or None
        metadata = {}
        if kind == ProposalKind.BUDGET:
            metadata["amount"] = request.POST.get("amount", "").strip()
            metadata["currency"] = request.POST.get("currency", "CAD").strip()
        if kind == ProposalKind.CONSULTATION:
            metadata["consultation_type"] = request.POST.get("consultation_type", "regulation")
        if kind == ProposalKind.LEGISLATION:
            metadata["bill_number"] = request.POST.get("bill_number", "").strip()
        tags = [t.strip().lower() for t in (request.POST.get("tags") or "").split(",") if t.strip()]
        from django.utils.dateparse import parse_datetime
        prop = Proposal.objects.create(
            kind=kind, title=title, body=body, author=request.user,
            organization_id=org_id, metadata=metadata, tags=tags,
            deadline=parse_datetime(deadline) if deadline else None,
        )
        award(request.user, POINTS["proposal_create"], "proposal_create",
              domain="governance", target_type="proposal", target_id=prop.id)
        return redirect("society-proposal-detail", pk=prop.id)
    return render(request, "society/proposal_form.html", {
        "kind_slug": kind_slug, "app": app, "form_data": {},
        "orgs": Organization.objects.all(),
    })


@login_required
def dispute_create(request):
    if request.method == "POST":
        d = Dispute.objects.create(
            kind=request.POST.get("kind", "community"),
            title=(request.POST.get("title") or "").strip(),
            body=(request.POST.get("body") or "").strip(),
            claimant=request.user,
            jurisdiction=request.POST.get("jurisdiction", "").strip(),
        )
        return redirect("society-dispute-detail", pk=d.id)
    return render(request, "society/dispute_form.html", {})


def dispute_detail(request, pk):
    d = get_object_or_404(Dispute, id=pk)
    return render(request, "society/dispute_detail.html", {
        "dispute": d,
        "mediations": d.mediations.select_related("mediator"),
        "models": _models(),
    })


@login_required
def oversight_create(request):
    if request.method == "POST":
        org_id = request.POST.get("organization")
        Over = OversightRequest.objects.create(
            kind=request.POST.get("kind", "explanation"),
            title=(request.POST.get("title") or "").strip(),
            body=(request.POST.get("body") or "").strip(),
            author=request.user,
            organization_id=org_id,
        )
        return redirect("society-oversight-list")
    return render(request, "society/oversight_form.html", {
        "orgs": Organization.objects.all(),
    })


def analytics(request):
    from django.db.models import Avg, Sum
    proposals_by_kind = (
        Proposal.objects.exclude(state="deleted")
        .values("kind").annotate(n=Count("id"))
    )
    participation = Argument.objects.values("author").annotate(
        n=Count("id")).order_by("-n")[:20]
    top_contributors = []
    for row in participation:
        from accounts.models import User
        u = User.objects.filter(pk=row["author"]).first()
        if u:
            top_contributors.append({"user": u, "n": row["n"]})
    return render(request, "society/analytics.html", {
        "proposals_by_kind": proposals_by_kind,
        "top_contributors": top_contributors,
        "total_proposals": Proposal.objects.exclude(state="deleted").count(),
        "total_arguments": Argument.objects.count(),
        "total_evidence": Evidence.objects.count(),
        "total_disputes": Dispute.objects.count(),
    })
