"""Restore a shipped example through the standard project backup validator."""

from __future__ import annotations

import json
import lzma
import shutil
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .project_backup import restore
from .research.repository import ResearchError

EXAMPLE_ROOT = Path(__file__).with_name("example")
EXAMPLE_BUNDLE = EXAMPLE_ROOT / "warehouse-4"
EXAMPLE_BUNDLE_DE = EXAMPLE_ROOT / "warehouse-4-de"
RESEARCH_PACK = "warehouse-4-research.tar.xz"
RESEARCH_FILE = "research.tar.gz"
MAX_EXAMPLE_RESEARCH_BYTES = 16 * 1024 * 1024


def restore_example(bundle: Path, target: Path) -> dict[str, Any]:
    """Materialize one bundled backup without changing its research snapshot."""
    with TemporaryDirectory(prefix="lixity-example-backup-") as directory:
        staged = Path(directory).resolve() / bundle.name
        shutil.copytree(bundle, staged)
        try:
            manifest = json.loads((staged / "BACKUP.json").read_text(encoding="utf-8"))
            size = manifest["files"][RESEARCH_FILE]["bytes"]
            if type(size) is not int or not 0 < size <= MAX_EXAMPLE_RESEARCH_BYTES:
                raise ValueError("Invalid bundled research size")
            member_name = f"{bundle.name}/research.tar"
            with tarfile.open(bundle.parent / RESEARCH_PACK, "r:xz") as pack:
                member = pack.getmember(member_name)
                if not member.isfile() or member.size != size:
                    raise ValueError("Invalid bundled research entry")
                # The standard restorer detects the tar format from the bytes.
                source = pack.extractfile(member)
                if source is None:
                    raise ValueError("Missing bundled research entry")
                with source, (staged / RESEARCH_FILE).open("xb") as output:
                    shutil.copyfileobj(source, output)
        except (EOFError, lzma.LZMAError, tarfile.TarError, LookupError, TypeError, ValueError) as exc:
            raise ResearchError("Invalid packaged example research") from exc
        return restore(staged, target)
