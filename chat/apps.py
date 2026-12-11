from django.apps import AppConfig

class ChatConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "chat"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(self._seed_categories, sender=self)

    def _seed_categories(self, **kwargs):
        from .models import Category, DEFAULT_CATEGORIES
        for slug, name in DEFAULT_CATEGORIES:
            Category.objects.get_or_create(slug=slug, defaults={"name": name})
