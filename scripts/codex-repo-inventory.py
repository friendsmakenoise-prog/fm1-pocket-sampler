#!/usr/bin/env python3
"""Read-only FM-1 repository inventory. No deletes, moves, Git changes or devices.

Usage: python3 scripts/codex-repo-inventory.py
Optional: python3 scripts/codex-repo-inventory.py --json docs/codex/repo-inventory.json
The optional --json is the ONLY path this script writes and requires an explicit flag.
"""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys


def git(args: list[str], root: Path | None = None) -> bytes:
    command = ["git"] + args
    return subprocess.check_output(command, cwd=root, stderr=subprocess.PIPE)


def inventory(root: Path) -> dict:
    paths = [Path(p.decode("utf-8", errors="replace"))
             for p in git(["ls-files", "-z"], root).split(b"\0") if p]
    ext: Counter[str] = Counter()
    top: Counter[str] = Counter()
    total_bytes = 0
    unreadable = []
    largest = []
    root_readmes = []
    root_overlay = []
    python_caches = []
    for rel in paths:
        f = root / rel
        size = 0
        try:
            if f.is_file():
                size = f.stat().st_size
        except OSError:
            unreadable.append(str(rel))
        total_bytes += size
        top[rel.parts[0]] += 1
        ext[rel.suffix.lower() or "[no extension]"] += 1
        if len(rel.parts) == 1 and rel.name.upper().startswith("README"):
            root_readmes.append(str(rel))
        if len(rel.parts) == 1 and rel.name.upper().startswith("BETA") and "OVERLAY" in rel.name.upper():
            root_overlay.append(str(rel))
        if "__pycache__" in rel.parts or rel.suffix == ".pyc":
            python_caches.append(str(rel))
        if size:
            largest.append((size, str(rel)))
    return {
        "purpose": "READ-ONLY INVENTORY; not a deletion list",
        "repo": str(root),
        "tracked_files": len(paths),
        "tracked_bytes_present_in_worktree": total_bytes,
        "extension_counts": dict(ext.most_common()),
        "top_level_counts": dict(top.most_common()),
        "root_readme_count": len(root_readmes),
        "root_overlay_count": len(root_overlay),
        "tracked_pycache_candidates": python_caches,
        "largest_tracked_files_present": [
            {"path": path, "bytes": size}
            for size, path in sorted(largest, reverse=True)[:25]],
        "unreadable_tracked_paths": unreadable,
        "warnings": [
            "Historical README/OVERLAY counts are not evidence of obsolescence.",
            "No file is safe to delete without dependency, test and recovery checks.",
            "Git-listed paths can include missing checkout files; size reflects current worktree."
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", metavar="PATH", type=Path, help="Explicitly write a JSON report relative to repo root")
    args = parser.parse_args()
    try:
        root = Path(git(["rev-parse", "--show-toplevel"]).decode().strip()).resolve()
        stats = inventory(root)
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"Unable to inspect Git checkout: {exc}", file=sys.stderr)
        return 2
    print("FM-1 READ-ONLY REPOSITORY INVENTORY")
    print(f"Root: {root}")
    print(f"Tracked paths: {stats['tracked_files']:,}")
    print(f"Present tracked data: {stats['tracked_bytes_present_in_worktree']/1_048_576:.1f} MiB")
    print(f"Root README files: {stats['root_readme_count']}")
    print(f"Root BETA*OVERLAY files: {stats['root_overlay_count']}")
    print(f"Tracked Python cache paths: {len(stats['tracked_pycache_candidates'])}")
    print("Largest tracked files:")
    for entry in stats["largest_tracked_files_present"][:8]:
        print(f"  {entry['bytes']/1_048_576:7.1f} MiB  {entry['path']}")
    if args.json:
        output = (root / args.json).resolve()
        if not output.is_relative_to(root):
            parser.error("--json path must remain inside the repository")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
        print(f"Report written (explicit --json): {output}")
    else:
        print("No files changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
