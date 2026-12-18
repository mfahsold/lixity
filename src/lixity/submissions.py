"""Private, content-addressed snapshots of explicitly prepared PDF submissions."""

from __future__ import annotations

import hashlib
import heapq
import re
import tempfile
from collections.abc import Iterator
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)

from . import _json
from .io import FileUtils

Digest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
MAX_PDF_BYTES = 100 * 1024 * 1024
HISTORY_LIMIT = 50
MAX_PROOF_RECEIPTS = 10_000


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _calendar_day(value: str, *, allow_future: bool = False) -> str:
    day = date.fromisoformat(value)
    if value != day.isoformat() or (not allow_future and day > datetime.now(timezone.utc).astimezone().date()):
        raise ValueError("Invalid calendar day")
    return value


class Activity(BaseModel):
    """One explicit author note. No download or clock tick generates an event."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, str_strip_whitespace=True)

    kind: Literal["sent", "reply", "follow_up"]
    day: str
    note: str = Field(max_length=1000)

    @field_validator("day")
    @classmethod
    def validate_day(cls, value: str, info: ValidationInfo) -> str:
        return _calendar_day(value, allow_future=info.data.get("kind") == "follow_up")


class Requirements(BaseModel):
    """The recipient and the author's interpretation of their instructions."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, str_strip_whitespace=True)

    recipient: str = Field(min_length=1, max_length=160)
    pages: int = Field(ge=1)
    instructions: str = Field(max_length=2000)
    synopsis_required: bool
    source: str = Field(default="", max_length=1000)
    checked_on: str | None = None
    requested_pages: int | None = Field(default=None, ge=1)
    exact_pages: bool = False

    @field_validator("exact_pages")
    @classmethod
    def validate_exact_pages(cls, value: bool, info: ValidationInfo) -> bool:
        if value and info.data.get("requested_pages") != info.data.get("pages"):
            raise ValueError("The sample must match the requested page count")
        return value

    @field_validator("checked_on")
    @classmethod
    def validate_checked_on(cls, value: str | None) -> str | None:
        return None if value is None else _calendar_day(value)


class Submission(BaseModel):
    """Private receipt. Only the PDFs are available for individual download."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    prepared: str
    requirements: Requirements
    source_sha256: Digest
    project_token: Digest
    sample_sha256: Digest
    synopsis_sha256: Digest | None
    bio_sha256: Digest | None = None

    def documents(self) -> dict[str, str | None]:
        return {"sample": self.sample_sha256, "synopsis": self.synopsis_sha256, "bio": self.bio_sha256}

    def key(self) -> str:
        # Preparing identical materials reuses their original timestamp.
        # Absent optional provenance must preserve existing receipt identifiers.
        fields = self.model_dump(exclude={"prepared"}, exclude_defaults=True)
        return digest(_json.dumps_bytes(fields, sort_keys=True))


class EditionProof(BaseModel):
    """Author attestation for an ordered file pair, independent of file names."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    kind: Literal["print", "digital"]
    source_sha256: Digest
    book_sha256: Digest
    cover_sha256: Digest


class EditionReceipt(EditionProof):
    project_token: Digest

    def content(self) -> bytes:
        if self.book_sha256 == self.cover_sha256:
            raise ValueError("Choose distinct book and cover files")
        return _json.dumps_bytes(self.model_dump(), sort_keys=True)

    @classmethod
    def read(cls, path: Path) -> EditionReceipt:
        if not re.fullmatch(r"[a-f0-9]{64}\.json", path.name) or path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected edition proof entry")
        data = FileUtils.read_bounded_regular_bytes(path, maximum=1024, nofollow=True)[0]
        receipt = cls.model_validate_json(data)
        if receipt.content() != data or digest(data) != path.stem:
            raise ValueError("Edition proof changed")
        return receipt


EDITION_TASKS = {
    "print": ("listing", "availability", "promotion"),
    "digital": ("listing", "sample", "promotion"),
}


class TaskChange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    receipt_id: Digest
    task: str
    done: bool


class ReviewTasks(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    kind: Literal["print", "digital"]
    source_sha256: Digest
    proof: EditionProof | None = None
    change: TaskChange | None = None


def read_review_tasks(path: Path, receipt: EditionReceipt) -> tuple[dict[str, bool], bytes]:
    """Accept only the canonical task flags bound to this immutable proof."""
    key = digest(receipt.content())
    if path.name != f"tasks-{key}.json" or path.is_symlink() or not path.is_file():
        raise ValueError("Invalid review task path")
    data = FileUtils.read_bounded_regular_bytes(path, maximum=1024, nofollow=True)[0]
    state = _json.loads(data)
    if not isinstance(state, dict) or set(state) != {"receipt_id", "tasks"} or state["receipt_id"] != key:
        raise ValueError("Invalid review task record")
    tasks = state["tasks"]
    if (not isinstance(tasks, dict) or set(tasks) != set(EDITION_TASKS[receipt.kind])
            or not all(type(value) is bool for value in tasks.values())
            or data != _json.dumps_bytes(state, sort_keys=True)):
        raise ValueError("Invalid review tasks")
    return tasks, data


class SubmissionHistory:
    """One local history per project-relative manuscript, across content revisions."""

    def __init__(self, root: Path, source: Path):
        self.root = root.resolve(strict=True)
        relative = source.resolve(strict=True).relative_to(self.root)
        self.document = self.document_id(relative.as_posix())

    @staticmethod
    def document_id(relative: str) -> str:
        return digest(relative.encode("utf-8"))

    def _directory(self, *, create: bool = False, area: Literal["submissions", "edition-proofs"] = "submissions") -> Path:
        path = self.root
        for name in (".lixity", area, self.document):
            path /= name
            if path.is_symlink() or path.resolve() != path:
                raise ValueError("Unsafe submission directory")
            if create:
                path.mkdir(mode=0o700, exist_ok=True)
        return path

    @property
    def proof_directory(self) -> Path:
        return self._directory(area="edition-proofs")

    def _proofs(self) -> Iterator[EditionReceipt]:
        folder = self.proof_directory
        if folder.exists():
            for index, path in enumerate(folder.iterdir()):
                if index >= MAX_PROOF_RECEIPTS:
                    raise ValueError("Too many edition receipts to compare")
                if not re.fullmatch(r"tasks-[a-f0-9]{64}\.json", path.name):
                    yield EditionReceipt.read(path)

    def _task_receipt(self, request: ReviewTasks, identity: str, *legacy: str) -> EditionReceipt:
        if request.proof:
            proof = request.proof
            if (proof.kind, proof.source_sha256) != (request.kind, request.source_sha256):
                raise ValueError("Wrong edition or revision")
            for token in (identity, *legacy):
                if self.edition_proof(proof, token, save=False):
                    return EditionReceipt(project_token=token, **proof.model_dump())
            raise ValueError("Review this pair first")
        selected = None
        for receipt in self._proofs():
            if (receipt.kind != request.kind or receipt.source_sha256 != request.source_sha256
                    or receipt.project_token not in (identity, *legacy)):
                continue
            if selected and (selected.book_sha256, selected.cover_sha256) != (receipt.book_sha256, receipt.cover_sha256):
                raise ValueError("Choose one reviewed pair")
            if not selected or receipt.project_token == identity:
                selected = receipt
        if not selected:
            raise ValueError("No current review")
        return selected

    def review_tasks(self, request: ReviewTasks, identity: str, *legacy: str) -> dict[str, object]:
        receipt = self._task_receipt(request, identity, *legacy)
        key = digest(receipt.content())
        path = self.proof_directory / f"tasks-{key}.json"
        tasks = dict.fromkeys(EDITION_TASKS[request.kind], False)
        if path.exists() or path.is_symlink():
            tasks.update(read_review_tasks(path, receipt)[0])
        change = request.change
        if change:
            if change.receipt_id != key or change.task not in tasks:
                raise ValueError("Unknown task or stale proof")
            tasks[change.task] = change.done
            data = _json.dumps_bytes({"receipt_id": key, "tasks": tasks}, sort_keys=True)
            FileUtils.atomic_write_bytes_if_changed(str(path), data)
        return {"receipt_id": key, "tasks": tasks}

    def proof_review(
        self, revision: str, identities: set[str], selection: EditionProof | None,
    ) -> dict[str, object]:
        """Match ordered pairs together, even if each file occurs in a different receipt."""
        pairs: dict[str, set[tuple[str, str]]] = {"print": set(), "digital": set()}
        older = {"print": False, "digital": False}
        previous = False
        for receipt in self._proofs():
            pair = (receipt.book_sha256, receipt.cover_sha256)
            if receipt.source_sha256 == revision and receipt.project_token in identities:
                pairs[receipt.kind].add(pair)
            else:
                older[receipt.kind] = True
                if selection and receipt.kind == selection.kind and pair == (selection.book_sha256, selection.cover_sha256):
                    previous = True
        if selection is None:
            return {kind: {"pairs": len(values), "other_context": older[kind]} for kind, values in pairs.items()}
        current = pairs[selection.kind]
        book, cover = selection.book_sha256, selection.cover_sha256
        if (book, cover) in current:
            return {"match": "exact"}
        if previous:
            return {"match": "other_context"}
        same_book = any(item[0] == book for item in current)
        same_cover = any(item[1] == cover for item in current)
        if same_book and same_cover:
            return {"match": "mixed"}
        if same_book:
            return {"match": "book_only"}
        return {"match": "cover_only" if same_cover else "none"}

    def edition_proof(self, proof: EditionProof, token: str, *, save: bool) -> bool:
        data = EditionReceipt(project_token=token, **proof.model_dump()).content()
        path = self._directory(create=save, area="edition-proofs") / f"{digest(data)}.json"
        if path.is_symlink():
            raise ValueError("Unsafe edition proof")
        if path.exists():
            if FileUtils.read_bounded_regular_bytes(path, maximum=1024, nofollow=True)[0] != data:
                raise ValueError("Edition proof changed")
            return True
        if save:
            FileUtils.atomic_write_bytes_if_changed(str(path), data)
        return save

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

    @property
    def directory(self) -> Path:
        """Return the private path for this manuscript without creating it."""
        return self._directory()

    def verify_documents(self, key: str) -> set[str]:
        """Verify and enumerate one receipt with all its attachments and notes."""
        _, item = self._read(key)
        names = {"receipt.json"}
        for part, checksum in item.documents().items():
            if checksum:
                self.download(key, part)
                names.add(f"{part}.pdf")
        names.update(f"activity-{event['id']}.json" for event in self.activity(key))
        return names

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
        fields = item.model_dump()
        if item.requirements.requested_pages is None:
            del fields["requirements"]["requested_pages"], fields["requirements"]["exact_pages"]
        if item.bio_sha256 is None:
            del fields["bio_sha256"]
        return {"id": key, **fields}

    def activity(self, key: str) -> list[dict[str, str]]:
        folder, _ = self._read(key)
        events = []
        for path in folder.glob("activity-*.json"):
            data = FileUtils.read_bounded_regular_bytes(path, maximum=8192, nofollow=True)[0]
            event_id = digest(data)
            if path.name != f"activity-{event_id}.json":
                raise ValueError("Activity record changed")
            event = Activity.model_validate(_json.loads(data))
            events.append({"id": event_id, **event.model_dump()})
        return sorted(events, key=lambda e: (e["day"], e["kind"], e["id"]))

    def record(self, key: str, event: Activity) -> None:
        folder, _ = self._read(key)
        data = _json.dumps_bytes(event.model_dump(), sort_keys=True)
        path = folder / f"activity-{digest(data)}.json"
        if path.is_symlink():
            raise ValueError("Unsafe activity record")
        if path.exists():
            if FileUtils.read_bounded_regular_bytes(path, maximum=8192, nofollow=True)[0] != data:
                raise ValueError("Activity record changed")
            return
        FileUtils.atomic_write_bytes_if_changed(str(path), data)

    def remove_activity(self, key: str, event_id: str) -> None:
        folder, _ = self._read(key)
        if not re.fullmatch(r"[a-f0-9]{64}", event_id):
            raise ValueError("Invalid activity identifier")
        path = folder / f"activity-{event_id}.json"
        data = FileUtils.read_bounded_regular_bytes(path, maximum=8192, nofollow=True)[0]
        if digest(data) != event_id:
            raise ValueError("Activity record changed")
        path.unlink()

    def download(self, key: str, part: str) -> bytes:
        folder, item = self._read(key)
        expected = item.documents().get(part)
        if not expected:
            raise ValueError("Unknown submission document")
        data = FileUtils.read_bounded_regular_bytes(folder / f"{part}.pdf", maximum=MAX_PDF_BYTES, nofollow=True)[0]
        if digest(data) != expected or not data.startswith(b"%PDF-"):
            raise ValueError("Submission PDF changed")
        return data

    def retain(
        self, requirements: Requirements, source_sha256: str, project_token: str,
        sample: bytes, synopsis: bytes | None, bio: bytes | None = None,
    ) -> str:
        if requirements.synopsis_required and synopsis is None:
            raise ValueError("A synopsis is required")
        item = Submission(
            prepared=datetime.now(timezone.utc).isoformat(),
            requirements=requirements, source_sha256=source_sha256, project_token=project_token,
            bio_sha256=digest(bio) if bio is not None else None,
            sample_sha256=digest(sample), synopsis_sha256=digest(synopsis) if synopsis is not None else None,
        )
        raw = _json.dumps_bytes(item.model_dump(), sort_keys=True)
        key = item.key()
        directory = self._directory(create=True)
        destination = directory / key
        parts = {"sample": sample, "synopsis": synopsis, "bio": bio}
        if destination.exists():
            for part, data in parts.items():
                if data is not None:
                    self.download(key, part)
            return key
        with tempfile.TemporaryDirectory(dir=directory) as staging:
            folder = Path(staging)
            for name, data in parts.items():
                if data is not None:
                    if not data.startswith(b"%PDF-") or len(data) > MAX_PDF_BYTES:
                        raise ValueError("Invalid submission PDF")
                    (folder / f"{name}.pdf").write_bytes(data)
            (folder / "receipt.json").write_bytes(raw)
            folder.rename(destination)
        return key
