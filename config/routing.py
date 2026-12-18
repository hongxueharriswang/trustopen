from django.urls import re_path

from chat.consumers import ChatConsumer
from cohort.consumers import CohortConsumer
from education.consumers import AIConsumer, ConferenceConsumer, NoOpConsumer
from health.consumers import AIConsumer as HealthConsumer
from press.consumers import AIConsumer as PressConsumer
from research.consumers import AIConsumer as ResearchConsumer
from society.consumers import AIConsumer as SocietyConsumer
from wisdom.consumers import ContributionAIConsumer as WisdomConsumer

websocket_urlpatterns = [
    re_path(r"^ws/education/$", AIConsumer.as_asgi()),
    re_path(
        r"^ws/conference/(?P<course>[^/]+)/(?P<room>[^/]+)/$",
        ConferenceConsumer.as_asgi(),
    ),
    re_path(r"^ws/chat/(?P<room>[^/]+)/$", ChatConsumer.as_asgi()),
    re_path(r"^ws/cohort/(?P<room>[^/]+)/$", CohortConsumer.as_asgi()),
    re_path(r"^ws/health/$", HealthConsumer.as_asgi()),
    re_path(r"^ws/research/$", ResearchConsumer.as_asgi()),
    re_path(r"^ws/press/$", PressConsumer.as_asgi()),
    re_path(r"^ws/wisdom/$", WisdomConsumer.as_asgi()),
    re_path(r"^ws/society/$", SocietyConsumer.as_asgi()),
    re_path(r"^ws/.*$", NoOpConsumer.as_asgi()),
]
