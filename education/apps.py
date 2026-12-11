from django.apps import AppConfig

class EducationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "education"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(self._seed, sender=self)

    def _seed(self, **kw):
        # Nothing to seed — the demo course is deployed via the CLI.
        pass
