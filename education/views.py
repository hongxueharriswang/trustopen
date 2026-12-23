import asyncio

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .injection import effective_services
from .models import (
    Assessment,
    ClassOffering,
    Course,
    Credential,
    CredentialAward,
    DeliveryMode,
    Enrollment,
    EnrollmentStatus,
    Institution,
    Lesson,
    Module,
    Program,
    ProgramOutcome,
    ServiceKind,
    Unit,
)
from .ollama_client import OllamaClient


def _models():
    try:
        return asyncio.run(OllamaClient().list_model_names())
    except Exception:
        return ["llama3"]


def home(request):
    stats = {
        "programs": Program.objects.filter(is_published=True).count(),
        "courses": Course.objects.filter(is_published=True).count(),
        "learners": Enrollment.objects.values("user").distinct().count(),
        "credentials": CredentialAward.objects.count(),
    }
    featured = Course.objects.filter(is_published=True).order_by("-updated_at")[:6]
    my_programs = []
    my_courses = []
    if request.user.is_authenticated:
        my_programs = Program.objects.filter(director=request.user, is_archived=False)
        my_courses = Course.objects.filter(professor=request.user, is_deployed=True)
    return render(
        request,
        "education/home.html",
        {
            "stats": stats,
            "featured": featured,
            "my_programs": my_programs,
            "my_courses": my_courses,
            "models": _models(),
        },
    )


def catalog(request):
    qs = Course.objects.filter(is_published=True).select_related("professor", "program")
    if d := request.GET.get("discipline"):
        qs = qs.filter(discipline__icontains=d)
    if diff := request.GET.get("difficulty"):
        qs = qs.filter(difficulty=diff)
    if q := request.GET.get("q"):
        qs = qs.filter(
            Q(title__icontains=q) | Q(description__icontains=q) | Q(code__icontains=q)
        )
    disciplines = qs.values_list("discipline", flat=True).distinct()
    return render(
        request,
        "education/catalog.html",
        {
            "courses": qs,
            "disciplines": [d for d in disciplines if d],
            "filter_discipline": d or "",
            "filter_difficulty": diff or "",
            "filter_q": q or "",
        },
    )


def catalog_list(request):
    from .models import Catalog

    catalogs = Catalog.objects.filter(is_published=True).select_related("institution")
    return render(
        request,
        "education/catalog_list.html",
        {
            "catalogs": catalogs,
        },
    )


def program_list(request):
    programs = Program.objects.filter(
        is_published=True, is_archived=False
    ).select_related("institution", "director")
    return render(
        request,
        "education/program_list.html",
        {
            "programs": programs,
        },
    )


def program_detail(request, slug):
    program = get_object_or_404(Program, slug=slug)
    if not program.is_published and (
        not request.user.is_authenticated or request.user != program.director
    ):
        raise Http404
    courses = program.courses.filter(is_published=True).order_by("code")
    outcomes = program.outcomes.all()
    credentials = program.credentials.all()
    return render(
        request,
        "education/program_detail.html",
        {
            "program": program,
            "courses": courses,
            "outcomes": outcomes,
            "credentials": credentials,
        },
    )

def course_detail(request, slug):
    course = get_object_or_404(Course, slug=slug, is_deployed=True)
    if not course.is_published and (
        not request.user.is_authenticated or request.user != course.professor
    ):
        raise Http404
    modules = course.modules.all().prefetch_related("units__Lessons")
    offerings = course.offerings.all()
    assessments = course.assessments.filter(is_published=True)
    # Services at course level
    services = effective_services(course)
    enabled = [ServiceKind(k).label for k, v in services.items() if v["enabled"]]
    enrolled = False
    if request.user.is_authenticated:
        enrolled = Enrollment.objects.filter(
            offering__course=course,
            user=request.user,
        ).exists()
    return render(
        request,
        "education/course_detail.html",
        {
            "course": course,
            "modules": modules,
            "offerings": offerings,
            "assessments": assessments,
            "services": services,
            "enabled_services": enabled,
            "enrolled": enrolled,
        },
    )

@login_required
def enroll(request, slug):
    from django.contrib import messages
    from django.shortcuts import get_object_or_404, redirect
    from django.utils import timezone

    course = get_object_or_404(Course, slug=slug, is_published=True)
    OfferingModel = Enrollment._meta.get_field("offering").related_model

    offering = OfferingModel.objects.filter(course=course).first()
    if offering is None:
        messages.error(
            request,
            f"Enrollment is not open for {course.title}. "
            f"An administrator must create an offering first.",
        )
        return _back_to(request, slug)

    status_value = "active"
    if hasattr(Enrollment, "Status") and hasattr(Enrollment.Status, "ACTIVE"):
        status_value = Enrollment.Status.ACTIVE

    enrollment, created = Enrollment.objects.get_or_create(
        user=request.user,
        offering=offering,
        defaults={"status": status_value},
    )

    if created:
        messages.success(request, f"You are now enrolled in {course.title}.")
    else:
        messages.info(request, f"You are already enrolled in {course.title}.")

    return _back_to(request, slug)


def _back_to(request, slug):
    """Redirect back to wherever the user came from within the course."""
    referer = request.META.get("HTTP_REFERER", "")
    if referer and f"/education/learn/{slug}/" in referer:
        # Keep them on the page they clicked from (tutorial.html, etc.).
        return redirect(referer)
    return redirect(f"/education/learn/{slug}/")


@login_required
def learner_dashboard(request):
    enr = Enrollment.objects.filter(user=request.user).select_related(
        "offering__course", "offering__term"
    )
    awards = CredentialAward.objects.filter(user=request.user).select_related(
        "credential"
    )
    return render(
        request,
        "education/learner_dashboard.html",
        {
            "enrollments": enr,
            "awards": awards,
        },
    )
from accounts.zones import Zone


@login_required
def professor_dashboard(request):
    if not request.user.has_zone_role(
        Zone.EDUCATION, "professor", "program_director", "admin"):
        return render(
            request,
            "education/professor_dashboard.html",
            {
                "not_professor": True,
            },
        )
    courses = Course.objects.filter(professor=request.user).annotate(
        n_modules=Count("modules")
    )
    return render(
        request,
        "education/professor_dashboard.html",
        {
            "courses": courses,
            "models": _models(),
        },
    )


@login_required
def program_director_dashboard(request):
    if request.user.primary_role not in ("program_director", "admin"):
        return render(
            request,
            "education/program_director_dashboard.html",
            {
                "not_director": True,
            },
        )
    programs = Program.objects.filter(director=request.user).select_related(
        "institution"
    )
    return render(
        request,
        "education/program_director_dashboard.html",
        {
            "programs": programs,
        },
    )


def credentials_list(request):
    creds = Credential.objects.all().select_related("issuer", "program")
    my_awards = []
    if request.user.is_authenticated:
        my_awards = CredentialAward.objects.filter(user=request.user).select_related(
            "credential"
        )
    return render(
        request,
        "education/credentials.html",
        {
            "credentials": creds,
            "my_awards": my_awards,
        },
    )


def deploy_help(request):
    """Documents the deploy-course CLI."""
    return render(request, "education/deploy_help.html", {})


@login_required
def video_room_page(request, slug, room_name):
    """Full-screen WebRTC conference page."""
    from .models import VideoRoom

    course = get_object_or_404(Course, slug=slug)
    enrollment = (
        Enrollment.objects.filter(
            offering__course=course,
            user=request.user,
        )
        .exclude(status=EnrollmentStatus.WITHDRAWN)
        .first()
    )
    if (
        not enrollment
        and not request.user.has_zone_role(
        Zone.EDUCATION, "professor", "program_director", "admin")
        and request.user.role not in ("admin", "staff")
    ):
        raise Http404

    room = get_object_or_404(VideoRoom, course=course, name=room_name)

    return render(
        request,
        "education/conference.html",
        {
            "course": course,
            "room": room,
            "user_display": request.user.display_name,
        },
    )

