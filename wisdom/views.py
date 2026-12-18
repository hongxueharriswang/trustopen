import asyncio
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import render, get_object_or_404, redirect

from .ollama_client import OllamaClient
from .models import (WisdomSubject, Contribution, EvaluationCriterion, SubjectKind)


KIND_BY_URL = {
    "truth":     SubjectKind.TRUTH,
    "answers":   SubjectKind.BEST_ANSWER,
    "design":    SubjectKind.BEST_DESIGN,
    "speeches":  SubjectKind.BEST_SPEECH,
    "solutions": SubjectKind.BEST_SOLUTION,
}

KIND_LABELS = {
    SubjectKind.TRUTH:         "The Truth",
    SubjectKind.BEST_ANSWER:   "The Best Answer",
    SubjectKind.BEST_DESIGN:   "The Best Design",
    SubjectKind.BEST_SPEECH:   "The Best Speech",
    SubjectKind.BEST_SOLUTION: "The Best Solution",
}


def _models():
    try: return asyncio.run(OllamaClient().list_model_names())
    except Exception: return ["llama3"]


def home(request):
    stats = {
        "subjects":         WisdomSubject.objects.exclude(state="deleted").count(),
        "contributions":    Contribution.objects.count(),
        "ai_contributions": Contribution.objects.filter(is_ai=True).count(),
    }
    return render(request, "wisdom/home.html", {"stats": stats, "kind_labels": KIND_LABELS})


def subject_list(request, kind_slug):
    kind = KIND_BY_URL.get(kind_slug)
    if not kind: raise Http404
    qs = WisdomSubject.objects.filter(kind=kind).exclude(state="deleted")
    if q := request.GET.get("q"):
        qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
    if tag := request.GET.get("tag"): qs = qs.filter(tags__contains=[tag])
    if st := request.GET.get("state"): qs = qs.filter(state=st)
    qs = qs.select_related("author").annotate(n_contribs=Count("contributions"))
    return render(request, "wisdom/subject_list.html", {
        "kind_slug": kind_slug, "kind": kind, "kind_label": KIND_LABELS[kind],
        "subjects": qs, "filter_q": q or "", "filter_tag": tag or "",
        "filter_state": st or "",
    })


def subject_detail(request, kind_slug, pk):
    kind = KIND_BY_URL.get(kind_slug)
    if not kind: raise Http404
    subject = get_object_or_404(WisdomSubject, id=pk, kind=kind)
    WisdomSubject.objects.filter(pk=subject.pk).update(views_count=subject.views_count + 1)
    contributions = subject.contributions.filter(deleted_at__isnull=True)\
                        .select_related("author").prefetch_related("votes","ratings")
    criteria = EvaluationCriterion.objects.filter(kind=kind)
    ctx = {
        "kind_slug": kind_slug, "kind": kind, "kind_label": KIND_LABELS[kind],
        "subject": subject, "contributions": contributions, "criteria": criteria,
        "models": _models(),
        "tally": subject.verdict_tally() if kind == SubjectKind.TRUTH else None,
        "consensus": subject.consensus() if kind == SubjectKind.TRUTH else None,
        "my_verdict": None,
    }
    if request.user.is_authenticated and kind == SubjectKind.TRUTH:
        ctx["my_verdict"] = subject.verdicts.filter(user=request.user).first()
    return render(request, "wisdom/subject_detail.html", ctx)


@login_required
def subject_create(request, kind_slug):
    kind = KIND_BY_URL.get(kind_slug)
    if not kind: raise Http404
    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()
        body  = (request.POST.get("body") or "").strip()
        if not title:
            return render(request, "wisdom/subject_form.html", {
                "error": "Title is required.", "kind_slug": kind_slug,
                "kind": kind, "kind_label": KIND_LABELS[kind],
                "form_data": request.POST,
            })
        metadata = {}
        if kind == SubjectKind.TRUTH:
            metadata["domain"] = request.POST.get("domain") or "claim"
        if kind == SubjectKind.BEST_DESIGN:
            metadata["requirements"] = request.POST.get("requirements", "").strip()
            metadata["constraints"]  = [c.strip() for c in
                (request.POST.get("constraints") or "").splitlines() if c.strip()]
        if kind == SubjectKind.BEST_SPEECH:
            metadata["audience"] = request.POST.get("audience", "").strip()
            metadata["occasion"] = request.POST.get("occasion", "").strip()
            metadata["tone"]     = request.POST.get("tone", "").strip()
            try:    metadata["duration_min"] = int(request.POST.get("duration_min") or 5)
            except ValueError: metadata["duration_min"] = 5
        if kind == SubjectKind.BEST_SOLUTION:
            metadata["constraints"]      = [c.strip() for c in
                (request.POST.get("constraints") or "").splitlines() if c.strip()]
            metadata["success_criteria"] = [c.strip() for c in
                (request.POST.get("success_criteria") or "").splitlines() if c.strip()]
        tags = [t.strip().lower() for t in (request.POST.get("tags") or "").split(",") if t.strip()]
        subj = WisdomSubject.objects.create(kind=kind, title=title, body=body,
                                            author=request.user, metadata=metadata, tags=tags)
        from .reputation import award, POINTS
        award(request.user, POINTS["subject_create"], "subject_create",
              subject_kind=kind, target_type="subject", target_id=subj.id)
        return redirect(f"/{kind_slug}/{subj.id}/")
    return render(request, "wisdom/subject_form.html", {
        "kind_slug": kind_slug, "kind": kind, "kind_label": KIND_LABELS[kind],
        "form_data": {},
    })
