from django.db import transaction
from django.db.models import Sum
from .models import ReputationEvent

DAILY_CAPS = {
    "message_sent": 30, "event_host": 20, "poll_create": 15,
    "task_complete": 20, "doc_create": 20,
}

POINTS = {
    "message_sent": 1, "event_host": 3, "poll_create": 2,
    "task_complete": 3, "doc_create": 3, "cohort_create": 10,
    "join": 1, "reaction_received": 1,
}

def award(user, delta, reason, *, cohort=None, domain="participation"):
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
            user=user, cohort=cohort, delta=delta, domain=domain, reason=reason,
        )

def total(user, cohort=None):
    if user is None: return 0
    qs = ReputationEvent.objects.filter(user=user)
    if cohort: qs = qs.filter(cohort=cohort)
    return qs.aggregate(s=Sum("delta"))["s"] or 0
