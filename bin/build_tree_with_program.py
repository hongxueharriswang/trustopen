#!/usr/bin/env python3
"""
Build the catalogue folder hierarchy from taxonomy.json.

Creates every container folder, writes discipline.json from taxonomy
metadata, writes program.json for program leaves, and writes a minimal
placeholder index.html for every course folder that doesn't already have
one. Existing content is never overwritten.

Modes:
    --dry-run    show what would happen; no disk writes
    --tree       print the taxonomy tree and exit

Usage:
    python build_tree.py
    python build_tree.py -f taxonomy.json
    python build_tree.py --tree
    python build_tree.py --dry-run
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

META_FIELDS = ('name', 'icon', 'color', 'tagline', 'description')

PROGRAM_FIELDS = (
    'name', 'code', 'degree', 'credits', 'duration', 'tagline',
    'description', 'icon', 'color', 'core_courses', 'electives',
    'requirements',
)


# ===========================================================================
# Helpers
# ===========================================================================

def course_slug(course):
    if course.get('slug'):
        return course['slug']
    return re.sub(r'\s+', '', course['code'].lower())


def ensure_dir(path, dry_run=False):
    if dry_run or os.path.isdir(path):
        return False
    os.makedirs(path, exist_ok=True)
    return True


def find_case_insensitive_dir(parent, slug):
    if not os.path.isdir(parent):
        return None
    for entry in os.listdir(parent):
        if entry.lower() == slug.lower():
            p = os.path.join(parent, entry)
            if os.path.isdir(p):
                return entry
    return None


def write_if_changed(path, content, dry_run=False):
    """Write `content` to `path` if different. Returns:
         True → written
         False → unchanged (skip)
         'would-write' → dry-run, would write
    """
    if os.path.exists(path):
        try:
            with open(path, encoding='utf-8') as f:
                if f.read() == content:
                    return False
        except OSError:
            pass
    if dry_run:
        return 'would-write'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    return True


# ===========================================================================
# Placeholder index.html for course leaves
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


# ===========================================================================
# Writers for the three leaf kinds
# ===========================================================================

def build_course(parent_path, course, stats, dry_run):
    slug = course_slug(course)
    actual_slug = find_case_insensitive_dir(parent_path, slug) or slug
    course_dir = os.path.join(parent_path, actual_slug)

    if ensure_dir(course_dir, dry_run):
        stats['dirs_created'] += 1

    path = os.path.join(course_dir, 'index.html')
    if os.path.exists(path):
        stats['placeholders_preserved'] += 1
    else:
        content = render_placeholder_index(course)
        r = write_if_changed(path, content, dry_run)
        if r == 'would-write':
            stats['placeholders_pending'].append(path)
        elif r is True:
            stats['placeholders_created'] += 1
    stats['courses'] += 1


def write_discipline_json(node_dir, node, dry_run=False):
    meta = {k: node[k] for k in META_FIELDS if k in node}
    if not meta:
        return False
    path = os.path.join(node_dir, 'discipline.json')
    content = json.dumps(meta, indent=2, ensure_ascii=False) + '\n'
    return write_if_changed(path, content, dry_run)


def write_program_json(program_dir, node, dry_run=False):
    """Write program.json. Merges with any existing content: taxonomy
    fields override, any extra fields already on disk are preserved."""
    path = os.path.join(program_dir, 'program.json')

    existing = {}
    if os.path.exists(path):
        try:
            with open(path, encoding='utf-8') as f:
                existing = json.load(f)
        except (OSError, json.JSONDecodeError):
            existing = {}

    manifest = dict(existing)
    for k in PROGRAM_FIELDS:
        if k in node:
            manifest[k] = node[k]

    content = json.dumps(manifest, indent=2, ensure_ascii=False) + '\n'
    return write_if_changed(path, content, dry_run)


def build_program(parent_path, program, stats, dry_run):
    """Materialise a program leaf: folder + program.json."""
    slug = program['slug']
    program_dir = os.path.join(parent_path, slug)

    if ensure_dir(program_dir, dry_run):
        stats['dirs_created'] += 1

    result = write_program_json(program_dir, program, dry_run)
    if result == 'would-write':
        stats['program_manifests_pending'].append(program_dir)
    elif result is True:
        stats['program_manifests_written'] += 1

    stats['programs'] += 1


# ===========================================================================
# Tree walker
# ===========================================================================

def build_node(parent_path, node, stats, dry_run, inherited_color=None):
    slug = node.get('slug', '')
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
        if child.get('type') == 'program':
            build_program(node_dir, child, stats, dry_run)
        else:
            build_node(node_dir, child, stats, dry_run,
                       inherited_color=effective_color)

    for course in node.get('courses', []):
        build_course(node_dir, course, stats, dry_run)


# ===========================================================================
# Orphan detection
# ===========================================================================

def collect_expected_paths(tree):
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
    orphans = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith('.') and d not in SKIP_DIRS]
        name = os.path.basename(dirpath)
        rel = os.path.relpath(dirpath, root)
        if rel == '.':
            continue

        is_program = 'program.json' in filenames
        is_course = DIGIT_RUN_RX.search(name) and 'index.html' in filenames

        if is_program:
            if os.path.normpath(rel) not in expected:
                orphans.append((rel, 'program'))
            continue
        if not is_course:
            continue
        if any(DIGIT_RUN_RX.search(d) for d in dirnames):
            continue
        if os.path.normpath(rel) not in expected:
            orphans.append((rel, 'course'))
    return orphans


# ===========================================================================
# Tree printing
# ===========================================================================

def print_tree(node, prefix='', is_last=True, is_root=False):
    if is_root:
        print('Catalogue')
        entries = [('container', c) for c in node.get('children', [])]
        entries += [('course', c) for c in node.get('courses', [])]
        for i, (kind, item) in enumerate(entries):
            print_tree(item, is_last=(i == len(entries) - 1))
        return

    if node.get('type') == 'program':
        glyph = '└── ' if is_last else '├── '
        print(f"{prefix}{glyph}🎓 {node.get('name', node['slug'])}"
              f"  [{node['slug']}/] (program)")
        return

    if 'code' in node:
        glyph = '└── ' if is_last else '├── '
        print(f"{prefix}{glyph}{node['code']} — {node.get('title', '')}")
        return

    glyph = '└── ' if is_last else '├── '
    print(f"{prefix}{glyph}{node.get('name', node['slug'])}"
          f"  [{node['slug']}/]")

    entries = [('container', c) for c in node.get('children', [])]
    entries += [('course', c) for c in node.get('courses', [])]
    ext = '    ' if is_last else '│   '
    for i, (kind, item) in enumerate(entries):
        print_tree(item, prefix + ext, is_last=(i == len(entries) - 1))


# ===========================================================================
# Main
# ===========================================================================

def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-f', '--file', default='taxonomy.json')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--tree', action='store_true')
    args = ap.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: {args.file} not found.")
        print("Create it or run rebuild_taxonomy.py to generate one.")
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
        print_tree(tree, is_root=True)
        return

    stats = {
        'nodes': 0, 'courses': 0, 'programs': 0, 'dirs_created': 0,
        'placeholders_created': 0, 'placeholders_preserved': 0,
        'discipline_jsons_written': 0,
        'program_manifests_written': 0,
        'placeholders_pending': [], 'discipline_jsons_pending': [],
        'program_manifests_pending': [],
    }

    prefix = '[dry-run] ' if args.dry_run else ''
    print(f"{prefix}Reading {args.file}")

    for child in tree.get('children', []):
        if child.get('type') == 'program':
            build_program('.', child, stats, args.dry_run)
        else:
            build_node('.', child, stats, args.dry_run)
    for course in tree.get('courses', []):
        build_course('.', course, stats, args.dry_run)

    print()
    print(f"{prefix}Tree built:")
    print(f"  Nodes:                {stats['nodes']}")
    print(f"  Courses:              {stats['courses']}")
    print(f"  Programs:             {stats['programs']}")
    print(f"  Dirs created:         {stats['dirs_created']}")
    print(f"  Placeholders written: {stats['placeholders_created']}")
    print(f"  Placeholders kept:    {stats['placeholders_preserved']}")
    print(f"  discipline.json:      {stats['discipline_jsons_written']}")
    print(f"  program.json:         {stats['program_manifests_written']}")

    if args.dry_run and stats['placeholders_pending']:
        print()
        print(f"{prefix}Would create {len(stats['placeholders_pending'])} placeholder(s):")
        for p in stats['placeholders_pending'][:20]:
            print(f"    {p}")
        if len(stats['placeholders_pending']) > 20:
            print(f"    … and {len(stats['placeholders_pending']) - 20} more")

    if args.dry_run and stats['program_manifests_pending']:
        print()
        print(f"{prefix}Would write {len(stats['program_manifests_pending'])} program.json file(s):")
        for p in stats['program_manifests_pending'][:20]:
            print(f"    {p}/program.json")
        if len(stats['program_manifests_pending']) > 20:
            print(f"    … and {len(stats['program_manifests_pending']) - 20} more")

    expected = collect_expected_paths(tree)
    orphans = find_orphans('.', expected)
    if orphans:
        print()
        print(f"Note: {len(orphans)} node(s) exist on disk but not in {args.file}:")
        for path, kind in orphans[:20]:
            marker = '🎓' if kind == 'program' else '  '
            print(f"    {marker} {path}/")
        if len(orphans) > 20:
            print(f"    … and {len(orphans) - 20} more")
        print("  (These will still render in the catalogue. Add them to")
        print(f"   {args.file} or delete them to silence this message.)")

    print()
    print(f"{prefix}Next: python make-landing-pages.py")


if __name__ == '__main__':
    main()