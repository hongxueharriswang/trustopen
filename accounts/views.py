from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView

from .forms import RegisterForm
from .models import UserRole
from .roles import (
    ROLE_DESCRIPTIONS,
    ROLES_REQUIRING_APPROVAL,
    SIGNUP_ROLES,
    Role,
)
from .zones import Zone, all_signup_role_slugs, role_requires_approval, signup_zones

# =========================================================================
# Authentication (unchanged except signup)
# =========================================================================



class RegisterView(CreateView):
    form_class = RegisterForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("chat:root-home")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)

        # Summarize what happened so the user knows what's pending
        approved = self.object.user_roles.filter(
            status=self.object.user_roles.model.Status.APPROVED,
        ).count()
        pending = self.object.user_roles.filter(
            status=self.object.user_roles.model.Status.PENDING,
        ).count()

        if pending and approved:
            messages.success(
                self.request,
                f"Welcome. {approved} role(s) activated now; "
                f"{pending} pending administrator approval.",
            )
        elif pending:
            messages.info(
                self.request,
                f"Welcome. {pending} role request(s) pending "
                f"administrator approval — you'll be notified by email.",
            )
        else:
            messages.success(
                self.request, "Welcome to TrustOpen.",
            )
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # The form exposes the zone list; reuse it in the template
        form = kwargs.get("form") or self.get_form()
        ctx["zone_options"] = getattr(form, "zone_options", [])
        return ctx


class TrustLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        # 1. Honour ?next= (set by @login_required and by the login form)
        redirect_to = self.get_redirect_url()
        if redirect_to:
            return redirect_to

        # 2. Otherwise land in the user's home zone
        user = self.request.user
        home = getattr(user, "home_zone", "") or Zone.ROOT.value
        try:
            from accounts.zones import ZONE_URLS
            url = ZONE_URLS.get(home)
            if url:
                return url
        except Exception:
            pass
        return super().get_success_url()


class TrustLogoutView(LogoutView):
    next_page = reverse_lazy("accounts:login")


class TrustPasswordResetView(PasswordResetView):
    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/password_reset_email.html"
    success_url = reverse_lazy("password_reset_done")


class TrustPasswordResetDoneView(PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class TrustPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("password_reset_complete")


class TrustPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"


# =========================================================================
# Role management — user self-service
# =========================================================================


@login_required
def my_roles(request):
    """Show the user their approved, pending, and rejected roles, and
    offer to request additional roles."""
    user = request.user
    approved = user.user_roles.filter(status=UserRole.Status.APPROVED)
    pending = user.user_roles.filter(status=UserRole.Status.PENDING)
    rejected = user.user_roles.filter(status=UserRole.Status.REJECTED)

    already_have = set(user.user_roles.values_list("role", flat=True))
    available = [
        {
            "value": r.value,
            "label": r.label,
            "description": ROLE_DESCRIPTIONS.get(r, ""),
            "requires_approval": r in ROLES_REQUIRING_APPROVAL,
        }
        for r in SIGNUP_ROLES
        if r.value not in already_have
    ]

    return render(
        request,
        "accounts/my_roles.html",
        {
            "approved": approved,
            "pending": pending,
            "rejected": rejected,
            "available_roles": available,
        },
    )


@login_required
@require_POST
def request_role(request):
    """Request a new role. Auto-approves if low-risk; queues otherwise."""
    role = (request.POST.get("role") or "").strip()
    evidence = (request.POST.get("evidence") or "").strip()

    if role not in {r.value for r in SIGNUP_ROLES}:
        messages.error(request, "Invalid role.")
        return redirect("my-roles")

    if request.user.user_roles.filter(role=role).exists():
        messages.warning(
            request,
            f"You already have or requested the '{role}' role.",
        )
        return redirect("my-roles")

    needs_approval = role in {r.value for r in ROLES_REQUIRING_APPROVAL}
    UserRole.objects.create(
        user=request.user,
        role=role,
        status=(
            UserRole.Status.PENDING if needs_approval else UserRole.Status.APPROVED
        ),
        evidence=evidence if needs_approval else "",
    )

    if needs_approval:
        messages.info(
            request,
            f"Role '{role}' requested. An administrator will review it.",
        )
    else:
        messages.success(request, f"Role '{role}' activated.")
    return redirect("my-roles")


# =========================================================================
# Role management — admin approval queue
# =========================================================================


def _can_approve(approver, target_role: str) -> bool:
    """Determine whether `approver` may approve a request for `target_role`.

    Rules:
      · Superusers may approve anything.
      · Admin role may approve anything except ADMIN (peer elevation
        requires a superuser).
      · Program directors may approve INSTRUCTOR, PROFESSOR, TUTOR,
        MEDIA_PRODUCER, EDUCATIONAL_DESIGNER, LEARNER.
      · Nobody else may approve.
    """
    if not approver.is_authenticated:
        return False
    if approver.is_superuser:
        return True

    approved = set(approver.approved_roles)

    if Role.ADMIN in approved:
        # Admin can approve everything except another admin
        return target_role != Role.ADMIN

    if Role.PROGRAM_DIRECTOR in approved:
        permitted = {
            Role.INSTRUCTOR,
            Role.PROFESSOR,
            Role.TUTOR,
            Role.MEDIA_PRODUCER,
            Role.EDUCATIONAL_DESIGNER,
            Role.LEARNER,
        }
        return target_role in permitted

    return False


@login_required
def role_approvals(request):
    if not request.user.can_approve_roles():
        raise Http404

    pending = (
        UserRole.objects.filter(status=UserRole.Status.PENDING)
        .select_related("user")
        .order_by("-created_at")
    )

    # Filter to what this approver is allowed to act on
    visible = [ur for ur in pending if _can_approve(request.user, ur.role)]

    return render(
        request,
        "accounts/role_approvals.html",
        {
            "pending": visible,
            "is_admin": request.user.is_superuser
            or Role.ADMIN in request.user.approved_roles,
        },
    )


@login_required
@require_POST
def role_action(request, role_id, action):
    if not request.user.can_approve_roles():
        return JsonResponse({"error": "not authorized"}, status=403)

    ur = get_object_or_404(UserRole, id=role_id)

    if not _can_approve(request.user, ur.role):
        return JsonResponse(
            {"error": f"you cannot act on role '{ur.role}'"},
            status=403,
        )

    action = action.lower()
    if action == "approve":
        ur.approve(by_user=request.user)
        messages.success(
            request,
            f"Approved '{ur.get_role_display()}' for {ur.user.username}.",
        )
    elif action == "reject":
        reason = (request.POST.get("reason") or "").strip()
        ur.reject(by_user=request.user, reason=reason)
        messages.success(
            request,
            f"Rejected '{ur.get_role_display()}' for {ur.user.username}.",
        )
    elif action == "revoke":
        reason = (request.POST.get("reason") or "").strip()
        ur.revoke(by_user=request.user, reason=reason)
        messages.success(
            request,
            f"Revoked '{ur.get_role_display()}' from {ur.user.username}.",
        )
    else:
        messages.error(request, f"Unknown action: {action}")

    return redirect("role-approvals")
