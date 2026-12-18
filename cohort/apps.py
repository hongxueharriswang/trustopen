from django.apps import AppConfig

class CohortConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "cohort"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(self._seed, sender=self)

    def _seed(self, **kw):
        pass
