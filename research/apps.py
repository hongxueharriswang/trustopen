from django.apps import AppConfig

SEED_INSTITUTIONS = [
    ("university-of-toronto", "University of Toronto", "university",
     "Public research university, founded 1827.", "Canada", "Toronto"),
    ("mit", "Massachusetts Institute of Technology", "university",
     "Private research university.", "United States", "Cambridge, MA"),
    ("cihr", "Canadian Institutes of Health Research", "agency",
     "Federal health research funding agency.", "Canada", "Ottawa"),
    ("nserc", "Natural Sciences and Engineering Research Council", "agency",
     "Federal funder for natural sciences and engineering.", "Canada", "Ottawa"),
    ("vector-institute", "Vector Institute", "institute",
     "AI research institute.", "Canada", "Toronto"),
]

SEED_DISCIPLINES = [
    ("computer-science", "Computer Science"),
    ("medicine", "Medicine"),
    ("physics", "Physics"),
    ("biology", "Biology"),
    ("engineering", "Engineering"),
    ("social-sciences", "Social Sciences"),
    ("humanities", "Humanities"),
    ("economics", "Economics"),
    ("environmental-sciences", "Environmental Sciences"),
    ("public-health", "Public Health"),
]

class ResearchConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "research"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(self._seed, sender=self)

    def _seed(self, **kw):
        from .models import Institution, Discipline
        for slug, name, kind, desc, country, city in SEED_INSTITUTIONS:
            Institution.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "kind": kind,
                          "description": desc, "country": country, "city": city},
            )
        for slug, name in SEED_DISCIPLINES:
            Discipline.objects.get_or_create(slug=slug, defaults={"name": name})
