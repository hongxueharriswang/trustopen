from django.apps import AppConfig

class HealthConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "health"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(self._seed, sender=self)

    def _seed(self, **kw):
        # Health has no seed data — patients create their own records.
        pass
