from django.apps import AppConfig

SEED_ORGS = [
    ("city-of-toronto", "City of Toronto", "municipal",
     "Municipal government serving 2.9M residents.", "Toronto, ON"),
    ("university-of-toronto", "University of Toronto", "university",
     "Public research university founded 1827.", "Toronto, ON"),
    ("parkdale-community", "Parkdale Community Association", "community",
     "Residents' association serving the Parkdale neighbourhood.", "Toronto, ON"),
    ("ontario-public-service", "Government of Ontario", "provincial",
     "Provincial government of Ontario.", "Ontario"),
]

class SocietyConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "society"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(self._seed, sender=self)

    def _seed(self, **kw):
        from .models import Organization
        for slug, name, kind, desc, juris in SEED_ORGS:
            Organization.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "kind": kind,
                          "description": desc, "jurisdiction": juris},
            )
