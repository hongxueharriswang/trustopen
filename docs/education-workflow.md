Below is a complete user guide for the TrustOpen Education management commands. It covers the full workflow: building the catalog tree from a taxonomy, importing static course packages, generating landing pages, and deploying the catalog or individual courses into the Education zone.

---

## Overview of the commands

The Education zone provides seven Django management commands under `education/management/commands/`. Three of them form the core **catalog pipeline**, and the others handle deployment, maintenance, and peer reviews.

| Command | Role |
|---|---|
| `build-tree` | Materialises `taxonomy.json` into a folder tree of disciplines, programs, and course placeholders. |
| `copy-courses` | Imports static course packages (directories of HTML/CSS/JS) into the catalog tree. |
| `make-landing-pages` | Regenerates container landing pages, navigation chrome, and search indexes. |
| `deploy-catalog` | Runs the pipeline (or ingests an existing tree) and registers it as `Catalog`, `CatalogNode`, `Course`, and `CatalogAsset` rows. |
| `deploy-course` | Deploys a single static course site directly to the Education zone. |
| `rebuild-taxonomy` | Regenerates `taxonomy.json` from an existing catalog tree. |
| `distribute-peer-reviews` | Assigns peer reviews for an assessment’s submissions. |

The first four are the primary workflow. `deploy-course` is the shortcut for adding a single course without a catalog. `rebuild-taxonomy` and `distribute-peer-reviews` are maintenance and operational commands.

---

## Prerequisites

Before running any command, ensure you have:

1. **Django configured** — the commands use `django.conf.settings`, `BaseCommand`, and the `education` app models.
2. **A `CATALOG_ROOT` setting** (or a `--root` override) pointing to the directory where the catalog tree should live.
3. **A `taxonomy.json` file** at `BASE_DIR/taxonomy.json`, or pass `-f PATH` to `build-tree`.
4. **The `education` app installed** and migrations applied (`python manage.py migrate`).

The `deploy-catalog` command also requires an `Institution` record. The command prints the exact shell one-liner to create one if `--institution` is not found:

```
python manage.py shell -c "
from education.models import Institution, InstitutionKind;
Institution.objects.get_or_create(slug='trustopen',
  defaults={'name': 'TrustOpen Education', 'kind': InstitutionKind.UNIVERSITY})"
```


---

## Step 1 — Prepare `taxonomy.json`

The entire tree is driven by `taxonomy.json`. It is a nested JSON object with a `"root"` key, whose children are either **containers** (disciplines with `slug`, `name`, `children`, `courses`) or **programs** (`type: "program"` with a `slug`). Each course entry under a container has at minimum a `code` and `title`.

A minimal example:

```json
{
  "version": 1,
  "root": {
    "slug": "",
    "children": [
      {
        "slug": "computing",
        "name": "Computing",
        "icon": "💻",
        "color": "#1f4e8c",
        "children": [
          {
            "slug": "software-engineering",
            "name": "Software Engineering",
            "courses": [
              {"code": "COMP4660", "title": "Full-Stack Web Development"},
              {"code": "COMP3280", "title": "Operating Systems"}
            ]
          }
        ]
      }
    ]
  }
}
```

`build-tree` reads this file, creates the container folders with `discipline.json` metadata, program leaves with `program.json`, and course folders with placeholder `index.html` files.

---

## Step 2 — `build-tree` (materialise the folder tree)

### Purpose

Walks `taxonomy.json` and creates the physical directory structure on disk. It is **idempotent**: existing metadata and placeholder files are preserved unless the content would change or `--force` is passed. At the end it reports orphan directories (entries on disk that are not in the taxonomy).

### Syntax

```
python manage.py build-tree [options]
```

### Key arguments

| Argument | Default | Meaning |
|---|---|---|
| `-f`, `--taxonomy`, `--file` | `BASE_DIR/taxonomy.json` | Path to the taxonomy file |
| `--root` | `settings.CATALOG_ROOT` | Target tree root |
| `--dry-run` | off | Show the plan without writing |
| `--tree` | off | Print the taxonomy tree and exit (no writes) |
| `--force` | off | Overwrite existing placeholders and metadata |



### Examples

```bash
# Preview the plan without touching the filesystem
python manage.py build-tree --dry-run

# Print the taxonomy as a tree
python manage.py build-tree --tree

# Build with a custom taxonomy file and target root
python manage.py build-tree -f ./taxonomy.json --root ./catalog-root

# Overwrite existing placeholders and metadata
python manage.py build-tree --force
```

### What it creates

- **Container folders** → `discipline.json` with fields `name`, `icon`, `color`, `tagline`, `description`.
- **Program leaves** → `program.json` with fields `name`, `code`, `degree`, `credits`, `duration`, `tagline`, `description`, `icon`, `color`, `core_courses`, `electives`, `requirements`.
- **Course folders** → a placeholder `index.html` containing the course code and title.

The summary reports nodes, courses, programs, placeholders created/kept, and how many metadata files were written or unchanged.

---

## Step 3 — `copy-courses` (import static course packages)

### Purpose

Copies static course directories (each containing an `index.html` and supporting assets) into the correct location in the catalog tree. The placement is determined in this priority order:

1. The `catalog_path` field of `course_no.json` inside the course package.
2. Inferred from the landing page’s `<title>` and `<meta>` tags, or by matching against `taxonomy.json`.
3. The source folder name under the catalog root (legacy fallback).



### Syntax

```
python manage.py copy-courses SOURCE [options]
```

`SOURCE` is the directory containing the course packages.

### Modes

| Mode | Flag | Behaviour |
|---|---|---|
| Skip existing (default) | `--skip-existing` | Leave courses already in the tree untouched |
| Overwrite | `--overwrite` | Replace existing courses; writes a backup |
| Sync | `--sync` | Update files that changed; preserve untracked files |



### Other arguments

| Argument | Meaning |
|---|---|
| `--filter PATTERN` | Only process packages matching a glob pattern (e.g. `"comp*,math*"`) |
| `--dry-run` | Show what would happen without copying |



### Examples

```bash
# Import all course packages, skipping those already in the tree
python manage.py copy-courses ./sources

# Overwrite existing courses (backup is written)
python manage.py copy-courses ./sources --overwrite

# Update only changed files, preserving untracked files
python manage.py copy-courses ./sources --sync

# Only import computing and maths packages
python manage.py copy-courses ./sources --filter "comp*,math*"

# Dry run
python manage.py copy-courses ./sources --dry-run
```

The command writes an inferred `course_no.json` back into each source package when the placement was inferred, so subsequent runs use the explicit path.

---

## Step 4 — `make-landing-pages` (generate container pages)

### Purpose

Regenerates the landing pages for container nodes (disciplines, subjects), including navigation chrome and the search index. It invokes the standalone `make-landing-pages.py` script under the hood.

### Syntax

```
python manage.py make-landing-pages [options]
```

### Arguments

| Argument | Default | Meaning |
|---|---|---|
| `--root` | `settings.CATALOG_ROOT` | Catalog root |
| `--force` | off | Regenerate every landing page |
| `--since` | `24h` | Only regenerate nodes touched after this duration (e.g. `30m`, `1h`, `2d`) |
| `--course` | — | Only regenerate parents of this course slug |
| `--script` | `make-landing-pages.py` | The standalone script to invoke |



### Examples

```bash
# Incremental: only nodes changed in the last 24 hours
python manage.py make-landing-pages

# Regenerate everything
python manage.py make-landing-pages --force

# Only nodes changed in the last hour
python manage.py make-landing-pages --since 1h

# Only the parents of one course
python manage.py make-landing-pages --course comp328
```

The incremental mode identifies containers with files newer than the cutoff, but because the underlying script regenerates everything, the command runs the script once against the full root — a note in the code explains that correctness is preferred over premature optimisation for the small cost involved.

---

## Step 5 — `deploy-catalog` (full pipeline + ingestion)

### Purpose

This is the **one-command workflow** for the whole catalog. It runs the three pipeline steps in order — `build_tree` → `copy_courses` → `make_landing_pages` — then ingests the resulting tree into the database as `Catalog`, `CatalogNode`, `Course`, and `CatalogAsset` rows.

It is **idempotent**: running it again updates existing rows rather than duplicating them.

### Syntax

```
python manage.py deploy-catalog SOURCE [options]
```

### Pipeline controls

| Flag | Behaviour |
|---|---|
| `--run-pipeline` | Run `build-tree` → `copy-courses` → `make-landing-pages` before ingesting |
| `--only-landing` | Run only `make-landing-pages` |
| `--no-pipeline` | Skip all pipeline steps; ingest the tree as-is |



### Catalog options

| Argument | Meaning |
|---|---|
| `--slug` | Catalog slug (default: slugified name) |
| `--name` | Catalog name (default: source basename) |
| `--institution` | Institution slug |
| `--description` | Catalog description |
| `--taxonomy` | Path to `taxonomy.json` |
| `--publish` | Mark the catalog as published |
| `--replace` | Delete and re-ingest the existing catalog (warns about `SET_NULL` on `Course.catalog`) |



### Other options

| Argument | Meaning |
|---|---|
| `--clean-source` | Pass `--clean-source` to `copy-courses` if supported |
| `--enable` | Comma-separated services to enable catalog-wide (e.g. `ai_tutor,forum,analytics,video`) |
| `--build-tree-script`, `--copy-script`, `--landing-script` | Legacy script fallbacks if a command is not installed |



### Examples

```bash
# Full pipeline: build tree, import courses, generate landing pages, ingest
python manage.py deploy-catalog ./catalog-root \
    --slug main \
    --name "TrustOpen Catalogue" \
    --institution trustopen \
    --run-pipeline \
    --clean-source \
    --enable ai_tutor,forum,analytics,video \
    --publish

# Ingest an already-built tree without re-running the pipeline
python manage.py deploy-catalog ./catalog-root --no-pipeline

# Only regenerate landing pages before ingestion
python manage.py deploy-catalog ./catalog-root --only-landing
```

### What it does during ingestion

1. **Container nodes** — creates or updates `CatalogNode` rows from each folder containing `discipline.json`, reading `name`, `icon`, `color`, `tagline`, and `description`.
2. **Courses** — creates or updates `Course` rows for leaf folders that match the course naming convention (a folder name containing three or more digits, with an `index.html`, and no descendant courses). Metadata is parsed from `<meta name="course-code">`, `<meta name="course-title">`, and `<meta name="course-topic">` in the `index.html`.
3. **Assets** — every file in the tree is stored as a `CatalogAsset` with its content type, size, role, and course path.
4. **Structure detection** — for each course, detects the conventional `module-NN / unit-NN-NN / lesson-N.html` layout and creates `Module`, `Unit`, and `Lesson` rows.
5. **Search index** — extracts `var TO_SEARCH_INDEX = [...]` from the catalog’s `index.html` files and stores it on the catalog.

At the end it prints the browse and admin URLs:

```
Browse: http://127.0.0.1:8007/catalog/<slug>/
Admin:  http://127.0.0.1:8007/admin/education/catalog/<id>/change/
```


---

## Alternative — `deploy-course` (single course, no catalog)

### Purpose

If you do not need a catalog tree and just want to deploy **one static course site**, use `deploy-course`. It creates or updates the `Course`, ingests all assets, detects structure, configures services, and creates a default term and class offering.

### Syntax

```
python manage.py deploy-course COURSE_CODE --source PATH [options]
```

### Required and common arguments

| Argument | Meaning |
|---|---|
| `course_code` | Course code, e.g. `COMP4660` |
| `--source` | Path to the static course site directory (required) |
| `--title` | Course title (defaults to detecting from `index.html`) |
| `--tagline`, `--discipline`, `--subject` | Metadata |
| `--mode` | Delivery mode: `self_paced` (default) or another `DeliveryMode` value |
| `--enable` | Comma-separated services to enable (e.g. `ai_tutor,forum,dropbox,assessment,virtual_classroom,analytics`) |
| `--institution` | Institution slug |
| `--professor` | Professor username |
| `--entry` | Entry point (default `index.html`) |
| `--publish` | Publish immediately |
| `--skip-assets` | Skip asset upload (useful for re-running metadata updates) |



### Example

```bash
python manage.py deploy-course COMP4660 \
    --source ./course_site \
    --discipline Computing \
    --subject FullStackWebDevelopment \
    --mode self_paced \
    --enable ai_tutor,forum,dropbox,assessment,virtual_classroom,analytics
```

The command prints preview, catalog, and admin URLs when done.

---

## Maintenance — `rebuild-taxonomy`

### Purpose

Regenerates `taxonomy.json` **from an existing catalog tree** by scanning `discipline.json`, `program.json`, `course_no.json`, and `index.html` files and reconstructing the nested structure. Useful after manual edits to the tree.

### Syntax

```
python manage.py rebuild-taxonomy [options]
```

### Arguments

| Argument | Meaning |
|---|---|
| `--root` | Tree to scan (default `settings.CATALOG_ROOT`) |
| `--out` | Output path (default `<root>/../taxonomy.json`) |
| `--validate` | Only validate — do not write |
| `--diff` | Only show differences vs the existing file |



### Examples

```bash
# Regenerate taxonomy.json from the tree
python manage.py rebuild-taxonomy

# Validate without writing
python manage.py rebuild-taxonomy --validate

# Show differences only
python manage.py rebuild-taxonomy --diff
```

---

## Operational — `distribute-peer-reviews`

### Purpose

Assigns peer reviews for an assessment’s submissions. It requires an existing `Assessment` with a `PeerReviewConfig` and at least two submissions.

### Syntax

```
python manage.py distribute-peer-reviews ASSESSMENT_CODE [options]
```

### Arguments

| Argument | Meaning |
|---|---|
| `assessment_code` | Assessment code, e.g. `Q1` or `A1` |
| `--course` | Optional course code filter |
| `--force` | Delete existing reviews and re-distribute |



### Example

```bash
python manage.py distribute-peer-reviews Q1 --course comp328
```

---

## The recommended end-to-end workflow

For a new catalog with multiple courses, the standard sequence is:

```bash
# 1. Build the folder tree from taxonomy.json
python manage.py build-tree --root ./catalog-root

# 2. Import your static course packages into the tree
python manage.py copy-courses ./sources --root ./catalog-root

# 3. Generate container landing pages and search indexes
python manage.py make-landing-pages --root ./catalog-root

# 4. Ingest the tree into the Education zone as a Catalog
python manage.py deploy-catalog ./catalog-root \
    --slug main \
    --name "TrustOpen Catalogue" \
    --institution trustopen \
    --no-pipeline \
    --publish
```

Alternatively, steps 1–3 can be replaced by a single `deploy-catalog --run-pipeline` call:

```bash
python manage.py deploy-catalog ./catalog-root \
    --slug main \
    --name "TrustOpen Catalogue" \
    --institution trustopen \
    --run-pipeline \
    --publish
```

For a single course without a catalog, skip the tree entirely and run:

```bash
python manage.py deploy-course COMP4660 --source ./course_site --publish
```

After any manual change to the tree, re-run `make-landing-pages` and `deploy-catalog --no-pipeline` to refresh the database; use `rebuild-taxonomy` if you want the JSON source of truth to reflect the tree.