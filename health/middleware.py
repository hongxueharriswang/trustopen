"""Log every HTTP request against patient data for the health audit trail.

This is deliberately conservative — only mutating methods and view
accesses to /records/, /medications/, etc. are logged here. Granular
per-record logging happens in health/consent.py called from views.
"""
from django.utils.deprecation import MiddlewareMixin
from .models import AuditLog


SENSITIVE_PREFIXES = ("/records/", "/medications/", "/wellness/",
                      "/mental-health/", "/precision/", "/appointments/")


class HealthAuditMiddleware(MiddlewareMixin):
    def process_response(self, request, response):
        try:
            u = getattr(request, "user", None)
            if u and u.is_authenticated:
                if request.method in ("POST","PUT","PATCH","DELETE") or \
                   any(request.path.startswith(p) for p in SENSITIVE_PREFIXES):
                    AuditLog.objects.create(
                        user=u,
                        action=f"{request.method} {request.path}",
                        ip_address=request.META.get("REMOTE_ADDR"),
                    )
        except Exception:
            pass
        return response
