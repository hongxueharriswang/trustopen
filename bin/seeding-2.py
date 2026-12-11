#!/usr/bin/env python3
"""Seed collaboration, virtual classroom, and advising for the demo."""

import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from datetime import timedelta

from django.utils import timezone

from accounts.models import User
from education.models import (
    AdvisingMessage,
    AdvisingRelationship,
    AdvisingSession,
    Assessment,
    Catalog,
    ClassOffering,
    Course,
    Enrollment,
    PeerReview,
    PeerReviewConfig,
    ServiceConfig,
    ServiceKind,
    ServiceScope,
    Submission,
    Term,
    VirtualSession,
)


def find_active_course():
    """Find the course that seeding-1.py seeded (has a Q1 assessment)."""
    # 1. Course that has the Q1 assessment seeding-1 created
    q1 = Assessment.objects.filter(code="Q1").select_related("course").first()
    if q1 and q1.course:
        return q1.course

    # 2. Legacy: COMP328 by code
    c = Course.objects.filter(code="COMP328").first()
    if c:
        return c

    # 3. Any course in any catalog
    c = Course.objects.filter(catalog__isnull=False).first()
    if c:
        return c

    # 4. Any course at all
    return Course.objects.first()


def get_or_create_user(username, password, role, email=None):
    u, created = User.objects.get_or_create(
        username=username,
        defaults={
            "email": email or f"{username}@example.com",
            "primary_role": role,
        },
    )
    if created:
        u.set_password(password)
        u.save()
        print(f"  ✓ Created user: {username} / {password}")
    else:
        print(f"  · Existing user: {username}")
    return u


def main():
    from django.conf import settings

    print(f"DB: {settings.DATABASES['default']['NAME']}")
    print()

    course = find_active_course()
    if not course:
        print("! No courses — run seeding-1.py first")
        return
    print(f"Course: {course.code} — {course.title}")

    catalog = course.catalog
    if not catalog:
        print("! Course has no catalog — deploy it first")
        return

    offering = course.offerings.first()
    if not offering:
        print("! No offering — run seeding-1.py first")
        return

    quiz = Assessment.objects.filter(course=course, code="Q1").first()
    assign = Assessment.objects.filter(course=course, code="A1").first()
    if not quiz or not assign:
        print(f"! Q1 / A1 not on {course.code} — run seeding-1.py first")
        return

    # ---- Enable the three new services --------------------------------
    for svc in ["collaboration", "virtual_classroom", "advising"]:
        ServiceConfig.objects.update_or_create(
            scope_type=ServiceScope.COURSE,
            scope_id=catalog.id,
            service=svc,
            defaults={"enabled": True},
        )
    print("✓ Enabled: collaboration, virtual_classroom, advising")

    # ---- Users --------------------------------------------------------
    print()
    print("Users:")
    dr_smith = get_or_create_user(
        "dr.smith", "dr12345678", "professor", email="dr.smith@example.com"
    )
    lord = User.objects.filter(username="lord").first()
    if not lord:
        print("! 'lord' user missing")
        return

    # ---- Enroll everyone in this course --------------------------------
    for u in (lord, dr_smith):
        Enrollment.objects.get_or_create(
            offering=offering,
            user=u,
        )

    stu2 = get_or_create_user("student2", "student234", "learner")
    stu3 = get_or_create_user("student3", "student345", "learner")
    for u in (stu2, stu3):
        Enrollment.objects.get_or_create(offering=offering, user=u)

    # ---- Collaboration — enable peer review, seed submissions -------
    print()
    print("Collaboration:")

    config, _ = PeerReviewConfig.objects.update_or_create(
        assessment=assign,
        defaults={
            "reviewers_per_submission": 2,
            "anonymize_reviewers": True,
            "anonymize_authors": True,
            "instructions": "Read the essay carefully. Score each criterion 1–5 "
            "and give at least one sentence of constructive feedback.",
            "rubric": [
                {
                    "name": "Clarity",
                    "description": "Is the thesis clear?",
                    "max_points": 5,
                },
                {
                    "name": "Use of examples",
                    "description": "Are examples concrete and relevant?",
                    "max_points": 5,
                },
                {
                    "name": "Constructiveness",
                    "description": "Is the reflection thoughtful?",
                    "max_points": 5,
                },
            ],
        },
    )
    print(f"  ✓ Peer review enabled on {assign.code}")

    seeded_subs = 0
    for u in (lord, stu2, stu3):
        body = (
            f"My proposed project (by {u.display_name}):\n\n"
            "I would study how online social networks shape adolescent "
            "peer relationships. Mixed-methods: survey of 200 students, "
            "followed by 12 in-depth interviews. Key themes: belonging, "
            "comparison, and privacy management."
        )
        sub, created = Submission.objects.get_or_create(
            assessment=assign,
            user=u,
            defaults={
                "enrollment": Enrollment.objects.get(offering=offering, user=u),
                "body": body,
            },
        )
        if created:
            seeded_subs += 1
    print(f"  ✓ Seeded {seeded_subs} new submissions for {assign.code}")

    from django.core.management import call_command

    PeerReview.objects.filter(submission__assessment=assign).delete()
    call_command("distribute_peer_reviews", assign.code, "--course", course.code)

    # ---- Virtual Classroom -------------------------------------------
    print()
    print("Virtual classroom:")
    VirtualSession.objects.filter(course=course).delete()

    live = VirtualSession.objects.create(
        course=course,
        host=dr_smith,
        title="Office Hours — Week 3",
        description="Drop in with any questions about the quiz or the essay.",
        kind="office_hours",
        starts_at=timezone.now() - timedelta(minutes=5),
        duration_minutes=60,
        status="live",
    )
    print(f"  ✓ Live session: {live.title}")
    print(f"    Join URL: {live.join_url}")

    upcoming = VirtualSession.objects.create(
        course=course,
        host=dr_smith,
        title="Tutorial — Writing strong essay conclusions",
        description="Walkthrough of common mistakes and better patterns.",
        kind="tutorial",
        starts_at=timezone.now() + timedelta(days=1, hours=2),
        duration_minutes=90,
        status="scheduled",
    )
    print(f"  ✓ Upcoming session: {upcoming.title}")

    past = VirtualSession.objects.create(
        course=course,
        host=dr_smith,
        title="Exam review — Modules 1–2",
        description="Recorded review session covering the midterm topics.",
        kind="review",
        starts_at=timezone.now() - timedelta(days=7),
        duration_minutes=90,
        status="ended",
        recording_url="https://example.com/recording/review-1",
    )
    print(f"  ✓ Past session: {past.title}")

    # ---- Advising ----------------------------------------------------
    print()
    print("Advising:")
    AdvisingRelationship.objects.filter(course=course).delete()

    for advisee in (lord, stu2, stu3):
        rel = AdvisingRelationship.objects.create(
            advisor=dr_smith,
            advisee=advisee,
            course=course,
            active=True,
        )
        AdvisingSession.objects.create(
            relationship=rel,
            title="Mid-semester check-in",
            scheduled_for=timezone.now() + timedelta(days=3, hours=1),
            duration_minutes=30,
            status="scheduled",
        )
        AdvisingMessage.objects.create(
            relationship=rel,
            author=dr_smith,
            body=(
                f"Hi {advisee.display_name.split()[0]}, "
                f"hope the term is going well. Let me know if you "
                f"need to talk through the peer review process or "
                f"the essay."
            ),
        )
        AdvisingMessage.objects.create(
            relationship=rel,
            author=advisee,
            body="Thanks — I'll come prepared with a couple of questions "
            "about the peer review rubric.",
        )
        print(f"  ✓ Advising: {dr_smith.username} → {advisee.username}")

    # ---- Summary -----------------------------------------------------
    print()
    print("=" * 64)
    print("  Seed complete")
    print("=" * 64)
    print(f"  Course:                   {course.code}")
    print(
        f"  Peer reviews distributed: "
        f"{PeerReview.objects.filter(submission__assessment=assign).count()}"
    )
    print(
        f"  Virtual sessions:         "
        f"{VirtualSession.objects.filter(course=course).count()}"
    )
    print(
        f"  Advising relationships:   "
        f"{AdvisingRelationship.objects.filter(course=course).count()}"
    )
    print()
    print("  Sign in as:")
    print(f"    lord       — advisee, peer reviewer, student")
    print(f"    dr.smith   — professor, advisor, session host (password: dr12345678)")
    print(f"    student2   — advisee, peer reviewer (password: student234)")
    print(f"    student3   — advisee, peer reviewer (password: student345)")
    print()
    print(f"  Open the course topic page and try 🤝 🎥 🎓")


if __name__ == "__main__":
    main()
