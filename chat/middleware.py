from django.utils.deprecation import MiddlewareMixin
from .models import AuditLog

class RequestAuditMiddleware(MiddlewareMixin):
    def process_response(self, request, response):
        try:
            if (request.method in ("POST", "PUT", "PATCH", "DELETE")
                    and getattr(request, "user", None)
                    and request.user.is_authenticated
                    and request.path.startswith("/api/")):
                AuditLog.objects.create(
                    user=request.user,
                    action=f"{request.method} {request.path}",
                    ip_address=request.META.get("REMOTE_ADDR"),
                )
        except Exception:
            pass
        return response
