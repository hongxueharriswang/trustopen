"""Service panel APIs — Forum, Dropbox, Assessment, Analytics.

All routes require authentication. Enrollment checks ensure that
learners interact only with courses they're actually enrolled in;
professors and staff bypass enrollment for read access.
"""

from __future__ import annotations

import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from accounts.models import User

from .models import (
    AdvisingMessage,
    AdvisingRelationship,
    AdvisingSession,
    Assessment,
    AssessmentQuestion,
    Course,
    Enrollment,
    EnrollmentStatus,
    ForumPost,
    ForumThread,
    PageView,
    PeerReview,
    PeerReviewConfig,
    SessionAttendance,
    Submission,
    VideoRoom,
    VideoRoomMember,
    VirtualSession,
)
from .reputation import POINTS, award

# ===========================================================================
# Helpers
# ===========================================================================


def _require_enrollment(user, course):
    """Return the most recent active Enrollment, or None."""
    return (
        Enrollment.objects.filter(
            offering__course=course,
            user=user,
        )
        .exclude(status=EnrollmentStatus.WITHDRAWN)
        .order_by("-enrolled_at")
        .first()
    )


def _is_privileged(user, course):
    """Professor / admin / staff."""
    if not user.is_authenticated:
        return False
    if user.role in ("admin", "staff"):
        return True
    if user.primary_role in ("professor", "program_director", "admin"):
        return True
    if course.professor_id == user.id:
        return True
    return False


def _json_body(request) -> dict:
    try:
        return json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return {}


def _err(msg, status=400):
    return JsonResponse({"error": msg}, status=status)


def _ok(data, status=200):
    return JsonResponse(data, status=status)


def _get_course(request):
    cid = request.GET.get("course_id") or _json_body(request).get("course_id")
    if not cid:
        return None
    return Course.objects.filter(id=cid).first()


# ===========================================================================
# FORUM
# ===========================================================================


@require_GET
def forum_list(request):
    """GET ?course_id=UUID&topic_path=...
    Returns threads for that course + topic scope. Learners see all
    threads; professors see all + a `can_moderate` flag."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    course = _get_course(request)
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    topic_path = request.GET.get("topic_path", "")
    threads = ForumThread.objects.filter(
        course=course,
        topic_path=topic_path,
    ).select_related("author")

    return _ok(
        {
            "threads": [
                {
                    "id": str(t.id),
                    "title": t.title,
                    "body_preview": t.body[:200],
                    "author": t.author.display_name,
                    "author_uuid": str(t.author.pk),
                    "reply_count": t.reply_count,
                    "is_pinned": t.is_pinned,
                    "is_locked": t.is_locked,
                    "created_at": t.created_at.isoformat(),
                }
                for t in threads
            ],
            "can_moderate": _is_privileged(request.user, course),
            "topic_path": topic_path,
        }
    )


@csrf_exempt
@require_POST
def forum_create_thread(request):
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    data = _json_body(request)
    course = Course.objects.filter(id=data.get("course_id")).first()
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    title = (data.get("title") or "").strip()
    body = (data.get("body") or "").strip()
    if not title or not body:
        return _err("title and body required")
    if len(title) > 300 or len(body) > 20000:
        return _err("too long")

    thread = ForumThread.objects.create(
        course=course,
        topic_path=(data.get("topic_path") or "").strip(),
        title=title,
        body=body,
        author=request.user,
    )

    # Award reputation (capped by reputation.py)
    award(
        request.user,
        POINTS["forum_post"],
        "forum_post",
        domain="contribution",
        target_type="forum_thread",
        target_id=thread.id,
    )

    return _ok(
        {
            "id": str(thread.id),
            "title": thread.title,
        },
        status=201,
    )


@require_GET
def forum_thread(request, thread_id):
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    thread = get_object_or_404(ForumThread, id=thread_id)
    enrollment = _require_enrollment(request.user, thread.course)
    if not enrollment and not _is_privileged(request.user, thread.course):
        return _err("not enrolled", 403)

    # Bump view count (fire and forget)
    ForumThread.objects.filter(id=thread.id).update(view_count=thread.view_count + 1)

    posts = thread.posts.select_related("author").order_by("created_at")

    return _ok(
        {
            "id": str(thread.id),
            "title": thread.title,
            "body": thread.body,
            "author": thread.author.display_name,
            "author_uuid": str(thread.author.pk),
            "is_locked": thread.is_locked,
            "created_at": thread.created_at.isoformat(),
            "posts": [
                {
                    "id": str(p.id),
                    "body": p.body,
                    "author": p.author.display_name,
                    "author_uuid": str(p.author.pk),
                    "created_at": p.created_at.isoformat(),
                }
                for p in posts
            ],
        }
    )


@csrf_exempt
@require_POST
def forum_reply(request, thread_id):
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    thread = get_object_or_404(ForumThread, id=thread_id)
    enrollment = _require_enrollment(request.user, thread.course)
    if not enrollment and not _is_privileged(request.user, thread.course):
        return _err("not enrolled", 403)

    if thread.is_locked and not _is_privileged(request.user, thread.course):
        return _err("thread is locked", 403)

    data = _json_body(request)
    body = (data.get("body") or "").strip()
    if not body:
        return _err("body required")
    if len(body) > 20000:
        return _err("too long")

    post = ForumPost.objects.create(
        thread=thread,
        author=request.user,
        body=body,
    )

    award(
        request.user,
        POINTS["forum_post"],
        "forum_post",
        domain="contribution",
        target_type="forum_post",
        target_id=post.id,
    )

    return _ok(
        {
            "id": str(post.id),
            "body": post.body,
            "author": post.author.display_name,
            "author_uuid": str(post.author.pk),
            "created_at": post.created_at.isoformat(),
        },
        status=201,
    )


# ===========================================================================
# DROPBOX
# ===========================================================================


@require_GET
def dropbox_list(request):
    """GET ?course_id=UUID&topic_path=...
    Lists my submissions plus available (unsubmitted) assessments."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    course = _get_course(request)
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    topic_path = request.GET.get("topic_path", "")

    assessments = Assessment.objects.filter(
        course=course,
        is_published=True,
    )
    if topic_path:
        assessments = assessments.filter(topic_path=topic_path)
    else:
        # course landing: show all
        pass

    my_subs = Submission.objects.filter(
        user=request.user,
        assessment__in=assessments,
    ).select_related("assessment")

    submitted_ids = {str(s.assessment_id) for s in my_subs}

    return _ok(
        {
            "submissions": [
                {
                    "id": str(s.id),
                    "assessment_id": str(s.assessment_id),
                    "assessment_code": s.assessment.code,
                    "assessment_title": s.assessment.title,
                    "submitted_at": s.submitted_at.isoformat(),
                    "grade": float(s.grade) if s.grade is not None else None,
                    "feedback": s.feedback,
                    "graded_at": s.graded_at.isoformat() if s.graded_at else None,
                }
                for s in my_subs
            ],
            "available": [
                {
                    "id": str(a.id),
                    "code": a.code,
                    "title": a.title,
                    "kind": a.get_kind_display(),
                    "weight": a.weight,
                    "due_at": a.due_at.isoformat() if a.due_at else None,
                    "is_quiz": a.questions.exists(),
                }
                for a in assessments
                if str(a.id) not in submitted_ids
            ],
        }
    )


@csrf_exempt
@require_POST
def dropbox_submit(request):
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    data = _json_body(request)
    assessment = Assessment.objects.filter(id=data.get("assessment_id")).first()
    if not assessment:
        return _err("assessment not found", 404)

    enrollment = _require_enrollment(request.user, assessment.course)
    if not enrollment:
        return _err("not enrolled", 403)

    if not assessment.is_published:
        return _err("assessment not published", 403)

    # One submission per assessment
    if Submission.objects.filter(assessment=assessment, user=request.user).exists():
        return _err("already submitted", 409)

    body = (data.get("body") or "").strip()
    if not body and not data.get("attachment_url"):
        return _err("body or attachment required")

    sub = Submission.objects.create(
        assessment=assessment,
        enrollment=enrollment,
        user=request.user,
        body=body,
        attachment_url=(data.get("attachment_url") or "").strip(),
    )

    return _ok(
        {
            "id": str(sub.id),
            "submitted_at": sub.submitted_at.isoformat(),
        },
        status=201,
    )


# ===========================================================================
# ASSESSMENT
# ===========================================================================


@require_GET
def assessment_list(request):
    """GET ?course_id=UUID&topic_path=...
    Lists assessments with question counts."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    course = _get_course(request)
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    topic_path = request.GET.get("topic_path", "")

    assessments = Assessment.objects.filter(
        course=course,
        is_published=True,
    )
    if topic_path:
        assessments = assessments.filter(topic_path=topic_path)

    submitted_ids = set(
        Submission.objects.filter(
            user=request.user,
            assessment__in=assessments,
        ).values_list("assessment_id", flat=True)
    )
    submitted_str = {str(i) for i in submitted_ids}

    return _ok(
        {
            "assessments": [
                {
                    "id": str(a.id),
                    "code": a.code,
                    "title": a.title,
                    "kind": a.get_kind_display(),
                    "weight": a.weight,
                    "due_at": a.due_at.isoformat() if a.due_at else None,
                    "is_quiz": a.questions.exists(),
                    "question_count": a.questions.count(),
                    "submitted": str(a.id) in submitted_str,
                    "description": a.description,
                }
                for a in assessments
            ],
        }
    )


@require_GET
def assessment_start(request, assessment_id):
    """Returns questions WITHOUT correct answers, for a quiz."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    assessment = get_object_or_404(Assessment, id=assessment_id, is_published=True)
    enrollment = _require_enrollment(request.user, assessment.course)
    if not enrollment:
        return _err("not enrolled", 403)

    if Submission.objects.filter(assessment=assessment, user=request.user).exists():
        return _err("already submitted", 409)

    questions = assessment.questions.all()
    if not questions.exists():
        return _err("this assessment has no questions — use dropbox", 400)

    return _ok(
        {
            "id": str(assessment.id),
            "code": assessment.code,
            "title": assessment.title,
            "body": assessment.body,
            "questions": [
                {
                    "id": str(q.id),
                    "order": q.order,
                    "prompt": q.prompt,
                    "kind": q.kind,
                    "options": q.options,
                    "points": q.points,
                }
                for q in questions
            ],
        }
    )


@csrf_exempt
@require_POST
def assessment_submit(request, assessment_id):
    """Auto-grade a quiz. Body: {"answers": {question_id: value}}"""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    assessment = get_object_or_404(Assessment, id=assessment_id, is_published=True)
    enrollment = _require_enrollment(request.user, assessment.course)
    if not enrollment:
        return _err("not enrolled", 403)

    if Submission.objects.filter(assessment=assessment, user=request.user).exists():
        return _err("already submitted", 409)

    data = _json_body(request)
    answers = data.get("answers") or {}
    if not isinstance(answers, dict):
        return _err("answers must be an object")

    questions = list(assessment.questions.all())
    if not questions:
        return _err("assessment has no questions", 400)

    earned = 0
    max_points = 0
    graded_results = []

    for q in questions:
        max_points += q.points
        user_answer = str(answers.get(str(q.id), "")).strip()
        correct = False

        if q.kind == "multiple_choice":
            correct = user_answer == q.correct_answer.strip()
        elif q.kind == "short_answer":
            correct = user_answer.lower() == q.correct_answer.strip().lower()
        elif q.kind == "long_answer":
            # Not auto-graded — set pending
            graded_results.append(
                {
                    "question_id": str(q.id),
                    "status": "pending_manual",
                    "points": q.points,
                    "user_answer": user_answer,
                }
            )
            continue

        if correct:
            earned += q.points
        graded_results.append(
            {
                "question_id": str(q.id),
                "status": "correct" if correct else "incorrect",
                "points": q.points,
                "user_answer": user_answer,
                "correct_answer": q.correct_answer,
            }
        )

    # Save submission
    score_pct = (earned / max_points * 100.0) if max_points else 0.0
    sub = Submission.objects.create(
        assessment=assessment,
        enrollment=enrollment,
        user=request.user,
        body=json.dumps(answers),
        grade=score_pct,
        graded_at=timezone.now(),
        feedback="",
        rubric_scores={"graded": graded_results, "earned": earned, "max": max_points},
    )

    # Pass threshold: 60%
    passed = score_pct >= 60
    if passed:
        award(
            request.user,
            POINTS["assessment_pass"],
            "assessment_pass",
            domain="learning",
            target_type="assessment",
            target_id=assessment.id,
        )

    return _ok(
        {
            "submission_id": str(sub.id),
            "score_pct": round(score_pct, 1),
            "earned": earned,
            "max": max_points,
            "passed": passed,
            "results": graded_results,
        },
        status=201,
    )


# ===========================================================================
# ANALYTICS
# ===========================================================================


@require_GET
def analytics_summary(request):
    """GET ?course_id=UUID
    Returns the learner's own analytics for a course."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    course = _get_course(request)
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    # My submissions for this course
    subs = Submission.objects.filter(
        user=request.user,
        assessment__course=course,
    ).select_related("assessment")

    graded = [s for s in subs if s.grade is not None]
    avg_grade = sum(float(s.grade) for s in graded) / len(graded) if graded else None

    # Forum activity
    thread_count = ForumThread.objects.filter(
        course=course, author=request.user
    ).count()
    post_count = ForumPost.objects.filter(
        thread__course=course, author=request.user
    ).count()

    # AI tutor usage
    from .models import AIContribution

    ai_count = AIContribution.objects.filter(course=course, user=request.user).count()

    # Recent page views (last 30)
    views = PageView.objects.filter(
        course=course,
        user=request.user,
    )[:30]

    # Total assessments available
    total_assessments = Assessment.objects.filter(
        course=course, is_published=True
    ).count()

    return _ok(
        {
            "enrollment": {
                "status": enrollment.get_status_display() if enrollment else "—",
                "enrolled_at": enrollment.enrolled_at.isoformat()
                if enrollment
                else None,
            },
            "assessments": {
                "total": total_assessments,
                "submitted": len(subs),
                "graded": len(graded),
                "avg_grade": round(avg_grade, 1) if avg_grade is not None else None,
            },
            "forum": {
                "threads": thread_count,
                "posts": post_count,
            },
            "ai_tutor": {"conversations": ai_count},
            "recent_views": [
                {
                    "topic_path": v.topic_path or "(course home)",
                    "viewed_at": v.created_at.isoformat(),
                }
                for v in views
            ],
            "can_see_course_stats": _is_privileged(request.user, course),
        }
    )


# ===========================================================================
# COLLABORATION (Peer Review)
# ===========================================================================


@require_GET
def collab_list(request):
    """GET ?course_id=UUID
    Returns (a) reviews I still need to do, and (b) reviews of my
    submissions with their statuses."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    course = _get_course(request)
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    # Reviews I need to complete
    to_do = (
        PeerReview.objects.filter(
            reviewer=request.user,
            submission__assessment__course=course,
        )
        .exclude(status="submitted")
        .select_related(
            "submission__assessment",
            "submission__user",
        )
    )

    # Reviews of my submissions
    of_mine = PeerReview.objects.filter(
        submission__user=request.user,
        submission__assessment__course=course,
    ).select_related("submission__assessment", "reviewer")

    # Group my submissions with their reviews
    my_submissions = {}
    for r in of_mine:
        sid = str(r.submission_id)
        if sid not in my_submissions:
            my_submissions[sid] = {
                "submission_id": sid,
                "assessment_code": r.submission.assessment.code,
                "assessment_title": r.submission.assessment.title,
                "reviews": [],
            }
        my_submissions[sid]["reviews"].append(
            {
                "status": r.status,
                "total_score": _review_total(r),
                "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
            }
        )

    for v in my_submissions.values():
        scored = [
            r["total_score"] for r in v["reviews"] if r["total_score"] is not None
        ]
        v["received_count"] = len(scored)
        v["average_score"] = round(sum(scored) / len(scored), 1) if scored else None

    return _ok(
        {
            "to_review": [
                {
                    "id": str(r.id),
                    "assessment_code": r.submission.assessment.code,
                    "assessment_title": r.submission.assessment.title,
                    "due_at": r.due_at.isoformat() if r.due_at else None,
                }
                for r in to_do
            ],
            "my_submissions": list(my_submissions.values()),
        }
    )


@require_GET
def collab_review(request, review_id):
    """Get an anonymized submission + rubric to review."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    review = get_object_or_404(PeerReview, id=review_id, reviewer=request.user)
    if review.status == "submitted":
        return _err("already submitted", 409)

    submission = review.submission
    config = getattr(submission.assessment, "peer_review_config", None)
    if not config:
        return _err("peer review not configured", 400)

    return _ok(
        {
            "review_id": str(review.id),
            "assessment": {
                "code": submission.assessment.code,
                "title": submission.assessment.title,
                "rubric": config.rubric,
                "instructions": config.instructions,
            },
            "submission": {
                "body": submission.body,
                "attachment_url": submission.attachment_url,
                "author": None
                if config.anonymize_authors
                else submission.user.display_name,
            },
        }
    )


@csrf_exempt
@require_POST
def collab_review_submit(request, review_id):
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    review = get_object_or_404(PeerReview, id=review_id, reviewer=request.user)
    if review.status == "submitted":
        return _err("already submitted", 409)

    data = _json_body(request)
    scores = data.get("scores") or {}
    comments = (data.get("comments") or "").strip()

    if not isinstance(scores, dict):
        return _err("scores must be an object")
    if not scores:
        return _err("at least one score is required")

    review.scores = scores
    review.comments = comments
    review.status = "submitted"
    review.submitted_at = timezone.now()
    review.save(update_fields=["scores", "comments", "status", "submitted_at"])

    return _ok({"id": str(review.id), "submitted": True})


def _review_total(review):
    """Sum of score values, or None."""
    if not review.scores:
        return None
    try:
        return sum(float(v) for v in review.scores.values())
    except (ValueError, TypeError):
        return None


# ===========================================================================
# VIRTUAL CLASSROOM
# ===========================================================================


@require_GET
def classroom_list(request):
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    course = _get_course(request)
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    now = timezone.now()
    sessions = (
        VirtualSession.objects.filter(
            course=course,
        )
        .exclude(status="cancelled")
        .select_related("host")
    )

    live, upcoming, past = [], [], []
    for s in sessions:
        payload = {
            "id": str(s.id),
            "title": s.title,
            "description": s.description,
            "kind": s.get_kind_display(),
            "host": s.host.display_name,
            "starts_at": s.starts_at.isoformat(),
            "duration": s.duration_minutes,
            "is_live": s.is_live,
            "join_url": s.join_url,
            "recording_url": s.recording_url,
            "attendees": s.attendance.count(),
            "notes": s.notes,
        }
        if s.is_live:
            live.append(payload)
        elif s.starts_at > now:
            upcoming.append(payload)
        else:
            past.append(payload)

    # Take the 5 most recent past
    past = sorted(past, key=lambda x: x["starts_at"], reverse=True)[:5]

    return _ok(
        {
            "live": live,
            "upcoming": list(reversed(upcoming))[:5],
            "past": past,
        }
    )


@csrf_exempt
@require_POST
def classroom_join(request, session_id):
    """Record attendance and return a prefilled join URL."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    session = get_object_or_404(VirtualSession, id=session_id)
    enrollment = _require_enrollment(request.user, session.course)
    if not enrollment and not _is_privileged(request.user, session.course):
        return _err("not enrolled", 403)

    if session.status == "cancelled":
        return _err("session cancelled", 403)
    if session.status == "ended":
        return _err("session has ended", 403)

    # Record attendance
    att, _ = SessionAttendance.objects.get_or_create(
        session=session,
        user=request.user,
    )

    # Build a Jitsi join URL with the user's display name prefilled
    from urllib.parse import quote

    join_url = session.join_url
    if session.provider == "jitsi" and session.room_name:
        join_url = (
            f"https://meet.jit.si/{session.room_name}"
            f"#config.prejoinPageEnabled=false"
            f'&userInfo.displayName="{quote(request.user.display_name)}"'
        )

    return _ok(
        {
            "join_url": join_url,
            "session_id": str(session.id),
            "attendance_id": str(att.id),
        }
    )


# ===========================================================================
# ADVISING
# ===========================================================================


@require_GET
def advising_list(request):
    """Role-aware advising payload.

    If the current user is an advisor → returns advisees + sessions.
    If the current user is an advisee → returns advisor + sessions + messages.
    If both → returns both shapes.
    """
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    course = _get_course(request)
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    # As advisor
    advising = list(
        AdvisingRelationship.objects.filter(
            advisor=request.user,
            course=course,
            active=True,
        ).select_related("advisee")
    )

    advisees = []
    for rel in advising:
        enr = Enrollment.objects.filter(
            offering__course=course,
            user=rel.advisee,
        ).first()
        subs = Submission.objects.filter(
            user=rel.advisee,
            assessment__course=course,
        )
        graded = [s for s in subs if s.grade is not None]
        avg = sum(float(s.grade) for s in graded) / len(graded) if graded else None

        next_session = (
            AdvisingSession.objects.filter(
                relationship=rel,
                status="scheduled",
            )
            .order_by("scheduled_for")
            .first()
        )

        advisees.append(
            {
                "relationship_id": str(rel.id),
                "advisee_id": str(rel.advisee.pk),
                "advisee_name": rel.advisee.display_name,
                "enrolled": bool(enr),
                "submissions": len(subs),
                "avg_grade": round(avg, 1) if avg is not None else None,
                "next_session": {
                    "title": next_session.title,
                    "scheduled_for": next_session.scheduled_for.isoformat(),
                }
                if next_session
                else None,
            }
        )

    # As advisee
    advised_by = list(
        AdvisingRelationship.objects.filter(
            advisee=request.user,
            course=course,
            active=True,
        ).select_related("advisor")
    )

    advisors = []
    for rel in advised_by:
        next_session = (
            AdvisingSession.objects.filter(
                relationship=rel,
                status="scheduled",
            )
            .order_by("scheduled_for")
            .first()
        )

        recent_msgs = rel.messages.select_related("author").order_by("-created_at")[:5]

        advisors.append(
            {
                "relationship_id": str(rel.id),
                "advisor_name": rel.advisor.display_name,
                "next_session": {
                    "title": next_session.title,
                    "scheduled_for": next_session.scheduled_for.isoformat(),
                }
                if next_session
                else None,
                "recent_messages": [
                    {
                        "id": str(m.id),
                        "author": m.author.display_name,
                        "author_uuid": str(m.author.pk),
                        "body": m.body,
                        "created_at": m.created_at.isoformat(),
                    }
                    for m in reversed(list(recent_msgs))
                ],
            }
        )

    return _ok(
        {
            "as_advisor": advisees,
            "as_advisee": advisors,
        }
    )


@csrf_exempt
@require_POST
def advising_send_message(request):
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    data = _json_body(request)
    rel = AdvisingRelationship.objects.filter(
        id=data.get("relationship_id"),
        active=True,
    ).first()
    if not rel:
        return _err("relationship not found", 404)

    if request.user not in (rel.advisor, rel.advisee):
        return _err("not a party to this relationship", 403)

    body = (data.get("body") or "").strip()
    if not body:
        return _err("body required")
    if len(body) > 10000:
        return _err("too long")

    msg = AdvisingMessage.objects.create(
        relationship=rel,
        author=request.user,
        body=body,
    )

    return _ok(
        {
            "id": str(msg.id),
            "author": msg.author.display_name,
            "created_at": msg.created_at.isoformat(),
        },
        status=201,
    )


# ===========================================================================
# VIDEO ROOMS (ad-hoc WebRTC)
# ===========================================================================


@require_GET
def video_list(request):
    """GET ?course_id=UUID
    Returns active rooms + recent rooms + my recent rooms."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    course = _get_course(request)
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    from datetime import timedelta

    cutoff = timezone.now() - timedelta(hours=2)

    active = (
        VideoRoom.objects.filter(
            course=course,
            last_activity_at__gte=cutoff,
        )
        .select_related("created_by")
        .order_by("-last_activity_at")
    )

    recent = (
        VideoRoom.objects.filter(
            course=course,
            last_activity_at__lt=cutoff,
        )
        .select_related("created_by")
        .order_by("-last_activity_at")[:5]
    )

    # Rooms I've attended
    my_room_ids = (
        VideoRoomMember.objects.filter(
            user=request.user,
            room__course=course,
        )
        .values_list("room_id", flat=True)
        .distinct()
    )
    mine = (
        VideoRoom.objects.filter(id__in=my_room_ids)
        .select_related("created_by")
        .order_by("-last_activity_at")[:5]
    )

    def serialize(r):
        return {
            "id": str(r.id),
            "name": r.name,
            "description": r.description,
            "created_by": r.created_by.display_name if r.created_by else "—",
            "participants": r.active_member_count,
            "last_activity": r.last_activity_at.isoformat(),
            "is_active": r.is_active,
            "join_path": f"/courses/{course.slug}/conference/{r.name}/",
        }

    return _ok(
        {
            "active": [serialize(r) for r in active],
            "recent": [serialize(r) for r in recent],
            "mine": [serialize(r) for r in mine],
        }
    )


@csrf_exempt
@require_POST
def video_create(request):
    """POST {"course_id": ..., "name": ..., "description": ...}
    Creates (or finds) a room and returns its join path."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    data = _json_body(request)
    course = Course.objects.filter(id=data.get("course_id")).first()
    if not course:
        return _err("course not found", 404)

    enrollment = _require_enrollment(request.user, course)
    if not enrollment and not _is_privileged(request.user, course):
        return _err("not enrolled", 403)

    raw = (data.get("name") or "").strip().lower()
    # Slugify-ish: keep letters, digits, hyphens
    import re as _re

    slug = _re.sub(r"[^a-z0-9-]+", "-", raw).strip("-")[:60]
    if not slug:
        return _err("name required")
    if len(slug) < 2:
        return _err("name too short")

    room, created = VideoRoom.objects.get_or_create(
        course=course,
        name=slug,
        defaults={
            "created_by": request.user,
            "description": (data.get("description") or "").strip()[:300],
        },
    )
    room.last_activity_at = timezone.now()
    room.save(update_fields=["last_activity_at"])

    return _ok(
        {
            "id": str(room.id),
            "name": room.name,
            "join_path": f"/courses/{course.slug}/conference/{room.name}/",
            "created": created,
        },
        status=201 if created else 200,
    )


@csrf_exempt
@require_POST
def video_join_track(request, room_id):
    """Called by the conference page before it opens the WebSocket.
    Records membership and returns the WebSocket path."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    room = get_object_or_404(VideoRoom, id=room_id)
    enrollment = _require_enrollment(request.user, room.course)
    if not enrollment and not _is_privileged(request.user, room.course):
        return _err("not enrolled", 403)

    VideoRoomMember.objects.update_or_create(
        room=room,
        user=request.user,
        defaults={"left_at": None, "joined_at": timezone.now()},
    )
    room.last_activity_at = timezone.now()
    room.save(update_fields=["last_activity_at"])

    return _ok(
        {
            "room_id": str(room.id),
            "room_name": room.name,
            "course": room.course.code,
            "ws_path": f"/ws/conference/{room.course.code}/{room.name}/",
        }
    )


@csrf_exempt
@require_POST
def video_leave_track(request, room_id):
    """Called when the conference page unloads or the user leaves."""
    if not request.user.is_authenticated:
        return _err("auth required", 401)

    room = get_object_or_404(VideoRoom, id=room_id)
    VideoRoomMember.objects.filter(
        room=room,
        user=request.user,
        left_at__isnull=True,
    ).update(left_at=timezone.now())

    return _ok({"left": True})
