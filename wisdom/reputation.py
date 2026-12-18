"""Append-only reputation ledger. Total = SUM(delta)."""
from __future__ import annotations
from django.db import transaction
from django.db.models import Sum
from .models import ReputationEvent

DAILY_CAPS = {
    "subject_create": 20, "contribution_create": 30,
    "upvote_received": 40, "accepted_author": 50,
}

POINTS = {
    "subject_create": 2, "contribution_create": 2,
    "upvote_received": 1, "downvote_received": -1,
    "accepted_author": 10, "accepted_actor": 5,
    "verdict_cast": 1, "rating_cast": 1,
}

def award(user, delta, reason, *, subject_kind="", target_type="",
          target_id=None, metadata=None):
    if delta == 0 or user is None: return None
    cap = DAILY_CAPS.get(reason)
    if cap is not None and delta > 0:
        from django.utils import timezone
        today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        earned = ReputationEvent.objects.filter(
            user=user, reason=reason, delta__gt=0, created_at__gte=today,
        ).aggregate(s=Sum("delta"))["s"] or 0
        room = cap - earned
        if room <= 0: return None
        delta = min(delta, room)
    with transaction.atomic():
        return ReputationEvent.objects.create(
            user=user, delta=delta, reason=reason, subject_kind=subject_kind,
            target_type=target_type, target_id=target_id, metadata=metadata or {},
        )

def total(user):
    if user is None: return 0
    return ReputationEvent.objects.filter(user=user).aggregate(s=Sum("delta"))["s"] or 0
