"""Consent checking and access logging.

Every read or write of patient-scoped data MUST go through one of the
helpers here so that `AccessLog` stays complete. This is the audit
backbone of TrustOpen Health.
"""
from django.utils import timezone
from .models import Consent, AccessLog, CaregiverLink, Visibility


def log_access(*, accessed_by, patient, record_type, record_id=None,
               access_kind="view", reason="", ip=None, ua=""):
    return AccessLog.objects.create(
        accessed_by=accessed_by, patient=patient,
        record_type=record_type, record_id=record_id,
        access_kind=access_kind, reason=reason,
        ip_address=ip, user_agent=(ua or "")[:400],
    )


def has_active_consent(*, granter, grantee, scope):
    if granter == grantee:
        return True
    return Consent.objects.filter(
        granter=granter, grantee=grantee, scope=scope, revoked_at__isnull=True,
    ).filter(
        # Only active: no expiry, or expiry in the future
        models_expiry_q := __import__("django.db.models", fromlist=["Q"]).Q(expires_at__isnull=True)
        | __import__("django.db.models", fromlist=["Q"]).Q(expires_at__gt=timezone.now())
    ).exists()


def can_view_record(*, viewer, record):
    """Return True if `viewer` is allowed to see `record`.

    Rules:
      - Owner always sees their own record.
      - Admins/staff with role=admin see everything (audited).
      - Providers see records whose visibility is PROVIDERS and who have
        an active READ_RECORDS consent from the patient.
      - Caregivers see records whose visibility is CAREGIVERS and who have
        the corresponding caregiver flag.
    """
    from accounts.models import User
    if viewer == record.patient:
        return True
    if getattr(viewer, "role", "") == "admin":
        return True

    if record.visibility == Visibility.PRIVATE:
        return False

    if record.visibility == Visibility.PROVIDERS:
        if getattr(viewer, "account_kind", "") == "provider":
            return has_active_consent(
                granter=record.patient, grantee=viewer, scope="read_records",
            )

    if record.visibility == Visibility.CAREGIVERS:
        link = CaregiverLink.objects.filter(
            patient=record.patient, caregiver=viewer, active=True,
            can_view_records=True,
        ).first()
        return bool(link)

    if record.visibility == Visibility.RESEARCH:
        return has_active_consent(
            granter=record.patient, grantee=viewer, scope="research",
        )

    return False


def caregiver_can(*, caregiver, patient, capability):
    """capability is one of: view_records, view_wellness,
    view_mental_health, book_appointments."""
    link = CaregiverLink.objects.filter(
        patient=patient, caregiver=caregiver, active=True,
    ).first()
    if not link: return False
    return {
        "view_records":         link.can_view_records,
        "view_wellness":        link.can_view_wellness,
        "view_mental_health":   link.can_view_mental_health,
        "book_appointments":    link.can_book_appointments,
    }.get(capability, False)
