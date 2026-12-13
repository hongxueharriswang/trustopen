# TrustOpen Ecosystem

> **Building Open Knowledge, Open Society, Open Research, Open Health and Open Education for human flourishing.**

TrustOpen is a multi-zone, open-source platform for knowledge sharing, creation, and collaboration. It provides a unified identity and role system across nine interconnected domains—from education and research to civic participation and health—enabling individuals and communities to learn, publish, deliberate, and build together.

This repository contains the complete Django implementation of the TrustOpen ecosystem. It is designed as a modular, zone-based architecture where each domain operates as a self-contained application while sharing a common user model, role registry, and approval workflow.

---

## Table of Contents

- [Key Features](#key-features)
- [Zone Overview](#zone-overview)
- [Architecture & Tech Stack](#architecture--tech-stack)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [Contributing](#contributing)
- [License](#license)
- [Acknowledgments](#acknowledgments)

---

## Key Features

- **Multi-Zone Architecture** – Nine independent zones (Root, Chat, Education, Health, Research, Press, Wisdom, Society, Cohort), each with its own models, views, and URLs.
- **Unified Identity & Role System** – A custom `User` model with zone-specific roles. Roles are defined centrally in `accounts/zones.py` and support automatic, admin-approved, or superuser-only approval workflows.
- **Role-Based Access Control** – Fine-grained permissions per zone. Users can hold different roles across zones, and higher-level roles inherit lower-level capabilities within the same zone.
- **Real-Time Capabilities** – Built with Django Channels and Redis for asynchronous, real-time features (e.g., chat).
- **REST API** – Powered by Django REST Framework and drf-spectacular for automatic OpenAPI documentation.
- **Extensible Domain Models** – Rich, purpose-built models for each zone:
  - **Education**: Institutions, programs, courses, credentials, assessments, and learning services.
  - **Press**: Journals, publications, peer-review workflows, and impact metrics.
  - **Society**: Organizations, proposals, voting systems, and civic participation.
  - **Research**: Projects and the research lifecycle.
  - **Health**: Care, wellness, and prevention (models present in the `health` app).
  - **Cohort**: Communities that organize.
  - **Wisdom**: Human + AI wisdom.
  - **Chat**: Private AI chat.
- **Centralized Configuration** – Environment-driven settings via `django-environ`; the active zone is controlled by the `TRUSTOPEN_ZONE` variable, allowing the same codebase to serve different domains.
- **Open by Design** – Emphasis on open access, peer review, community governance, and transparent role approval processes.

---

## Zone Overview

Each zone is a distinct subdomain of the TrustOpen ecosystem, with its own purpose, role hierarchy, and feature set.

| Zone | Local URL | Production URL | Tagline | Core Concepts |
|------|-----------|----------------|---------|---------------|
| **Root** | `/` | `trustopen.org` | *One identity across everything.* | Platform home, cross-zone profile, role management, global stats |
| **Chat** | `/chat/` | `chat.trustopen.org` | *Private AI chat.* | Real-time AI-assisted conversations |
| **Education** | `/education/` | `education.trustopen.org` | *Learn, teach, credential.* | Institutions, programs, courses, microcredentials, assessments, digital badges |
| **Health** | `/health/` | `health.trustopen.org` | *Care, wellness, prevention.* | Health-related knowledge and services |
| **Research** | `/research/` | `research.trustopen.org` | *The research lifecycle, human + AI.* | Research projects, collaboration |
| **Press** | `/press/` | `press.trustopen.org` | *Open publishing.* | Journals, publications, peer review, open access, impact tracking |
| **Wisdom** | `/wisdom/` | `wisdom.trustopen.org` | *Human + AI wisdom.* | Collective intelligence and knowledge synthesis |
| **Society** | `/society/` | `society.trustopen.org` | *Civic participation.* | Organizations, proposals, consultations, voting, policy deliberation |
| **Cohort** | `/cohort/` | `cohort.trustopen.org` | *Communities that organize.* | Cohorts, group management, community organizing |

> **Note:** The local URLs assume the development server runs on `http://127.0.0.1:8080/`. Adjust if you use a different port.

---

## Architecture & Tech Stack

TrustOpen is built as a **Django project** with a modular app structure. Each zone is a Django app, and shared concerns (user model, role registry, core views) live in the `accounts` and `root` apps.

### Core Technologies

| Component | Technology |
|-----------|------------|
| Web Framework | Django 5.0.6 |
| Real-time / ASGI | Django Channels 4.1, Daphne |
| Background / Cache | Redis (via `channels-redis` and `redis`) |
| API | Django REST Framework 3.15, drf-spectacular |
| Database | SQLite (default; easily swappable) |
| Environment Config | `django-environ` |
| Static Files | WhiteNoise |
| Authentication | Custom user model (`accounts.User`) |

The full dependency list is in `requirements.txt`.

### Role & Permission Model

- **Zone registry** (`accounts/zones.py`) is the single source of truth for all zone names, URLs, taglines, and role hierarchies.
- **Roles** have three approval modes:
  - `auto` – self-service, approved immediately.
  - `admin` – requires zone admin or platform staff approval.
  - `superuser` – only grantable by a Django superuser.
- **Role levels** determine inheritance: a higher-level role automatically includes the capabilities of lower-level roles within the same zone.
- The `User` model provides helpers like `zone_role(zone)`, `has_zone_role(zone, *roles)`, `is_zone_admin(zone)`, and `is_platform_admin()`.

---

## Installation

### Prerequisites

- Python 3.11+ (recommended)
- Redis (for Channels and real-time features)
- Git

### Step-by-Step

1. **Clone the repository**
   ```bash
   git clone https://github.com/hongxueharriswang/trustopen.git
   cd trustopen
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate      # Linux / macOS
   # venv\Scripts\activate       # Windows
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   ```bash
   cp .env.example .env   # if an example exists; otherwise create .env manually
   ```
   Edit `.env` and configure at least:
   ```ini
   DEBUG=True
   DJANGO_SECRET_KEY=your-development-secret-key
   TRUSTOPEN_ZONE=root
   ALLOWED_HOSTS=localhost,127.0.0.1
   ```
   > The `TRUSTOPEN_ZONE` variable determines which zone the instance represents. For local development, `root` is a good starting point.

5. **Apply database migrations**
   ```bash
   python manage.py migrate
   ```

6. **Create a superuser** (for admin access)
   ```bash
   python manage.py createsuperuser
   ```

7. **(Optional) Load sample data**
   If the repository includes fixtures or management commands, load them now. (Check for `fixtures/` directories or custom `management/commands/` in each app.)

8. **Run Redis** (required for Channels)
   ```bash
   redis-server
   ```
   If Redis is not running, real-time features may not work.

9. **Start the development server**
   ```bash
   python manage.py runserver 8080
   ```
   The platform will be available at `http://127.0.0.1:8080/`.

---

## Configuration

Key environment variables (loaded via `django-environ`):

| Variable | Default | Description |
|----------|---------|-------------|
| `DEBUG` | `True` | Debug mode. Set to `False` in production. |
| `DJANGO_SECRET_KEY` | insecure dev key | **Must** be changed for production. |
| `TRUSTOPEN_ZONE` | `root` | Active zone. One of: `root`, `chat`, `education`, `health`, `research`, `press`, `wisdom`, `society`, `cohort`. |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated list of allowed hostnames. |
| `CSRF_TRUSTED_ORIGINS` | localhost variants | Comma-separated list of trusted origins for CSRF. |

Additional settings such as database configuration, static/media paths, and password validators can be overridden in `config/settings.py`.

---

## Usage

### First Login & Profile

After logging in, users are redirected to their **home zone** (configurable in their profile). The root dashboard shows cards for every zone the user has access to, along with their current role in each zone.

### Requesting Roles

- **Auto-approved roles** are granted instantly upon request.
- **Admin-approved roles** appear in the zone admin’s approval queue.
- **Superuser-only roles** (such as Platform Admin) require a Django superuser to grant them.

Role requests and approvals are managed through the root zone’s views and templates.

### Navigating Zones

- From the root home page, click on any zone card to enter that zone (if you have the required role).
- Each zone has its own navigation, templates, and feature set.
- Cross-zone actions (e.g., viewing your unified profile) are handled by the `root` app.

### Admin Interface

Django’s built-in admin is available at `/admin/` for superusers and users with the appropriate Django-level role (`admin` or `staff`). The admin provides full access to all models across zones.

### API

The REST API (if enabled in your zone) is accessible under `/api/` (exact paths depend on URL configuration). Interactive documentation is generated by drf-spectacular and can be viewed at `/api/schema/swagger-ui/` (or the configured path).

---

## Project Structure

```
trustopen/
├── accounts/          # Custom user model, zone/role registry, authentication
├── bin/               # Utility scripts (if any)
├── chat/              # Real-time chat zone (Channels)
├── cohort/            # Cohort and community management
├── config/            # Django project settings, URLs, ASGI/WSGI
├── education/         # Courses, programs, credentials, assessments
├── health/            # Health and wellness models
├── press/             # Publishing, journals, peer review
├── research/          # Research projects and lifecycle
├── root/              # Cross-zone dashboard, profile, role approvals
├── society/           # Civic participation, proposals, voting
├── static/            # Source static files
├── staticfiles/       # Collected static files (generated)
├── templates/         # Shared templates
├── venv/              # Virtual environment (not committed)
├── wisdom/            # Human + AI wisdom zone
├── manage.py
├── requirements.txt
└── db.sqlite3         # Default SQLite database (development)
```

Each zone app typically contains:

- `models.py` – Domain-specific data models.
- `views.py` – Business logic and request handlers.
- `urls.py` – Zone-specific URL routing.
- `admin.py` – Django admin integration.
- `migrations/` – Database migrations.
- `templates/` – Zone-specific templates (if not shared).

---

## Contributing

TrustOpen is an open ecosystem, and contributions are welcome. To contribute:

1. **Fork** the repository.
2. **Create a feature branch** (`git checkout -b feature/your-feature`).
3. **Make your changes** following the existing code style and zone-based architecture.
4. **Add or update tests** where appropriate.
5. **Run the test suite**:
   ```bash
   python manage.py test
   ```
6. **Submit a pull request** with a clear description of the problem and solution.

Please ensure that any new zone or role definitions are added to `accounts/zones.py` and that migrations are included for model changes.

---

## License

The TrustOpen ecosystem is intended to be open source. A specific license file is not included in the repository at the time of writing. If you plan to use or contribute to this project, please contact the maintainers to clarify licensing terms. In the spirit of the project’s mission, we encourage open, permissive licensing that supports knowledge sharing.

---

## Acknowledgments

TrustOpen is built on the belief that open knowledge, open society, open research, open health, and open education are essential for human flourishing. This implementation reflects a commitment to transparency, community governance, and the thoughtful integration of human and artificial intelligence.

We thank all contributors, researchers, educators, and civic participants who are building the TrustOpen ecosystem.

---

*For questions, discussions, or collaboration inquiries, please open an issue on the GitHub repository.*