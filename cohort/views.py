import asyncio
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone

from accounts.models import User
from .models import (
    Cohort, Membership, Channel, ChannelMessage, Event, EventAttendance,
    Poll, PollOption, PollVote, Project, Task, Document, Announcement,
    Badge, UserBadge, CohortKind, MemberRole, ChannelKind, TaskState,
)
from .ollama_client import OllamaClient
from .reputation import award, POINTS


def _models():
    try: return asyncio.run(OllamaClient().list_model_names())
    except Exception: return ["llama3"]


def _my_membership(cohort, user):
    if not user.is_authenticated: return None
    return Membership.objects.filter(cohort=cohort, user=user,
                                       is_active=True).first()


def home(request):
    cohorts = Cohort.objects.filter(is_archived=False,
                                      visibility="public"
                                      ).annotate(n_members=Count("memberships")
                                      ).order_by("-updated_at")[:9]
    stats = {
        "cohorts": Cohort.objects.filter(is_archived=False).count(),
        "members": Membership.objects.count(),
        "events": Event.objects.filter(starts_at__gte=timezone.now()).count(),
        "polls": Poll.objects.filter(is_closed=False).count(),
    }
    my_cohorts = []
    if request.user.is_authenticated:
        my_cohorts = list(Membership.objects.filter(
            user=request.user, is_active=True).select_related("cohort"))
    return render(request, "cohort/home.html", {
        "cohorts": cohorts, "stats": stats, "my_cohorts": my_cohorts,
        "models": _models(),
    })


def explore(request):
    qs = Cohort.objects.filter(is_archived=False, visibility="public"
                                ).annotate(n_members=Count("memberships"))
    if k := request.GET.get("kind"): qs = qs.filter(kind=k)
    if q := request.GET.get("q"):
        qs = qs.filter(Q(name__icontains=q) | Q(tagline__icontains=q)
                        | Q(description__icontains=q))
    return render(request, "cohort/explore.html", {
        "cohorts": qs, "filter_kind": k or "", "filter_q": q or "",
        "kinds": CohortKind.choices,
    })


@login_required
def my_cohorts(request):
    memberships = Membership.objects.filter(user=request.user, is_active=True
                                             ).select_related("cohort")
    return render(request, "cohort/my_cohorts.html", {
        "memberships": memberships,
    })


@login_required
def cohort_create(request):
    if request.method == "POST":
        c = Cohort.objects.create(
            name=request.POST.get("name", "").strip(),
            tagline=request.POST.get("tagline", "").strip(),
            description=request.POST.get("description", "").strip(),
            kind=request.POST.get("kind", "community"),
            visibility=request.POST.get("visibility", "public"),
            emoji=request.POST.get("emoji", "🌱"),
            cover_color=request.POST.get("cover_color", "#7C3AED"),
            owner=request.user,
            tags=[t.strip().lower() for t in
                  (request.POST.get("tags") or "").split(",") if t.strip()],
        )
        Membership.objects.create(cohort=c, user=request.user, role="owner")
        # Create default channels
        Channel.objects.create(cohort=c, name="general", order=1,
                                description="Everything and anything")
        Channel.objects.create(cohort=c, name="introductions", order=2,
                                description="Say hello to the community")
        Channel.objects.create(cohort=c, name="help", order=3,
                                description="Ask questions and get help")
        award(request.user, POINTS["cohort_create"], "cohort_create",
              cohort=c, domain="leadership")
        return redirect("cohort-detail", slug=c.slug)
    return render(request, "cohort/cohort_form.html", {
        "kinds": CohortKind.choices, "models": _models(),
    })


def _require_member(request, cohort):
    m = _my_membership(cohort, request.user)
    if not m and cohort.visibility != "public":
        raise Http404
    return m


def cohort_detail(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug, is_archived=False)
    m = _require_member(request, cohort)
    # Ensure only members can see details
    if not m and not request.user.is_authenticated:
        return render(request, "cohort/cohort_public.html", {
            "cohort": cohort,
        })
    if not m:
        return redirect("cohort-join", slug=cohort.slug)

    recent_announcements = cohort.announcements.all()[:3]
    upcoming_events = cohort.events.filter(starts_at__gte=timezone.now()
                                             )[:5]
    open_polls = [p for p in cohort.polls.all()[:10] if p.is_open()][:3]
    channels = cohort.channels.filter(is_archived=False)
    projects = cohort.projects.filter(is_archived=False)[:5]
    members_preview = cohort.memberships.select_related("user"
        ).order_by("-joined_at")[:8]

    return render(request, "cohort/cohort_detail.html", {
        "cohort": cohort, "membership": m,
        "announcements": recent_announcements,
        "events": upcoming_events, "polls": open_polls,
        "channels": channels, "projects": projects,
        "members": members_preview, "models": _models(),
    })


@login_required
def cohort_join(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if cohort.visibility == "private":
        return render(request, "cohort/cohort_public.html", {
            "cohort": cohort, "error": "This cohort is invite-only.",
        })
    m, created = Membership.objects.get_or_create(
        cohort=cohort, user=request.user,
        defaults={"role": MemberRole.MEMBER},
    )
    if created:
        award(request.user, POINTS["join"], "join", cohort=cohort)
    return redirect("cohort-detail", slug=cohort.slug)


# ---- Channels ---------------------------------------------------------
def channel_detail(request, slug, pk):
    cohort = get_object_or_404(Cohort, slug=slug)
    m = _my_membership(cohort, request.user)
    if not m: raise Http404
    channel = get_object_or_404(Channel, id=pk, cohort=cohort)
    messages = channel.messages.select_related("author").order_by("created_at")
    # Limit to last 200 for performance
    messages = list(messages)[-200:]
    channels = cohort.channels.filter(is_archived=False)
    return render(request, "cohort/channel_detail.html", {
        "cohort": cohort, "membership": m, "channel": channel,
        "messages": messages, "channels": channels, "models": _models(),
    })


# ---- Members ----------------------------------------------------------
def members(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    memberships = cohort.memberships.select_related("user"
        ).order_by("-role","-joined_at")
    return render(request, "cohort/members.html", {
        "cohort": cohort, "memberships": memberships,
    })


# ---- Events -----------------------------------------------------------
def events(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    upcoming = cohort.events.filter(starts_at__gte=timezone.now()
                                      ).order_by("starts_at")
    past = cohort.events.filter(starts_at__lt=timezone.now()
                                  ).order_by("-starts_at")[:10]
    return render(request, "cohort/events.html", {
        "cohort": cohort, "upcoming": upcoming, "past": past,
    })


@login_required
def event_create(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    if request.method == "POST":
        try:
            starts = timezone.datetime.fromisoformat(
                request.POST["starts_at"]).astimezone(timezone.get_current_timezone())
        except Exception:
            return render(request, "cohort/event_form.html", {
                "cohort": cohort, "error": "Invalid start time.",
            })
        e = Event.objects.create(
            cohort=cohort,
            title=request.POST.get("title", "").strip(),
            description=request.POST.get("description", "").strip(),
            kind=request.POST.get("kind", "meeting"),
            starts_at=starts,
            location=request.POST.get("location", "").strip(),
            virtual_url=request.POST.get("virtual_url", "").strip(),
            created_by=request.user,
        )
        EventAttendance.objects.create(event=e, user=request.user, status="going")
        award(request.user, POINTS["event_host"], "event_host",
              cohort=cohort, domain="leadership")
        return redirect("cohort-events", slug=cohort.slug)
    return render(request, "cohort/event_form.html", {"cohort": cohort})


# ---- Polls ------------------------------------------------------------
def polls(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    all_polls = cohort.polls.all()[:50]
    return render(request, "cohort/polls.html", {
        "cohort": cohort, "polls": all_polls,
    })


@login_required
def poll_create(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    if request.method == "POST":
        p = Poll.objects.create(
            cohort=cohort,
            question=request.POST.get("question", "").strip(),
            description=request.POST.get("description", "").strip(),
            kind=request.POST.get("kind", "single"),
            created_by=request.user,
        )
        options = [o.strip() for o in
                   (request.POST.get("options") or "").splitlines() if o.strip()]
        for i, label in enumerate(options):
            PollOption.objects.create(poll=p, label=label, order=i)
        award(request.user, POINTS["poll_create"], "poll_create", cohort=cohort)
        return redirect("cohort-polls", slug=cohort.slug)
    return render(request, "cohort/poll_form.html", {"cohort": cohort})


@login_required
def poll_vote(request, slug, pk):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    poll = get_object_or_404(Poll, id=pk, cohort=cohort)
    if request.method == "POST" and poll.is_open():
        # Simple single-choice payload
        option_id = request.POST.get("option_id")
        if option_id:
            PollVote.objects.update_or_create(
                poll=poll, user=request.user,
                defaults={"payload": {"option_id": option_id}},
            )
    return redirect("cohort-polls", slug=cohort.slug)


# ---- Projects ---------------------------------------------------------
def projects(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    projects = cohort.projects.filter(is_archived=False).annotate(
        n_tasks=Count("tasks"))
    return render(request, "cohort/projects.html", {
        "cohort": cohort, "projects": projects,
    })


@login_required
def project_detail(request, slug, pk):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    project = get_object_or_404(Project, id=pk, cohort=cohort)
    tasks_by_state = {
        state: project.tasks.filter(state=state).order_by("order","due_date")
        for state, _ in TaskState.choices
    }
    return render(request, "cohort/project_detail.html", {
        "cohort": cohort, "project": project,
        "tasks_by_state": tasks_by_state,
    })


@login_required
def project_create(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    if request.method == "POST":
        project = Project.objects.create(
            cohort=cohort,
            name=request.POST.get("name", "").strip(),
            description=request.POST.get("description", "").strip(),
            created_by=request.user,
        )
        return redirect("cohort-project-detail", slug=cohort.slug, pk=project.id)
    return render(request, "cohort/project_form.html", {"cohort": cohort})


@login_required
def task_create(request, slug, pk):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    project = get_object_or_404(Project, id=pk, cohort=cohort)
    if request.method == "POST":
        Task.objects.create(
            project=project,
            title=request.POST.get("title", "").strip(),
            description=request.POST.get("description", "").strip(),
            state=request.POST.get("state", "todo"),
        )
        return redirect("cohort-project-detail", slug=cohort.slug, pk=project.id)
    return redirect("cohort-project-detail", slug=cohort.slug, pk=project.id)


# ---- Documents --------------------------------------------------------
def documents(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    docs = cohort.documents.all()[:50]
    return render(request, "cohort/documents.html", {
        "cohort": cohort, "documents": docs,
    })


@login_required
def document_create(request, slug):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    if request.method == "POST":
        d = Document.objects.create(
            cohort=cohort,
            title=request.POST.get("title", "").strip(),
            body=request.POST.get("body", "").strip(),
            created_by=request.user,
            last_edited_by=request.user,
        )
        award(request.user, POINTS["doc_create"], "doc_create",
              cohort=cohort, domain="helpfulness")
        return redirect("cohort-documents", slug=cohort.slug)
    return render(request, "cohort/document_form.html", {"cohort": cohort})


def document_detail(request, slug, pk):
    cohort = get_object_or_404(Cohort, slug=slug)
    if not _my_membership(cohort, request.user): raise Http404
    doc = get_object_or_404(Document, id=pk, cohort=cohort)
    return render(request, "cohort/document_detail.html", {
        "cohort": cohort, "document": doc,
    })


# ---- AI workbench -----------------------------------------------------
@login_required
def ai_workbench(request):
    recent = []  # filled if user has AI history
    from .models import AIContribution
    recent = AIContribution.objects.filter(invoked_by=request.user)[:10]
    my = Membership.objects.filter(user=request.user, is_active=True
                                    ).select_related("cohort")
    return render(request, "cohort/ai_workbench.html", {
        "my_cohorts": my, "history": recent, "models": _models(),
    })
