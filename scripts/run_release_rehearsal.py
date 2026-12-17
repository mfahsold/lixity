#!/usr/bin/env python3
"""Run local release journeys and retain comparable evidence for development."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if __package__:
    from .benchmark_pipeline import DEFAULT_CORPUS
    from .build_evidence import build_output_parent, source_state, utc_now, write_build_receipt
    from .check_release import promote_artifacts, source_version
    from .run_browser_suites import diagnostic_counts
    from .technical_debt import generate as generate_debt
else:
    from benchmark_pipeline import DEFAULT_CORPUS
    from build_evidence import build_output_parent, source_state, utc_now, write_build_receipt
    from check_release import promote_artifacts, source_version
    from run_browser_suites import diagnostic_counts
    from technical_debt import generate as generate_debt

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "lixity-release-rehearsal/1"
JOURNEYS = ("manuscript-editor.cjs", "warehouse-author.cjs", "linguistic-reference.cjs", "home-tour.cjs")
STAGES = ("browser", "corpus", "wheel")


def write_receipt(directory: Path, receipt: dict) -> None:
    write_build_receipt(directory / "results.json", receipt)


def run_stage(directory: Path, receipt: dict, name: str, command: list[str], *,
              json_output: Path | None = None,
              lock: threading.Lock | None = None) -> bool:
    def _update_receipt(**updates: object) -> None:
        if lock is not None:
            with lock:
                receipt["stages"][name].update(updates)
                write_receipt(directory, receipt)
        else:
            receipt["stages"][name].update(updates)
            write_receipt(directory, receipt)

    _update_receipt(status="running")
    print(f"Running {name} checks", flush=True)
    started = time.monotonic()
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHON_BIN": sys.executable}
    env.pop("LIXITY_BROWSER_FULL", None)
    status = "failed"
    extra: dict[str, object] = {}
    try:
        outcome = subprocess.run(  # noqa: S603 - fixed checked-in tools, no shell
            [sys.executable, *command], cwd=ROOT, env=env, check=False,
            text=True, stdout=subprocess.PIPE if json_output else None,
        )
        status = "passed" if not outcome.returncode else "failed"
        extra["exit_code"] = outcome.returncode
        if name == "browser" and not outcome.returncode:
            browser_outcomes(directory, require_complete=True)
        if json_output is not None and not outcome.returncode:
            data = json.loads(outcome.stdout)
            if [(item["file"], item["language"]) for item in data["results"]] != list(DEFAULT_CORPUS):
                raise ValueError("The benchmark did not measure every reviewed manuscript")
            json_output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            extra["evidence"] = json_output.name
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        status = "failed"
    finally:
        _update_receipt(status=status, seconds=round(time.monotonic() - started, 3), **extra)
    return status == "passed"


def rehearse(*, jobs: int, tag: str | None, dist: Path | None, skip_wheel: bool,
             expected_commit: str | None = None, output_root: Path | None = None) -> int:
    before = source_state(ROOT)
    if expected_commit is not None and before["commit"] != expected_commit:
        raise ValueError("HEAD changed after the release checks began")
    if dist is not None and before["dirty"]:
        raise ValueError("Promote release artifacts from a clean checkout of the reviewed commit")
    version = source_version(ROOT, tag)
    parent = build_output_parent(ROOT, ROOT / ".artifacts/release-rehearsal", output_root)
    parent.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="run-", dir=parent))
    receipt = {
        "schema_version": SCHEMA, "status": "running", "started_at": utc_now(),
        "version": version, "source": before,
        "fixtures": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                     for name in ("samples/first-look.md", "scripts/example_project.py",
                                  "tests/fixtures/literary_reference.json")},
        "stages": {name: {"status": "not_run"} for name in STAGES},
    }
    browser = receipt["stages"]["browser"]
    browser["evidence"] = "browser/results.json"
    wheel = receipt["stages"]["wheel"]
    target = directory / "dist"
    write_receipt(directory, receipt)
    print(f"Rehearsal evidence: {directory}", flush=True)
    try:
        receipt_lock = threading.Lock()
        with ThreadPoolExecutor(max_workers=2) as pool:
            ui_future = pool.submit(
                run_stage, directory, receipt, "browser", [
                    "scripts/run_browser_suites.py", "--only", *JOURNEYS, "--jobs", str(jobs),
                    "--diagnostics", str(directory / "browser"),
                ], lock=receipt_lock,
            )
            corpus_future = pool.submit(
                run_stage, directory, receipt, "corpus", [
                    "scripts/benchmark_pipeline.py", "--workspace", "--json",
                    "--iterations", "3", "--synthetic-chapters", "0",
                ], json_output=directory / "corpus.json", lock=receipt_lock,
            )
            ui_ok = ui_future.result()
            corpus_ok = corpus_future.result()
        same_state = source_state(ROOT) == before
        receipt["debt_review"] = "unavailable"
        if same_state:
            try:
                generate_debt(ROOT, directory, before, include_results=True)
                receipt["debt_review"] = "debt.json"
            except (OSError, ValueError, SyntaxError, subprocess.CalledProcessError) as exc:
                print(f"Advisory debt review unavailable: {exc}", file=sys.stderr)
        wheel_ok = skip_wheel
        if skip_wheel:
            wheel.update(status="skipped", reason="development run requested without a build")
        elif not (ui_ok and corpus_ok and same_state):
            wheel["reason"] = "browser, corpus or source check did not pass"
        else:
            command = ["scripts/check_release.py", "--build", "--smoke", "--dist", str(target)]
            if tag:
                command.extend(("--tag", tag))
            wheel_ok = run_stage(directory, receipt, "wheel", command)
            if wheel_ok:
                lines = (target / "SHA256SUMS").read_text(encoding="ascii").splitlines()
                receipt["wheel_checksums"] = {filename: digest for digest, filename in map(str.split, lines)}
        after = source_state(ROOT)
        receipt["source_after"] = after
        ok = ui_ok and corpus_ok and wheel_ok and same_state and before == after
        if not same_state or before != after:
            print("The checkout changed during rehearsal.", file=sys.stderr)
        if dist is not None:
            receipt["promotion"] = "not_run"
            if ok:
                try:
                    promote_artifacts(ROOT, target, dist.absolute(), tag)
                except (OSError, ValueError) as exc:
                    print(f"Artifact promotion failed: {exc}", file=sys.stderr)
                    receipt["promotion"] = "failed"
                    ok = False
                else:
                    receipt["promotion"] = "passed"
        receipt["reviewed_commit"] = before["commit"] if ok and not skip_wheel and not before["dirty"] else None
        receipt["status"] = "passed" if ok else "failed"
        return 0 if ok else 1
    finally:
        if receipt["status"] == "running":
            receipt["status"] = "incomplete"
        receipt["finished_at"] = utc_now()
        write_receipt(directory, receipt)
        print(f"Rehearsal {receipt['status']}: {directory / 'results.json'}")


def read_receipt(directory: Path) -> dict:
    data = json.loads((directory / "results.json").read_text(encoding="utf-8"))
    if data["schema_version"] != SCHEMA:
        raise ValueError("Unsupported rehearsal result schema")
    return data


def browser_outcomes(directory: Path, *, require_complete: bool = False) -> dict[str, str]:
    path = directory / "browser" / "results.json"
    if not require_complete and not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    diagnostic_counts(data)
    outcomes = {suite["name"]: suite["status"] for suite in data["suites"]}
    if require_complete:
        missing = [name for name in JOURNEYS if outcomes.get(name) != "passed"]
        if missing or data["status"] != "passed":
            raise ValueError(f"Browser rehearsal {data['status']}. Missing or unsuccessful journeys: {missing}")
    return outcomes


def compare(previous: Path, current: Path) -> None:
    before, after = (read_receipt(directory) for directory in (previous, current))
    for label, data in (("Previous", before), ("Current", after)):
        source = data["source"]
        identity = "reviewed commit" if data.get("reviewed_commit") else "working or unverified tree"
        print(f"{label}: {source['commit'][:12]} ({identity}), Lixity {data['version']}")
    for name in STAGES:
        print(f"{name}: {before['stages'][name]['status']} -> {after['stages'][name]['status']}")
    earlier, later = browser_outcomes(previous), browser_outcomes(current)
    for name in sorted(earlier.keys() | later.keys()):
        old_state, new_state = earlier.get(name, "unavailable"), later.get(name, "unavailable")
        if old_state != new_state or new_state != "passed":
            print(f"  {name}: {old_state} -> {new_state}")
    for fixture in sorted(before["fixtures"].keys() | after["fixtures"].keys()):
        if before["fixtures"].get(fixture) != after["fixtures"].get(fixture):
            print(f"Fixture changed: {fixture}")
    if any(data["stages"]["corpus"]["status"] != "passed" for data in (before, after)):
        print("Corpus comparison unavailable: both runs need a completed corpus check.")
        return
    old, new = (json.loads((directory / "corpus.json").read_text(encoding="utf-8"))
                for directory in (previous, current))
    compatible = all(old.get(key) == new.get(key) for key in
                     ("python", "machine", "platform", "mode", "iterations"))
    if not compatible:
        print("Timing comparison unavailable: benchmark environments or settings differ.")
    else:
        print("Use timing deltas from the same machine and comparable load.")
    old_cases = {(item["file"], item["language"]): item for item in old["results"]}
    for item in new["results"]:
        key = (item["file"], item["language"])
        baseline = old_cases.get(key)
        label = f"{key[0]} ({key[1]})"
        if baseline is None or item["source_sha256"] != baseline["source_sha256"]:
            print(f"{label}: input changed or has no baseline.")
            continue
        print(f"{label}: result digest {'unchanged' if item['digests'] == baseline['digests'] else 'changed'}")
        if compatible:
            for stage, value in item["median_ms"].items():
                if stage in baseline["median_ms"]:
                    previous_ms = baseline["median_ms"][stage]
                    print(f"  {stage}: {previous_ms:.2f} -> {value:.2f} ms ({value - previous_ms:+.2f} ms)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=2, help="Browser workers")
    parser.add_argument("--tag", help="Version tag when rehearsing a prepared release")
    parser.add_argument("--expected-commit", help="Commit recorded before the full source checks")
    parser.add_argument("--dist", type=Path, help="Promote checksummed artifacts to this directory")
    parser.add_argument("--output-root", type=Path,
                        help="Evidence root (overrides LIXITY_BUILD_OUTPUT_ROOT)")
    parser.add_argument("--skip-wheel", action="store_true", help="Run the source journeys and corpus only")
    parser.add_argument("--compare", nargs=2, metavar=("PREVIOUS", "CURRENT"), type=Path,
                        help="Compare two recorded runs without starting checks")
    args = parser.parse_args()
    if args.jobs < 1 or (args.skip_wheel and args.dist is not None):
        parser.error("Use a positive worker count and request a build when specifying --dist")
    try:
        if args.compare:
            compare(*args.compare)
            return 0
        return rehearse(jobs=args.jobs, tag=args.tag, dist=args.dist, skip_wheel=args.skip_wheel,
                        expected_commit=args.expected_commit, output_root=args.output_root)
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, TypeError) as exc:
        print(f"Release rehearsal failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
