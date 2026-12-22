#!/usr/bin/env python3
"""Download and attest hosted desktop candidate inventories for native QA."""

import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

WORKFLOW = ".github/workflows/desktop-release.yml"
TARGETS = {
    "windows": ("Windows-64-bit", "x86_64-pc-windows-msvc"),
    "linux": ("Linux-64-bit", "x86_64-unknown-linux-gnu"),
}
RUN_ID = re.compile(r"[1-9][0-9]+")
SOURCE_SHA = re.compile(r"[a-f0-9]{40}")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def gh(args: list[str], failure: str, *, capture: bool = False) -> str:
    binary = shutil.which("gh")
    if binary is None:
        raise ValueError("GitHub CLI is required to fetch desktop candidates")
    try:
        result = subprocess.run(  # noqa: S603 - fixed GitHub CLI verbs and argv
            [str(Path(binary).resolve()), *args], check=True, encoding="utf-8", timeout=120,
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise ValueError(failure) from None
    return result.stdout or ""


def verified_run_source(repository: str, run_id: str) -> str:
    failure = "Select a successful desktop-release run from this repository on main"
    try:
        run = json.loads(gh(["api", f"repos/{repository}/actions/runs/{run_id}"],
                            "Could not read the desktop-release run metadata", capture=True))
    except json.JSONDecodeError:
        raise ValueError(failure) from None
    if not isinstance(run, dict):
        raise ValueError(failure)
    origin, revision = run.get("head_repository"), run.get("head_sha")
    if (run.get("path") != WORKFLOW or not isinstance(origin, dict) or origin.get("full_name") != repository
            or run.get("head_branch") != "main" or run.get("status") != "completed"
            or run.get("conclusion") != "success" or not isinstance(revision, str)
            or not SOURCE_SHA.fullmatch(revision)):
        raise ValueError(failure)
    return revision


def fetch_inventory(repository: str, target: str, run_id: str, source: str, directory: Path) -> None:
    archive, triple = TARGETS[target]
    gh(["run", "download", run_id, "--repo", repository, "--name", f"Lixity-Desktop-{archive}",
        "--dir", str(directory)], "Could not download the desktop installer inventory")
    manifest = directory / f"desktop-artifacts-{triple}.json"
    gh(["attestation", "verify", str(manifest), "--repo", repository,
        "--signer-workflow", f"{repository}/{WORKFLOW}", "--source-ref", "refs/heads/main",
        "--source-digest", source, "--deny-self-hosted-runners"],
       "Desktop installer inventory attestation verification failed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--baseline", default="")
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    repository, outputs = os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GITHUB_OUTPUT")
    if not REPOSITORY.fullmatch(repository) or not outputs:
        parser.error("Set GITHUB_REPOSITORY and GITHUB_OUTPUT")
    if not RUN_ID.fullmatch(args.candidate) or (args.baseline and not RUN_ID.fullmatch(args.baseline)):
        parser.error("Enter a desktop-release run ID")
    if args.candidate == args.baseline:
        parser.error("Select different candidate and baseline runs")
    try:
        revision = verified_run_source(repository, args.candidate)
        baseline = verified_run_source(repository, args.baseline) if args.baseline else ""
        if revision == baseline:
            raise ValueError("Select different source revisions for the transition")
        fetch_inventory(repository, args.target, args.candidate, revision,
                        args.output_root / f"{args.target}-candidate")
        if args.baseline:
            fetch_inventory(repository, args.target, args.baseline, baseline,
                            args.output_root / f"{args.target}-baseline")
        with Path(outputs).open("a", encoding="utf-8", newline="\n") as output:
            output.write(f"revision={revision}\nbaseline_revision={baseline}\n")
    except OSError:
        parser.exit(1, "Could not write desktop QA outputs\n")
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
