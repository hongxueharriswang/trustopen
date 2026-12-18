#!/usr/bin/env python3
"""Seed demo video rooms for the Education platform."""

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
    Assessment,
    Course,
    ServiceConfig,
    ServiceKind,
    ServiceScope,
    VideoRoom,
    VideoRoomMember,
)


def find_active_course():
    q1 = Assessment.objects.filter(code="Q1").select_related("course").first()
    if q1 and q1.course:
        return q1.course
    c = Course.objects.filter(code="COMP328").first()
    if c:
        return c
    return (
        Course.objects.filter(catalog__isnull=False).first() or Course.objects.first()
    )


def main():
    course = find_active_course()
    if not course:
        print("! No courses — run seeding-1.py first")
        return
    print(f"Course: {course.code} — {course.title}")

    catalog = course.catalog
    if not catalog:
        print("! No catalog on the course")
        return

    # Enable the video service
    ServiceConfig.objects.update_or_create(
        scope_type=ServiceScope.COURSE,
        scope_id=catalog.id,
        service=ServiceKind.VIDEO,
        defaults={"enabled": True},
    )
    print("✓ Enabled video service on catalog")

    # Clean out old rooms
    VideoRoom.objects.filter(course=course).delete()

    lord = User.objects.filter(username="lord").first()
    dr_smith = User.objects.filter(username="dr.smith").first()

    active = VideoRoom.objects.create(
        course=course,
        name="office-hours",
        description="Open drop-in room for questions about Module 1",
        created_by=dr_smith or lord,
        last_activity_at=timezone.now(),
    )
    if lord:
        VideoRoomMember.objects.create(room=active, user=lord)
    print(f"✓ Active room: {active.name}")

    idle = VideoRoom.objects.create(
        course=course,
        name="study-group-a",
        description="Group A's study session from last week",
        created_by=lord,
        last_activity_at=timezone.now() - timedelta(days=6),
    )
    print(f"✓ Recent room: {idle.name}")

    VideoRoom.objects.create(
        course=course,
        name="exam-review-1",
        description="Review session for the midterm",
        created_by=dr_smith or lord,
        last_activity_at=timezone.now() - timedelta(days=14),
    )
    print("✓ Historic room: exam-review-1")

    print()
    print("=" * 60)
    print("  Seed complete")
    print("=" * 60)
    print(f"  Course:  {course.code}")
    print(f"  Rooms:   {VideoRoom.objects.filter(course=course).count()}")
    print()
    print(f"  Try the 📹 Video button in the toolbar")


if __name__ == "__main__":
    main()
