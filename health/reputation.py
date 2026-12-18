from django.db import transaction
from django.db.models import Sum
from .models import ReputationEvent

DAILY_CAPS = {
    "knowledge_post": 20, "wellness_goal": 15,
    "care_plan_create": 15, "trial_enroll": 10,
}

POINTS = {
    "knowledge_post": 3, "wellness_goal": 2,
    "care_plan_create": 3, "trial_enroll": 5,
    "screening_complete": 2, "public_health_report": 2,
}

def award(user, delta, reason, *, domain="care",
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
