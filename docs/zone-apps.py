# health zone

RIBBON = [
    # stage -> list of apps
    ("Prevent", [
        ("portal",       "My Health",       "/me/",           "#0891B2"),
        ("assistant",    "AI Assistant",    "/assistant/",    "#059669"),
        ("wellness",     "Wellness",        "/wellness/",     "#0891B2"),
    ]),
    ("Care", [
        ("clinic",       "Virtual Care",    "/clinic/",       "#0891B2"),
        ("coordination", "Care Coordination","/coordination/","#059669"),
    ]),
    ("Manage", [
        ("chronic",      "Chronic Care",    "/chronic/",      "#0891B2"),
        ("precision",    "Precision",       "/precision/",    "#059669"),
    ]),
    ("Support", [
        ("mental",       "Mental Health",   "/mental-health/","#059669"),
        ("knowledge",    "Knowledge",       "/knowledge/",    "#0891B2"),
    ]),
    ("Research", [
        ("public",       "Public Health",   "/public-health/","#0891B2"),
        ("trials",       "Clinical Trials", "/trials/",       "#059669"),
    ]),
    ("Portal", [
        ("provider",     "Provider Portal", "/provider/",     "#DC2626"),
    ]),
]

# press zone


RIBBON = [
    # (slug, label, url, accent)
    ("journals",     "Journals",     "/journals/",     "#111827"),
    ("conferences",  "Conferences",  "/conferences/",  "#991B1B"),
    ("news",         "News",         "/news/",         "#111827"),
    ("books",        "Books",        "/books/",        "#991B1B"),
    ("magazines",    "Magazines",    "/magazines/",    "#111827"),
    ("research",     "Research→Public","/dissemination/","#CA8A04"),
    ("education",    "Education",    "/education/",    "#111827"),
    ("creative",     "Creative",     "/creative/",     "#991B1B"),
    ("community",    "Community",    "/community/",    "#111827"),
]


# education zone
# yet to be collected and organized


# Research zone

RIBBON = [
    # (slug, label, url, stage)
    ("opportunities", "Opportunities", "/opportunities/", "discover"),
    ("literature",    "Literature",    "/literature/",    "discover"),
    ("funding",       "Funding",       "/funding/",       "discover"),
    ("team",          "Team",          "/team/",          "build"),
    ("proposals",     "Proposals",     "/proposals/",     "build"),
    ("projects",      "Projects",      "/projects/",      "build"),
    ("data",          "Data",          "/data/",          "do"),
    ("ai",            "AI Assistants", "/ai/",            "do"),
    ("integrity",     "Integrity",     "/integrity/",     "do"),
    ("publications",  "Publications",  "/publications/",  "share"),
    ("review",        "Peer Review",   "/review/",        "share"),
    ("impact",        "Impact",        "/impact/",        "share"),
    ("funding_portal","Funding Portal","/portals/funding/","portals"),
    ("admin_portal",  "Admin Portal",  "/portals/admin/", "portals"),
]


# Cohort zone
<nav class="cohort-nav" aria-label="Cohort navigation">
   <a href="{% url 'cohort:cohort-detail' cohort.slug %}"
     class="cohort-nav__item {% if section == 'dashboard' %}is-current{% endif %}">Dashboard</a>
  <a href="{% url 'cohort:cohort-members' cohort.slug %}"
     class="cohort-nav__item {% if section == 'members' %}is-current{% endif %}">Members</a>
  <a href="{% url 'cohort:cohort-events' cohort.slug %}"
     class="cohort-nav__item {% if section == 'events' %}is-current{% endif %}">Events</a>
  <a href="{% url 'cohort:cohort-polls' cohort.slug %}"
     class="cohort-nav__item {% if section == 'polls' %}is-current{% endif %}">Polls</a>
  <a href="{% url 'cohort:cohort-projects' cohort.slug %}"
     class="cohort-nav__item {% if section == 'projects' %}is-current{% endif %}">Projects</a>
  <a href="{% url 'cohort:cohort-documents' cohort.slug %}"
     class="cohort-nav__item {% if section == 'documents' %}is-current{% endif %}">Docs</a>
</nav>

# society zone
{% comment %}
Nine-app ribbon for TrustOpen Society.
The slug `kind_slug` (set by views.app_view and proposal views) drives
the active tab. On the home page it's empty, so no tab highlights.
{% endcomment %}
<nav class="society-apps" aria-label="Society applications">
  <a href="/society/consultations/" class="society-app {% if kind_slug == 'consultations' %}is-current{% endif %}" style="--app-accent:#15803D"><span class="society-app__dot"></span>Consultations</a>
  <a href="/society/policies/"      class="society-app {% if kind_slug == 'policies' %}is-current{% endif %}"      style="--app-accent:#0369A1"><span class="society-app__dot"></span>Policy</a>
  <a href="/society/legislation/"   class="society-app {% if kind_slug == 'legislation' %}is-current{% endif %}"   style="--app-accent:#7C3AED"><span class="society-app__dot"></span>Legislation</a>
  <a href="/society/budgets/"       class="society-app {% if kind_slug == 'budgets' %}is-current{% endif %}"       style="--app-accent:#CA8A04"><span class="society-app__dot"></span>Budgets</a>
  <a href="/society/universities/"  class="society-app {% if kind_slug == 'universities' %}is-current{% endif %}"  style="--app-accent:#0891B2"><span class="society-app__dot"></span>Universities</a>
  <a href="/society/organizations/" class="society-app {% if kind_slug == 'organizations' %}is-current{% endif %}" style="--app-accent:#15803D"><span class="society-app__dot"></span>Organizations</a>
  <a href="/society/justice/"       class="society-app {% if kind_slug == 'justice' %}is-current{% endif %}"       style="--app-accent:#B91C1C"><span class="society-app__dot"></span>Justice</a>
  <a href="/society/oversight/"     class="society-app {% if kind_slug == 'oversight' %}is-current{% endif %}"     style="--app-accent:#0F766E"><span class="society-app__dot"></span>Oversight</a>
  <a href="/society/innovation/"    class="society-app {% if kind_slug == 'innovation' %}is-current{% endif %}"    style="--app-accent:#7C3AED"><span class="society-app__dot"></span>Innovation</a>
</nav>

# root zone

{# templates/root/partials/nav.html #}
<nav class="to-subnav" aria-label="Root sections">
    <a href="{% url 'root:home' %}"
       class="{% if request.resolver_match.url_name == 'home' %}is-active{% endif %}">Home</a>
    <a href="{% url 'root:zones' %}"
       class="{% if request.resolver_match.url_name == 'zones' %}is-active{% endif %}">Zones</a>
    <a href="{% url 'root:roles' %}"
       class="{% if request.resolver_match.url_name == 'roles' %}is-active{% endif %}">Roles</a>
    <a href="{% url 'accounts:profile' %}"
       class="{% if request.resolver_match.url_name == 'profile' %}is-active{% endif %}">Profile</a>
    {% if user.is_authenticated and user.is_platform_admin %}
        <a href="{% url 'root:approvals' %}"
           class="{% if request.resolver_match.url_name == 'approvals' %}is-active{% endif %}">Approvals</a>
    {% endif %}
</nav>

# wisdome zone

{% comment %}
Five-app ribbon for TrustOpen Wisdom.
Included at the top of {% block content %} by each Wisdom template.
The active tab is highlighted via `kind_slug` from the view context.
{% endcomment %}
<nav class="wisdom-apps" aria-label="Wisdom applications">
  <a href="/wisdom/truth/"
     class="wisdom-app {% if kind_slug == 'truth' %}is-current{% endif %}"
     style="--app-accent:#7C2D12">
    <span class="wisdom-app__dot"></span> The Truth
  </a>
  <a href="/wisdom/answers/"
     class="wisdom-app {% if kind_slug == 'answers' %}is-current{% endif %}"
     style="--app-accent:#B45309">
    <span class="wisdom-app__dot"></span> The Best Answer
  </a>
  <a href="/wisdom/design/"
     class="wisdom-app {% if kind_slug == 'design' %}is-current{% endif %}"
     style="--app-accent:#D97706">
    <span class="wisdom-app__dot"></span> The Best Design
  </a>
  <a href="/wisdom/speeches/"
     class="wisdom-app {% if kind_slug == 'speeches' %}is-current{% endif %}"
     style="--app-accent:#8B5CF6">
    <span class="wisdom-app__dot"></span> The Best Speech
  </a>
  <a href="/solutions/"
     class="wisdom-app {% if kind_slug == 'solutions' %}is-current{% endif %}"
     style="--app-accent:#EF4444">
    <span class="wisdom-app__dot"></span> The Best Solution
  </a>
</nav>
