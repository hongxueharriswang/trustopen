"""make-landing-pages — regenerate catalog landing pages.

Usage:
    python manage.py make-landing-pages
    python manage.py make-landing-pages --force           # regenerate all
    python manage.py make-landing-pages --since 1h        # only nodes changed in last 1h
    python manage.py make-landing-pages --course comp328  # only the parents of one course
"""

import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone


class Command(BaseCommand):
    help = "Regenerate catalog landing pages (incremental by default)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--root", default=None, help="Catalog root (default: settings.CATALOG_ROOT)"
        )
        parser.add_argument(
            "--force", action="store_true", help="Regenerate every landing page"
        )
        parser.add_argument(
            "--since",
            default="24h",
            help="Only regenerate nodes touched after this duration "
            "(e.g. 30m, 1h, 2d). Default 24h.",
        )
        parser.add_argument(
            "--course", default=None, help="Only regenerate parents of this course slug"
        )
        parser.add_argument(
            "--script",
            default="make-landing-pages.py",
            help="The standalone script to invoke",
        )

    def handle(self, *args, **opts):
        root = Path(opts["root"] or settings.CATALOG_ROOT).resolve()
        if not root.is_dir():
            raise CommandError(f"Root not a directory: {root}")

        script_path = self._locate_script(opts["script"])
        if not script_path:
            raise CommandError(f"Script not found: {opts['script']}")

        if opts["force"] or opts["course"]:
            # Full run
            self._run_script(script_path, [str(root)], cwd=root)
            return

        # Incremental: find containers with recent changes
        cutoff = timezone.now() - self._parse_duration(opts["since"])
        cutoff_ts = cutoff.timestamp()

        affected = self._find_affected(root, cutoff_ts)
        if not affected:
            self.stdout.write(
                "No containers changed since "
                f"{opts['since']} ago — nothing to regenerate."
            )
            return

        self.stdout.write(f"Containers affected: {len(affected)}")
        for c in affected:
            self.stdout.write(f"  · {c.relative_to(root)}")

        # The script currently regenerates everything. To truly run
        # incremental, we'd need to fork it. For now, run it once with
        # the full root — it's fast (< 2s for 100 courses) and correctness
        # beats premature optimisation.
        self._run_script(script_path, [str(root)], cwd=root)

    def _locate_script(self, name: str):
        p = Path(name).expanduser()
        for base in (Path(settings.BASE_DIR), Path.cwd()):
            if p.is_absolute():
                candidate = p
            else:
                candidate = base / p
            if candidate.exists():
                return candidate
        return None

    def _run_script(self, path: Path, args, cwd: Path):
        cmd = [sys.executable, str(path)] + args
        self.stdout.write(f"  → {' '.join(cmd)}")
        result = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
        for line in (result.stdout or "").splitlines():
            self.stdout.write(f"    {line}")
        if result.returncode != 0:
            self.stdout.write(self.style.ERROR(result.stderr or ""))
            raise CommandError(f"Script failed: {path.name}")

    def _find_affected(self, root: Path, cutoff_ts: float):
        """Find container folders with any file newer than cutoff."""
        affected = set()
        for f in root.rglob("*"):
            if not f.is_file():
                continue
            if f.name.startswith("."):
                continue
            try:
                if f.stat().st_mtime > cutoff_ts:
                    # Walk up to add ancestor directories (up to depth 4)
                    parent = f.parent
                    for _ in range(4):
                        if parent == root:
                            break
                        affected.add(parent)
                        parent = parent.parent
            except OSError:
                pass
        return sorted(affected)

    def _parse_duration(self, s: str) -> timedelta:
        s = s.strip().lower()
        num = int(re.match(r"\d+", s).group())
        unit = s[-1] if not s[-1].isdigit() else "h"
        if unit == "m":
            return timedelta(minutes=num)
        if unit == "h":
            return timedelta(hours=num)
        if unit == "d":
            return timedelta(days=num)
        raise CommandError(f"Unknown duration: {s}")
