#!/usr/bin/env python3
"""Package reviewed English and German example backups into a fresh directory."""

from __future__ import annotations

import argparse
import gzip
import io
import json
import shutil
import tarfile
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from lixity.example_backup import (
    EXAMPLE_BUNDLE,
    EXAMPLE_BUNDLE_DE,
    MAX_EXAMPLE_RESEARCH_BYTES,
    RESEARCH_FILE,
    RESEARCH_PACK,
    restore_example,
)


def pack_examples(english: Path, german: Path, destination: Path) -> None:
    with TemporaryDirectory(prefix="lixity-pack-examples-") as work:
        work_root = Path(work).resolve()
        staging = work_root / "example"
        staging.mkdir()
        with tarfile.open(staging / RESEARCH_PACK, "w:xz") as pack:
            for source, name in ((english, EXAMPLE_BUNDLE.name), (german, EXAMPLE_BUNDLE_DE.name)):
                bundle = staging / name
                shutil.copytree(source, bundle, ignore=shutil.ignore_patterns(RESEARCH_FILE))
                marker = bundle / "BACKUP.json"
                manifest = json.loads(marker.read_text(encoding="utf-8"))
                with (source / RESEARCH_FILE).open("rb") as archive:
                    original = {
                        "sha256": sha256(archive.read()).hexdigest(),
                        "bytes": archive.tell(),
                    }
                    if manifest["files"][RESEARCH_FILE] != original:
                        raise ValueError(f"{name} research does not match the backup inventory")
                    archive.seek(0)
                    with gzip.GzipFile(fileobj=archive) as research:
                        content = research.read(MAX_EXAMPLE_RESEARCH_BYTES + 1)
                if len(content) > MAX_EXAMPLE_RESEARCH_BYTES:
                    raise ValueError(f"{name} research exceeds the bundled archive limit")
                member = tarfile.TarInfo(f"{name}/research.tar")
                member.size = len(content)
                pack.addfile(member, io.BytesIO(content))
                manifest["files"][RESEARCH_FILE] = {"sha256": sha256(content).hexdigest(), "bytes": len(content)}
                marker.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for example in (EXAMPLE_BUNDLE, EXAMPLE_BUNDLE_DE):
            restore_example(staging / example.name, work_root / example.name)
        shutil.copytree(staging, destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("english", type=Path)
    parser.add_argument("german", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    pack_examples(args.english, args.german, args.destination)


if __name__ == "__main__":
    main()
