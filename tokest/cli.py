"""Command line entry point for the token estimate reporter."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import heuristics, report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tokest",
        description="Estimate token counts per file with a pluggable heuristic.",
    )
    parser.add_argument("root", nargs="?", default=".", help="directory to scan")
    parser.add_argument("--model", default="heuristic-v1", help="heuristic name")
    parser.add_argument("--top", type=int, default=10, help="rows in the summary")
    parser.add_argument("--exclude", action="append", default=[], help="substring to skip")
    parser.add_argument("--cache", default=None, help="sqlite cache file")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    parser.add_argument("--list-models", action="store_true", help="print heuristics and exit")
    return parser


def render_table(rep: report.Report, top: int) -> str:
    """Render the ranked table shown on a plain terminal run."""
    width = max([len(item.path) for item in rep.files] + [4])
    rule = "-" * (width + 28)
    lines = [f"{'file'.ljust(width)}  {'chars':>8}  {'lines':>6}  {'tokens':>8}", rule]
    for item in rep.ranked(top):
        lines.append(
            f"{item.path.ljust(width)}  {item.characters:>8}  {item.lines:>6}  {item.tokens:>8}"
        )
    lines.append(rule)
    lines.append(
        f"{'total'.ljust(width)}  {rep.total_characters:>8}  {'':>6}  {rep.total_tokens:>8}"
    )
    return "\n".join(lines)


def main(argv=None) -> int:
    """Run the CLI and return a process exit code."""
    args = build_parser().parse_args(argv)
    if args.list_models:
        for line in heuristics.describe():
            print(line)
        return 0
    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    try:
        heuristics.get(args.model)
    except KeyError as exc:
        print(exc, file=sys.stderr)
        return 2
    cache_path = Path(args.cache) if args.cache else None
    rep = report.build_report(root, args.model, args.exclude, cache_path)
    if args.json:
        print(json.dumps(rep.to_dict(), indent=2))
    else:
        print(render_table(rep, max(args.top, 1)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
