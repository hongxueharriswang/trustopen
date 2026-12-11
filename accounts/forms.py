"""Registration form — multi-zone role selection."""
from __future__ import annotations

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from .models import User, UserRole
from .zones import (
    Zone, ROLES, signup_zones, all_signup_role_slugs,
    role_requires_approval,
)


class RegisterForm(UserCreationForm):
    """Signup that lets the user pick roles across every zone at once.

    Dynamic fields — created in __init__ based on `signup_zones()`:
        roles_<zone>     MultipleChoiceField — the role checkboxes
        evidence_<zone>  CharField (textarea) — evidence for approvals

    Defaults: each zone's lowest-privilege role is pre-checked. Users can
    uncheck any of them, or add higher-privilege roles. Approval-required
    roles go into the approval queue on submit; auto-approved roles take
    effect immediately.
    """

    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    # ------------------------------------------------------------------
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.zone_options = signup_zones()

        for zone in self.zone_options:
            slug = zone["slug"]
            self.fields[f"roles_{slug}"] = forms.MultipleChoiceField(
                choices=[(r["slug"], r["label"]) for r in zone["roles"]],
                widget=forms.CheckboxSelectMultiple,
                initial=[zone["default_role"]],
                required=False,
                label=zone["label"],
            )
            self.fields[f"evidence_{slug}"] = forms.CharField(
                required=False,
                widget=forms.Textarea(attrs={
                    "rows": 2,
                    "placeholder": "Credentials, background, rationale…",
                }),
                label=f"Evidence for {zone['label']} approval-required roles",
            )

    # ------------------------------------------------------------------
    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )
        return email

    def clean(self):
        cleaned = super().clean()

        selected: dict[str, list[str]] = {}
        for zone in self.zone_options:
            slug = zone["slug"]
            chosen = list(cleaned.get(f"roles_{slug}") or [])
            if not chosen:
                continue

            # Validate against the zone's allowed signup roles
            allowed = all_signup_role_slugs(slug)
            invalid = set(chosen) - allowed
            if invalid:
                self.add_error(
                    f"roles_{slug}",
                    f"Invalid role(s): {', '.join(sorted(invalid))}",
                )
                continue

            # Stable, deduplicated order
            seen: list[str] = []
            for r in chosen:
                if r not in seen:
                    seen.append(r)
            selected[slug] = seen

        if not selected:
            raise forms.ValidationError(
                "Select at least one role from any zone."
            )

        cleaned["_selected_roles"] = selected
        return cleaned

    # ------------------------------------------------------------------
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"].lower()

        # Provisional default — recompute_primary_role() corrects it once
        # the UserRole rows are created below.
        user.primary_role = ""
        # Default home zone: the first non-root zone the user picked a role in
        picked_zones = list(self.cleaned_data["_selected_roles"].keys())
        user.home_zone = (
            picked_zones[0] if picked_zones else Zone.ROOT.value
        )

        if commit:
            user.save()
            self._create_roles(user)
            user.recompute_primary_role()
        return user

    # ------------------------------------------------------------------
    def _create_roles(self, user: User):
        selected = self.cleaned_data["_selected_roles"]
        now = timezone.now()

        for zone_slug, role_slugs in selected.items():
            evidence = (
                self.cleaned_data.get(f"evidence_{zone_slug}") or ""
            ).strip()

            for role_slug in role_slugs:
                needs_approval = role_requires_approval(zone_slug, role_slug)
                UserRole.objects.create(
                    user=user,
                    zone=zone_slug,
                    role=role_slug,
                    status=(
                        UserRole.Status.PENDING if needs_approval
                        else UserRole.Status.APPROVED
                    ),
                    evidence=evidence if needs_approval else "",
                    approved_at=None if needs_approval else now,
                )