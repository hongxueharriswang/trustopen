#!/usr/bin/env python3
"""
TrustOpen — arbitrary-depth landing page generator.

Discovers every course folder anywhere in the tree. A "course" is a
folder whose name contains 3+ consecutive digits, that contains
index.html, and that has no nested course folders (i.e., a leaf).

Container folders (any folder with descendant courses) each get their
own index.html landing page. Works at any depth.

The script does NOT read taxonomy.json — it is purely filesystem-driven.
Folders created by build_tree.py from taxonomy.json work exactly the same
as folders added manually. When a container lacks discipline.json, it
inherits its parent container's colour and generates a stable name from
the folder slug. When a course has no metadata meta tags, it falls back
to title/heading extraction and filename-derived defaults.

Generated per container node:
  · <node>/index.html                          — landing page
  · <node>/<slug>.css                          — design system (if absent)
  · <node>/_trustopen-chrome.css               — chrome for course pages

Rewritten per course leaf:
  · <course>/index.html                        — chrome bar + search injected

Usage:
    python make-landing-pages.py
"""

import html
import json
import os
import re
from html import unescape

# ===========================================================================
# Constants
# ===========================================================================

DIGIT_RUN_RX = re.compile(r'\d{3,}')
CODE_RX      = re.compile(r'^[A-Za-z]+\s*\d{3,}[A-Za-z0-9]*$')

SKIP_DIRS = frozenset({
    '.git', '.github', 'node_modules', '__pycache__',
    '.venv', 'venv', 'env', 'dist', 'build', '_build',
    'assets', 'img', 'images', 'css', 'js', 'static', 'templates',
})

KIND_LABELS = {
    'tutorial': {'badge': 'Open Tutorials', 'tag_class': 'teal',
                 'link_label': 'View Tutorials'},
    'course':   {'badge': 'Open Course',    'tag_class': 'green',
                 'link_label': 'View Course'},
}

SITE_TITLE       = 'Open Courses & Tutorials | TrustOpen'
SITE_DESCRIPTION = ('Browse free, open courses and tutorials from TrustOpen '
                    'across multiple disciplines — no enrollment required.')
SITE_BRAND       = 'TrustOpen'
SITE_TAGLINE     = 'Open Learning'

TOP_HERO_EYEBROW = 'TrustOpen · Multi-Discipline Platform'
TOP_HERO_LIGHT   = 'Learn anything, freely.'
TOP_HERO_TITLE   = 'One platform. Many disciplines.'
TOP_HERO_LEDE    = ('Explore free, open courses and tutorials across multiple '
                    'disciplines. All materials are publicly available — '
                    'no enrollment required.')
TOP_HERO_BROWSE  = 'Browse Disciplines'

SECTION_FEAT_KICKER = 'A taste of what\'s inside'
SECTION_FEAT_TITLE  = 'Featured Courses'
SECTION_FEAT_LEDE   = 'A representative sample from across the catalogue.'

FOOTER_BLURB = ('Free, open courses and tutorials from TrustOpen across '
                'multiple disciplines. All content is freely available to '
                'support learners worldwide.')

KNOWN_CONTAINERS = ('wrap', 'wrap-narrow', 'wrap-wide', 'container',
                    'page-wrap', 'page-main', 'content-wrap')

INJECT_MARKERS = [
    ('<!-- TO:CHROMECSS:START -->', '<!-- TO:CHROMECSS:END -->'),
    ('<!-- TO:CHROME:START -->',    '<!-- TO:CHROME:END -->'),
    ('<!-- TO:SEARCHJS:START -->',  '<!-- TO:SEARCHJS:END -->'),
    # Legacy markers from earlier script versions
    ('<!-- TO:SEARCHBOX:START -->',  '<!-- TO:SEARCHBOX:END -->'),
    ('<!-- TO:BREADCRUMB:START -->', '<!-- TO:BREADCRUMB:END -->'),
    ('<!-- TO:DISCSTYLE:START -->',  '<!-- TO:DISCSTYLE:END -->'),
    ('<!-- TO:STYLES:START -->',     '<!-- TO:STYLES:END -->'),
    ('<!-- TO:NAVCOMBO:START -->',   '<!-- TO:NAVCOMBO:END -->'),
]

search_json_placeholder = '__SEARCH_INDEX_PLACEHOLDER__'


# ===========================================================================
# Logo
# ===========================================================================

LOGO_SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-labelledby="to-title">
  <title id="to-title">TrustOpen</title>
  <defs>
    <linearGradient id="to-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1f4e8c"/><stop offset="100%" stop-color="#0f7b6c"/>
    </linearGradient>
    <linearGradient id="to-body" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#e6eef7"/>
    </linearGradient>
    <radialGradient id="to-shine" cx="30%" cy="0%" r="80%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
    <filter id="to-shadow" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="1.5" stdDeviation="1.5" flood-color="#0d2745" flood-opacity="0.3"/>
    </filter>
  </defs>
  <rect width="64" height="64" rx="14" fill="url(#to-bg)"/>
  <rect width="64" height="64" rx="14" fill="url(#to-shine)"/>
  <path d="M24 30 V20 a8 8 0 0 1 16 0" stroke="#ffffff" stroke-width="5"
        stroke-linecap="round" fill="none"/>
  <rect x="16" y="30" width="32" height="22" rx="4.5"
        fill="url(#to-body)" filter="url(#to-shadow)"/>
  <circle cx="32" cy="39" r="3" fill="#1f4e8c"/>
  <rect x="30.6" y="41" width="2.8" height="5.5" rx="1.4" fill="#1f4e8c"/>
</svg>
'''


def write_logo(root='.'):
    with open(os.path.join(root, 'logo.svg'), 'w', encoding='utf-8') as f:
        f.write(LOGO_SVG)


# ===========================================================================
# Colour utilities
# ===========================================================================

def hex_to_rgb(h):
    h = h.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return '#{:02x}{:02x}{:02x}'.format(
        max(0, min(255, int(rgb[0]))),
        max(0, min(255, int(rgb[1]))),
        max(0, min(255, int(rgb[2]))))


def darken(c, factor=0.65):
    r, g, b = hex_to_rgb(c)
    return rgb_to_hex((r * factor, g * factor, b * factor))


def lighten(c, factor=0.35):
    r, g, b = hex_to_rgb(c)
    return rgb_to_hex((r + (255 - r) * factor,
                       g + (255 - g) * factor,
                       b + (255 - b) * factor))


def hex_luminance(c):
    try:
        r, g, b = hex_to_rgb(c)
    except (ValueError, AttributeError):
        return 0.5
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


def is_dark_color(c):
    return hex_luminance(c) < 0.45


def extract_theme_colors(css):
    colors = {}
    for m in re.finditer(r':root\s*\{([^}]+)\}', css or ''):
        for v in re.finditer(r'--([\w-]+)\s*:\s*([^;]+);', m.group(1)):
            colors[v.group(1).strip()] = v.group(2).strip()
    return colors


def detect_theme_from_css(css):
    colors = extract_theme_colors(css or '')
    for name in ('bg-0', 'bg-1', 'bg-2', 'bg', 'bg-alt', 'surface', 'card'):
        v = colors.get(name, '')
        if v.startswith('#'):
            return ('dark' if is_dark_color(v) else 'light', colors)
    for name in ('text', 'ink', 'fg'):
        v = colors.get(name, '')
        if v.startswith('#'):
            return ('dark' if not is_dark_color(v) else 'light', colors)
    return ('light', colors)


# ===========================================================================
# Discipline identity
# ===========================================================================

DISCIPLINE_ICONS = {
    'computing': 'fas fa-microchip', 'computer-science': 'fas fa-microchip',
    'cs': 'fas fa-microchip', 'it': 'fas fa-server',
    'information-technology': 'fas fa-server',
    'mathematics': 'fas fa-square-root-variable',
    'maths': 'fas fa-square-root-variable', 'math': 'fas fa-square-root-variable',
    'physics': 'fas fa-atom', 'chemistry': 'fas fa-flask',
    'biology': 'fas fa-dna', 'medicine': 'fas fa-stethoscope',
    'engineering': 'fas fa-gears', 'business': 'fas fa-chart-line',
    'economics': 'fas fa-coins', 'finance': 'fas fa-coins',
    'law': 'fas fa-scale-balanced', 'psychology': 'fas fa-brain',
    'sociology': 'fas fa-users', 'history': 'fas fa-landmark',
    'philosophy': 'fas fa-comments', 'literature': 'fas fa-book',
    'languages': 'fas fa-language', 'linguistics': 'fas fa-language',
    'art': 'fas fa-palette', 'music': 'fas fa-music',
    'design': 'fas fa-pen-nib', 'architecture': 'fas fa-building',
    'geography': 'fas fa-globe',
    'environmental-science': 'fas fa-leaf', 'astronomy': 'fas fa-star',
    'statistics': 'fas fa-chart-bar', 'data-science': 'fas fa-database',
    'ai': 'fas fa-robot', 'artificial-intelligence': 'fas fa-robot',
    'machine-learning': 'fas fa-brain', 'cybersecurity': 'fas fa-shield-halved',
    'security': 'fas fa-shield-halved', 'networking': 'fas fa-network-wired',
    'science': 'fas fa-flask', 'humanities': 'fas fa-book-open',
    'social-sciences': 'fas fa-users', 'arts': 'fas fa-palette',
    'engineering-and-technology': 'fas fa-gears',
    'health-sciences': 'fas fa-heart-pulse',
    'general_study': 'fas fa-book-open', 'general-study': 'fas fa-book-open',
}

DISCIPLINE_COLORS = {
    'computing': '#1f4e8c', 'computer-science': '#1f4e8c',
    'mathematics': '#9a6b12', 'maths': '#9a6b12', 'math': '#9a6b12',
    'physics': '#6d597a', 'chemistry': '#0f7b6c',
    'biology': '#256d3d', 'medicine': '#9b2c1c',
    'law': '#4a6fa5', 'business': '#e76f51',
    'economics': '#c8553d', 'history': '#8b5a2b',
    'philosophy': '#5a6b7c', 'psychology': '#a4508b',
    'art': '#d7263d', 'music': '#7b2d8e',
    'engineering': '#2a6f97',
    'science': '#0f7b6c', 'humanities': '#8b5a2b',
    'social-sciences': '#a4508b', 'arts': '#d7263d',
    'engineering-and-technology': '#2a6f97',
    'health-sciences': '#9b2c1c',
    'general_study': '#2a6f97', 'general-study': '#2a6f97',
}

FALLBACK_ICONS = ['fas fa-graduation-cap', 'fas fa-book', 'fas fa-laptop-code',
                  'fas fa-chalkboard-teacher', 'fas fa-university',
                  'fas fa-code', 'fas fa-microchip', 'fas fa-database']
FALLBACK_COLORS = ['#2a6f97', '#e76f51', '#2a9d8f', '#0077b6',
                   '#e9c46a', '#6d597a', '#4a6fa5', '#c8553d']


def stable_hash(t):
    h = 0
    for ch in t:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return h


def _norm_key(slug):
    return slug.lower().replace('_', '-')


def discipline_icon(slug):
    """Icon for a container. Curated map, else stable hash fallback."""
    return DISCIPLINE_ICONS.get(_norm_key(slug),
        FALLBACK_ICONS[stable_hash(slug) % len(FALLBACK_ICONS)])


def discipline_color(slug, fallback=None):
    """Colour for a container. Precedence:
         1. Curated map (DISCIPLINE_COLORS)
         2. `fallback` argument (typically parent container's colour)
         3. Stable hash-derived colour
    Enables unknown sub-disciplines to inherit their parent's colour."""
    if _norm_key(slug) in DISCIPLINE_COLORS:
        return DISCIPLINE_COLORS[_norm_key(slug)]
    if fallback:
        return fallback
    return FALLBACK_COLORS[stable_hash(slug) % len(FALLBACK_COLORS)]


def display_name(slug):
    return ' '.join(p.capitalize() for p in re.split(r'[-_]', slug))


def load_node_meta(path):
    for name in ('discipline.json', '_discipline.json'):
        f = os.path.join(path, name)
        if os.path.exists(f):
            try:
                with open(f, encoding='utf-8') as fh:
                    return json.load(fh)
            except (OSError, json.JSONDecodeError):
                pass
    return {}


# ===========================================================================
# CSS generators
# ===========================================================================

def build_node_css(node):
    c = node['color']
    dark, mid, light = darken(c, 0.65), darken(c, 0.40), lighten(c, 0.25)
    soft, line = lighten(c, 0.92), lighten(c, 0.75)
    return f'''/* TrustOpen node theme: {node["name"]}
   Auto-generated by make-landing-pages.py — edit freely.
   Delete this file and re-run the script to regenerate. */

:root {{
  --disc-color:   {c};
  --accent:       {c};
  --accent-dk:    {dark};
  --accent-lt:    {light};
  --accent-soft:  {soft};
  --accent-line:  {line};
}}

.hero {{
  background:
    radial-gradient(1100px 460px at 12% -10%, {light} 0%, transparent 62%),
    radial-gradient(900px 420px at 92% 8%,   {dark}  0%, transparent 58%),
    linear-gradient(150deg, {dark} 0%, {mid} 48%, {c} 100%);
}}
'''


def find_nearest_design_css(node):
    candidates = [node] + list(reversed(node['ancestors']))
    for n in candidates:
        if not n['slug']:
            continue
        p = os.path.join(n['path'], f"{n['slug']}.css")
        if os.path.exists(p):
            return (p, n)
    return (None, None)


def _read_file(path):
    if not path or not os.path.exists(path):
        return ''
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except OSError:
        return ''


def generate_chrome_css(node):
    css_path, _ = find_nearest_design_css(node)
    theme, c = detect_theme_from_css(_read_file(css_path))

    def pick(*names, default=''):
        for n in names:
            if n in c:
                return c[n]
        return default

    if theme == 'dark':
        bg     = pick('surface', 'bg-2', 'bg-1', default='#141a2b')
        fg     = pick('text', 'fg', default='#e6ecf5')
        bdr    = pick('border', default='rgba(148,163,184,0.12)')
        inp_bg = pick('bg-0', 'bg-1', 'bg', default='#070a14')
        muted  = pick('text-muted', 'muted', 'text-dim', default='#94a3b8')
        muted_l = pick('text-dim', default='rgba(148,163,184,0.65)')
        accent = pick('cyan', 'accent', 'accent-lt', default=node['color'])
        accent_s = pick('accent-soft', default='rgba(34,211,238,0.10)')
        drop_bg = pick('surface-2', 'surface', default='#1a2138')
        shadow  = '0 12px 32px -8px rgba(0,0,0,0.6)'
    else:
        bg     = pick('bg-alt', 'card', default='#ffffff')
        fg     = pick('ink', 'text', default='#16191f')
        bdr    = pick('line', 'border', default='#dfe3e9')
        inp_bg = pick('bg', 'bg-0', default='#f4f6f9')
        muted  = pick('muted', 'text-muted', default='#5b6472')
        muted_l = pick('muted-light', default='#7d8796')
        accent = pick('accent', 'cyan', default=node['color'])
        accent_s = pick('accent-soft', default='#eaf1fa')
        drop_bg = pick('card', 'bg-alt', default='#ffffff')
        shadow  = '0 12px 32px -8px rgba(16,24,40,0.22)'

    return f'''/* TrustOpen chrome for {node["name"]} (theme: {theme}) */

.to-chrome {{
    background: {bg}; color: {fg};
    border-bottom: 1px solid {bdr};
    padding: .65rem 0;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    font-size: 14px; line-height: 1.5; position: relative; z-index: 50;
}}
.to-chrome-inner {{
    display: flex; align-items: center; justify-content: space-between;
    gap: 1.5rem; flex-wrap: wrap;
}}
.to-breadcrumb {{
    flex: 1 1 auto; min-width: 0;
    font-size: .84rem; color: {muted}; margin: 0; padding: 0;
}}
.to-breadcrumb ol {{
    list-style: none; margin: 0; padding: 0;
    display: flex; flex-wrap: wrap; gap: .35rem; align-items: center;
}}
.to-breadcrumb li {{
    display: inline-flex; align-items: center;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    max-width: 30rem;
}}
.to-breadcrumb li + li::before {{
    content: "/"; color: {muted_l}; margin-right: .35rem;
}}
.to-breadcrumb a {{ color: {muted}; text-decoration: none; }}
.to-breadcrumb a:hover {{
    color: {accent}; text-decoration: underline; text-underline-offset: 3px;
}}
.to-breadcrumb strong {{ color: {fg}; }}
.to-chrome-search {{
    flex: 0 1 18rem; min-width: 0; display: flex; align-items: center;
}}
.to-search {{
    position: relative; display: flex; align-items: center;
    gap: .45rem; padding: .35rem .85rem;
    background: {inp_bg}; border: 1px solid {bdr};
    border-radius: 999px; width: 100%;
    transition: border-color .15s ease, box-shadow .15s ease;
}}
.to-search:focus-within {{
    border-color: {accent}; box-shadow: 0 0 0 3px {accent_s};
}}
.to-search-icon {{
    color: {muted}; flex: none; display: block; width: 16px; height: 16px;
}}
.to-search-input {{
    flex: 1; min-width: 0; border: 0; background: transparent;
    padding: .15rem 0; font: inherit; font-size: .86rem;
    color: {fg}; outline: none;
}}
.to-search-input::placeholder {{ color: {muted_l}; }}
.to-search-results {{
    position: absolute; top: calc(100% + .5rem); right: 0;
    width: max(20rem, 100%); max-height: 24rem; overflow-y: auto;
    background: {drop_bg}; border: 1px solid {bdr};
    border-radius: 10px; box-shadow: {shadow}; padding: .35rem;
    z-index: 200; color: {fg};
}}
.to-search-results[hidden] {{ display: none; }}
.to-search-results a {{
    display: block; padding: .55rem .75rem; border-radius: 6px;
    text-decoration: none; color: inherit; transition: background .12s ease;
}}
.to-search-results a:hover {{ background: {accent_s}; text-decoration: none; }}
.to-sr-code {{
    font-size: .72rem; font-weight: 700; letter-spacing: .06em;
    text-transform: uppercase; color: {muted}; margin-bottom: .15rem;
}}
.to-sr-dot {{
    display: inline-block; width: 7px; height: 7px;
    border-radius: 50%; margin-right: 6px; vertical-align: middle; opacity: .85;
}}
.to-sr-title {{
    font-size: .9rem; font-weight: 600; color: {fg}; line-height: 1.3;
}}
.to-sr-disc {{
    font-size: .76rem; color: {muted_l}; margin-top: .1rem;
}}
.to-search-empty {{
    padding: .75rem; font-size: .85rem; color: {muted}; text-align: center;
}}
@media (max-width: 48rem) {{
    .to-chrome-inner  {{ flex-direction: column; align-items: stretch; }}
    .to-chrome-search {{ flex-basis: 100%; }}
    .to-breadcrumb li {{ max-width: 16rem; }}
}}
@media (max-width: 34rem) {{
    .to-breadcrumb    {{ font-size: .78rem; }}
    .to-breadcrumb li {{ max-width: 12rem; }}
}}
'''


# ===========================================================================
# Tree discovery — filesystem-driven, handles any depth / any orphan
# ===========================================================================

def _has_descendant_course(path):
    try:
        entries = os.listdir(path)
    except OSError:
        return False
    for entry in entries:
        if entry.startswith('.') or entry in SKIP_DIRS:
            continue
        subpath = os.path.join(path, entry)
        if not os.path.isdir(subpath):
            continue
        if has_digit_run(entry) and os.path.exists(os.path.join(subpath, 'index.html')):
            if not _has_descendant_course(subpath):
                return True
        else:
            if _has_descendant_course(subpath):
                return True
    return False


def has_digit_run(name):
    return DIGIT_RUN_RX.search(name) is not None


def _classify(path, name):
    has_index = os.path.exists(os.path.join(path, 'index.html'))
    has_desc = _has_descendant_course(path)
    if has_digit_run(name) and has_index and not has_desc:
        return 'course'
    if has_desc:
        return 'container'
    return None


def _make_container(slug, path, parent):
    """Build a container node. `discipline.json` is optional — when absent,
    falls back to derived name, icon, and parent's colour."""
    meta = load_node_meta(path)
    ancestors = parent['ancestors'] + [parent]
    return {
        'slug': slug, 'path': path, 'parent': parent,
        'ancestors': ancestors, 'depth': len(ancestors),
        'name': meta.get('name') or display_name(slug),
        'icon': meta.get('icon') or discipline_icon(slug),
        # Colour: explicit → curated map → parent's colour → hash fallback
        'color': (meta.get('color')
                  or discipline_color(slug, fallback=parent['color'])),
        'description': meta.get('description') or '',
        'tagline': meta.get('tagline') or '',
        'children': [], 'courses': [],
    }


def _walk(node, all_nodes, all_courses):
    try:
        entries = sorted(os.listdir(node['path']))
    except OSError:
        return
    for entry in entries:
        if entry.startswith('.') or entry in SKIP_DIRS:
            continue
        subpath = os.path.join(node['path'], entry)
        if not os.path.isdir(subpath):
            continue
        kind = _classify(subpath, entry)
        if kind == 'course':
            snap = build_course_snapshot(entry, node)
            node['courses'].append(snap)
            all_courses.append(snap)
        elif kind == 'container':
            child = _make_container(entry, subpath, node)
            _walk(child, all_nodes, all_courses)
            if child['children'] or child['courses']:
                node['children'].append(child)
                all_nodes.append(child)


def discover_tree(root):
    root_node = {
        'slug': '', 'path': root, 'parent': None,
        'ancestors': [], 'depth': 0,
        'name': 'Catalogue',
        'icon': 'fas fa-graduation-cap',
        'color': '#1f4e8c',
        'description': '', 'tagline': '',
        'children': [], 'courses': [],
    }
    all_nodes = [root_node]
    all_courses = []
    _walk(root_node, all_nodes, all_courses)
    return root_node, all_nodes, all_courses


# ===========================================================================
# Metadata extraction
# ===========================================================================

def read_course_page(path):
    try:
        with open(os.path.join(path, 'index.html'), encoding='utf-8') as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ''


def meta_content(page, name):
    esc = re.escape(name)
    for pat in [
        rf'<meta\s+name=["\']{esc}["\']\s+content=["\'](.*?)["\']',
        rf'<meta\s+content=["\'](.*?)["\']\s+name=["\']{esc}["\']',
        rf'<meta\s+property=["\']{esc}["\']\s+content=["\'](.*?)["\']',
        rf'<meta\s+content=["\'](.*?)["\']\s+property=["\']{esc}["\']',
    ]:
        m = re.search(pat, page, re.IGNORECASE | re.DOTALL)
        if m:
            t = html.unescape(re.sub(r'\s+', ' ', m.group(1)).strip())
            if t:
                return t
    return None


def title_from_page(page):
    m = re.search(r'<title\b[^>]*>(.*?)</title>', page, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    raw = html.unescape(re.sub(r'\s+', ' ', m.group(1)).strip())
    if not raw:
        return None
    parts = re.split(r'\s*[|\u2014\u2013\u00b7]\s*', raw, maxsplit=1)
    if len(parts) == 2:
        if CODE_RX.match(parts[0]):
            raw = parts[1].strip()
        elif CODE_RX.match(parts[1]):
            raw = parts[0].strip()
    return raw if raw and not CODE_RX.match(raw) else None


def heading_from_page(page):
    m = re.search(r'<h1\b[^>]*>(.*?)</h1>', page, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    t = re.sub(r'<[^>]+>', '', m.group(1))
    t = html.unescape(re.sub(r'\s+', ' ', t).strip())
    return t or None


# ===========================================================================
# Description generation
# ===========================================================================

def extract_visible_text(page):
    if not page:
        return ''
    for pat in [r'<script\b.*?</script>', r'<style\b.*?</style>']:
        page = re.sub(pat, ' ', page, flags=re.IGNORECASE | re.DOTALL)
    page = re.sub(r'<!--.*?-->', ' ', page, flags=re.DOTALL)
    page = re.sub(r'</?(h[1-6]|p|div|section|article|li|ul|ol|br)\b[^>]*>',
                  '. ', page, flags=re.IGNORECASE)
    page = re.sub(r'<[^>]+>', ' ', page)
    t = unescape(page)
    t = re.sub(r'\s+', ' ', t)
    t = re.sub(r'\.+', '. ', t)
    return t.strip()


def extract_topics(page, limit=6):
    topics, seen = [], set()
    for m in re.finditer(r'<h[23][^>]*>(.*?)</h[23]>', page,
                         flags=re.IGNORECASE | re.DOTALL):
        t = html.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip()
        k = t.lower()
        if 4 <= len(t) <= 60 and k not in seen:
            seen.add(k)
            topics.append(t)
    return topics[:limit]


def infer_subject(text):
    low = text.lower()
    SUBJECTS = {
        'Networking': ['routing', 'switching', 'tcp/ip', 'network',
                       'ospf', 'bgp', 'subnet', 'ethernet'],
        'Cybersecurity': ['security', 'cryptography', 'authentication',
                          'authorization', 'firewall', 'penetration'],
        'Programming': ['programming', 'python', 'java', 'algorithm',
                        'software development', 'coding'],
        'Database Systems': ['database', 'sql', 'mysql', 'normalization',
                             'relation', 'query'],
        'Artificial Intelligence': ['machine learning',
                                    'artificial intelligence', 'neural',
                                    'deep learning', 'llm'],
        'Data Science': ['data science', 'analytics', 'visualization',
                         'data mining'],
        'Web Development': ['html', 'css', 'javascript', 'django',
                            'web application'],
    }
    best, best_s = None, 0
    for subj, words in SUBJECTS.items():
        score = sum(1 for w in words if w in low)
        if score > best_s:
            best_s, best = score, subj
    return best


def truncate_sentence(text, max_len=260):
    if len(text) <= max_len:
        return text
    cut = text[:max_len]
    pos = cut.rfind('.')
    if pos > 100:
        return cut[:pos + 1]
    pos = cut.rfind(' ')
    return cut[:pos] + '...' if pos > 50 else cut + '...'


def generate_description(page, title, modules, units, lessons):
    meta = (meta_content(page, 'description')
            or meta_content(page, 'og:description'))
    if meta and len(meta) >= 120:
        return meta
    text = extract_visible_text(page)
    if not text:
        parts = []
        if modules: parts.append(f"{modules} modules")
        if lessons: parts.append(f"{lessons} lessons")
        if parts:
            return f"{title}. Includes " + ", ".join(parts) + "."
        return f"Open learning materials for {title}."
    if title:
        text = re.sub(re.escape(title), '', text, flags=re.IGNORECASE)
    sentences = re.split(r'(?<=[.!?])\s+', text)
    selected = []
    bad = {'menu', 'navigation', 'copyright', 'login',
           'home', 'previous', 'next'}
    for s in sentences:
        s = s.strip()
        if len(s) < 40:
            continue
        if any(w in s.lower() for w in bad):
            continue
        selected.append(s)
        if len(" ".join(selected)) > 180:
            break
    summary = " ".join(selected).strip()
    subject = infer_subject(text)
    prefix = ""
    if subject:
        prefix = (f"This {subject.lower()} "
                  f"{'course' if modules > 0 else 'tutorial'} "
                  f"introduces key concepts, methods, and practical skills. ")
    topics = extract_topics(page)
    topic_text = (" Topics include " + ", ".join(topics[:5]) + ".") if topics else ""
    parts = []
    if modules: parts.append(f"{modules} modules")
    if units:   parts.append(f"{units} units")
    if lessons: parts.append(f"{lessons} lessons")
    structure = (" Includes " + ", ".join(parts) + ".") if parts else ""
    final = re.sub(r'\s+', ' ', prefix + summary + topic_text + structure).strip()
    return truncate_sentence(final, 320)


# ===========================================================================
# Filesystem counts
# ===========================================================================

def count_dirs(parent, prefix):
    if not os.path.isdir(parent):
        return 0
    rx = re.compile(re.escape(prefix) + r'.+$', re.IGNORECASE)
    return sum(1 for e in os.scandir(parent)
               if e.is_dir() and rx.match(e.name))


def count_nested_units(course_dir):
    total = 0
    for e in os.scandir(course_dir):
        if e.is_dir() and re.match(r'^module-', e.name, re.IGNORECASE):
            total += count_dirs(e.path, 'unit-')
    return total


def count_lessons(course_dir):
    rx = re.compile(r'^t-\d+\.html$', re.IGNORECASE)
    count = 0
    for root_, dirs, files in os.walk(course_dir):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in SKIP_DIRS]
        count += sum(1 for f in files if rx.match(f))
    return count


# ===========================================================================
# Course snapshot — works for orphans (falls back to slug-derived defaults)
# ===========================================================================

def build_course_snapshot(dirname, parent_node):
    parent_path = parent_node['path']
    course_dir = os.path.join(parent_path, dirname)
    page = read_course_page(course_dir)

    m = DIGIT_RUN_RX.search(dirname)
    digit_len = len(m.group()) if m else 0
    kind = 'tutorial' if digit_len == 3 else 'course'
    lbl = KIND_LABELS[kind]

    def display_code():
        m2 = re.match(r'^([A-Za-z]+)\s*(\d.*)$', dirname)
        return f'{m2.group(1).upper()} {m2.group(2).upper()}' if m2 else dirname.upper()

    def infer_level():
        n = int(DIGIT_RUN_RX.search(dirname).group()) if DIGIT_RUN_RX.search(dirname) else 0
        for lo, label in [(100, '100-level'), (200, '200-level'),
                          (300, '300-level'), (400, '400-level'),
                          (500, '500-level'), (600, 'Graduate')]:
            if lo <= n < lo + 100:
                return label
        return ''

    code = meta_content(page, 'course-code') or display_code()
    title = (meta_content(page, 'course-title')
             or title_from_page(page) or heading_from_page(page) or code)

    modules = count_dirs(course_dir, 'module-')
    units = count_nested_units(course_dir)
    lessons = count_lessons(course_dir)
    desc = generate_description(page, title, modules, units, lessons)

    icon = (meta_content(page, 'course-icon')
            or FALLBACK_ICONS[stable_hash(dirname) % len(FALLBACK_ICONS)])
    # Course cards use their own colour; fallback to parent's for cohesion
    color = (meta_content(page, 'course-color')
             or FALLBACK_COLORS[stable_hash(dirname) % len(FALLBACK_COLORS)])

    ancestors = parent_node['ancestors'] + [parent_node]
    depth = len(ancestors)
    url_parts = [a['slug'] for a in ancestors if a['slug']] + [dirname, 'index.html']

    return {
        'slug': dirname,
        'parent_path': parent_path,
        'parent_node': parent_node,
        'ancestors': ancestors,
        'depth': depth,
        'code': code, 'title': title, 'description': desc,
        'icon': icon, 'color': color, 'kind': kind,
        'credits': meta_content(page, 'course-credits') or '',
        'level': meta_content(page, 'course-level') or infer_level(),
        'topic': meta_content(page, 'course-topic') or '',
        'topic_icon': meta_content(page, 'course-topic-icon') or 'fas fa-laptop-code',
        'link_label': meta_content(page, 'course-link-label') or lbl['link_label'],
        'modules': modules, 'units': units, 'lessons': lessons,
        'url': '/'.join(url_parts),
        'local_url': f'{dirname}/index.html',
    }


# ===========================================================================
# Stats & featured
# ===========================================================================

def all_courses_under(node):
    result = list(node['courses'])
    for child in node['children']:
        result.extend(all_courses_under(child))
    return result


def compute_node_stats(node):
    courses = all_courses_under(node)
    return {
        'entries':   len(courses),
        'courses':   sum(1 for c in courses if c['kind'] == 'course'),
        'tutorials': sum(1 for c in courses if c['kind'] == 'tutorial'),
        'modules':   sum(c['modules'] for c in courses),
        'units':     sum(c['units'] for c in courses),
        'lessons':   sum(c['lessons'] for c in courses),
        'children':  len(node['children']),
        'direct':    len(node['courses']),
    }


def pick_featured(root_node, limit=8):
    groups = [all_courses_under(c) for c in root_node['children']]
    if root_node['courses']:
        groups.append(root_node['courses'])
    groups = [g for g in groups if g]
    featured, idx = [], 0
    while len(featured) < limit:
        added = False
        for g in groups:
            if idx < len(g) and len(featured) < limit:
                featured.append(g[idx])
                added = True
        if not added:
            break
        idx += 1
    return featured


# ===========================================================================
# Search index
# ===========================================================================

def build_search_index_json(courses):
    entries = []
    for c in courses:
        entries.append({
            'code': c['code'], 'title': c['title'],
            'desc': (c['description'] or '')[:180],
            'url': c['url'],
            'disc': c['ancestors'][-1]['name'] if c['ancestors'] else '',
            'color': c['color'], 'kind': c['kind'],
        })
    return json.dumps(entries, ensure_ascii=False).replace('</', '<\\/')


# ===========================================================================
# Card rendering
# ===========================================================================

def render_meta_items(c):
    items = []
    if c['credits']:
        items.append(f'<span><i class="fas fa-calendar-alt"></i> '
                     f'{html.escape(c["credits"])}</span>')
    if c['level']:
        items.append(f'<span><i class="fas fa-signal"></i> '
                     f'{html.escape(c["level"])}</span>')
    if c['topic']:
        items.append(f'<span><i class="{html.escape(c["topic_icon"])}"></i> '
                     f'{html.escape(c["topic"])}</span>')
    if c['modules']:
        items.append(f'<span><i class="fas fa-cubes"></i> {c["modules"]} '
                     f'module{"" if c["modules"] == 1 else "s"}</span>')
    if c['lessons']:
        items.append(f'<span><i class="fas fa-book-open"></i> {c["lessons"]} '
                     f'lesson{"" if c["lessons"] == 1 else "s"}</span>')
    return items


def render_course_card(c, url=None):
    url = url or c['local_url']
    lbl = KIND_LABELS[c['kind']]
    desc = c['description'] or 'Open course materials for this subject.'
    meta_items = render_meta_items(c)
    meta_block = ''
    if meta_items:
        meta_block = ('                        <div class="course-card-meta">\n'
                      '                            '
                      + '\n                            '.join(meta_items)
                      + '\n                        </div>\n')
    return (
        f'                    <article class="module-card" '
        f'style="border-top: 4px solid {c["color"]};">\n'
        f'                        <div class="module-top">\n'
        f'                            <span class="tag">'
        f'<i class="{html.escape(c["icon"])}"></i>'
        f'{html.escape(c["code"])}</span>\n'
        f'                            <span class="tag {lbl["tag_class"]}">'
        f'{lbl["badge"]}</span>\n'
        f'                        </div>\n'
        f'                        <h3><a href="{url}">'
        f'{html.escape(c["title"])}</a></h3>\n'
        f'                        <p>{html.escape(desc)}</p>\n'
        f'{meta_block}'
        f'                        <div class="module-foot">\n'
        f'                            <a href="{url}">'
        f'{html.escape(c["link_label"])} '
        f'<i class="fas fa-arrow-right"></i></a>\n'
        f'                        </div>\n'
        f'                    </article>\n'
    )


def render_subnode_card(n, url=None):
    url = url or f"{n['slug']}/index.html"
    stats = compute_node_stats(n)
    count = stats['entries']
    count_label = f"{count} course{'' if count == 1 else 's'}"
    if stats['children']:
        count_label += f" · {stats['children']} sub-section{'' if stats['children'] == 1 else 's'}"
    return (
        f'                    <a href="{url}" class="discipline-card" '
        f'style="border-left: 4px solid {n["color"]};">\n'
        f'                        <div class="discipline-icon" '
        f'style="background: {n["color"]};">\n'
        f'                            <i class="{html.escape(n["icon"])}"></i>\n'
        f'                        </div>\n'
        f'                        <div class="discipline-info">\n'
        f'                            <h3>{html.escape(n["name"])}</h3>\n'
        f'                            <p>{count_label}</p>\n'
        f'                        </div>\n'
        f'                        <span class="discipline-arrow">'
        f'<i class="fas fa-arrow-right"></i></span>\n'
        f'                    </a>'
    )


def render_featured_card(c):
    lbl = KIND_LABELS[c['kind']]
    disc_name = c['ancestors'][-1]['name'] if c['ancestors'] else ''
    desc = c['description'] or 'Open course materials for this subject.'
    return (
        f'                    <article class="module-card" '
        f'style="border-top: 4px solid {c["color"]};">\n'
        f'                        <div class="module-top">\n'
        f'                            <span class="tag">'
        f'<i class="{html.escape(c["icon"])}"></i>'
        f'{html.escape(c["code"])}</span>\n'
        f'                            <span class="tag {lbl["tag_class"]}">'
        f'{lbl["badge"]}</span>\n'
        f'                        </div>\n'
        f'                        <h3><a href="{c["url"]}">'
        f'{html.escape(c["title"])}</a></h3>\n'
        f'                        <p>{html.escape(desc)}</p>\n'
        f'                        <div class="featured-disc">'
        f'<i class="fas fa-folder"></i> '
        f'{html.escape(disc_name)}</div>\n'
        f'                        <div class="module-foot">\n'
        f'                            <a href="{c["url"]}">'
        f'{html.escape(c["link_label"])} '
        f'<i class="fas fa-arrow-right"></i></a>\n'
        f'                        </div>\n'
        f'                    </article>\n'
    )


# ===========================================================================
# Shared page chrome
# ===========================================================================

def render_topbar(prefix, search_placeholder, back_link=None):
    back = ''
    if back_link:
        back = (f'<a href="{back_link}" class="nav-back">'
                f'<i class="fas fa-arrow-left"></i> All Disciplines</a>')
    return f'''    <header class="topbar">
        <div class="topbar-inner">
            <a class="brand" href="{prefix}index.html">
                <img src="{prefix}logo.svg" alt="" class="brand-logo"
                     width="34" height="34" />
                <span class="brand-text">
                    <b>{SITE_BRAND}</b>
                    <span>{SITE_TAGLINE}</span>
                </span>
            </a>
            <div class="search-box" role="search">
                <svg class="search-box-icon" viewBox="0 0 24 24" fill="none"
                     stroke="currentColor" stroke-width="2"
                     stroke-linecap="round" stroke-linejoin="round"
                     aria-hidden="true"><circle cx="11" cy="11" r="7" />
                     <path d="m21 21-4.3-4.3" /></svg>
                <input type="search" id="search" autocomplete="off"
                       placeholder="{html.escape(search_placeholder)}"
                       aria-label="Search courses" />
                <div class="search-dropdown" hidden></div>
            </div>
            <nav class="topnav" aria-label="Primary">
                {back}
                <a href="https://www.trustopen.org"
                   target="_blank" rel="noopener">About</a>
            </nav>
        </div>
    </header>'''


def render_footer(prefix):
    return f'''    <footer class="site-footer">
        <div class="wrap">
            <div class="footer-grid">
                <div class="footer-brand">
                    <img src="{prefix}logo.svg" alt="" class="brand-logo"
                         width="34" height="34" />
                    <div>
                        <b>{SITE_BRAND} · {SITE_TAGLINE}</b>
                        <p>{FOOTER_BLURB}</p>
                    </div>
                </div>
                <div class="footer-col">
                    <h3>Catalogue</h3>
                    <ul>
                        <li><a href="{prefix}index.html">Home</a></li>
                        <li><a href="{prefix}index.html#catalog">All Disciplines</a></li>
                    </ul>
                </div>
                <div class="footer-col">
                    <h3>Resources</h3>
                    <ul>
                        <li><a href="https://www.trustopen.org"
                               target="_blank" rel="noopener">TrustOpen.org</a></li>
                        <li><a href="https://www.trustopen.org"
                               target="_blank" rel="noopener">About TrustOpen</a></li>
                    </ul>
                </div>
            </div>
            <div class="footer-bottom">
                <p>© TrustOpen University.</p>
                <p>Open educational materials for learners worldwide.</p>
            </div>
        </div>
    </footer>'''


# ===========================================================================
# Node landing page rendering
# ===========================================================================

def render_breadcrumb(node):
    depth = node['depth']
    parts = []
    for i, anc in enumerate(node['ancestors']):
        label = 'Catalogue' if i == 0 else anc['name']
        href = '../' * (depth - i) + 'index.html'
        parts.append(f'<li><a href="{href}">{html.escape(label)}</a></li>')
    if node['slug']:
        parts.append(f'<li aria-current="page">{html.escape(node["name"])}</li>')
    body = '\n                    '.join(parts)
    return f'''    <nav class="breadcrumb" aria-label="Breadcrumb">
        <div class="wrap">
            <ol>
                    {body}
            </ol>
        </div>
    </nav>'''


def render_root_hero(stats):
    return f'''        <section class="hero">
            <div class="wrap">
                <div class="hero-inner">
                    <div>
                        <p class="hero-eyebrow">
                            <span class="dot"></span>
                            {TOP_HERO_EYEBROW}
                        </p>
                        <h1>
                            <span class="light">{TOP_HERO_LIGHT}</span>
                            {TOP_HERO_TITLE}
                        </h1>
                        <p class="hero-lede">{TOP_HERO_LEDE}</p>
                        <div class="hero-actions">
                            <a class="btn btn-white" href="#catalog">
                                {TOP_HERO_BROWSE} <span class="arrow">→</span>
                            </a>
                            <a class="btn btn-ghost"
                               href="https://www.trustopen.org"
                               target="_blank" rel="noopener">
                                About TrustOpen
                            </a>
                        </div>
                        <div class="hero-meta">
                            <span><i class="fas fa-layer-group"></i>
                                <strong>{stats['children']}</strong>
                                section{"" if stats['children'] == 1 else "s"}</span>
                            <span><i class="fas fa-graduation-cap"></i>
                                <strong>{stats['courses']}</strong> courses</span>
                            <span><i class="fas fa-book-open"></i>
                                <strong>{stats['tutorials']}</strong> tutorials</span>
                        </div>
                    </div>
                    <div class="hero-card">
                        <h2>Catalogue at a Glance</h2>
                        <ul class="stat-list">
                            <li><span class="stat-num">{stats['entries']}</span>
                                <span class="stat-label"><b>Total Entries</b>Across all sections</span></li>
                            <li><span class="stat-num">{stats['courses']}</span>
                                <span class="stat-label"><b>Open Courses</b>In-depth subject coverage</span></li>
                            <li><span class="stat-num">{stats['tutorials']}</span>
                                <span class="stat-label"><b>Open Tutorials</b>Focused introductions</span></li>
                            <li><span class="stat-num">{stats['lessons']}</span>
                                <span class="stat-label"><b>Lessons</b>Topic-by-topic material</span></li>
                        </ul>
                    </div>
                </div>
            </div>
        </section>'''


def render_node_hero(node, stats):
    tagline = node['tagline'] or f"Explore {node['name']}."
    description = (node['description']
                   or f"Browse all courses and sub-sections within {node['name']}.")
    return f'''        <section class="hero hero-compact">
            <div class="wrap">
                <div class="hero-inner single">
                    <div>
                        <p class="hero-eyebrow">
                            <span class="dot"></span>
                            {html.escape(node['name'])}
                        </p>
                        <h1>
                            <span class="light">{SITE_BRAND} · {html.escape(node['name'])}</span>
                            {html.escape(tagline)}
                        </h1>
                        <p class="hero-lede">{html.escape(description)}</p>
                        <div class="hero-meta">
                            <span><i class="fas fa-book"></i>
                                <strong>{stats['entries']}</strong>
                                entr{"y" if stats['entries'] == 1 else "ies"}</span>
                            <span><i class="fas fa-cubes"></i>
                                <strong>{stats['modules']}</strong> modules</span>
                            <span><i class="fas fa-book-open"></i>
                                <strong>{stats['lessons']}</strong> lessons</span>
                        </div>
                    </div>
                </div>
            </div>
        </section>'''


def render_siblings_section(node):
    if not node['parent']:
        return ''
    parent = node['parent']
    siblings = [c for c in parent['children'] if c['slug'] != node['slug']]
    courses = parent['courses']
    if not siblings and not courses:
        return ''
    parent_name = parent['name'] if parent['slug'] else 'the catalogue'
    chips = []
    for s in siblings:
        chips.append(
            f'                    <a href="../{s["slug"]}/index.html">'
            f'<i class="{html.escape(s["icon"])}"></i> '
            f'{html.escape(s["name"])}</a>')
    for c in courses:
        chips.append(
            f'                    <a href="../{c["slug"]}/index.html">'
            f'<i class="{html.escape(c["icon"])}"></i> '
            f'{html.escape(c["code"])}</a>')
    strip = '\n'.join(chips)
    return f'''
        <section class="band alt">
            <div class="wrap">
                <div class="section-head">
                    <p class="section-kicker">Also in {html.escape(parent_name)}</p>
                    <h2>Related Sections</h2>
                </div>
                <div class="discipline-strip">
{strip}
                </div>
            </div>
        </section>'''


def render_node_page(node, root_node):
    depth = node['depth']
    prefix = '../' * depth

    if depth == 0:
        search_ph = 'Search all courses…'
        back_link = None
    else:
        search_ph = f'Search {node["name"]}…'
        back_link = prefix + 'index.html'

    children_html = ''
    if node['children']:
        cards = '\n'.join(render_subnode_card(c) for c in node['children'])
        kicker = 'Sections' if depth == 0 else 'Sub-sections'
        title = 'Disciplines' if depth == 0 else 'Sections'
        lede = ('Choose a section to explore its full catalogue.'
                if depth == 0 else
                f'Further categorisation of {node["name"]}.')
        children_html = f'''
                <div class="section-head">
                    <p class="section-kicker">{kicker}</p>
                    <h2>{title}</h2>
                    <p>{lede}</p>
                </div>
                <div class="discipline-grid">
{cards}
                </div>'''

    courses_html = ''
    if node['courses']:
        cards = '\n'.join(render_course_card(c) for c in node['courses'])
        kicker = f'{node["name"]}' if node['slug'] else 'Direct entries'
        title = 'Courses & Tutorials'
        lede = f'All {len(node["courses"])} direct entries in {node["name"]}.'
        courses_html = f'''
                <div class="section-head" style="margin-top: 2.5rem;">
                    <p class="section-kicker">{html.escape(kicker)}</p>
                    <h2>{title}</h2>
                    <p>{html.escape(lede)}</p>
                </div>
                <div class="module-grid">
{cards}
                </div>'''

    featured_html = ''
    if depth == 0:
        featured = pick_featured(root_node)
        if featured:
            featured_cards = '\n'.join(render_featured_card(c) for c in featured)
            featured_html = f'''
                <div class="section-head" style="margin-top: 3rem;">
                    <p class="section-kicker">{SECTION_FEAT_KICKER}</p>
                    <h2>{SECTION_FEAT_TITLE}</h2>
                    <p>{SECTION_FEAT_LEDE}</p>
                </div>
                <div class="module-grid">
{featured_cards}
                </div>'''

    stats = compute_node_stats(node)
    hero = render_root_hero(stats) if depth == 0 else render_node_hero(node, stats)
    breadcrumb = render_breadcrumb(node) if node['slug'] else ''
    siblings = render_siblings_section(node) if node['slug'] else ''

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{html.escape(node["name"])} — Courses &amp; Tutorials | {SITE_BRAND}</title>
    <meta name="description"
          content="Browse {stats["entries"]} free, open courses and tutorials in {html.escape(node["name"])} at {SITE_BRAND}." />

    <link rel="icon" type="image/svg+xml" href="{prefix}logo.svg" />
    <link rel="stylesheet" href="{prefix}styles.css" />
    <link rel="stylesheet"
          href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/css/all.min.css" />

    <style>
{CATALOG_CSS}

/* Per-node accent override */
:root {{
    --disc-color:   {node["color"]};
    --accent:       {node["color"]};
    --accent-dk:    {darken(node["color"], 0.65)};
    --accent-lt:    {lighten(node["color"], 0.25)};
    --accent-soft:  {lighten(node["color"], 0.92)};
    --accent-line:  {lighten(node["color"], 0.75)};
}}
.hero {{
    background:
        radial-gradient(1100px 460px at 12% -10%,
                        {lighten(node["color"], 0.25)} 0%, transparent 62%),
        radial-gradient(900px 420px at 92% 8%,
                        {darken(node["color"], 0.65)} 0%, transparent 58%),
        linear-gradient(150deg,
                        {darken(node["color"], 0.65)} 0%,
                        {darken(node["color"], 0.40)} 48%,
                        {node["color"]} 100%);
}}
    </style>
</head>
<body>
    <a class="skip-link" href="#main">Skip to content</a>

{render_topbar(prefix, search_ph, back_link)}

{breadcrumb}

    <main id="main">
{hero}

        <section class="band" id="catalog">
            <div class="wrap">
{children_html}
{courses_html}
{featured_html}
            </div>
        </section>

{siblings}
    </main>

{render_footer(prefix)}

    <script>
    var TO_SEARCH_INDEX = {search_json_placeholder};
    var TO_PAGE_DEPTH = {depth};
    var TO_PREFIX = '../'.repeat(TO_PAGE_DEPTH);
{SEARCH_JS}
    </script>
</body>
</html>
'''


# ===========================================================================
# Course page rewriting — works for orphans (no discipline.json needed)
# ===========================================================================

def strip_injections(text):
    for start, end in INJECT_MARKERS:
        text = re.sub(re.escape(start) + r'.*?' + re.escape(end),
                      '', text, flags=re.DOTALL)
    return text


def detect_breadcrumb_container(text):
    def matched(attr):
        return [c for c in attr.split() if c in KNOWN_CONTAINERS]
    m = re.search(r'<main[^>]*\bclass=["\']([^"\']+)["\']', text, re.IGNORECASE)
    if m:
        mc = matched(m.group(1))
        if mc:
            return ' '.join(mc)
    body_m = re.search(r'<body[^>]*>', text, re.IGNORECASE)
    start = body_m.end() if body_m else 0
    for m in re.finditer(r'\bclass=["\']([^"\']+)["\']', text[start:],
                         re.IGNORECASE):
        mc = matched(m.group(1))
        if mc:
            return ' '.join(mc)
    return 'wrap'


def _already_linked(text, href):
    return re.search(rf'<link[^>]*href=["\']{re.escape(href)}["\']',
                     text, re.IGNORECASE) is not None


def render_chrome_bar(course, container_cls):
    depth = course['depth']
    parts = []
    for i, anc in enumerate(course['ancestors']):
        label = 'Catalogue' if i == 0 else anc['name']
        href = '../' * (depth - i) + 'index.html'
        parts.append(f'<li><a href="{href}">{html.escape(label)}</a></li>')
    parts.append(f'<li aria-current="page">'
                 f'<strong>{html.escape(course["code"])}</strong> · '
                 f'{html.escape(course["title"])}</li>')
    breadcrumb = '<ol>' + ''.join(parts) + '</ol>'

    return (
        '<!-- TO:CHROME:START -->'
        '<div class="to-chrome">'
        f'<div class="to-chrome-inner {container_cls}">'
        f'<nav class="to-breadcrumb" aria-label="Breadcrumb">{breadcrumb}</nav>'
        '<div class="to-chrome-search" role="search">'
        '<div class="to-search">'
        '<svg class="to-search-icon" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></svg>'
        '<input type="search" class="to-search-input" autocomplete="off" '
        'placeholder="Search all courses…" aria-label="Search all courses" />'
        '<div class="to-search-results" hidden></div>'
        '</div>'
        '</div>'
        '</div>'
        '</div>'
        '<!-- TO:CHROME:END -->'
    )


def render_chrome_css_link():
    return ('<!-- TO:CHROMECSS:START -->'
            '<link rel="stylesheet" href="../_trustopen-chrome.css" />'
            '<!-- TO:CHROMECSS:END -->')


def render_search_js(search_json, depth):
    return (
        '<!-- TO:SEARCHJS:START -->\n'
        '<script>\n'
        f'var TO_SEARCH_INDEX = {search_json};\n'
        f'var TO_PAGE_DEPTH = {depth};\n'
        f"var TO_PREFIX = '../'.repeat(TO_PAGE_DEPTH);\n"
        + SEARCH_JS +
        '</script>\n'
        '<!-- TO:SEARCHJS:END -->\n'
    )


def rewrite_course_page(course, search_json):
    path = os.path.join(course['parent_path'], course['slug'], 'index.html')
    try:
        with open(path, encoding='utf-8') as f:
            original = f.read()
    except (OSError, UnicodeDecodeError) as e:
        print(f"    ! could not read {path}: {e}")
        return False

    text = strip_injections(original)
    container_cls = detect_breadcrumb_container(text)
    depth = course['depth']

    nearest_css_path, nearest_node = find_nearest_design_css(course['parent_node'])
    if nearest_css_path:
        rel_css = '../' * (depth - nearest_node['depth']) + \
                  f"{nearest_node['slug']}.css"
    else:
        rel_css = None

    head_end = text.lower().find('</head>')
    if head_end != -1:
        links = ''
        if rel_css and not _already_linked(text, rel_css):
            links += f'<link rel="stylesheet" href="{rel_css}" />'
        links += render_chrome_css_link()
        text = text[:head_end] + links + text[head_end:]

    body_m = re.search(r'<body[^>]*>', text, re.IGNORECASE)
    if body_m:
        chrome = render_chrome_bar(course, container_cls)
        text = text[:body_m.end()] + chrome + text[body_m.end():]

    body_end = text.lower().rfind('</body>')
    if body_end != -1:
        text = (text[:body_end] + render_search_js(search_json, depth)
                + text[body_end:])

    if text == original:
        return True
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
    except OSError as e:
        print(f"    ! could not write {path}: {e}")
        return False
    return True


# ===========================================================================
# Search JS
# ===========================================================================

SEARCH_JS = r'''(function () {
    var input = document.querySelector('.search-box input[type="search"], .to-search-input');
    var results = document.querySelector('.search-dropdown, .to-search-results');
    if (!input || !results) return;

    function esc(s) {
        return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
            return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]);
        });
    }
    function render(c) {
        return (
            '<a href="' + esc(TO_PREFIX + c.url) + '">' +
                '<div class="to-sr-code"><span class="to-sr-dot" ' +
                    'style="background:' + esc(c.color) + '"></span>' +
                    esc(c.code) + '</div>' +
                '<div class="to-sr-title">' + esc(c.title) + '</div>' +
                '<div class="to-sr-disc">' + esc(c.disc) + '</div>' +
            '</a>'
        );
    }
    input.addEventListener('input', function () {
        var q = this.value.trim().toLowerCase();
        if (!q) { results.hidden = true; results.innerHTML = ''; return; }
        var m = TO_SEARCH_INDEX.filter(function (c) {
            return c.code.toLowerCase().indexOf(q) !== -1 ||
                   c.title.toLowerCase().indexOf(q) !== -1 ||
                   (c.disc || '').toLowerCase().indexOf(q) !== -1 ||
                   (c.desc || '').toLowerCase().indexOf(q) !== -1;
        }).slice(0, 8);
        if (!m.length) {
            results.innerHTML =
                '<div class="to-search-empty">No matching courses</div>';
            results.hidden = false;
            return;
        }
        results.innerHTML = m.map(render).join('');
        results.hidden = false;
    });
    document.addEventListener('click', function (e) {
        if (!e.target.closest('.search-box, .to-search')) {
            results.hidden = true;
        }
    });
    input.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') { input.blur(); results.hidden = true; }
    });
})();'''


# ===========================================================================
# Page-local CSS
# ===========================================================================

CATALOG_CSS = r'''
        .brand-logo { width: 2.1rem; height: 2.1rem; flex: none;
                      border-radius: 7px; display: block; }

        .search-box {
            position: relative;
            display: flex; align-items: center; gap: .45rem;
            padding: .35rem .85rem; background: var(--bg-alt);
            border: 1px solid var(--line); border-radius: var(--radius-pill);
            flex: 0 1 18rem; min-width: 0;
            transition: border-color .15s var(--ease),
                        box-shadow .15s var(--ease);
        }
        .search-box:focus-within {
            border-color: var(--accent);
            box-shadow: 0 0 0 3px var(--accent-soft);
        }
        .search-box-icon { color: var(--muted); width: 15px; height: 15px;
                           flex: none; }
        .search-box input {
            flex: 1; min-width: 0; border: 0; background: transparent;
            padding: .2rem 0; font: inherit; font-size: .88rem;
            color: var(--ink); outline: none;
        }
        .search-box input::placeholder { color: var(--muted-light); }

        .search-dropdown {
            position: absolute;
            top: calc(100% + .5rem); right: 0;
            width: max(20rem, 100%); max-height: 24rem;
            overflow-y: auto;
            background: var(--card); border: 1px solid var(--line);
            border-radius: 10px;
            box-shadow: 0 12px 32px -8px rgba(0,0,0,.28);
            padding: .35rem; z-index: 200;
        }
        .search-dropdown[hidden] { display: none; }
        .search-dropdown a {
            display: block; padding: .55rem .75rem;
            border-radius: 6px; text-decoration: none; color: inherit;
            transition: background .12s ease;
        }
        .search-dropdown a:hover { background: var(--accent-soft);
                                    text-decoration: none; }
        .to-sr-code {
            font-size: .72rem; font-weight: 700; letter-spacing: .06em;
            text-transform: uppercase; color: var(--muted);
            margin-bottom: .15rem;
        }
        .to-sr-dot {
            display: inline-block; width: 7px; height: 7px;
            border-radius: 50%; margin-right: 6px;
            vertical-align: middle; opacity: .85;
        }
        .to-sr-title { font-size: .9rem; font-weight: 600;
                        color: var(--ink); line-height: 1.3; }
        .to-sr-disc { font-size: .76rem; color: var(--muted-light);
                       margin-top: .1rem; }
        .to-search-empty { padding: .75rem; font-size: .85rem;
                           color: var(--muted); text-align: center; }

        .breadcrumb { padding: 1rem 1.5rem 0; }

        .discipline-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr));
            gap: 1rem; margin-bottom: 1rem;
        }
        .discipline-card {
            display: flex; align-items: center; gap: 1rem;
            padding: 1.25rem 1.4rem; background: var(--card);
            border: 1px solid var(--line); border-radius: var(--radius);
            box-shadow: var(--shadow-sm); text-decoration: none;
            color: inherit;
            transition: transform .16s var(--ease),
                        box-shadow .16s var(--ease),
                        border-color .16s var(--ease);
        }
        .discipline-card:hover {
            transform: translateY(-2px); box-shadow: var(--shadow);
            border-color: var(--accent-line); color: inherit;
        }
        .discipline-icon {
            width: 3rem; height: 3rem; display: grid;
            place-items: center; border-radius: var(--radius);
            color: #fff; font-size: 1.35rem; flex: none;
        }
        .discipline-info { flex: 1; min-width: 0; }
        .discipline-info h3 { margin: 0 0 .2rem; font-size: 1.05rem;
                               letter-spacing: -.01em; }
        .discipline-info p { margin: 0; font-size: .85rem;
                              color: var(--muted); }
        .discipline-arrow {
            color: var(--muted-light); font-size: .85rem; flex: none;
            transition: transform .15s var(--ease), color .15s var(--ease);
        }
        .discipline-card:hover .discipline-arrow {
            color: var(--accent); transform: translateX(3px);
        }

        .module-card > p {
            display: -webkit-box; -webkit-line-clamp: 4;
            -webkit-box-orient: vertical; overflow: hidden;
        }
        .module-card .module-foot { margin-top: auto; }

        .course-card-meta {
            display: flex; flex-wrap: wrap; gap: .35rem .9rem;
            font-size: .82rem; color: var(--muted);
            padding: .65rem 0; margin: .1rem 0 .85rem;
            border-top: 1px solid var(--line-soft);
            border-bottom: 1px solid var(--line-soft);
        }
        .course-card-meta span {
            display: inline-flex; align-items: center; gap: .3rem;
        }
        .course-card-meta i {
            font-size: .78rem; opacity: .7; color: var(--accent);
        }
        .module-top .tag i { margin-right: .35rem; opacity: .8; }

        .featured-disc {
            display: flex; align-items: center; gap: .4rem;
            font-size: .8rem; color: var(--muted);
            padding: .45rem 0 .6rem; margin-top: .25rem;
            border-top: 1px solid var(--line-soft);
        }
        .featured-disc i {
            color: var(--accent); opacity: .75; font-size: .78rem;
        }

        .discipline-strip { display: flex; flex-wrap: wrap; gap: .5rem; }
        .discipline-strip a {
            display: inline-flex; align-items: center; gap: .45rem;
            padding: .5rem 1rem; background: var(--card);
            border: 1px solid var(--line); border-radius: var(--radius-pill);
            font-size: .88rem; text-decoration: none; color: var(--ink-soft);
            transition: all .15s var(--ease);
        }
        .discipline-strip a:hover {
            border-color: var(--accent-line); background: var(--accent-soft);
            color: var(--accent-dk);
        }

        .topnav a.nav-back {
            display: inline-flex; align-items: center; gap: .35rem;
            color: var(--muted); font-size: .84rem;
        }
        .topnav a.nav-back i { font-size: .75rem; }
        .topnav a.nav-back:hover {
            background: var(--accent-soft); color: var(--accent-dk);
        }

        @media (max-width: 48rem) { .search-box { flex-basis: 12rem; } }
        @media (max-width: 34rem) {
            .topbar-inner { flex-wrap: wrap; }
            .search-box { flex: 1 1 100%; order: 3; }
            .discipline-grid { grid-template-columns: 1fr; }
        }
'''


# ===========================================================================
# Main
# ===========================================================================

def make_landing_pages(root='.'):
    write_logo(root)

    root_node, all_nodes, all_courses = discover_tree(root)

    if not all_courses:
        print("No course folders found.")
        print("Place course folders (name with 3+ digits + index.html) at any")
        print("depth under the site root.")
        return

    search_json = build_search_index_json(all_courses)

    print(f"Discovered {len(all_nodes) - 1} container node(s), "
          f"{len(all_courses)} course(s).")

    # Report orphans (containers without discipline.json — not curated via taxonomy)
    orphan_nodes = [n for n in all_nodes
                    if n['slug'] and not os.path.exists(
                        os.path.join(n['path'], 'discipline.json'))]
    if orphan_nodes:
        print(f"  ({len(orphan_nodes)} container(s) without discipline.json "
              f"— inheriting parent colour)")

    print()
    print("Container nodes:")

    for node in all_nodes:
        if node['slug']:
            ds_path = os.path.join(node['path'], f"{node['slug']}.css")
            if not os.path.exists(ds_path):
                with open(ds_path, 'w', encoding='utf-8') as f:
                    f.write(build_node_css(node))

        if node['slug'] or node['courses']:
            chrome_path = os.path.join(node['path'], '_trustopen-chrome.css')
            with open(chrome_path, 'w', encoding='utf-8') as f:
                f.write(generate_chrome_css(node))

        page_html = render_node_page(node, root_node)
        page_html = page_html.replace(search_json_placeholder, search_json)
        out = os.path.join(node['path'], 'index.html')
        with open(out, 'w', encoding='utf-8') as f:
            f.write(page_html)

        stats = compute_node_stats(node)
        indent = '  ' * node['depth']
        slug = node['slug'] or '(root)'
        print(f"  {indent}{slug:<28}  depth={node['depth']}  "
              f"{len(node['children'])} sub-node(s), "
              f"{len(node['courses'])} course(s), "
              f"{stats['entries']} total")

    print()
    print("Course pages:")
    failed = 0
    for course in all_courses:
        if not rewrite_course_page(course, search_json):
            failed += 1

    print()
    total = len(all_courses)
    print(f"Rewrote {total - failed}/{total} course page(s)"
          + (f" ({failed} failed)" if failed else ""))
    print(f"Generated {len(all_nodes)} landing page(s).")


if __name__ == '__main__':
    make_landing_pages()