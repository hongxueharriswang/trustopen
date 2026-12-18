from django.apps import AppConfig

SEED_JOURNALS = [
    ("trustopen-open-science", "TrustOpen Open Science",
     "A multidisciplinary open-access journal for reproducible, transparent research."),
    ("journal-civic-innovation", "Journal of Civic Innovation",
     "Peer-reviewed research on governance, policy, and civic technology."),
    ("health-evidence-quarterly", "Health Evidence Quarterly",
     "Evidence syntheses and clinical reviews in health and medicine."),
]

class PressConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "press"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(self._seed, sender=self)

    def _seed(self, **kw):
        from .models import Journal
        for slug, name, desc in SEED_JOURNALS:
            Journal.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "description": desc},
            )
