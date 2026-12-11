"""Root zone views — profile, roles, zones, approvals.

These are the only place that touches *all* zones simultaneously. Every
other zone's views stay scoped to their own zone.
"""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from accounts.models import UserRole
from accounts.zones import (
    Zone, ZONE_URLS, ZONE_URLS_LOCAL, ZONE_TAGLINES, ROLES,
    role_label, role_description, role_requires_approval,
    role_is_superuser_only, signup_roles, signup_zones,
)


# =========================================================================
# Landing page — unchanged
# =========================================================================

def home(request):
    """Public landing page at trustopen.org."""
    zones_info = _build_zone_cards(request.user)
    stats = _collect_stats()
    return render(request, "root/home.html", {
        "zones": zones_info,
        "stats": stats,
    })


def _build_zone_cards(user):
    cards = []
    for zone in Zone:
        if zone == Zone.ROOT:
            continue
        meta = {
            "slug":    zone.value,
            "name":    zone.label,
            "url":     ZONE_URLS_LOCAL.get(zone, "#"),
            "tagline": ZONE_TAGLINES.get(zone, ""),
            "current_role": None,
            "can_enter": False,
            "n_roles": len(ROLES.get(zone, {})),
        }
        if user and user.is_authenticated:
            role = user.zone_role(zone.value)
            meta["current_role"] = (
                role_label(zone.value, role) if role else None
            )
            meta["can_enter"] = role is not None
        cards.append(meta)
    return cards


def _collect_stats():
    stats = {}
    try:
        from education.models import Course
        stats["courses"] = Course.objects.filter(is_published=True).count()
    except Exception:
        pass
    try:
        from press.models import Publication
        stats["publications"] = Publication.objects.filter(
            state="published").count()
    except Exception:
        pass
    try:
        from society.models import Proposal
        stats["proposals"] = Proposal.objects.count()
    except Exception:
        pass
    try:
        from research.models import Project
        stats["research_projects"] = Project.objects.count()
    except Exception:
        pass
    try:
        from cohort.models import Cohort
        stats["cohorts"] = Cohort.objects.count()
    except Exception:
        pass
    try:
        stats["members"] = UserRole.objects.values("user").distinct().count()
    except Exception:
        pass
    return stats


# =========================================================================
# Profile — the user's own information + roles summary
# =========================================================================

@login_required
def profile(request):
    """Full profile page: identity fields, home zone, roles summary,
    pending-role summary, links to /roles/ and password change."""
    if request.method == "POST":
        u = request.user
        u.display_name = (request.POST.get("display_name") or "").strip()[:100]
        u.tagline = (request.POST.get("tagline") or "").strip()[:200]
        u.bio = (request.POST.get("bio") or "").strip()
        u.institution_name = (
            request.POST.get("institution_name") or ""
        ).strip()[:200]

        home_zone = (request.POST.get("home_zone") or "").strip()
        if home_zone in {z.value for z in Zone}:
            u.home_zone = home_zone

        u.save()
        messages.success(request, "Profile updated.")
        return redirect("root-profile")

    # ---- Roles summary, grouped by zone ----
    approved_by_zone: dict[str, list[str]] = {}
    for ur in request.user.user_roles.filter(
            status=UserRole.Status.APPROVED):
        approved_by_zone.setdefault(ur.zone, []).append(ur.role)

    pending_by_zone: dict[str, list[UserRole]] = {}
    for ur in request.user.user_roles.filter(
            status=UserRole.Status.PENDING).select_related("user"):
        pending_by_zone.setdefault(ur.zone, []).append(ur)

    rejected_by_zone: dict[str, list[UserRole]] = {}
    for ur in request.user.user_roles.filter(
            status=UserRole.Status.REJECTED).order_by("-created_at")[:10]:
        rejected_by_zone.setdefault(ur.zone, []).append(ur)

    zone_summary = []
    for zone in Zone:
        if zone == Zone.ROOT and not request.user.is_platform_staff():
            # Root zone roles aren't shown to ordinary users
            continue
        slug = zone.value
        approved = approved_by_zone.get(slug, [])
        pending = pending_by_zone.get(slug, [])
        if not approved and not pending:
            continue
        zone_summary.append({
            "slug":             slug,
            "label":            zone.label,
            "tagline":          ZONE_TAGLINES.get(slug, ""),
            "url":              ZONE_URLS_LOCAL.get(slug, "#"),
            "approved_labels":  [role_label(slug, r) for r in approved],
            "pending_count":    len(pending),
            "home_zone_here":   request.user.home_zone == slug,
        })

    return render(request, "root/profile.html", {
        "zone_summary":  zone_summary,
        "rejected_by_zone": rejected_by_zone,
        "home_zone":     request.user.home_zone,
        "zones":         list(Zone),
    })


# =========================================================================
# Roles — self-service across all zones
# =========================================================================

@login_required
def roles(request):
    """Per-zone role management. Shows approved, pending, and available
    roles in every zone the user can request roles in."""
    if request.user.is_superuser:
        # Superusers have admin everywhere; show a read-only summary
        superuser_zones = []
        for zone in Zone:
            superuser_zones.append({
                "slug":    zone.value,
                "label":   zone.label,
                "tagline": ZONE_TAGLINES.get(zone, ""),
                "url":     ZONE_URLS_LOCAL.get(zone, "#"),
            })
        return render(request, "root/roles.html", {
            "is_superuser": True,
            "superuser_zones": superuser_zones,
        })

    my_approved: dict[str, list[UserRole]] = {}
    for ur in request.user.user_roles.filter(
            status=UserRole.Status.APPROVED):
        my_approved.setdefault(ur.zone, []).append(ur)

    my_pending: dict[str, list[UserRole]] = {}
    for ur in request.user.user_roles.filter(
            status=UserRole.Status.PENDING):
        my_pending.setdefault(ur.zone, []).append(ur)

    by_zone = []
    for zone_info in signup_zones():
        slug = zone_info["slug"]
        held_slugs = (
            {ur.role for ur in my_approved.get(slug, [])}
            | {ur.role for ur in my_pending.get(slug, [])}
        )
        available = [
            r for r in zone_info["roles"]
            if r["slug"] not in held_slugs
        ]
        by_zone.append({
            "slug":      slug,
            "label":     zone_info["label"],
            "tagline":   zone_info["tagline"],
            "url":       zone_info["url"],
            "approved":  my_approved.get(slug, []),
            "pending":   my_pending.get(slug, []),
            "available": available,
        })

    return render(request, "root/roles.html", {
        "is_superuser": False,
        "by_zone":      by_zone,
    })


@login_required
@require_POST
def request_role(request):
    """Request a new role in a specific zone."""
    zone = (request.POST.get("zone") or "").strip()
    role = (request.POST.get("role") or "").strip()
    evidence = (request.POST.get("evidence") or "").strip()

    if zone not in ROLES or role not in ROLES[zone]:
        messages.error(request, "Unknown role.")
        return redirect("root-roles")

    if role_is_superuser_only(zone, role):
        messages.error(
            request,
            f"'{role_label(zone, role)}' can only be granted by a superuser.",
        )
        return redirect("root-roles")

    if request.user.user_roles.filter(zone=zone, role=role).exists():
        messages.warning(request, "You already have or requested this role.")
        return redirect("root-roles")

    needs_approval = role_requires_approval(zone, role)
    UserRole.objects.create(
        user=request.user,
        zone=zone,
        role=role,
        status=(
            UserRole.Status.PENDING if needs_approval
            else UserRole.Status.APPROVED
        ),
        evidence=evidence if needs_approval else "",
    )

    if needs_approval:
        messages.info(
            request,
            f"'{role_label(zone, role)}' requested — an administrator "
            f"will review it.",
        )
    else:
        messages.success(
            request, f"'{role_label(zone, role)}' activated.",
        )
    return redirect("root-roles")


# =========================================================================
# Zones — the zone switcher
# =========================================================================

@login_required
def zones_view(request):
    """Show every zone, which the user can enter, and let them choose
    their default landing zone."""
    cards = []
    for zone in Zone:
        slug = zone.value
        role = request.user.zone_role(slug)
        cards.append({
            "slug":         slug,
            "label":        zone.label,
            "tagline":      ZONE_TAGLINES.get(slug, ""),
            "url":          ZONE_URLS_LOCAL.get(slug, "#"),
            "current_role": role_label(slug, role) if role else None,
            "can_enter":    role is not None,
            "is_home":      request.user.home_zone == slug,
        })

    return render(request, "root/zones.html", {
        "zones":     cards,
        "home_zone": request.user.home_zone,
    })


@login_required
@require_POST
def set_home_zone(request):
    zone = (request.POST.get("zone") or "").strip()
    if zone not in ROLES:
        messages.error(request, "Unknown zone.")
        return redirect("root-zones")

    request.user.home_zone = zone
    request.user.save(update_fields=["home_zone"])
    messages.success(
        request, f"Default zone set to {Zone(zone).label}.",
    )
    return redirect("root-zones")


# =========================================================================
# Approvals — the admin queue
# =========================================================================

def _can_approve(approver, target_zone: str, target_role: str) -> bool:
    """Who can approve a role request in a zone?

    Rules:
      · Superusers — anything, including superuser-only roles
      · Platform staff — anything except superuser-only roles
      · Zone admin — anything in their own zone except superuser-only
      · Everyone else — nothing
    """
    if not approver.is_authenticated:
        return False
    if approver.is_superuser:
        return True
    if approver.is_platform_staff():
        return not role_is_superuser_only(target_zone, target_role)
    if approver.zone_role(target_zone) == "admin":
        return not role_is_superuser_only(target_zone, target_role)
    return False


@login_required
def approvals(request):
    if not (
        request.user.is_platform_staff()
        or any(request.user.zone_role(z.value) == "admin" for z in Zone)
    ):
        raise Http404

    pending = (
        UserRole.objects
        .filter(status=UserRole.Status.PENDING)
        .select_related("user")
        .order_by("-created_at")
    )

    grouped: dict[str, list[UserRole]] = {}
    for ur in pending:
        if _can_approve(request.user, ur.zone, ur.role):
            grouped.setdefault(ur.zone, []).append(ur)

    ordered = [
        (z.value, z.label, grouped[z.value])
        for z in Zone if z.value in grouped
    ]

    counts = {slug: len(items) for slug, _label, items in ordered}

    return render(request, "root/approvals.html", {
        "grouped":      ordered,
        "counts":       counts,
        "total":        sum(counts.values()),
        "zone_labels":  dict(Zone.choices),
    })


@login_required
@require_POST
def role_action(request, role_id, action):
    ur = get_object_or_404(UserRole, id=role_id)

    if not _can_approve(request.user, ur.zone, ur.role):
        return JsonResponse({"error": "not authorized"}, status=403)

    action = action.lower()
    if action == "approve":
        ur.approve(by_user=request.user)
        messages.success(
            request,
            f"Approved '{role_label(ur.zone, ur.role)}' for "
            f"{ur.user.display_name}.",
        )
    elif action == "reject":
        reason = (request.POST.get("reason") or "").strip()
        ur.reject(by_user=request.user, reason=reason)
        messages.success(
            request,
            f"Rejected '{role_label(ur.zone, ur.role)}' for "
            f"{ur.user.display_name}.",
        )
    elif action == "revoke":
        reason = (request.POST.get("reason") or "").strip()
        ur.revoke(by_user=request.user, reason=reason)
        messages.success(
            request,
            f"Revoked '{role_label(ur.zone, ur.role)}' from "
            f"{ur.user.display_name}.",
        )
    else:
        messages.error(request, f"Unknown action: {action}")

    return redirect("root-approvals")