from django.db import transaction
from django.db.models import Sum
from .models import ReputationEvent

DAILY_CAPS = {
    "topic_complete": 30, "assessment_pass": 20, "forum_post": 20,
    "course_publish": 15, "review_submitted": 15,
}

POINTS = {
    "topic_complete": 1, "assessment_pass": 3, "forum_post": 1,
    "course_publish": 10, "review_submitted": 3, "credential_earned": 10,
}

def award(user, delta, reason, *, domain="learning",
          target_type="", target_id=None):
    if delta == 0 or user is None: return None
    cap = DAILY_CAPS.get(reason)
    if cap and delta > 0:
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
            user=user, delta=delta, domain=domain, reason=reason,
            target_type=target_type, target_id=target_id,
        )

def total(user, domain=None):
    if user is None: return 0
    qs = ReputationEvent.objects.filter(user=user)
    if domain: qs = qs.filter(domain=domain)
    return qs.aggregate(s=Sum("delta"))["s"] or 0
