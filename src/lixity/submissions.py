"""Private, content-addressed snapshots of explicitly prepared PDF submissions."""

from __future__ import annotations

import hashlib
import heapq
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import _json
from .io import FileUtils

Digest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
MAX_PDF_BYTES = 100 * 1024 * 1024
HISTORY_LIMIT = 50


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Requirements(BaseModel):
    """The recipient and the author's interpretation of their instructions."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, str_strip_whitespace=True)

    recipient: str = Field(min_length=1, max_length=160)
    pages: int = Field(ge=1)
    instructions: str = Field(max_length=2000)
    synopsis_required: bool


class Submission(BaseModel):
    """Private receipt. Only the PDFs are available for individual download."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    prepared: str
    requirements: Requirements
    source_sha256: Digest
    project_token: Digest
    sample_sha256: Digest
    synopsis_sha256: Digest | None

    def key(self) -> str:
        # Preparing identical materials reuses their original timestamp.
        return digest(_json.dumps_bytes(self.model_dump(exclude={"prepared"}), sort_keys=True))


class SubmissionHistory:
    """One local history per project-relative manuscript, across content revisions."""

    def __init__(self, root: Path, source: Path):
        self.root = root.resolve(strict=True)
        relative = source.resolve(strict=True).relative_to(self.root)
        self.document = digest(relative.as_posix().encode("utf-8"))

    def _directory(self, *, create: bool = False) -> Path:
        path = self.root
        for name in (".lixity", "submissions", self.document):
            path /= name
            if path.is_symlink() or path.resolve() != path:
                raise ValueError("Unsafe submission directory")
            if create:
                path.mkdir(mode=0o700, exist_ok=True)
        return path

    def _read(self, key: str) -> tuple[Path, Submission]:
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            raise ValueError("Invalid submission identifier")
        folder = self._directory() / key
        if folder.is_symlink() or folder.resolve(strict=True) != folder:
            raise ValueError("Unsafe submission path")
        raw = FileUtils.read_bounded_regular_bytes(folder / "receipt.json", maximum=32_768, nofollow=True)[0]
        item = Submission.model_validate(_json.loads(raw))
        if item.key() != key:
            raise ValueError("Submission receipt changed")
        return folder, item

    def entries(self) -> tuple[list[dict[str, object]], bool]:
        directory = self._directory()
        if not directory.exists():
            return [], False
        candidates = heapq.nlargest(
            HISTORY_LIMIT + 1,
            ((p.lstat().st_mtime_ns, p.name) for p in directory.iterdir() if re.fullmatch(r"[a-f0-9]{64}", p.name)),
        )
        return [self._entry(key) for _, key in candidates[:HISTORY_LIMIT]], len(candidates) > HISTORY_LIMIT

    def _entry(self, key: str) -> dict[str, object]:
        try:
            _, item = self._read(key)
        except (OSError, ValueError):
            # An unreadable record must not hide a different recipient's files.
            return {"id": key, "unavailable": True}
        return {"id": key, **item.model_dump()}

    def download(self, key: str, part: Literal["sample", "synopsis"]) -> bytes:
        folder, item = self._read(key)
        expected = item.sample_sha256 if part == "sample" else item.synopsis_sha256
        if not expected or part not in ("sample", "synopsis"):
            raise ValueError("Unknown submission document")
        data = FileUtils.read_bounded_regular_bytes(folder / f"{part}.pdf", maximum=MAX_PDF_BYTES, nofollow=True)[0]
        if digest(data) != expected or not data.startswith(b"%PDF-"):
            raise ValueError("Submission PDF changed")
        return data

    def retain(
        self, requirements: Requirements, source_sha256: str, project_token: str,
        sample: bytes, synopsis: bytes | None,
    ) -> str:
        if requirements.synopsis_required and synopsis is None:
            raise ValueError("A synopsis is required")
        item = Submission(
            prepared=datetime.now(timezone.utc).isoformat(),
            requirements=requirements, source_sha256=source_sha256, project_token=project_token,
            sample_sha256=digest(sample), synopsis_sha256=digest(synopsis) if synopsis is not None else None,
        )
        raw = _json.dumps_bytes(item.model_dump(), sort_keys=True)
        key = item.key()
        directory = self._directory(create=True)
        destination = directory / key
        if destination.exists():
            self.download(key, "sample")
            if synopsis is not None:
                self.download(key, "synopsis")
            return key
        with tempfile.TemporaryDirectory(dir=directory) as staging:
            folder = Path(staging)
            for name, data in (("sample.pdf", sample), ("synopsis.pdf", synopsis)):
                if data is not None:
                    if not data.startswith(b"%PDF-") or len(data) > MAX_PDF_BYTES:
                        raise ValueError("Invalid submission PDF")
                    (folder / name).write_bytes(data)
            (folder / "receipt.json").write_bytes(raw)
            folder.rename(destination)
        return key
