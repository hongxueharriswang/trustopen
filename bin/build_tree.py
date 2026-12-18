#!/usr/bin/env python3
"""
Build the catalogue folder hierarchy from taxonomy.json.

Reads the tree defined in taxonomy.json and, from the site root:

  · Creates every container folder
  · Creates a placeholder index.html for every course folder that doesn't
    already have one (existing content is never overwritten)
  · Writes discipline.json in every container folder that has metadata in
    the taxonomy (name / icon / color / tagline / description)
  · Reports orphaned course folders (with index.html but not in taxonomy)

Idempotent: safe to re-run after editing taxonomy.json.

Usage:
    python build_tree.py              # build
    python build_tree.py --dry-run    # show what would happen
    python build_tree.py --tree       # print the taxonomy tree
    python build_tree.py -f other.json
"""

import argparse
import json
import os
import re
import sys

SKIP_DIRS = frozenset({
    '.git', '.github', 'node_modules', '__pycache__',
    '.venv', 'venv', 'env', 'dist', 'build', '_build',
    'assets', 'img', 'images', 'css', 'js', 'static', 'templates',
})

DIGIT_RUN_RX = re.compile(r'\d{3,}')


# ===========================================================================
# Helpers
# ===========================================================================

def course_slug(course):
    """Derive a folder name from a course entry: 'MATH 2600' → 'math2600'."""
    if course.get('slug'):
        return course['slug']
    return re.sub(r'\s+', '', course['code'].lower())


def ensure_dir(path, dry_run=False):
    if dry_run or os.path.isdir(path):
        return False
    os.makedirs(path, exist_ok=True)
    return True


def find_case_insensitive_dir(parent, slug):
    """Find a subfolder of `parent` whose name matches `slug` ignoring case."""
    if not os.path.isdir(parent):
        return None
    for entry in os.listdir(parent):
        if entry.lower() == slug.lower():
            p = os.path.join(parent, entry)
            if os.path.isdir(p):
                return entry
    return None


# ===========================================================================
# Placeholder index.html
# ===========================================================================

def render_placeholder_index(course):
    code = course['code']
    title = course['title']
    topic = course.get('topic', '')
    desc = course.get('description', f'{code} — {title}.')
    topic_meta = f'\n<meta name="course-topic" content="{topic}" />' if topic else ''
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{code} — {title}</title>
<meta name="course-code" content="{code}" />
<meta name="course-title" content="{title}" />{topic_meta}
<meta name="description" content="{desc}" />
</head>
<body>
<main class="wrap">
<h1>{code} — {title}</h1>
<p>Replace this placeholder with the real course landing page content.</p>
</main>
</body>
</html>
'''


def write_placeholder(course_dir, course, dry_run=False):
    path = os.path.join(course_dir, 'index.html')
    if os.path.exists(path):
        return False
    if dry_run:
        return 'would-create'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(render_placeholder_index(course))
    return True


# ===========================================================================
# discipline.json
# ===========================================================================

META_FIELDS = ('name', 'icon', 'color', 'tagline', 'description')


def write_discipline_json(node_dir, node, dry_run=False):
    meta = {k: node[k] for k in META_FIELDS if k in node}
    if not meta:
        return False
    path = os.path.join(node_dir, 'discipline.json')
    serialized = json.dumps(meta, indent=2, ensure_ascii=False) + '\n'
    if os.path.exists(path):
        try:
            with open(path, encoding='utf-8') as f:
                if f.read() == serialized:
                    return False  # no change
        except OSError:
            pass
    if dry_run:
        return 'would-write'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(serialized)
    return True


# ===========================================================================
# Tree walking
# ===========================================================================

def build_course(parent_path, course, stats, dry_run):
    slug = course_slug(course)
    existing = find_case_insensitive_dir(parent_path, slug)
    actual_slug = existing or slug
    course_dir = os.path.join(parent_path, actual_slug)

    if ensure_dir(course_dir, dry_run):
        stats['dirs_created'] += 1

    result = write_placeholder(course_dir, course, dry_run)
    if result == 'would-create':
        stats['placeholders_pending'].append(course_dir)
    elif result is True:
        stats['placeholders_created'] += 1
    else:
        stats['placeholders_preserved'] += 1

    stats['courses'] += 1


def build_node(parent_path, node, stats, dry_run, inherited_color=None):
    slug = node['slug']
    # Inherit parent color when node doesn't specify one
    effective_color = node.get('color') or inherited_color
    node_with_inheritance = dict(node)
    if effective_color and 'color' not in node:
        node_with_inheritance['color'] = effective_color

    node_dir = os.path.join(parent_path, slug) if parent_path else slug
    if ensure_dir(node_dir, dry_run):
        stats['dirs_created'] += 1

    r = write_discipline_json(node_dir, node_with_inheritance, dry_run)
    if r == 'would-write':
        stats['discipline_jsons_pending'].append(node_dir)
    elif r is True:
        stats['discipline_jsons_written'] += 1

    stats['nodes'] += 1

    for child in node.get('children', []):
        build_node(node_dir, child, stats, dry_run,
                   inherited_color=effective_color)

    for course in node.get('courses', []):
        build_course(node_dir, course, stats, dry_run)


# ===========================================================================
# Orphan detection
# ===========================================================================

def collect_expected_course_paths(tree):
    """Return a set of absolute-or-relative paths of all courses in the tree."""
    expected = set()

    def walk(node, parent_path):
        slug = node.get('slug', '')
        node_path = os.path.join(parent_path, slug) if parent_path else slug
        for course in node.get('courses', []):
            cslug = course_slug(course)
            expected.add(os.path.normpath(os.path.join(node_path, cslug)))
        for child in node.get('children', []):
            walk(child, node_path)

    walk(tree, '')
    return expected


def find_orphans(root, expected):
    """Find folders with index.html that look like courses but aren't in taxonomy."""
    orphans = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith('.') and d not in SKIP_DIRS]
        name = os.path.basename(dirpath)
        if not DIGIT_RUN_RX.search(name):
            continue
        if 'index.html' not in filenames:
            continue
        rel = os.path.relpath(dirpath, root)
        if rel == '.':
            continue
        # Skip if this folder itself has subfolder-courses (it's a container)
        if any(DIGIT_RUN_RX.search(d) and
               os.path.exists(os.path.join(dirpath, d, 'index.html'))
               for d in dirnames):
            continue
        if os.path.normpath(rel) not in expected:
            orphans.append(rel)
    return orphans


# ===========================================================================
# Tree printing
# ===========================================================================

def print_tree(node, parent_path='', prefix='', is_last=True, is_root=True):
    slug = node.get('slug', '')
    label = node.get('name') or slug or '(root)'
    glyph = '├── ' if not is_root else ''
    if not is_last:
        glyph = '├── '
    else:
        glyph = '└── ' if not is_root else ''
    print(f"{prefix}{glyph}{label}"
          + (f"  [{slug}/]" if slug else ''))

    children = list(node.get('children', []))
    courses = list(node.get('courses', []))

    entries = []
    for c in children:
        entries.append(('container', c))
    for c in courses:
        entries.append(('course', c))

    ext = '│   ' if not is_last and not is_root else '    '
    for i, (kind, item) in enumerate(entries):
        last = (i == len(entries) - 1)
        if kind == 'container':
            print_tree(item, prefix=prefix + ext,
                       is_last=last, is_root=False)
        else:
            glyph2 = '└── ' if last else '├── '
            print(f"{prefix}{ext}{glyph2}{item['code']} — {item['title']}")


# ===========================================================================
# Main
# ===========================================================================

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-f', '--file', default='taxonomy.json',
                    help='Path to taxonomy JSON (default: taxonomy.json)')
    ap.add_argument('--dry-run', action='store_true',
                    help='Show what would happen without touching disk')
    ap.add_argument('--tree', action='store_true',
                    help='Print the taxonomy tree and exit')
    args = ap.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: {args.file} not found.")
        print("Create it (see documentation) or pass --file <path>.")
        sys.exit(1)

    try:
        with open(args.file, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"Error reading {args.file}: {e}")
        sys.exit(1)

    tree = data.get('root', {})
    if not tree:
        print(f"Error: {args.file} has no 'root' key.")
        sys.exit(1)

    if args.tree:
        print_tree(tree)
        return

    stats = {
        'nodes': 0, 'courses': 0, 'dirs_created': 0,
        'placeholders_created': 0, 'placeholders_preserved': 0,
        'discipline_jsons_written': 0,
        'placeholders_pending': [], 'discipline_jsons_pending': [],
    }

    prefix = '[dry-run] ' if args.dry_run else ''
    print(f"{prefix}Reading {args.file}")

    # Walk top-level children (skip the root's own discipline.json)
    for child in tree.get('children', []):
        build_node('.', child, stats, args.dry_run)
    for course in tree.get('courses', []):
        build_course('.', course, stats, args.dry_run)

    # Summary
    print()
    print(f"{prefix}Tree built:")
    print(f"  Nodes:                {stats['nodes']}")
    print(f"  Courses:              {stats['courses']}")
    print(f"  Dirs created:         {stats['dirs_created']}")
    print(f"  Placeholders written: {stats['placeholders_created']}")
    print(f"  Placeholders kept:    {stats['placeholders_preserved']}")
    print(f"  discipline.json:      {stats['discipline_jsons_written']}")

    if args.dry_run and stats['placeholders_pending']:
        print()
        print(f"{prefix}Would create {len(stats['placeholders_pending'])} placeholder(s):")
        for p in stats['placeholders_pending'][:20]:
            print(f"    {p}/index.html")
        if len(stats['placeholders_pending']) > 20:
            print(f"    … and {len(stats['placeholders_pending']) - 20} more")

    # Orphan detection
    expected = collect_expected_course_paths(tree)
    orphans = find_orphans('.', expected)
    if orphans:
        print()
        print(f"Note: {len(orphans)} course folder(s) exist on disk but not in {args.file}:")
        for o in orphans[:20]:
            print(f"    {o}/")
        if len(orphans) > 20:
            print(f"    … and {len(orphans) - 20} more")
        print("  (These will still appear in the catalogue. Delete or add")
        print(f"   them to {args.file} to silence this message.)")

    print()
    print(f"{sys.prefix}Next: python make-landing-pages.py")

if __name__ == '__main__':
    main()