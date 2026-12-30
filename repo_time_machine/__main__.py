"""Entry point for both the checkout and the installed command."""

import argparse
import json
import subprocess
from pathlib import Path

from . import __version__
from .demo import demo
from .history import HistoryError, collect
from .report import render


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="repo-time-machine",
        description="Turn local Git history into a standalone file map.",
    )
    parser.add_argument(
        "path", nargs="?", type=Path, help="local repository (default: .)"
    )
    parser.add_argument(
        "--demo", action="store_true", help="use a temporary example repository"
    )
    parser.add_argument(
        "--ref", default="HEAD", help="branch, tag or commit (default: HEAD)"
    )
    parser.add_argument(
        "--limit",
        default=200,
        type=int,
        help="latest first-parent commits (default: 200)",
    )
    parser.add_argument(
        "--no-subjects", action="store_true", help="omit commit message subjects"
    )
    parser.add_argument(
        "--json", action="store_true", help="export raw replay data instead of HTML"
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output path (default: replay.html or replay.json)",
    )
    parser.add_argument(
        "--force", action="store_true", help="replace an existing regular output file"
    )
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error("--limit must be positive")
    if args.demo and (args.path or args.ref != "HEAD"):
        parser.error("--demo cannot be combined with a path or --ref")
    target = args.output or Path("replay.json" if args.json else "replay.html")
    try:
        if target.is_symlink() or (target.exists() and not target.is_file()):
            parser.error("choose a regular output file")
        if target.exists() and not args.force:
            parser.error(
                f"{target} already exists. Choose -o PATH or pass --force to replace it."
            )
        if args.demo:
            data = demo(args.limit, not args.no_subjects)
        else:
            data = collect(
                args.path or Path.cwd(), args.ref, args.limit, not args.no_subjects
            )
        content = json.dumps(data, indent=2) if args.json else render(data)
        with target.open("w" if args.force else "x", encoding="utf-8") as output:
            output.write(content)
    except (HistoryError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"repo-time-machine: {exc}\n")
    print(
        f"{target}  ·  {len(data['commits'])} commits  ·  {data['commits'][-1]['files']} files at tip"
    )


if __name__ == "__main__":
    main()
