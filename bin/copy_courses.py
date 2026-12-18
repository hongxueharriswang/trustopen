#!/usr/bin/env python3
"""
Copy source course folders (depth-1 of cwd) into matching course folders
elsewhere in the tree, bringing along every external asset they reference
so each subtree is fully self-contained.

Correctness model
-----------------
A course at <root>/agis001/ referencing ../agis.css still references
../agis.css after copy to <parent>/agis001/. To satisfy that, we copy
<root>/agis.css → <parent>/agis.css. Because we preserve the *relative-
to-root* structure of every external asset, existing references in the
source HTML/CSS keep resolving — no rewriting needed.

  Source layout          → Target layout
  ─────────────────────────  ──────────────────────────────────
  /agis.css                  /computing/ai/kr/agis.css
  /fonts/inter.woff2         /computing/ai/kr/fonts/inter.woff2
  /agis001/index.html        /computing/ai/kr/agis001/index.html
    refs ../agis.css           (still refs ../agis.css ✓)

Generated files (NOT copied)
----------------------------
The following are regenerated per-container by make-landing-pages.py /
build_tree.py and MUST NOT be copied from source. The target's own
version is authoritative:

  _trustopen-chrome.css    — per-container chrome bar theme
  _trustopen-theme.css     — legacy variant
  discipline.json          — per-container taxonomy metadata
  program.json             — per-program taxonomy manifest
  _discipline.json         — legacy variant
  .to-copy-meta.json       — this script's bookkeeping

If a course's source HTML references one of these, the reference is
left untouched and will resolve to the target container's own version
after make-landing-pages.py runs on the target tree.

Workflow
--------
    python copy_courses.py -y --verify --check-refs
    python make-landing-pages.py

Idempotency
-----------
  · .to-copy-meta.json in each target records source path + mtimes
  · Re-runs skip up-to-date copies, byte-identical targets, and
    already-copied external assets

Usage
-----
    python copy_courses.py                    # dry-run, show plan
    python copy_courses.py -y                 # execute
    python copy_courses.py -y --verify        # + post-copy integrity check
    python copy_courses.py -y --check-refs    # + assert all refs resolve
    python copy_courses.py -y --backup bak    # preserve overwritten targets
    python copy_courses.py -y --force         # overwrite real content
    python copy_courses.py -y --clean-source  # remove sources after verify
    python copy_courses.py --debug            # per-file detail
"""

import argparse
import json
import os
import re
import shutil
import sys
import tempfile

# ===========================================================================
# Constants
# ===========================================================================

DIGIT_RUN_RX   = re.compile(r'\d{3,}')
PLACEHOLDER_RX = re.compile(r'Replace this placeholder', re.IGNORECASE)
CHROME_MARKER  = '<!-- TO:CHROME:START -->'

META_FILE = '.to-copy-meta.json'

# Files owned by the pipeline — never copied as external assets
GENERATED_ASSETS = frozenset({
    '_trustopen-chrome.css',
    '_trustopen-theme.css',
    'discipline.json',
    '_discipline.json',
    'program.json',
    '.to-copy-meta.json',
})

SKIP_DIRS = frozenset({
    '.git', '.github', 'node_modules', '__pycache__',
    '.venv', 'venv', 'env', 'dist', 'build', '_build',
    'assets', 'img', 'images', 'css', 'js', 'static', 'templates',
})

COPY_IGNORE = shutil.ignore_patterns(
    '.git', '.DS_Store', '__pycache__', '.venv', 'node_modules', META_FILE)

ASSET_TAGS = (
    ('link', 'href'), ('script', 'src'), ('img', 'src'),
    ('source', 'src'), ('video', 'src'), ('audio', 'src'),
    ('iframe', 'src'), ('embed', 'src'), ('object', 'data'),
    ('track', 'src'), ('use', 'href'),
)

SKIP_REF_PREFIXES = ('http://', 'https://', '//', '/', 'data:',
                     '#', 'mailto:', 'tel:', 'javascript:', 'blob:')


# ===========================================================================
# Generic helpers
# ===========================================================================

def has_digit_run(name):
    return DIGIT_RUN_RX.search(name) is not None


def is_generated_asset(rel_path):
    """True if `rel_path`'s basename is a pipeline-generated artifact."""
    return os.path.basename(rel_path) in GENERATED_ASSETS


def read_text(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ''


def is_placeholder(path):
    return bool(PLACEHOLDER_RX.search(
        read_text(os.path.join(path, 'index.html'))))


def files_equal(a, b):
    if not (os.path.isfile(a) and os.path.isfile(b)):
        return False
    try:
        if os.path.getsize(a) != os.path.getsize(b):
            return False
        with open(a, 'rb') as fa, open(b, 'rb') as fb:
            return fa.read() == fb.read()
    except OSError:
        return False


def count_files(path):
    files, total = 0, 0
    for walk_root, dirs, filenames in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for f in filenames:
            full = os.path.join(walk_root, f)
            try:
                if os.path.islink(full):
                    files += 1
                elif os.path.isfile(full):
                    files += 1
                    total += os.path.getsize(full)
            except OSError:
                files += 1
    return files, total


def files_signature(path):
    sig = set()
    for walk_root, dirs, filenames in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for f in filenames:
            if f == META_FILE or f.startswith('.'):
                continue
            full = os.path.join(walk_root, f)
            try:
                size = (os.path.getsize(full)
                        if not os.path.islink(full) else -1)
            except OSError:
                size = -2
            sig.add((os.path.relpath(full, path), size))
    return sig


def are_identical(a, b):
    if not os.path.isdir(a) or not os.path.isdir(b):
        return False
    return files_signature(a) == files_signature(b)


def format_bytes(n):
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == 'B' else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _has_descendant_leaf(path, visited=None):
    if visited is None:
        visited = set()
    if path in visited:
        return False
    visited.add(path)
    try:
        entries = os.listdir(path)
    except OSError:
        return False
    for entry in entries:
        if entry.startswith('.') or entry in SKIP_DIRS:
            continue
        sub = os.path.join(path, entry)
        if not os.path.isdir(sub):
            continue
        has_index   = os.path.exists(os.path.join(sub, 'index.html'))
        has_program = os.path.exists(os.path.join(sub, 'program.json'))
        is_course   = has_digit_run(entry) and has_index
        if (has_program or is_course) and not _has_descendant_leaf(sub, visited):
            return True
        if _has_descendant_leaf(sub, visited):
            return True
    return False


# ===========================================================================
# Reference extraction
# ===========================================================================

def extract_refs(content, ext):
    refs = []
    if ext in ('.html', '.htm'):
        for tag, attr in ASSET_TAGS:
            pattern = rf'<{tag}\b[^>]*?\b{attr}\s*=\s*["\']([^"\']+)["\']'
            for m in re.finditer(pattern, content, re.IGNORECASE):
                refs.append(m.group(1))
        for m in re.finditer(
                r'url\(\s*["\']?([^"\')\s]+)["\']?\s*\)', content, re.IGNORECASE):
            refs.append(m.group(1))
        for m in re.finditer(
                r'@import\s+["\']([^"\']+)["\']', content, re.IGNORECASE):
            refs.append(m.group(1))
    elif ext == '.css':
        for m in re.finditer(
                r'url\(\s*["\']?([^"\')\s]+)["\']?\s*\)', content, re.IGNORECASE):
            refs.append(m.group(1))
        for m in re.finditer(
                r'@import\s+["\']([^"\']+)["\']', content, re.IGNORECASE):
            refs.append(m.group(1))
    elif ext == '.js':
        for m in re.finditer(
                r'''(?:from|import)\s*\(?\s*["\'](\.[^"\']*)["\']''', content):
            refs.append(m.group(1))

    for r in refs:
        if not r or r.startswith(SKIP_REF_PREFIXES):
            continue
        clean = r.split('?')[0].split('#')[0]
        if clean:
            yield clean


# ===========================================================================
# External asset discovery
# ===========================================================================

def discover_external_assets(course_path, root, debug=False):
    """Return (assets, above_root, regenerated).

      assets      : {rel-to-root: source-abs} — files to copy
      above_root  : [(fpath, ref, resolved_abs)] — warnings
      regenerated : [(rel-to-root, source-abs)] — skipped generated files
    """
    course_abs = os.path.abspath(course_path)
    root_abs   = os.path.abspath(root)
    assets     = {}
    above_root = []
    regenerated = []

    def scan(fpath, visited):
        if fpath in visited:
            return
        visited.add(fpath)
        ext = os.path.splitext(fpath)[1].lower()
        if ext not in ('.html', '.htm', '.css', '.js'):
            return
        content = read_text(fpath)
        if not content:
            return
        fdir = os.path.dirname(fpath)
        for ref in extract_refs(content, ext):
            resolved = os.path.normpath(os.path.join(fdir, ref))
            if not os.path.isfile(resolved):
                continue
            resolved_abs = os.path.abspath(resolved)

            # Skip refs internal to the course
            if (resolved_abs == course_abs or
                    resolved_abs.startswith(course_abs + os.sep)):
                continue

            # Refs that escape the site root
            if not (resolved_abs == root_abs or
                    resolved_abs.startswith(root_abs + os.sep)):
                above_root.append((fpath, ref, resolved_abs))
                if debug:
                    print(f"      ! {ref} from "
                          f"{os.path.relpath(fpath, course_path)} "
                          f"escapes root")
                continue

            rel_to_root = os.path.relpath(resolved_abs, root_abs)

            # Pipeline-generated: skip. Target's own version is authoritative.
            if is_generated_asset(rel_to_root):
                if not any(r == rel_to_root for r, _ in regenerated):
                    regenerated.append((rel_to_root, resolved_abs))
                if debug:
                    print(f"      ~ {rel_to_root} (regenerated — not copied)")
                continue

            if rel_to_root not in assets:
                assets[rel_to_root] = resolved_abs
                scan(resolved_abs, visited)

    visited = set()
    for walk_root, dirs, files in os.walk(course_path):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for fname in files:
            scan(os.path.join(walk_root, fname), visited)

    return assets, above_root, regenerated


# ===========================================================================
# External asset copy
# ===========================================================================

def copy_external_assets(assets, target_parent, force_external=False,
                         debug=False):
    copied, skipped, conflicts = [], [], []
    for rel_to_root, source_abs in sorted(assets.items()):
        target_abs = os.path.join(target_parent, rel_to_root)

        if os.path.exists(target_abs):
            if files_equal(source_abs, target_abs):
                skipped.append((rel_to_root, source_abs, target_abs))
                continue
            if not force_external:
                conflicts.append((rel_to_root, source_abs, target_abs))
                continue
            try:
                os.remove(target_abs)
            except OSError:
                shutil.rmtree(target_abs, ignore_errors=True)

        try:
            os.makedirs(os.path.dirname(target_abs) or '.', exist_ok=True)
            shutil.copy2(source_abs, target_abs)
            copied.append((rel_to_root, source_abs, target_abs))
            if debug:
                print(f"      + {rel_to_root} "
                      f"({format_bytes(os.path.getsize(target_abs))})")
        except OSError as e:
            conflicts.append((rel_to_root, source_abs, target_abs))
            print(f"    ! failed to copy {rel_to_root}: {e}")

    return {'copied': copied, 'skipped': skipped, 'conflicts': conflicts}


# ===========================================================================
# Meta file
# ===========================================================================

def write_meta(target_path, source_abs, source_depth, target_depth,
               external_assets, regenerated_assets):
    meta = {
        'source':            source_abs,
        'source_depth':      source_depth,
        'target_depth':      target_depth,
        'external_assets':   sorted(external_assets),
        'regenerated_assets': sorted(regenerated_assets),
    }
    try:
        with open(os.path.join(target_path, META_FILE), 'w',
                  encoding='utf-8') as f:
            json.dump(meta, f, indent=2)
    except OSError:
        pass


def read_meta(target_path):
    p = os.path.join(target_path, META_FILE)
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def newest_mtime(p):
    best = 0
    for walk_root, dirs, files in os.walk(p):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for f in files:
            if f == META_FILE or f.startswith('.'):
                continue
            try:
                mt = os.path.getmtime(os.path.join(walk_root, f))
                if mt > best:
                    best = mt
            except OSError:
                pass
    return best


def is_up_to_date(source, target):
    meta = read_meta(target)
    if not meta:
        return False
    if os.path.abspath(meta.get('source', '')) != os.path.abspath(source):
        return False
    return newest_mtime(target) >= newest_mtime(source)


# ===========================================================================
# Atomic course copy
# ===========================================================================

def atomic_copytree(source, target, debug=False):
    source_real = os.path.realpath(source)
    if not os.path.isdir(source_real):
        raise RuntimeError(f"source is not a directory: {source}")
    if os.path.realpath(target) == source_real:
        raise RuntimeError(f"source and target are the same: {source}")

    src_files, src_bytes = count_files(source_real)
    if src_files == 0:
        raise RuntimeError(f"source contains no files: {source}")
    if debug:
        print(f"      course: {src_files} files, {format_bytes(src_bytes)}")

    parent = os.path.dirname(target) or '.'
    os.makedirs(parent, exist_ok=True)
    temp_root = tempfile.mkdtemp(prefix='.to-copy-', dir=parent)
    staged = os.path.join(temp_root, 'staged')

    try:
        shutil.copytree(
            source_real, staged,
            copy_function=shutil.copy2,
            symlinks=True,
            ignore=COPY_IGNORE,
            ignore_dangling_symlinks=True,
        )
        dst_files, _ = count_files(staged)
        if dst_files != src_files:
            raise RuntimeError(
                f"file count mismatch: src={src_files} dst={dst_files}")

        if os.path.lexists(target):
            if os.path.islink(target) or os.path.isfile(target):
                os.remove(target)
            else:
                shutil.rmtree(target)
        os.rename(staged, target)
        return dst_files, src_bytes

    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


# ===========================================================================
# Reference checker
# ===========================================================================

def check_all_refs_resolve(start_path, root):
    """Return (broken, regenerated_refs).

    `broken`         — refs that don't resolve AND aren't generated assets
    `regenerated`    — refs to generated files that don't exist YET
                       (expected until make-landing-pages.py runs)
    """
    broken, regenerated = [], []

    for walk_root, dirs, files in os.walk(start_path):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for fname in files:
            ext = os.path.splitext(fname)[1].lower()
            if ext not in ('.html', '.htm', '.css'):
                continue
            fpath = os.path.join(walk_root, fname)
            content = read_text(fpath)
            if not content:
                continue
            fdir = os.path.dirname(fpath)

            for ref in extract_refs(content, ext):
                resolved = os.path.normpath(os.path.join(fdir, ref))
                if os.path.exists(resolved):
                    continue
                if is_generated_asset(ref):
                    regenerated.append({
                        'file':     os.path.relpath(fpath, root),
                        'ref':      ref,
                        'resolved': os.path.relpath(resolved, root),
                    })
                else:
                    broken.append({
                        'file':     os.path.relpath(fpath, root),
                        'ref':      ref,
                        'resolved': os.path.relpath(resolved, root),
                    })
    return broken, regenerated


# ===========================================================================
# Discovery
# ===========================================================================

def scan_sources(root):
    sources = {}
    try:
        entries = sorted(os.listdir(root))
    except OSError:
        return sources
    for entry in entries:
        if entry.startswith('.') or entry in SKIP_DIRS:
            continue
        path = os.path.join(root, entry)
        if not os.path.isdir(path):
            continue
        if not has_digit_run(entry):
            continue
        if not os.path.exists(os.path.join(path, 'index.html')):
            continue
        if _has_descendant_leaf(path):
            continue
        sources[entry] = path
    return sources


def scan_targets(root, source_paths):
    targets = {}
    source_abs = {os.path.abspath(p) for p in source_paths}

    def walk(path, root_level):
        try:
            entries = sorted(os.listdir(path))
        except OSError:
            return
        for entry in entries:
            if entry.startswith('.') or entry in SKIP_DIRS:
                continue
            sub = os.path.join(path, entry)
            if not os.path.isdir(sub):
                continue
            if root_level and os.path.abspath(sub) in source_abs:
                continue
            is_course_name = has_digit_run(entry)
            has_index      = os.path.exists(os.path.join(sub, 'index.html'))
            has_program    = os.path.exists(os.path.join(sub, 'program.json'))
            if is_course_name and has_index and not _has_descendant_leaf(sub):
                targets.setdefault(entry, []).append(sub)
            elif has_program and not _has_descendant_leaf(sub):
                pass
            else:
                walk(sub, root_level=False)

    walk(root, root_level=True)
    return targets


# ===========================================================================
# Plan
# ===========================================================================

def plan_copies(root, sources, targets):
    plan = []
    for name in sorted(sources):
        source_path = sources[name]
        if name not in targets:
            plan.append({
                'source': source_path, 'source_name': name,
                'target': None, 'target_name': None,
                'target_state': None,
                'status': 'orphan_source',
                'reason': 'no matching target in tree',
            })
            continue
        for target_path in targets[name]:
            if is_up_to_date(source_path, target_path):
                status, reason, state = ('skip_up_to_date',
                                         'unchanged', 'real')
            elif are_identical(source_path, target_path):
                status, reason, state = ('skip_identical',
                                         'byte-identical', 'real')
            elif is_placeholder(target_path):
                status, reason, state = ('copy',
                                         'replaces placeholder', 'placeholder')
            else:
                status, reason, state = ('conflict',
                                         'target has real content', 'real')
            plan.append({
                'source': source_path, 'source_name': name,
                'target': target_path,
                'target_name': os.path.basename(target_path),
                'target_state': state,
                'status': status,
                'reason': reason,
            })
    return plan


# ===========================================================================
# Execution
# ===========================================================================

def backup_target(target_abs, backup_root, target_rel):
    dest = os.path.join(backup_root, target_rel)
    if os.path.exists(dest):
        import time
        dest = f"{dest}.{int(time.time())}"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.isdir(target_abs):
        shutil.copytree(target_abs, dest, symlinks=True,
                        ignore_dangling_symlinks=True)
    else:
        shutil.copy2(target_abs, dest)
    return dest


def depth_from_root(path, root):
    rel = os.path.relpath(path, root)
    return 0 if rel == '.' else len(rel.split(os.sep))


def execute_copies(plan, root, force=False, force_external=False,
                   backup_root=None, debug=False):
    copied = []
    skipped = []
    errors = []

    for item in plan:
        status = item['status']
        if status in ('skip_identical', 'skip_up_to_date', 'orphan_source'):
            skipped.append((item, item['reason']))
            continue
        if status == 'conflict' and not force:
            skipped.append((item, 'conflict (use --force)'))
            continue

        source = item['source']
        target = item['target']
        target_parent = os.path.dirname(target)

        if (target.startswith(source + os.sep) or
                source.startswith(target + os.sep)):
            errors.append((item, 'source/target nest'))
            continue

        try:
            if debug:
                print(f"    Copy: {item['source_name']} → "
                      f"{os.path.relpath(target, root)}")

            # 1. Discover external assets (recursive)
            assets, above_root, regenerated = discover_external_assets(
                source, root, debug=debug)

            # 2. Pre-flight conflict check (before any write)
            conflicts = []
            for rel_to_root, src_abs in assets.items():
                dst_abs = os.path.join(target_parent, rel_to_root)
                if os.path.exists(dst_abs) and not files_equal(src_abs, dst_abs):
                    if not force_external:
                        conflicts.append((rel_to_root, src_abs, dst_abs))

            if conflicts:
                for rel, _src, _dst in conflicts:
                    errors.append((item,
                        f"external asset conflict: {rel} "
                        f"(pass --force-external)"))
                continue

            # 3. Backup
            if backup_root and os.path.lexists(target):
                backup_target(target, backup_root,
                              os.path.relpath(target, root))

            # 4. Atomic copy of course
            files, bytes_ = atomic_copytree(source, target, debug=debug)

            # 5. Copy external assets (excluding generated ones)
            ext = copy_external_assets(
                assets, target_parent,
                force_external=force_external, debug=debug)

            # 6. Meta
            write_meta(
                target,
                os.path.abspath(source),
                depth_from_root(source, root),
                depth_from_root(target, root),
                assets.keys(),
                [rel for rel, _ in regenerated])

            copied.append({
                'item':        item,
                'files':       files,
                'bytes':       bytes_,
                'external':    ext['copied'],
                'shared':      ext['skipped'],
                'regenerated': regenerated,
                'above_root':  above_root,
            })

        except (OSError, shutil.Error, RuntimeError) as e:
            errors.append((item, f'{type(e).__name__}: {e}'))

    return copied, skipped, errors


def verify_copies(copied):
    ok, failed = [], []
    for entry in copied:
        item = entry['item']
        src_sig = files_signature(item['source'])
        dst_sig = {s for s in files_signature(item['target'])
                   if not s[0].endswith(META_FILE)}
        if src_sig == dst_sig:
            ok.append(item)
        else:
            missing = src_sig - dst_sig
            extra   = dst_sig - src_sig
            failed.append((item,
                           f'missing={len(missing)} extra={len(extra)}'))
    return ok, failed


def clean_sources(copied, root):
    removed = []
    for entry in copied:
        source = entry['item']['source']
        try:
            shutil.rmtree(source)
            removed.append(source)
        except OSError:
            pass
    return removed


# ===========================================================================
# Reporting
# ===========================================================================

def print_plan(plan, root):
    groups = {}
    for item in plan:
        groups.setdefault(item['status'], []).append(item)

    if groups.get('copy'):
        print("── Copies pending ───────────────────────────────────────────")
        for item in groups['copy']:
            print(f"  COPY  {item['source_name']:<20} → "
                  f"{os.path.relpath(item['target'], root)}")
        print()

    if groups.get('skip_up_to_date'):
        print("── Up to date ───────────────────────────────────────────────")
        for item in groups['skip_up_to_date']:
            print(f"  OK    {item['source_name']:<20} → "
                  f"{os.path.relpath(item['target'], root)}")
        print()

    if groups.get('skip_identical'):
        print("── Already identical ────────────────────────────────────────")
        for item in groups['skip_identical']:
            print(f"  OK    {item['source_name']:<20} → "
                  f"{os.path.relpath(item['target'], root)}")
        print()

    if groups.get('conflict'):
        print("── Conflicts (use --force to overwrite) ─────────────────────")
        for item in groups['conflict']:
            print(f"  X     {item['source_name']:<20} → "
                  f"{os.path.relpath(item['target'], root)}")
        print()

    if groups.get('orphan_source'):
        print("── Orphan sources ───────────────────────────────────────────")
        for item in groups['orphan_source']:
            print(f"  ?     {item['source_name']:<20} (no matching target)")
        print()


def print_summary(plan):
    counts = {}
    for item in plan:
        counts[item['status']] = counts.get(item['status'], 0) + 1
    print("── Summary ──────────────────────────────────────────────────")
    print(f"  Copies pending:     {counts.get('copy', 0)}")
    print(f"  Up to date:         {counts.get('skip_up_to_date', 0)}")
    print(f"  Already identical:  {counts.get('skip_identical', 0)}")
    print(f"  Conflicts:          {counts.get('conflict', 0)}")
    print(f"  Orphan sources:     {counts.get('orphan_source', 0)}")
    print(f"  Total:              {len(plan)}")
    return counts


def report_json(plan, root, path):
    out = [{
        'source':       i['source_name'],
        'target':       (os.path.relpath(i['target'], root)
                         if i['target'] else None),
        'status':       i['status'],
        'reason':       i['reason'],
        'target_state': i['target_state'],
    } for i in plan]
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Wrote plan to {path}")


# ===========================================================================
# Main
# ===========================================================================

def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-r', '--root', default='.')
    ap.add_argument('-y', '--execute', action='store_true')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--force-external', action='store_true')
    ap.add_argument('--backup', metavar='DIR')
    ap.add_argument('--verify', action='store_true')
    ap.add_argument('--check-refs', action='store_true')
    ap.add_argument('--clean-source', action='store_true')
    ap.add_argument('--debug', action='store_true')
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--report', metavar='PATH')
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"Error: {args.root} is not a directory", file=sys.stderr)
        sys.exit(1)

    if args.clean_source and not args.verify:
        print("Note: --clean-source implies --verify.", file=sys.stderr)
        args.verify = True

    print(f"Scanning {root} …")
    sources = scan_sources(root)
    if not sources:
        print("No source courses found at depth-1.")
        return

    source_paths = list(sources.values())
    targets = scan_targets(root, source_paths)
    print(f"  {len(sources)} source course(s) at depth-1")
    print(f"  {sum(len(v) for v in targets.values())} course folder(s) "
          f"in tree")
    print()

    plan = plan_copies(root, sources, targets)
    if not plan:
        print("Nothing to do.")
        return

    print_plan(plan, root)
    counts = print_summary(plan)

    if args.report:
        report_json(plan, root, args.report)

    if args.strict and counts.get('copy', 0) > 0:
        sys.exit(1)

    if not args.execute:
        if counts.get('copy', 0) > 0:
            print()
            print(f"Would copy {counts['copy']} source(s).")
            print("Re-run with --execute (-y) to apply.")
        else:
            print()
            print("Nothing to copy.")
        return

    if counts.get('copy', 0) == 0 and not args.force:
        print()
        print("Nothing to copy.")
        return

    print()
    print("── Executing copies ─────────────────────────────────────────")
    copied, skipped, errors = execute_copies(
        plan, root,
        force=args.force,
        force_external=args.force_external,
        backup_root=args.backup,
        debug=args.debug)

    total_ext_copied = 0
    total_ext_shared = 0
    total_regenerated = 0
    total_above_root = 0

    for entry in copied:
        item = entry['item']
        total_ext_copied += len(entry['external'])
        total_ext_shared += len(entry['shared'])
        total_regenerated += len(entry['regenerated'])
        total_above_root += len(entry['above_root'])

        print(f"  COPIED  {item['source_name']:<20} → "
              f"{os.path.relpath(item['target'], root)}")
        print(f"          ({entry['files']} files, "
              f"{format_bytes(entry['bytes'])})")
        for rel, _src, _dst in entry['external']:
            print(f"          + asset: {rel}")
        for rel, _src, _dst in entry['shared']:
            print(f"          = asset: {rel} (shared)")
        if entry['regenerated']:
            print(f"          ~ regenerated: {len(entry['regenerated'])} "
                  f"file(s) skipped "
                  f"(make-landing-pages.py will regenerate)")

    for item, reason in skipped:
        print(f"  SKIPPED {item['source_name']:<20} ({reason})")
    for item, reason in errors:
        print(f"  ERROR   {item['source_name']:<20}")
        print(f"          {reason}")

    print()
    print(f"  {len(copied)} course(s) copied"
          + (f", {len(skipped)} skipped" if skipped else "")
          + (f", {len(errors)} error(s)" if errors else ""))
    if total_ext_copied or total_ext_shared:
        print(f"  External assets: {total_ext_copied} copied, "
              f"{total_ext_shared} shared")
    if total_regenerated:
        print(f"  Generated assets: {total_regenerated} reference(s) "
              f"left for make-landing-pages.py")
    if total_above_root:
        print(f"  {total_above_root} ref(s) escape root (skipped — "
              f"see --debug)")

    if args.verify and copied:
        print()
        print("── Verifying copies ─────────────────────────────────────────")
        ok, failed = verify_copies(copied)
        for item in ok:
            print(f"  OK      {os.path.relpath(item['target'], root)}")
        for item, reason in failed:
            print(f"  FAILED  {os.path.relpath(item['target'], root)} "
                  f"({reason})")
        print()
        print(f"  {len(ok)} verified, {len(failed)} failed")

        if args.clean_source and ok:
            ok_targets = {item['target'] for item in ok}
            to_clean = [e for e in copied if e['item']['target'] in ok_targets]
            print()
            print("── Cleaning sources ─────────────────────────────────────────")
            removed = clean_sources(to_clean, root)
            for source in removed:
                print(f"  REMOVED {os.path.relpath(source, root)}/")
            print(f"  {len(removed)} source folder(s) removed")

    if args.check_refs and copied:
        print()
        print("── Checking refs resolve ────────────────────────────────────")
        total_broken = 0
        total_reg = 0
        for entry in copied:
            broken, reg = check_all_refs_resolve(
                entry['item']['target'], root)
            total_broken += len(broken)
            total_reg    += len(reg)
            if broken:
                print(f"  {os.path.relpath(entry['item']['target'], root)}:")
                for b in broken[:8]:
                    print(f"    ! {b['file']}: {b['ref']} → "
                          f"{b['resolved']} (not found)")
                if len(broken) > 8:
                    print(f"    … and {len(broken) - 8} more")
        if total_broken == 0:
            print(f"  All refs resolve in all copied courses"
                  f" ({total_reg} generated ref(s) will be satisfied "
                  f"by make-landing-pages.py)")
        else:
            print(f"\n  {total_broken} broken reference(s) — these "
                  f"indicate bugs in the source course itself.")
            print(f"  {total_reg} generated ref(s) will be satisfied "
                  f"by make-landing-pages.py.")

    print()
    print("Next: python make-landing-pages.py")


if __name__ == '__main__':
    main()