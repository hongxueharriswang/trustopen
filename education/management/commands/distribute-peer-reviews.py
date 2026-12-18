"""distribute-peer-reviews — assign peer reviews for an assessment.

Usage:
    python manage.py distribute-peer-reviews Q1
    python manage.py distribute-peer-reviews Q1 --course comp328
    python manage.py distribute-peer-reviews Q1 --force
"""

import random

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from datetime import timedelta

from education.models import (
    Assessment,
    PeerReview,
    PeerReviewConfig,
    Submission,
)


class Command(BaseCommand):
    help = "Distribute peer reviews for an assessment's submissions."

    def add_arguments(self, parser):
        parser.add_argument("assessment_code", help="Assessment code, e.g. Q1 or A1")
        parser.add_argument(
            "--course", default=None, help="Optional course code filter"
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Delete existing reviews and re-distribute",
        )

    def handle(self, *args, **opts):
        code = opts["assessment_code"]
        qs = Assessment.objects.filter(code=code)
        if opts["course"]:
            qs = qs.filter(course__code=opts["course"])

        assessment = qs.first()
        if not assessment:
            raise CommandError(f"No assessment with code '{code}'")

        config = getattr(assessment, "peer_review_config", None)
        if not config:
            raise CommandError(
                f"'{code}' has no PeerReviewConfig — create one in admin first"
            )

        submissions = list(
            Submission.objects.filter(assessment=assessment).select_related("user")
        )
        if len(submissions) < 2:
            raise CommandError(
                f"Need at least 2 submissions to distribute reviews "
                f"(found {len(submissions)})"
            )

        n = config.reviewers_per_submission

        with transaction.atomic():
            if opts["force"]:
                PeerReview.objects.filter(submission__assessment=assessment).delete()
                self.stdout.write("Deleted existing reviews")

            created = 0
            skipped = 0
            due = assessment.due_at or timezone.now() + timedelta(days=7)

            for submission in submissions:
                # Pick n distinct reviewers, excluding the author
                candidates = [s for s in submissions if s.user_id != submission.user_id]
                random.shuffle(candidates)
                reviewers = candidates[:n]

                for other in reviewers:
                    review, was_created = PeerReview.objects.get_or_create(
                        submission=submission,
                        reviewer=other.user,
                        defaults={
                            "due_at": due,
                            "status": "assigned",
                        },
                    )
                    if was_created:
                        created += 1
                    else:
                        skipped += 1

        self.stdout.write(
            self.style.SUCCESS(f"Distribution complete for {assessment.code}")
        )
        self.stdout.write(f"  Submissions: {len(submissions)}")
        self.stdout.write(f"  Reviews created: {created}")
        self.stdout.write(f"  Already existed: {skipped}")
        self.stdout.write(f"  Reviews per submission: {n}")
