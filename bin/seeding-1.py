#!/usr/bin/env python3
"""Seed test data for the Education service panels.

Run either way:
    python seeding-1.py
    python manage.py shell < seeding-1.py
"""

import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from accounts.models import User
from education.models import (
    Institution,
    Term,
    ClassOffering,
    Enrollment,
    Course,
    Assessment,
    AssessmentQuestion,
    ForumThread,
    ForumPost,
)


DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "admin12345"
DEFAULT_EMAIL = "admin@example.com"


# =========================================================================
# Helpers
# =========================================================================
def get_or_create_learner() -> User:
    """Return a user to enroll. Prefers `admin`, then any superuser,
    then any user. Creates `admin` if the DB is completely empty."""
    # 1. Try the conventional username first
    u = User.objects.filter(username=DEFAULT_USERNAME).first()
    if u:
        print(f"· Using existing user: {u.username}")
        return u

    # 2. Fall back to any superuser
    u = User.objects.filter(is_superuser=True).order_by("date_joined").first()
    if u:
        print(f"· '{DEFAULT_USERNAME}' not found. Using superuser: {u.username}")
        return u

    # 3. Fall back to any user
    u = User.objects.order_by("date_joined").first()
    if u:
        print(f"· No superuser. Using first user: {u.username}")
        return u

    # 4. Create the default admin
    print(f"· No users at all. Creating '{DEFAULT_USERNAME}'…")
    u = User.objects.create_superuser(
        username=DEFAULT_USERNAME,
        email=DEFAULT_EMAIL,
        password=DEFAULT_PASSWORD,
    )
    u.primary_role = "admin"
    u.save(update_fields=["primary_role"])
    print(f"  ✓ Created {u.username} / {DEFAULT_PASSWORD}")
    return u


def ensure_offering(course: Course) -> ClassOffering | None:
    """Return an open ClassOffering, creating one if needed."""
    offering = course.offerings.filter(enrollment_open=True).first()
    if offering:
        print(f"· Found offering: {offering}")
        return offering

    institution = course.institution or Institution.objects.first()
    if not institution:
        print("! No institution — cannot create a Term")
        return None

    term, _ = Term.objects.get_or_create(
        institution=institution,
        code="2026W1",
        defaults={
            "name": "2026 Winter",
            "starts_on": timezone.now().date(),
            "ends_on": (timezone.now() + timedelta(days=120)).date(),
        },
    )

    offering, created = ClassOffering.objects.get_or_create(
        course=course,
        term=term,
        section="A",
        defaults={
            "enrollment_open": True,
            "instructor": course.professor,
        },
    )
    print(f"{'✓ Created' if created else '· Found'} offering: {offering}")
    return offering


# =========================================================================
# Main
# =========================================================================
def main():
    print(f"DB: {settings.DATABASES['default']['NAME']}")
    print()

    # ---- Find the course -----------------------------------------------
    course = Course.objects.filter(code="COMP328").first() or Course.objects.first()
    if not course:
        print("! No courses found — run deploy-catalog first")
        return
    print(f"Course: {course.code} — {course.title}")

    # ---- Ensure a user exists -----------------------------------------
    learner = get_or_create_learner()
    print(f"Learner: {learner.username} (pk={learner.pk})")

    # ---- Ensure an offering + enrollment -------------------------------
    offering = ensure_offering(course)
    if not offering:
        print("! Could not create offering — skipping enrollment")
    else:
        _, created = Enrollment.objects.get_or_create(
            offering=offering,
            user=learner,
        )
        print(
            f"{'✓ Enrolled' if created else '· Already enrolled'}: "
            f"{learner.username} → {offering}"
        )

    # ---- Quiz (multiple-choice, auto-graded) --------------------------
    quiz, _ = Assessment.objects.update_or_create(
        course=course,
        code="Q1",
        defaults={
            "title": "ML Fundamentals Quiz",
            "kind": "formative",
            "weight": 10,
            "is_published": True,
            "description": "Short quiz on the basics covered in Module 1.",
            "topic_path": "module-01/unit-1-1/topic-1.html",
        },
    )
    quiz.questions.all().delete()

    questions = [
        (
            "What does 'supervised' mean in ML?",
            [
                "The model is given labels",
                "The model finds patterns without labels",
                "The model is trained by a teacher at runtime",
            ],
            "0",
        ),
        (
            "Which task is a regression problem?",
            [
                "Classifying emails as spam",
                "Predicting tomorrow's temperature",
                "Clustering customers",
            ],
            "1",
        ),
        (
            "What is a feature in ML?",
            [
                "The output the model predicts",
                "A measurable input variable",
                "The learning rate",
            ],
            "1",
        ),
    ]
    for i, (prompt, opts, correct) in enumerate(questions):
        AssessmentQuestion.objects.create(
            assessment=quiz,
            order=i,
            prompt=prompt,
            kind="multiple_choice",
            options=opts,
            correct_answer=correct,
            points=1,
        )
    print(f"✓ Seeded quiz '{quiz.code}' with {len(questions)} questions")

    # ---- Assignment (no questions → routed to Dropbox) ----------------
    assign, _ = Assessment.objects.update_or_create(
        course=course,
        code="A1",
        defaults={
            "title": "Essay — your first ML project",
            "kind": "summative",
            "weight": 30,
            "is_published": True,
            "description": "Describe a real-world problem you would solve with ML. "
            "500 words.",
            "topic_path": "",
        },
    )
    print(f"✓ Seeded assignment '{assign.code}'")

    # ---- Forum thread -------------------------------------------------
    thread, created = ForumThread.objects.get_or_create(
        course=course,
        topic_path="module-01/unit-1-1/topic-1.html",
        title="Welcome to Module 1",
        defaults={
            "body": "Introduce yourself. What's your background and what "
            "do you hope to learn?",
            "author": learner,
            "is_pinned": True,
        },
    )
    print(f"{'✓ Created' if created else '· Found'} thread: {thread.title}")

    ForumPost.objects.get_or_create(
        thread=thread,
        author=learner,
        defaults={
            "body": "Hi! I'm the demo learner. Looking forward to "
            "learning with you all."
        },
    )

    print()
    print("=" * 60)
    print("  Seed complete")
    print("=" * 60)
    print(f"  DB:          {settings.DATABASES['default']['NAME']}")
    print(f"  Learner:     {learner.username}")
    print(f"  Course:      {course.code}")
    print(f"  Offering:    {offering}")
    print(f"  Quiz:        {quiz.code} ({quiz.questions.count()} questions)")
    print(f"  Assignment:  {assign.code}")
    print(f"  Thread:      {thread.title}")
    print()
    print(f"  Sign in at /accounts/login/ with:")
    print(f"    username: {learner.username}")
    if learner.username == DEFAULT_USERNAME and learner.check_password(
        DEFAULT_PASSWORD
    ):
        print(f"    password: {DEFAULT_PASSWORD}")
    else:
        print(f"    password: (the password you set for {learner.username})")
    print()
    print("  Then open the topic page and click 📝 / 💬 / 📤 / 📊 in the toolbar.")


if __name__ == "__main__":
    main()
