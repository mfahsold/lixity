#!/usr/bin/env python3
"""Generate or check the Rust notices shipped with native Lixity packages."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

DESKTOP = Path(__file__).resolve().parents[1]
NOTICE = DESKTOP / "THIRD_PARTY_NOTICES.txt"
INPUTS = ("Cargo.lock", "Cargo.toml", "src-tauri/Cargo.toml", "deny.toml", "notice-supplements.json")
GENERATOR = "cargo-about 0.9.3"


def fingerprint() -> str:
    digest = hashlib.sha256()
    for name in INPUTS:
        digest.update(name.encode() + b"\0" + (DESKTOP / name).read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


def header() -> str:
    return (
        "Lixity Desktop — Third-party Rust notices\n"
        "Dependency inputs SHA-256: " + fingerprint() + "\n"
        "Generated with " + GENERATOR + " from the locked workspace across platforms.\n"
        "This inventory can include dependencies for other platforms and build steps.\n\n"
    )


def check_notices() -> None:
    if NOTICE.read_text(encoding="utf-8").split("\n\n", 1)[0] != header().strip():
        raise ValueError("Desktop Rust notices are stale. Run desktop/scripts/generate_third_party_notices.py.")


def generate(executable: str) -> None:
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib

    version = subprocess.check_output([executable, "--version"], text=True).strip()  # noqa: S603
    if version != GENERATOR:
        raise ValueError(f"Expected {GENERATOR}, got {version}")
    policy = tomllib.loads((DESKTOP / "deny.toml").read_text(encoding="utf-8"))["licenses"]
    with tempfile.TemporaryDirectory(prefix="lixity-rust-notices-") as temp:
        config = Path(temp) / "about.toml"
        config.write_text("accepted = " + json.dumps(policy["allow"]) + "\n", encoding="utf-8")
        raw = subprocess.check_output([  # noqa: S603
            executable, "generate", "--locked", "--fail", "--format", "json",
            "--manifest-path", str(DESKTOP / "Cargo.toml"), "--config", str(config),
        ], text=True, cwd=DESKTOP)
    inventory = json.loads(raw)
    supplements = json.loads((DESKTOP / "notice-supplements.json").read_text(encoding="utf-8"))
    supplemented = {crate for entry in supplements for crate in entry["crates"]}
    sections = []
    for license_record in inventory["licenses"]:
        crates = sorted({
            f"{item['crate']['name']} {item['crate']['version']}"
            for item in license_record["used_by"] if item["crate"]["source"] is not None
        })
        if crates:
            if not license_record["source_path"] and license_record["id"] in {"MIT", "BSD-2-Clause", "BSD-3-Clause", "ISC"}:
                missing = sorted(set(crates) - supplemented)
                if missing:
                    raise ValueError(f"Review upstream copyright notices missing from package metadata: {', '.join(missing)}")
            sections.append((
                license_record["id"], ", ".join(crates), license_record["text"].replace("\r\n", "\n"),
            ))
    for crate in inventory["crates"]:
        package = crate["package"]
        if package["source"] is None:
            continue
        directory = Path(package["manifest_path"]).parent
        sections.extend(
            (path.name, f"{package['name']} {package['version']}", path.read_text(encoding="utf-8"))
            for path in directory.iterdir()
            if path.is_file() and re.fullmatch(r"notice(?:\.(?:txt|md|rst))?", path.name, re.IGNORECASE)
        )
    rendered = [header()]
    for kind, crates, body in sorted(sections):
        rendered.append(f"{'=' * 72}\n{kind}\n{crates}\n\n{body.rstrip()}\n\n")
    for supplement in supplements:
        covered = "\n".join(f"{crate} — {url}" for crate, url in sorted(supplement["crates"].items()))
        rendered.append(f"{'=' * 72}\nSupplemental upstream notice\n{covered}\n\n{supplement['text'].rstrip()}\n\n")
    text = "\n".join(line.rstrip() for line in "".join(rendered).splitlines()).rstrip() + "\n"
    NOTICE.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check the committed dependency fingerprint offline")
    parser.add_argument("--cargo-about", default="cargo-about")
    args = parser.parse_args()
    if args.check:
        check_notices()
    else:
        generate(args.cargo_about)
        check_notices()


if __name__ == "__main__":
    main()
