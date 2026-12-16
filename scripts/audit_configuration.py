"""List review candidates in tracked sources. Never print source text or literal values."""

from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# This is a review queue. Syntax alone cannot distinguish policy from an invariant.
LANGUAGE = re.compile(r"""(?:==?=?|!=?=?|case|matches!)\s*['"][a-z]{2}(?:[-_][A-Za-z]+)?['"]""")
LIMIT = re.compile(r"(?:[<>]=?|[!=]==?)\s*-?\d+(?:\.\d+)?\b")
TIMER = re.compile(r"(?:setTimeout|setInterval|from_millis|from_secs)\(.*?\b\d+\b")
SUFFIXES = {".py", ".js", ".cjs", ".rs", ".sh", ".ps1", ".html", ".template", ".lean", ".ts"}


def candidates(path: Path, source: str) -> list[tuple[int, str]]:
    hits: set[tuple[int, str]] = set()
    if path.suffix == ".py":
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Compare):
                for arg in (node.left, *node.comparators):
                    if (
                        isinstance(arg, ast.Constant)
                        and type(arg.value) in (float, int)
                        and arg.value not in (0, 1)
                    ):
                        hits.add((node.lineno, "numeric comparison"))
            elif (
                isinstance(node, (ast.List, ast.Set, ast.Tuple))
                and len(node.elts) > 1
                and all(
                    isinstance(item, ast.Constant) and isinstance(item.value, str)
                    for item in node.elts
                )
            ):
                hits.add((node.lineno, "string collection"))
    for number, line in enumerate(source.splitlines(), 1):
        if line.lstrip().startswith(("#", "//", "--")):
            continue
        if LANGUAGE.search(line):
            hits.add((number, "possible language branch"))
        if path.suffix != ".py":
            if LIMIT.search(line):
                hits.add((number, "numeric comparison"))
            if TIMER.search(line):
                hits.add((number, "timer"))
    return sorted(hits)


def scope(name: str) -> str:
    if "/vendor/" in name:
        return "vendor"
    if name.startswith(("docs/demo/", "docs/examples/")):
        return "generated examples"
    return name.split("/")[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json", action="store_true", help="Include every location for local review"
    )
    args = parser.parse_args()
    git = shutil.which("git")
    if not git:
        parser.error("Git is required")
    files = subprocess.check_output([git, "ls-files", "-z"], cwd=ROOT).decode().split("\0")  # noqa: S603 - fixed Git arguments
    scanned = Counter()
    hits = []
    for name in files:
        path = ROOT / name
        if path.suffix not in SUFFIXES or path.is_symlink():
            continue
        scanned[path.suffix] += 1
        for line, kind in candidates(path, path.read_text(encoding="utf-8")):
            hits.append({"scope": scope(name), "path": name, "line": line, "kind": kind})
    if args.json:
        print(json.dumps({"scanned": scanned, "candidates": hits}, indent=2))
    else:
        print("Scanned files by extension", dict(scanned))
        print("Review candidates by category", dict(Counter(hit["kind"] for hit in hits)))
        print("Review candidates by scope", dict(Counter(hit["scope"] for hit in hits)))


if __name__ == "__main__":
    main()
