from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import User, UserRole
from .roles import Role


@receiver(post_save, sender=User)
def ensure_superuser_role(sender, instance, created, **kwargs):
    """Every superuser gets a UserRole(admin) row.

    Catches:
      · createsuperuser
      · admin.site user edits that set is_superuser=True
      · programmatic User.objects.create_superuser(...)
    """
    if not instance.is_superuser:
        return
    UserRole.objects.get_or_create(
        user=instance,
        role=Role.ADMIN,
        defaults={
            "status": UserRole.Status.APPROVED,
            "approved_at": timezone.now(),
        },
    )
