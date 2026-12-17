"""Local review queue for Lixity product code. Never retain source excerpts."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from .build_evidence import source_state, utc_now
    from .run_browser_suites import diagnostic_counts
else:
    from build_evidence import source_state, utc_now
    from run_browser_suites import diagnostic_counts

ROOT = Path(__file__).resolve().parents[1]
TREES = ("src/lixity", "desktop/src-tauri/src")
FLOWS = {
    "manuscript-editor.cjs": "Edit and recover a draft",
    "project-history.cjs": "Open a project",
    "workbench.cjs": "Desktop exports",
    "nda-draft.cjs": "Save an agreement",
    "audio-loading.cjs": "Retry audio studio loading",
    "audio-recording-diagnostics.cjs": "Recording and cancellation",
    "warehouse-author.cjs": "Author revision",
    "linguistic-reference.cjs": "Language evidence",
    "home-tour.cjs": "First visit",
}
RULES = (
    "broad suppression",
    "typed pass",
    "empty catch",
    "empty rejection",
    "ignored Rust result",
    "long function",
    "branch-heavy function",
    "duplicate block",
)
JS = re.compile(
    r"\bcatch\s*(?:(\(\s*(?:async\s+)?(?:function\s*\([^)]*\)|(?:\([^)]*\)|\w+)\s*=>))"
    r"|(?:\([^)]*\))?)\s*\{\s*\}"
)
DECL = re.compile(r"^(\s*)(?:(?:pub(?:\(crate\))?|async|unsafe)\s+)*(?:function|fn)\s+(\w+)\b")


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def scan(path, text):
    """Return small records keyed by rule and stable local context."""
    lines = text.splitlines()
    hits = []
    occurrences = Counter()

    def add(rule, line, owner, context, value=None):
        key = digest(str((path, rule, owner, context)))
        occurrences[key] += 1
        hits.append(
            {
                "id": f"{key}:{occurrences[key]}",
                "rule": rule,
                "path": path,
                "line": line,
                "owner": owner,
                "value": value,
            }
        )

    def function(name, start, end, branches):
        length = end - start + 1
        if length > 100:
            add("long function", start, name, "", length)
        if branches > 15:
            add("branch-heavy function", start, name, "", branches)

    if path.endswith(".py"):

        class Visitor(ast.NodeVisitor):
            owner = ""

            def scoped(self, node):
                outer = self.owner
                self.owner = f"{outer}.{node.name}".strip(".")
                self.generic_visit(node)
                self.owner = outer

            visit_ClassDef = scoped

            def visit_FunctionDef(self, node):
                name = f"{self.owner}.{node.name}".strip(".")
                decisions = (
                    ast.If,
                    ast.IfExp,
                    ast.For,
                    ast.AsyncFor,
                    ast.While,
                    ast.ExceptHandler,
                    ast.match_case,
                    ast.comprehension,
                )
                branches = sum(isinstance(n, decisions) for n in ast.walk(node))
                function(name, node.lineno, node.end_lineno, branches)
                self.scoped(node)

            visit_AsyncFunctionDef = visit_FunctionDef

            def visit_Try(self, node):
                for handler in node.handlers:
                    if len(handler.body) == 1 and isinstance(handler.body[0], ast.Pass):
                        broad = handler.type is None or any(
                            isinstance(n, ast.Name) and n.id in ("Exception", "BaseException")
                            for n in ast.walk(handler.type)
                        )
                        add(
                            "broad suppression" if broad else "typed pass",
                            handler.lineno,
                            self.owner,
                            ast.dump(handler) + ast.dump(node.body[0]),
                        )
                self.generic_visit(node)

            visit_TryStar = visit_Try

            def visit_Call(self, node):
                fn = node.func
                if (getattr(fn, "id", None) or getattr(fn, "attr", None)) == "suppress" and any(
                    isinstance(arg, ast.Name) and arg.id in ("Exception", "BaseException") for arg in node.args
                ):
                    add("broad suppression", node.lineno, self.owner, ast.dump(node))
                self.generic_visit(node)

        Visitor().visit(ast.parse(text, filename=path))
    else:
        owners = {}
        for i, line in enumerate(lines):
            match = DECL.match(line)
            if not match:
                continue
            indent, name = match.groups()
            if "}" in line or line.rstrip().endswith(";"):
                continue
            for j in range(i + 1, len(lines)):
                if lines[j].rstrip() == indent + "}":
                    body = [s.strip() for s in lines[i + 1 : j] if s.strip() and not s.lstrip().startswith("//")]
                    branches = sum(len(re.findall(r"\b(?:if|for|while|case|catch|match)\b", s)) for s in body)
                    function(name, i + 1, j + 1, branches)
                    owners.update(dict.fromkeys(range(i, j + 1), name))
                    break
        if path.endswith(".rs"):
            for i, line in enumerate(lines):
                if re.match(r"\s*let\s+_\s*=", line):
                    add("ignored Rust result", i + 1, owners.get(i, ""), line.strip())
        else:
            for match in JS.finditer(text):
                i = text.count("\n", 0, match.start())
                add(
                    "empty rejection" if match[1] else "empty catch",
                    i + 1,
                    owners.get(i, ""),
                    (lines[i - 1].strip() if i and lines[i].lstrip().startswith("}") else "") + lines[i].strip(),
                )
    # Hash windows once per blob. Never include a matched excerpt in the report.
    comment = "#" if path.endswith(".py") else "//"
    code = [(i, s.strip()) for i, s in enumerate(lines, 1) if s.strip() and not s.lstrip().startswith(comment)]
    windows = []
    for i in range(len(code) - 11):
        block = "\n".join(line for _, line in code[i : i + 12])
        if len(block) >= 180:
            windows.append((digest(block), code[i][0], i))
    return hits, windows


def duplicates(files, cache):
    """Report each matching location once per contiguous chain of matching windows."""
    locations = defaultdict(list)
    for name, sha in files.items():
        for key, line, index in cache[name, sha][1]:
            locations[key].append((name, line, index))
    seen = {}
    occurrences = Counter()
    for key, matches in locations.items():
        if len(matches) > 1:
            for name, _, index in matches:
                seen[name, index] = key
    for key, matches in locations.items():
        if len(matches) < 2:
            continue
        prior = {seen.get((name, index - 1)) for name, _, index in matches}
        if None not in prior and len(prior) == 1:
            continue
        for name, line, _ in matches:
            occurrences[name, key] += 1
            yield {
                "id": digest(f"{name}:{key}:{occurrences[name, key]}"),
                "rule": "duplicate block",
                "path": name,
                "line": line,
                "owner": "",
                "value": key,
            }


def product(path):
    return (
        path.endswith((".py", ".js", ".rs"))
        and not path.endswith(".min.js")
        and not ({"vendor", "private", "confidential"} & set(Path(path).parts))
    )


def git(root, *args, data=None):
    binary = shutil.which("git")
    if not binary:
        raise ValueError("Git is required")
    return subprocess.run(  # noqa: S603 - fixed Git queries, resolved commit IDs
        [binary, *args], cwd=root, input=data, stdout=subprocess.PIPE, check=True
    ).stdout


def snapshot(root, revision, cache):
    files = {}
    if revision:
        for record in git(root, "ls-tree", "-rz", revision, "--", *TREES).split(b"\0"):
            if not record:
                continue
            meta, name = record.decode().split("\t", 1)
            if product(name) and meta.startswith("100"):
                files[name] = meta.split()[2]
        missing = [(name, sha) for name, sha in files.items() if (name, sha) not in cache]
        if missing:
            blobs = git(root, "cat-file", "--batch", data="".join(sha + "\n" for _, sha in missing).encode())
            offset = 0
            for name, sha in missing:
                end = blobs.index(b"\n", offset)
                size = int(blobs[offset:end].split()[2])
                cache[name, sha] = scan(name, blobs[end + 1 : end + 1 + size].decode())
                offset = end + size + 2
    else:
        for name in (
            git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *TREES)
            .decode()
            .split("\0")
        ):
            file = root / name
            if product(name) and not file.is_symlink() and file.is_file():
                raw = file.read_bytes()
                sha = hashlib.sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()
                files[name] = sha
                if (name, sha) not in cache:
                    cache[name, sha] = scan(name, raw.decode())
    hits = [h for item in files.items() for h in cache[item][0]]
    hits.extend(duplicates(files, cache))
    return len(files), {h["id"]: h for h in hits}


def compare(current, baseline, history):
    """Match occurrences one-to-one and stop the age clock at a gap."""
    remaining = set(current)
    seen = {}
    for revision, day, findings in history:
        remaining.intersection_update(findings)
        if not remaining:
            break
        for key in remaining:
            seen[key] = (revision, day)
    rows = []
    for key in sorted(current.keys() | baseline.keys()):
        row = dict(current.get(key) or baseline[key])
        row["change"] = "removed" if key not in current else "existing" if key in baseline else "added"
        row["baseline_value"] = baseline[key]["value"] if key in baseline else None
        row["oldest_observed"], row["since"] = seen.get(key, (None, None))
        rows.append(row)
    return sorted(rows, key=lambda r: (r["change"], RULES.index(r["rule"]), r["path"], r["line"]))


def journeys(root, directory, include_results):
    path = directory / "browser/results.json"
    outcomes = {}
    if include_results and path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        try:
            diagnostic_counts(data)
        except (KeyError, TypeError) as exc:
            raise ValueError("Malformed browser evidence") from exc
        outcomes = {s["name"]: s["status"] for s in data["suites"]}
    return [
        {
            "flow": flow,
            "suite": name,
            "status": outcomes.get(name, "not_run") if (root / "tests/browser" / name).is_file() else "missing",
        }
        for name, flow in FLOWS.items()
    ]


def review_warnings(rows):
    """Prioritize new failure boundaries, then structural additions and growth."""
    warnings = []
    for row in rows:
        rule = row["rule"]
        if row["change"] == "added":
            reason = "added"
        elif (
            row["change"] == "existing"
            and rule in ("long function", "branch-heavy function")
            and row["value"] > row["baseline_value"]
        ):
            reason = "grew"
        else:
            continue
        warnings.append({
            "id": row["id"],
            "reason": reason,
            "category": "structure" if rule in (
                "long function", "branch-heavy function", "duplicate block"
            ) else "handling",
            "message": f"{row['path']}:{row['line']} {reason} {rule}"
            + (f" ({row['baseline_value']} -> {row['value']})" if reason == "grew" else ""),
        })
    return sorted(warnings, key=lambda w: (w["category"], w["message"]))


def markdown(report):
    rows = report["findings"]
    lines = [
        "# Lixity technical debt review",
        "",
        f"Source `{report['source']['commit'][:12]}`"
        + (" + local edits" if report["source"]["dirty"] else "")
        + f" | Base `{report['base'][:12]}` | {report['files']} product files",
        "",
        "These are review candidates. Removal means a pattern disappeared. Verify the effect in its caller.",
        "",
        "| Signal | Current | Added | Removed | Existing |",
        "|---|---:|---:|---:|---:|",
    ]
    for rule in RULES:
        c = Counter(r["change"] for r in rows if r["rule"] == rule)
        lines.append(
            f"| {rule} | {c['added'] + c['existing']} | {c['added']} | {c['removed']} | {c['existing']} |"
        )
    if report["warnings"]:
        lines += ["", "## Review first", "",
                  "Trace failures to the caller. Check new boundaries against the original behavior.", ""]
        lines.extend(f"- `{warning['message']}`" for warning in report["warnings"])
    lines += [
        "",
        "## Product history",
        "",
        "Newest first. Counts can overlap within one function.",
        "",
        "| Commit | Date | " + " | ".join(RULES) + " |",
        "|---|---|" + "---:|" * len(RULES),
    ]
    for snapshot_row in report["history"]:
        values = " | ".join(str(snapshot_row["counts"].get(rule, 0)) for rule in RULES)
        lines.append(f"| `{snapshot_row['commit'][:10]}` | {snapshot_row['date']} | {values} |")
    lines += ["", "## Largest functions", "", "| Location | Owner | Physical lines |", "|---|---|---:|"]
    large = (r for r in rows if r["rule"] == "long function" and r["change"] != "removed")
    for row in sorted(large, key=lambda r: -r["value"])[:10]:
        lines.append(f"| `{row['path']}:{row['line']}` | `{row['owner']}` | {row['value']} |")
    lines += [
        "",
        "## Critical journeys",
        "",
        "Suite outcomes in this run. No statement about line coverage.",
        "",
        "| Journey | Suite | Result |",
        "|---|---|---|",
    ]
    for item in report["journeys"]:
        lines.append(f"| {item['flow']} | `{item['suite']}` | {item['status']} |")
    lines += [
        "",
        "## Review queue",
        "",
        f"Dates show the oldest continuous observation in {report['history_depth']} product revisions. "
        "A dash means no committed observation of a current finding. Removed locations refer to the base.",
        "",
        "| Change | Signal | Location | Owner | Base → now | Observed since |",
        "|---|---|---|---|---|---|",
    ]

    def display(value):
        return str(value)[:12] if value is not None else "–"

    for row in rows:
        value = row["value"] if row["change"] != "removed" else None
        lines.append(
            f"| {row['change']} | {row['rule']} | `{row['path']}:{row['line']}` | "
            f"`{row['owner'] or '—'}` | {display(row['baseline_value'])} → {display(value)} | "
            f"{row['since'] or '–'} |"
        )
    return "\n".join(lines) + "\n"


def generate(root, directory, source, base=None, depth=12, *, include_results=False):
    cache = {}
    head = source["commit"]
    history = git(root, "log", "--first-parent", "--format=%H %cs", f"-{depth}", head, "--", *TREES)
    samples = [line.split() for line in history.decode().splitlines()]
    if base:
        base = git(root, "rev-parse", "--verify", "--end-of-options", base + "^{commit}").decode().strip()
    elif source["dirty"]:
        base = head
    else:
        parents = git(root, "rev-list", "--parents", "-1", head).decode().split()
        base = parents[1] if len(parents) > 1 else head
    _, baseline = snapshot(root, base, cache)
    files, current = snapshot(root, None if source["dirty"] else head, cache)
    if not files:
        raise ValueError("No product files found")
    history_rows = []
    observed = []
    for rev, day in samples:
        _, past = snapshot(root, rev, cache)
        observed.append((rev, day, past))
        history_rows.append({"commit": rev, "date": day, "counts": Counter(h["rule"] for h in past.values())})
    findings = compare(current, baseline, observed)
    report = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "source": source,
        "base": base,
        "files": files,
        "history_depth": len(samples),
        "history": history_rows,
        "findings": findings,
        "warnings": review_warnings(findings),
        "journeys": journeys(root, directory, include_results),
    }
    if source_state(root) != source:
        raise ValueError("Source changed during review. Repeat the check.")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "debt.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (directory / "debt.md").write_text(markdown(report), encoding="utf-8")
    counts = Counter(item["change"] for item in findings)
    print(
        f"Debt review +{counts['added']} -{counts['removed']} ({counts['existing']} existing) "
        f"in {directory / 'debt.md'}",
        flush=True,
    )
    warnings = report["warnings"]
    for warning in warnings[:10]:
        print(f"warning: {warning['message']}", file=sys.stderr)
    if len(warnings) > 10:
        print(f"{len(warnings) - 10} more warnings in debt.md", file=sys.stderr)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="Compare against a Git commit or tag")
    parser.add_argument("--depth", type=int, default=12, help="Number of product revisions to inspect")
    parser.add_argument("--verify", action="store_true", help="Run the critical browser journeys first")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--fail-on", choices=("handling", "all"),
                        help="Fail on new error-handling signals or all warnings including growth")
    args = parser.parse_args()
    if args.depth < 1 or args.jobs < 1:
        parser.error("Depth and jobs must be positive")
    parent = ROOT / ".artifacts" / "technical-debt"
    parent.mkdir(parents=True, exist_ok=True)
    source = source_state(ROOT)
    directory = Path(tempfile.mkdtemp(prefix="run-", dir=parent)) if args.verify else parent
    code = 0
    if args.verify:
        code = subprocess.call(  # noqa: S603 - fixed local suite list
            [
                sys.executable,
                "scripts/run_browser_suites.py",
                "--only",
                *FLOWS,
                "--jobs",
                str(args.jobs),
                "--diagnostics",
                str(directory / "browser"),
            ],
            cwd=ROOT,
        )
    report = generate(ROOT, directory, source, args.base, args.depth, include_results=args.verify)
    failed = args.verify and any(i["status"] != "passed" for i in report["journeys"])
    flagged = any(args.fail_on in ("all", w["category"]) for w in report["warnings"])
    return code or int(failed or flagged)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, SyntaxError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Technical debt review unavailable: {exc}")
