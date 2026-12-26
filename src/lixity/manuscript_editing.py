"""Revision-bound UTF-8 manuscript writes and bounded local recovery.

The source write lock coordinates cooperating local Lixity processes.
External editors can still race the final check and replacement.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import sqlite3
import stat
import time
from collections import defaultdict
from collections.abc import Generator, Iterable, Mapping
from contextlib import closing, nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from threading import RLock
from typing import Any

from .config import CUE_PATTERNS_BY_LANGUAGE, project_language_cues
from .dialogue import find_indirect_speech_spans, indirect_speech_available
from .diversity import mattr as mattr_value
from .io import FileUtils, manuscript_write_lock
from .language import ResolvedLanguage, compile_word_pattern, resolve_language
from .log import get_logger, log_event
from .markdown_parser import (
    _front_matter_end,
    _without_comments,
    before_appendix,
    chapter_heading_spans,
    legacy_whitespace_text,
    prose_text,
    split_chapters,
    split_scenes,
)
from .models import CorpusConfig
from .pacing import compute_rhythm_profile
from .pipeline import resolve_document_config
from .quotation import count_quoted_words, merge_quotation_spans
from .quotation_projection import quoted_prose
from .sentences import split_prose_sentences
from .sticky import measure_function_words

logger = get_logger("manuscript")

SOURCE_WRITE_LOCK = RLock()
_DOC_LOCKS_GUARD = RLock()
_RECOVERY_SCHEMA_LOCK = RLock()
_DOC_LOCKS: dict[str, tuple[RLock, RLock]] = {}


def _document_locks(source: str | Path) -> tuple[RLock, RLock]:
    key = str(Path(source).resolve())
    with _DOC_LOCKS_GUARD:
        locks = _DOC_LOCKS.get(key)
        if locks is None:
            locks = RLock(), RLock()
            _DOC_LOCKS[key] = locks
        return locks


def _document_key(root: Path, source: Path) -> str:
    return _digest((str(root) + "\0" + str(source)).encode())


def document_lock(source: str | Path) -> RLock:
    """Return the state lock shared with other in-process source writers."""
    return _document_locks(source)[0]


MAX_TEXT_BYTES = 4 * 1024 * 1024
RECOVERY_DRAFT_LIMIT = 8
RECOVERY_VERSION_LIMIT = 20
# The saved original can be committed immediately before the pruning transaction.
RECOVERY_BACKUP_VERSION_LIMIT = RECOVERY_VERSION_LIMIT + 1
RECOVERY_ID = re.compile(r"[a-f0-9]{32,64}\Z")
RECOVERY_TOKEN = re.compile(r"[a-f0-9]{64}\Z")
_MAX_CHAPTER_SIMILARITY_PAIRS = 16_384
_RECOVERY_SCHEMA_VERSION = 3
_RECOVERY_BUSY_TIMEOUT = 5.0
_SELECT_RECOVERY_CONTENT = "SELECT CASE WHEN typeof(content) = 'blob' AND length(content) <= ? THEN content END AS content"


def _recovery_summary(db: sqlite3.Connection, database: Path) -> dict[str, Any]:
    """Count retained copies on an already opened recovery connection."""
    summary: dict[str, Any] = {"state": "unreadable", "bytes": None, "documents": None,
                              "drafts": None, "versions": None}
    try:
        info = database.lstat()
    except OSError:
        return summary
    if not stat.S_ISREG(info.st_mode):
        return summary
    summary["bytes"] = info.st_size
    db.execute("PRAGMA trusted_schema=OFF")
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "recovery" not in tables:
        return summary
    counts = dict(db.execute("SELECT kind, count(*) FROM recovery GROUP BY kind"))
    documents = int(db.execute("SELECT count(DISTINCT document) FROM recovery").fetchone()[0])
    return summary | {"state": "available", "documents": documents,
                      "drafts": int(counts.get("draft", 0)), "versions": int(counts.get("version", 0))}


def recovery_store_summary(database: str | Path) -> dict[str, Any]:
    """Describe one recovery journal without migrating or writing it.

    Counts cover retained drafts, source versions and distinct documents. An
    absent or unreadable journal is reported explicitly, never as zero copies.
    """
    path = Path(database)
    unknown: dict[str, Any] = {"state": "absent", "bytes": None, "documents": None,
                              "drafts": None, "versions": None}
    try:
        info = path.lstat()
    except OSError:
        return unknown
    if not stat.S_ISREG(info.st_mode):
        return unknown | {"state": "unreadable"}
    try:
        db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=_RECOVERY_BUSY_TIMEOUT)
        with closing(db):
            return _recovery_summary(db, path)
    except (OSError, sqlite3.Error, ValueError):
        return unknown | {"state": "unreadable", "bytes": info.st_size}


class RecoveryFull(ValueError):
    """No slot is available for a new operation in this document."""


class EditConflict(ValueError):
    """The caller's base no longer identifies the selected source."""


@dataclass(frozen=True)
class _ComparisonRevision:
    revision: str
    recorded: sqlite3.Row | None
    text: str | None = None
    compatible: bool = True


def _editor_bytes(text: str) -> bytes:
    if "\r" in text or "\0" in text:
        raise ValueError("Editor text must use LF and contain no NUL")
    encoded = text.encode("utf-8")
    if len(encoded) > MAX_TEXT_BYTES:
        raise ValueError("Manuscript exceeds the 4 MiB editing limit")
    return encoded


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _recovery_token(document: str, row: sqlite3.Row, content_digest: str) -> str:
    identity = (document, row["id"], row["kind"], row["created"], row["base_revision"], content_digest)
    return _digest(json.dumps(identity, separators=(",", ":")).encode())


def _decode(data: bytes) -> tuple[str, str, bytes]:
    if len(data) > MAX_TEXT_BYTES:
        raise ValueError("Manuscript exceeds the 4 MiB editing limit")
    bom = b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
    try:
        text = data[len(bom):].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Editing requires UTF-8; retain the original before converting") from exc
    if "\0" in text:
        raise ValueError("Binary content cannot be edited")
    crlf = "\r\n" in text
    remainder = text.replace("\r\n", "")
    if "\r" in remainder or (crlf and "\n" in remainder):
        raise ValueError("Mixed or CR-only line endings require an explicit conversion")
    return text.replace("\r\n", "\n"), "\r\n" if crlf else "\n", bom


def snapshot_settings_digest(
    language: str = "en",
    project_config: Mapping[str, Any] | None = None,
) -> str:
    """Return a deterministic digest of the effective snapshot analysis settings."""
    effective: dict[str, Any] = {
        key: value
        for key, value in (project_config or {}).items()
        if key in CorpusConfig.model_fields and key not in {"language", "frequent_word_exclusions"}
    }
    effective["language"] = language or "en"
    if project_config and CUE_PATTERNS_BY_LANGUAGE in project_config:
        effective.update(project_language_cues(project_config[CUE_PATTERNS_BY_LANGUAGE], effective["language"]))
    effective["snapshot_method"] = "lixity-snapshot/4"
    payload = json.dumps(effective, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ManuscriptStore:
    """Selected-file editing; no request may choose a filesystem destination."""

    def __init__(
        self,
        root: Path,
        source: Path,
        *,
        language: str = "en",
        project_config: Mapping[str, Any] | None = None,
    ) -> None:
        self.root = root.resolve(strict=True)
        if source.is_symlink():
            raise ValueError("Editing a manuscript symlink is not supported")
        self.source = source.resolve(strict=True)
        if not self.source.is_relative_to(self.root) or self.source.suffix.lower() not in {".md", ".txt", ".markdown"}:
            raise ValueError("Choose a Markdown or text manuscript inside the selected project")
        self.document = _document_key(self.root, self.source)
        self._state_lock, self._operation_lock = _document_locks(self.source)
        self.directory = self.root / ".lixity" / "editing"
        self._database_path = self.directory / "recovery.sqlite3"
        self.language = language or "en"
        self.project_config: dict[str, Any] = dict(project_config) if project_config else {}
        self._settings_sha256 = snapshot_settings_digest(self.language, self.project_config)

    def _read(self) -> bytes:
        if self.source.is_symlink() or not self.source.resolve(strict=True).is_relative_to(self.root):
            raise ValueError("Manuscript path changed")
        return FileUtils.read_bounded_regular_bytes(
            self.source, maximum=MAX_TEXT_BYTES, nofollow=True
        )[0]

    def _initialize_schema(self, db: sqlite3.Connection) -> None:
        deadline = time.monotonic() + _RECOVERY_BUSY_TIMEOUT
        while True:
            try:
                mode = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            except sqlite3.OperationalError as error:  # noqa: PERF203 - bounded journal-mode contention
                # SQLite may return busy immediately when two connections try to change journal mode.
                if str(error) != "database is locked" or time.monotonic() >= deadline:
                    raise
                time.sleep(0.025)
            else:
                break
        if mode != "wal":
            raise ValueError("Recovery database requires write-ahead logging")
        db.execute("BEGIN IMMEDIATE")
        # Another process may have completed an upgrade while this connection waited.
        if self._recovery_schema_version(db) == _RECOVERY_SCHEMA_VERSION:
            db.commit()
            return
        db.execute(
            "CREATE TABLE IF NOT EXISTS recovery (document TEXT, id TEXT, kind TEXT, content BLOB, "
            "created REAL, base_revision TEXT, PRIMARY KEY(document,id))"
        )
        if not any(row[1] == "base_revision" for row in db.execute("PRAGMA table_info(recovery)")):
            db.execute("ALTER TABLE recovery ADD COLUMN base_revision TEXT")
        db.execute("CREATE INDEX IF NOT EXISTS idx_recovery_doc_created ON recovery (document, kind, created DESC)")
        db.execute("CREATE TABLE IF NOT EXISTS receipts (document TEXT, id TEXT, request TEXT, response TEXT, created REAL, PRIMARY KEY(document,id))")
        db.execute("CREATE INDEX IF NOT EXISTS idx_receipts_doc_created ON receipts (document, created DESC)")
        revision_columns = (
            "document TEXT NOT NULL, revision TEXT NOT NULL, parent_revision TEXT, "
            "created_at REAL NOT NULL, words INTEGER NOT NULL, sentences INTEGER NOT NULL, "
            "asl REAL, asl_cv REAL, dialogue_ratio REAL, mattr REAL, "
            "length_entropy REAL, sticky_pct REAL, indirect_speech_per_1000 REAL, "
            "flags_count INTEGER, chapter_metrics TEXT NOT NULL DEFAULT '[]', "
            "settings_sha256 TEXT, "
            "PRIMARY KEY(document, revision)"
        )
        db.execute(f"CREATE TABLE IF NOT EXISTS manuscript_revisions ({revision_columns})")
        table_info = db.execute("PRAGMA table_info(manuscript_revisions)").fetchall()
        existing_cols = {str(row[1]) for row in table_info}
        for col_name in ("length_entropy", "sticky_pct", "indirect_speech_per_1000"):
            if col_name not in existing_cols:
                db.execute(f"ALTER TABLE manuscript_revisions ADD COLUMN {col_name} REAL")
        if "settings_sha256" not in existing_cols:
            db.execute("ALTER TABLE manuscript_revisions ADD COLUMN settings_sha256 TEXT")
        flags_col = next((row for row in table_info if str(row[1]) == "flags_count"), None)
        if flags_col is not None and int(flags_col[3]) != 0:
            db.execute(f"CREATE TABLE manuscript_revisions_new ({revision_columns})")
            db.execute(
                "INSERT INTO manuscript_revisions_new "
                "(document, revision, parent_revision, created_at, words, sentences, "
                "asl, asl_cv, dialogue_ratio, mattr, length_entropy, sticky_pct, "
                "indirect_speech_per_1000, flags_count, chapter_metrics, settings_sha256) "
                "SELECT document, revision, parent_revision, created_at, words, sentences, "
                "asl, asl_cv, dialogue_ratio, mattr, length_entropy, sticky_pct, "
                "indirect_speech_per_1000, "
                "CASE WHEN flags_count = 0 THEN NULL ELSE flags_count END, "
                "chapter_metrics, settings_sha256 FROM manuscript_revisions"
            )
            db.execute("DROP TABLE manuscript_revisions")
            db.execute("ALTER TABLE manuscript_revisions_new RENAME TO manuscript_revisions")
        db.execute("CREATE INDEX IF NOT EXISTS idx_manuscript_revisions_doc_created ON manuscript_revisions (document, created_at DESC)")
        db.execute(f"PRAGMA user_version={_RECOVERY_SCHEMA_VERSION}")
        db.commit()

    @staticmethod
    def _recovery_schema_version(db: sqlite3.Connection) -> int:
        version = int(db.execute("PRAGMA user_version").fetchone()[0])
        if version > _RECOVERY_SCHEMA_VERSION:
            raise ValueError("Recovery database requires a newer Lixity version")
        return version

    def _database_exists(self) -> bool:
        try:
            self._database_path.lstat()
        except FileNotFoundError:
            return False
        return True

    def _prepare_database_path(self, readonly: bool) -> Path:
        if self.directory.parent.is_symlink() or self.directory.is_symlink():
            raise ValueError("Recovery directory must not be a symlink")
        if not self.directory.resolve().is_relative_to(self.root):
            raise ValueError("Recovery directory must stay inside the project")
        path = self._database_path
        for suffix in ("", "-wal", "-shm", "-journal"):
            member = path.with_name(path.name + suffix)
            try:
                mode = member.lstat().st_mode
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(mode):
                raise ValueError("Recovery database and journal files must be regular files")
        if not readonly and not self._database_exists():
            self.directory.parent.mkdir(mode=0o700, exist_ok=True)
            self.directory.mkdir(mode=0o700, exist_ok=True)
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                if not stat.S_ISREG(path.lstat().st_mode):
                    raise ValueError("Recovery database must be a regular file") from None
            else:
                os.close(fd)
        return path

    def _database(self, *, readonly: bool = False, migrate: bool = True) -> sqlite3.Connection:
        path = self._prepare_database_path(readonly)
        access = "ro" if readonly else "rw"
        db = sqlite3.connect(f"{path.as_uri()}?mode={access}", uri=True, timeout=_RECOVERY_BUSY_TIMEOUT)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            if readonly:
                try:
                    if self._recovery_schema_version(db) >= 2 or not migrate:
                        return db
                except sqlite3.OperationalError as error:
                    name = getattr(error, "sqlite_errorname", None)
                    if name != "SQLITE_READONLY_ROLLBACK" and not (
                        name is None and str(error) == "attempt to write a readonly database"
                        and path.with_name(path.name + "-journal").is_file()
                    ):
                        raise
                if not migrate:
                    raise ValueError("Recovery journal needs to be opened by the editor before backup")
                # Older journals may need SQLite rollback recovery before migration.
                db.close()
                with closing(self._database()):
                    pass
                return self._database(readonly=True)
            db.execute("PRAGMA synchronous=FULL")
            # Separately opened manuscripts share the project journal.
            with _RECOVERY_SCHEMA_LOCK:
                if (self._recovery_schema_version(db) < _RECOVERY_SCHEMA_VERSION
                        or db.execute("PRAGMA journal_mode").fetchone()[0] != "wal"):
                    self._initialize_schema(db)
            return db
        except BaseException:
            db.close()
            raise

    @staticmethod
    def validate_recovery_copy(identifier: str, kind: str, created: float, content: bytes) -> None:
        if (not isinstance(identifier, str) or not RECOVERY_ID.fullmatch(identifier)
                or kind not in {"draft", "version"} or type(created) not in (float, int)
                or not 0 <= created < 253402300800
                or not isinstance(content, bytes) or len(content) > MAX_TEXT_BYTES
                or (kind == "version" and _digest(content) != identifier)):
            raise ValueError("Invalid manuscript recovery copy")
        _decode(content)

    def recovery_copies(self) -> Generator[tuple[str, str, float, bytes], None, None]:
        """Read the selected document's retained bytes from one SQLite snapshot."""
        if not self._database_exists():
            return
        with self._lock(), closing(self._database(readonly=True, migrate=False)) as db:
            rows = db.execute(
                _SELECT_RECOVERY_CONTENT + ",id,kind,created FROM recovery WHERE document=? ORDER BY id LIMIT ?",
                (MAX_TEXT_BYTES, self.document, RECOVERY_DRAFT_LIMIT + RECOVERY_BACKUP_VERSION_LIMIT + 1),
            )
            for row in rows:
                copy = (row["id"], row["kind"], row["created"], row["content"])
                self.validate_recovery_copy(*copy)
                yield copy

    def restore_recovery_copies(
        self, copies: Iterable[tuple[str, str, float, bytes]], *, destination: Path,
    ) -> None:
        """Rebind portable copies to this document in a fresh, unpublished project."""
        manuscript = destination / self.source.relative_to(self.root)
        document = _document_key(destination, manuscript)
        with self._lock():
            if self._database_exists():
                raise ValueError("Expected a fresh manuscript recovery database")
            with closing(self._database()) as db, db:
                for identifier, kind, created, content in copies:
                    self.validate_recovery_copy(identifier, kind, created, content)
                    db.execute(
                        "INSERT INTO recovery (document,id,kind,created,content) VALUES (?,?,?,?,?)",
                        (document, identifier, kind, created, content),
                    )

    def analyze_snapshot(self, text: str) -> dict[str, Any]:
        """Compute deterministic offline stylometric metrics for a manuscript snapshot."""
        return analyze_manuscript_snapshot(
            text, language=self.language, project_config=self.project_config
        )

    def _fixed_auto_config(self, text: str) -> CorpusConfig | None:
        if self.language.strip().lower() != "auto":
            return None
        return resolve_document_config(text, self.language, project_config=self.project_config)[0]

    def _snapshot_settings(self, config: CorpusConfig | None) -> str:
        if config is None:
            return self._settings_sha256
        return snapshot_settings_digest(config.language, self.project_config)

    def _measure_snapshot(self, text: str, config: CorpusConfig | None) -> dict[str, Any]:
        return self.analyze_snapshot(text) if config is None else analyze_manuscript_snapshot(text, config=config)

    def _insert_revision_snapshot(
        self,
        db: sqlite3.Connection,
        revision: str,
        snap: dict[str, Any],
        *,
        settings_sha256: str,
        parent_revision: str | None = None,
        created_at: float | None = None,
        flags_count: int | None = None,
    ) -> None:
        ts = float(created_at if created_at is not None else time.time())
        resolved_flags = (
            int(flags_count)
            if flags_count is not None
            else (int(snap["flags_count"]) if snap.get("flags_count") is not None else None)
        )
        db.execute(
            "INSERT OR IGNORE INTO manuscript_revisions "
            "(document, revision, parent_revision, created_at, words, sentences, asl, asl_cv, "
            "dialogue_ratio, mattr, length_entropy, sticky_pct, indirect_speech_per_1000, "
            "flags_count, chapter_metrics, settings_sha256) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                self.document,
                revision,
                parent_revision,
                ts,
                snap["words"],
                snap["sentences"],
                snap["asl"],
                snap["asl_cv"],
                snap["dialogue_ratio"],
                snap["mattr"],
                snap["length_entropy"],
                snap["sticky_pct"],
                snap["indirect_speech_per_1000"],
                resolved_flags,
                json.dumps(snap["chapter_metrics"], ensure_ascii=False),
                settings_sha256,
            ),
        )

    def _revision_exists(self, db: sqlite3.Connection, revision: str) -> bool:
        return db.execute(
            "SELECT 1 FROM manuscript_revisions WHERE document=? AND revision=?",
            (self.document, revision),
        ).fetchone() is not None

    def _lock(self) -> RLock:
        return self._state_lock

    def _recovery_entries(self, db: sqlite3.Connection) -> list[dict[str, Any]]:
        # A current version ID already binds its bytes. Read bounded content only for
        # drafts and older opaque version IDs. Guarded deletion verifies the bytes.
        base = "base_revision" if self._recovery_schema_version(db) >= 3 else "NULL AS base_revision"
        rows = db.execute(
            "SELECT id, kind, created, "  # noqa: S608 - base selects a fixed column expression.
            "CASE WHEN typeof(content) = 'blob' AND length(content) <= ? THEN "
            "CASE WHEN kind = 'version' AND length(id) = 64 THEN id ELSE content END "
            "END AS identity, "
            f"{base} FROM recovery WHERE document=? ORDER BY created DESC",
            (MAX_TEXT_BYTES, self.document),
        )
        entries = []
        for row in rows:
            identity = row["identity"]
            content_digest = _digest(identity) if isinstance(identity, bytes) else identity
            token = _recovery_token(self.document, row, content_digest) if content_digest is not None else None
            entries.append({"id": row["id"], "kind": row["kind"], "created": row["created"], "token": token})
        return entries

    def open(self) -> dict[str, Any]:
        with self._lock():
            data = self._read()
            text, _, _ = _decode(data)
            recovery: list[dict[str, Any]] = []
            recovery_store: dict[str, Any] = {"state": "absent", "bytes": None, "documents": None,
                                              "drafts": None, "versions": None}
            if self._database_exists():
                with closing(self._database(readonly=True)) as db:
                    recovery = self._recovery_entries(db)
                    recovery_store = _recovery_summary(db, self._database_path)
            log_event(logger, "manuscript_open", level=logging.DEBUG, bytes=len(data), recovery=len(recovery))
            return {"schema_version": "lixity-editor/1", "document": self.document,
                    "revision": _digest(data), "text": text, "recovery": recovery,
                    "recovery_store": recovery_store}

    def recover(self, identifier: str) -> dict[str, str]:
        if not RECOVERY_ID.fullmatch(identifier):
            raise ValueError("Invalid recovery identifier")
        if not self._database_exists():
            raise ValueError("Recovery entry is unavailable")
        with self._lock(), closing(self._database(readonly=True)) as db:
            row = db.execute(
                _SELECT_RECOVERY_CONTENT + ",kind FROM recovery WHERE document=? AND id=?",
                (MAX_TEXT_BYTES, self.document, identifier),
            ).fetchone()
            if row is None:
                raise ValueError("Recovery entry is unavailable")
            content = row["content"]
            if not isinstance(content, bytes):
                raise ValueError("Recovery content is invalid or exceeds the 4 MiB editing limit")
            revision = _digest(content)
            # Older recovery entries use opaque IDs rather than content addresses.
            if row["kind"] == "version" and len(identifier) == 64 and revision != identifier:
                raise ValueError("Recovery version does not match the retained revision")
            return {"schema_version": "lixity-editor/1", "document": self.document,
                    "revision": revision, "id": identifier, "kind": str(row["kind"]),
                    "text": _decode(content)[0]}

    def _saved_response(self, db: sqlite3.Connection, operation: str, request: str) -> dict[str, str] | None:
        receipt = db.execute(
            "SELECT request,response FROM receipts WHERE document=? AND id=?",
            (self.document, operation),
        ).fetchone()
        if receipt is None:
            return None
        if receipt["request"] != request:
            raise ValueError("Operation identifier was reused for different content")
        response: dict[str, str] = json.loads(str(receipt["response"]))
        return response

    def save(self, document: str, revision: str, operation: str, text: str) -> dict[str, str]:
        if document != self.document or not re.fullmatch(r"[a-f0-9]{64}", revision) or not re.fullmatch(r"[a-f0-9]{32}", operation):
            raise ValueError("Invalid document, revision or operation")
        # Keep editor saves and discards ordered while readers can use the state lock.
        with self._operation_lock:
            return self._save(revision, operation, text)

    def _journal_save(
        self, db: sqlite3.Connection, operation: str, revision: str, original: bytes, candidate: bytes,
    ) -> tuple[bool, str | None, float]:
        """Commit recovery bytes before checking for conflicts or replacing the manuscript."""
        document = self.document
        prior = db.execute(
            _SELECT_RECOVERY_CONTENT + ",created,base_revision FROM recovery WHERE document=? AND id=?",
            (MAX_TEXT_BYTES, document, operation),
        ).fetchone()
        recorded_base = prior["base_revision"] if prior is not None else None
        if prior is not None and (prior["content"] != candidate
                                  or (recorded_base is not None and recorded_base != revision)):
            raise ValueError("Operation identifier was reused for different content")
        count = int(db.execute("SELECT count(*) AS n FROM recovery WHERE document=? AND kind='draft'", (document,)).fetchone()["n"])
        if prior is None and count >= RECOVERY_DRAFT_LIMIT:
            raise RecoveryFull("Eight recovery drafts retained; recover or remove a draft before saving")
        verified_base = _digest(original) == revision
        journal_base = revision if verified_base else recorded_base
        now = (
            float(prior["created"]) if not verified_base and prior is not None
            and recorded_base is not None else time.time()
        )
        with db:
            db.execute(
                "INSERT INTO recovery (document, id, kind, content, created, base_revision) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(document, id) DO UPDATE SET kind=excluded.kind, content=excluded.content, "
                "created=excluded.created, base_revision=excluded.base_revision",
                (document, operation, "draft", candidate, now, journal_base),
            )
            if verified_base and original != candidate:
                db.execute(
                    "INSERT INTO recovery (document, id, kind, content, created) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(document, id) DO UPDATE SET kind=excluded.kind, content=excluded.content, "
                    "created=excluded.created",
                    (document, revision, "version", original, now),
                )
        # A retry after replacement but before receipt persistence is safe
        # only when this exact operation was already journaled.
        if not verified_base and not (prior is not None and original == candidate):
            log_event(logger, "manuscript_save_conflict", level=logging.WARNING, stage="revision-mismatch")
            raise EditConflict("Manuscript changed elsewhere; your draft is retained")
        return verified_base, journal_base, now

    def _replace_manuscript(self, original: bytes, candidate: bytes) -> None:
        identity = self.source.stat()

        def guard() -> None:
            current = self.source.stat()
            if (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino) or self._read() != original:
                log_event(logger, "manuscript_save_conflict", level=logging.WARNING, stage="write-guard")
                raise EditConflict("Manuscript changed while saving; your draft is retained")

        FileUtils.atomic_write_bytes_if_changed(str(self.source), candidate, before_replace=guard)

    def _record_receipt(
        self, db: sqlite3.Connection, operation: str, request: str, response: dict[str, str],
        candidate: bytes, journal_base: str | None,
    ) -> None:
        """Finish this draft inside the revision snapshot transaction."""
        document = self.document
        db.execute(
            "DELETE FROM recovery WHERE document=? AND id=? AND kind='draft' AND content=? AND base_revision IS ?",
            (document, operation, candidate, journal_base),
        )
        db.execute(
            "INSERT INTO receipts (document, id, request, response, created) VALUES (?,?,?,?,?)",
            (document, operation, request, json.dumps(response), time.time()),
        )
        db.execute(
            "DELETE FROM recovery WHERE document=? AND kind='version' AND id IN ("
            "SELECT id FROM (SELECT version.id, ROW_NUMBER() OVER (ORDER BY EXISTS ("
            "SELECT 1 FROM recovery AS pending WHERE pending.document=version.document "
            "AND pending.kind='draft' AND pending.base_revision=version.id"
            ") DESC, version.created DESC, version.id DESC) AS rn "
            "FROM recovery AS version WHERE version.document=? AND version.kind='version') WHERE rn > ?)",
            (document, document, RECOVERY_VERSION_LIMIT),
        )
        db.execute(
            "DELETE FROM receipts WHERE document=? AND id IN ("
            "SELECT id FROM (SELECT id, ROW_NUMBER() OVER (ORDER BY created DESC, id DESC) AS rn "
            "FROM receipts WHERE document=?) WHERE rn > 100)",
            (document, document),
        )

    def _save(self, revision: str, operation: str, text: str) -> dict[str, str]:
        document = self.document
        encoded = _editor_bytes(text)
        request = _digest(revision.encode() + b"\0" + encoded)
        with self._lock(), manuscript_write_lock(self.source), closing(self._database()) as db:
            saved = self._saved_response(db, operation, request)
            if saved is not None:
                return saved
            original = self._read()
            original_text, newline, bom = _decode(original)
            candidate = bom + text.replace("\n", newline).encode("utf-8")
            if len(candidate) > MAX_TEXT_BYTES:
                raise ValueError("Encoded manuscript exceeds the 4 MiB editing limit")
            verified_base, journal_base, now = self._journal_save(db, operation, revision, original, candidate)
            if original != candidate:
                self._replace_manuscript(original, candidate)
            target_rev = _digest(candidate)
            response = {"document": document, "revision": target_rev}
            parent = journal_base if journal_base != target_rev else None
            orig_text = None
            if parent is not None and not self._revision_exists(db, parent):
                orig_text = original_text if verified_base else self._retained_revision_text(db, parent)
                if orig_text is None:
                    parent = None
            need_target = not self._revision_exists(db, target_rev)
        # Retain the draft until the receipt and available measurements commit together.
        # Compute from captured bytes outside the document lock.
        orig_config = self._fixed_auto_config(orig_text) if orig_text is not None else None
        target_config = self._fixed_auto_config(text) if need_target else None
        orig_snap = self._measure_snapshot(orig_text, orig_config) if orig_text is not None else None
        target_snap = self._measure_snapshot(text, target_config) if need_target else None
        with self._lock(), closing(self._database()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            saved = self._saved_response(db, operation, request)
            if saved is not None:
                return saved
            if parent is not None and orig_snap is not None:
                self._insert_revision_snapshot(
                    db, parent, orig_snap, settings_sha256=self._snapshot_settings(orig_config),
                    created_at=now - 0.001,
                )
            if target_snap is not None:
                self._insert_revision_snapshot(
                    db, target_rev, target_snap, settings_sha256=self._snapshot_settings(target_config),
                    parent_revision=parent, created_at=now,
                )
            self._record_receipt(db, operation, request, response, candidate, journal_base)
        log_event(logger, "manuscript_save", changed=parent is not None, bytes=len(candidate))
        return response

    def discard(self, identifier: str, *, expected_token: str | None = None) -> None:
        """Explicitly remove a selected recovery copy, never the manuscript."""
        if not RECOVERY_ID.fullmatch(identifier):
            raise ValueError("Invalid recovery identifier")
        if expected_token is not None and not RECOVERY_TOKEN.fullmatch(expected_token):
            raise ValueError("Invalid recovery token")
        stale = "The selected recovery copy changed or is no longer available"
        with self._operation_lock, self._lock():
            if not self._database_exists():
                if expected_token is not None:
                    raise EditConflict(stale)
                return
            with closing(self._database()) as db, db:
                if expected_token is not None:
                    db.execute("BEGIN IMMEDIATE")
                    row = db.execute(
                        _SELECT_RECOVERY_CONTENT + ", id, kind, created, base_revision "
                        "FROM recovery WHERE document=? AND id=?",
                        (MAX_TEXT_BYTES, self.document, identifier),
                    ).fetchone()
                    if (row is None or not isinstance(row["content"], bytes)
                            or _recovery_token(self.document, row, _digest(row["content"])) != expected_token):
                        raise EditConflict(stale)
                db.execute("DELETE FROM recovery WHERE document=? AND id=?", (self.document, identifier))
        log_event(logger, "manuscript_discard", kind="recovery")

    @staticmethod
    def _row_to_revision(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "revision": str(row["revision"]),
            "parent_revision": str(row["parent_revision"]) if row["parent_revision"] is not None else None,
            "created_at": float(row["created_at"]),
            "words": int(row["words"]),
            "sentences": int(row["sentences"]),
            "asl": float(row["asl"]) if row["asl"] is not None else None,
            "asl_cv": float(row["asl_cv"]) if row["asl_cv"] is not None else None,
            "dialogue_ratio": float(row["dialogue_ratio"]) if row["dialogue_ratio"] is not None else None,
            "mattr": float(row["mattr"]) if row["mattr"] is not None else None,
            "length_entropy": float(row["length_entropy"]) if row["length_entropy"] is not None else None,
            "sticky_pct": float(row["sticky_pct"]) if row["sticky_pct"] is not None else None,
            "indirect_speech_per_1000": (
                float(row["indirect_speech_per_1000"])
                if row["indirect_speech_per_1000"] is not None
                else None
            ),
            "flags_count": int(row["flags_count"]) if row["flags_count"] is not None else None,
            "chapter_metrics": json.loads(str(row["chapter_metrics"])),
        }

    def _retained_revision_text(self, db: sqlite3.Connection, revision: str) -> str | None:
        rec = db.execute(
            _SELECT_RECOVERY_CONTENT + " FROM recovery WHERE document=? AND id=? LIMIT 1",
            (MAX_TEXT_BYTES, self.document, revision),
        ).fetchone()
        if rec is None:
            return None
        content = rec["content"]
        return _decode(content)[0] if isinstance(content, bytes) and _digest(content) == revision else None

    def read_review_texts(self, reviewed_revision: str) -> tuple[str, str, str | None]:
        """Read current and exact reviewed text without migrating the journal."""
        with self._lock():
            raw = self._read()
            revision = _digest(raw)
            text = _decode(raw)[0]
            if reviewed_revision == revision:
                return revision, text, text
            if not self._database_exists():
                return revision, text, None
            with closing(self._database(readonly=True, migrate=False)) as db:
                return revision, text, self._retained_revision_text(db, reviewed_revision)

    def _timeline_rows(self, db: sqlite3.Connection, bounded: int, *, positions_only: bool = False) -> list[sqlite3.Row]:
        projection = "SELECT revision, created_at" if positions_only else "SELECT *"
        rows = db.execute(
            projection + " FROM manuscript_revisions WHERE document=? "
            "ORDER BY created_at DESC, revision DESC LIMIT ?",
            (self.document, bounded),
        ).fetchall()
        rows.reverse()
        return rows

    def _revision_row(self, db: sqlite3.Connection, revision: str) -> sqlite3.Row | None:
        row: sqlite3.Row | None = db.execute(
            "SELECT * FROM manuscript_revisions WHERE document=? AND revision=?",
            (self.document, revision),
        ).fetchone()
        return row

    def _capture_comparison_revision(
        self,
        db: sqlite3.Connection,
        row: sqlite3.Row,
        *,
        config: CorpusConfig | None = None,
        current_bytes: tuple[str, str] | None = None,
    ) -> _ComparisonRevision:
        revision = str(row["revision"])
        if config is None and self.language.strip().lower() == "auto":
            return _ComparisonRevision(revision, row, compatible=False)
        recorded = row["settings_sha256"] if "settings_sha256" in set(row.keys()) else None
        if recorded is not None and str(recorded) == self._snapshot_settings(config):
            return _ComparisonRevision(revision, row)
        text = (current_bytes[1] if current_bytes is not None and current_bytes[0] == revision
                else self._retained_revision_text(db, revision))
        return _ComparisonRevision(revision, row, text, compatible=text is not None)

    def _comparison_snapshot(self, captured: _ComparisonRevision, config: CorpusConfig | None) -> dict[str, Any]:
        row = captured.recorded
        if row is None:
            if captured.text is None:
                raise RuntimeError("Comparison has no captured source text")
            snap = self._measure_snapshot(captured.text, config)
            snap.update(revision=captured.revision, created_at=None)
            return snap
        if captured.text is None:
            return self._row_to_revision(row)
        snap = self._measure_snapshot(captured.text, config)
        parent = row["parent_revision"]
        snap.update(revision=captured.revision, parent_revision=str(parent) if parent is not None else None,
                    created_at=float(row["created_at"]))
        return snap

    @staticmethod
    def _implicit_base_id(history: list[sqlite3.Row], target: sqlite3.Row, *, explicit: bool) -> str | None:
        revision = target["revision"]
        if len(history) < 2 or (not explicit and revision != history[-1]["revision"]):
            return None
        index = next((i for i, item in enumerate(history) if item["revision"] == revision), None)
        if index is None:
            return None
        created = float(target["created_at"])
        day = datetime.fromtimestamp(created, tz=timezone.utc).date()
        for item in history:
            if (item["revision"] != revision and item["created_at"] <= created
                    and datetime.fromtimestamp(item["created_at"], tz=timezone.utc).date() == day):
                return str(item["revision"])
        return str(history[index - 1]["revision"]) if index > 0 else None

    def review_positions(self) -> list[dict[str, Any]]:
        """List saved snapshot identifiers without creating or migrating a journal."""
        if not self._database_exists():
            return []
        with self._lock(), closing(self._database(readonly=True, migrate=False)) as db:
            return [dict(row) for row in self._timeline_rows(db, 200, positions_only=True)]

    def timeline(self, limit: int = 30) -> list[dict[str, Any]]:
        """Return unique content snapshots by first recording time (oldest to newest)."""
        bounded = max(1, min(int(limit), 200))
        if not self._database_exists():
            return []
        with self._lock(), closing(self._database(readonly=True)) as db:
            return [self._row_to_revision(row) for row in self._timeline_rows(db, bounded)]

    def compare(
        self,
        *,
        revision: str,
        base_text: str,
        draft_text: str,
        settings_sha256: str | None = None,
    ) -> dict[str, Any]:
        """Measure an exact disk revision and two editor texts without opening history."""
        if not re.fullmatch(r"[a-f0-9]{64}", revision):
            raise ValueError("Invalid current revision identifier")
        if settings_sha256 is not None and not re.fullmatch(r"[a-f0-9]{64}", settings_sha256):
            raise ValueError("Invalid comparison settings identifier")
        for supplied in (base_text, draft_text):
            _editor_bytes(supplied)

        with self._lock():
            source = self._read()
            if _digest(source) != revision:
                raise EditConflict("The current file changed; reopen the comparison")
            current_text, _, _ = _decode(source)
        # One profile for all columns, including in projects using auto detection.
        config, _ = resolve_document_config(current_text, self.language, project_config=self.project_config)
        settings = snapshot_settings_digest(config.language, self.project_config)
        if settings_sha256 is not None and settings_sha256 != settings:
            raise EditConflict("The analysis settings changed; reopen the comparison")

        by_text: dict[str, dict[str, Any]] = {}
        measurements: dict[str, dict[str, Any]] = {}
        for key, raw in (("base", base_text), ("current", current_text), ("draft", draft_text)):
            if raw not in by_text:
                by_text[raw] = analyze_manuscript_snapshot(raw, config=config)
            digest = revision if key == "current" else _digest(raw.encode("utf-8"))
            measurements[key] = {**by_text[raw], "revision": digest}

        primary_diff: str | None = None
        if draft_text != current_text:
            primary_diff = "current_to_draft"
        elif base_text != current_text:
            primary_diff = "base_to_current"

        return {
            "schema_version": "lixity-compare/1",
            "document": self.document,
            "settings_sha256": settings,
            "measurements": measurements,
            "base_to_current": _comparison_fields(measurements["base"], measurements["current"]),
            "current_to_draft": _comparison_fields(measurements["current"], measurements["draft"]),
            "primary_diff": primary_diff,
        }

    def _comparison_target(
        self, db: sqlite3.Connection | None, target_revision: str | None,
    ) -> tuple[_ComparisonRevision, sqlite3.Row | None, CorpusConfig | None, tuple[str, str] | None]:
        """Resolve the target and language against the same captured bytes as the baseline."""
        current_bytes: tuple[str, str] | None
        if target_revision is None:
            source = self._read()
            revision, text = _digest(source), _decode(source)[0]
            current_bytes = (revision, text)
            config = self._fixed_auto_config(text)
            target_row = self._revision_row(db, revision) if db is not None else None
            current = (self._capture_comparison_revision(db, target_row, config=config, current_bytes=current_bytes)
                       if db is not None and target_row is not None else _ComparisonRevision(revision, None, text))
        else:
            target_row = self._revision_row(db, target_revision) if db is not None else None
            if db is None or target_row is None:
                raise ValueError("Target revision not found in manuscript history")
            try:
                source = self._read()
                current_bytes = (_digest(source), _decode(source)[0])
            except (OSError, ValueError):
                # An explicit historical comparison can still use retained data.
                current_bytes = None
            config = None
            if self.language.strip().lower() == "auto":
                target_text = (current_bytes[1] if current_bytes is not None and current_bytes[0] == target_revision
                               else self._retained_revision_text(db, target_revision))
                if target_text is not None:
                    config = self._fixed_auto_config(target_text)
            current = self._capture_comparison_revision(db, target_row, config=config, current_bytes=current_bytes)
        return current, target_row, config, current_bytes

    def delta(self, base_revision: str | None = None, target_revision: str | None = None) -> dict[str, Any]:
        """Compare retained measurements or the captured current source, never interpolating."""
        if base_revision is not None and not RECOVERY_ID.fullmatch(base_revision):
            raise ValueError("Invalid base revision identifier")
        if target_revision is not None and not RECOVERY_ID.fullmatch(target_revision):
            raise ValueError("Invalid target revision identifier")
        with self._lock(), (closing(self._database(readonly=True)) if self._database_exists() else nullcontext()) as db:
            # Capture the revision selection, measurements and any retained text together.
            if db is not None:
                db.execute("BEGIN")
            history = self._timeline_rows(db, 100, positions_only=True) if db is not None else []
            current, target_row, config, current_bytes = self._comparison_target(db, target_revision)
            baseline_id = base_revision
            if baseline_id is None and target_row is not None:
                baseline_id = self._implicit_base_id(history, target_row, explicit=target_revision is not None)
            base_row = self._revision_row(db, baseline_id) if db is not None and baseline_id is not None else None
            if base_revision is not None and base_row is None:
                raise ValueError("Base revision not found in manuscript history")
            baseline = (self._capture_comparison_revision(db, base_row, config=config, current_bytes=current_bytes)
                        if db is not None and base_row is not None else None)

        # Measurements and chapter matching may be expensive. They use captured bytes
        # after releasing the SQLite snapshot and the document's state lock.
        target = self._comparison_snapshot(current, config)
        if baseline is None or not (current.compatible and baseline.compatible):
            return {
                "schema_version": "lixity-timeline/1",
                "document": self.document,
                "has_baseline": False,
                "revisions_count": len(history),
                "base": None,
                "current": target,
                "deltas": None,
                "chapter_deltas": [],
                "chapter_matching": {"clear": True, "matched": 0, "unmatched": 0, "ambiguous": 0},
            }

        base = target if baseline.revision == current.revision else self._comparison_snapshot(baseline, config)
        return {
            "schema_version": "lixity-timeline/1",
            "document": self.document,
            "has_baseline": True,
            "revisions_count": len(history),
            "base": base,
            "current": target,
            **_comparison_fields(base, target),
        }


@lru_cache(maxsize=16)
def _chapter_context(
    cfg_json: str, lang_key: str,
) -> tuple[CorpusConfig, Any, re.Pattern[str], frozenset[str], bool, bool]:
    cfg = CorpusConfig.model_validate_json(cfg_json)
    resolved = resolve_language(cfg.model_copy(update={"language": lang_key}))
    word_re = compile_word_pattern(resolved.word_regex)
    function_words = resolved.function_words
    return (
        cfg,
        resolved,
        word_re,
        function_words,
        bool(function_words),
        indirect_speech_available(lang_key),
    )


def _sticky_counts(
    body: str, c_sent_tokens: list[list[str]], word_re: re.Pattern[str],
    lang_key: str, function_words: frozenset[str], cfg: CorpusConfig,
) -> tuple[int, int]:
    sticky_sents = sticky_denom = 0
    raw_scenes, _ = split_scenes(body)
    for scene_raw in raw_scenes:
        if len(raw_scenes) == 1 and scene_raw == body:
            scene_tokens = iter(c_sent_tokens)
        else:
            scene_clean = prose_text(scene_raw, _front_matter=False)
            if not word_re.search(scene_clean):
                continue
            scene_tokens = (
                [word.lower() for word in word_re.findall(sentence)]
                for sentence in split_prose_sentences(scene_clean, lang_key)
            )
        for sentence_tokens in scene_tokens:
            if sentence_tokens:
                sticky_denom += 1
                sticky_sents += measure_function_words(
                    sentence_tokens, function_words,
                    min_words=cfg.sticky_min_words, min_pct=cfg.sticky_glue_pct,
                ).sticky
    return sticky_sents, sticky_denom


@dataclass(frozen=True)
class _ChapterMeasurement:
    words: int
    asl: float | None
    dialogue_pct: float | None
    signature: tuple[str, ...]
    text_hash: str
    tokens: tuple[str, ...]
    sentence_lengths: tuple[int, ...]
    dialogue_words: int
    sticky_sentences: int
    sticky_total: int
    indirect_words: int
    indirect_hits: int


@lru_cache(maxsize=256)
def _measure_chapter_body(
    body: str, cfg_json: str, lang_key: str,
) -> _ChapterMeasurement | None:
    cfg, resolved, word_re, function_words, sticky_available, ind_speech_available = _chapter_context(
        cfg_json, lang_key
    )
    chapter = quoted_prose(body, cfg, language=resolved, chapter_body=True)
    cl_b = chapter.text
    c_words = word_re.findall(cl_b)
    if not c_words:
        return None
    n_cw = len(c_words)
    c_lower = tuple(w.lower() for w in c_words)
    sig, text_hash = _chapter_signature(list(c_lower))
    c_sentences = split_prose_sentences(cl_b, lang_key)
    c_sent_tokens = [[w.lower() for w in word_re.findall(s)] for s in c_sentences]
    c_sent_lengths = tuple(len(toks) for toks in c_sent_tokens if toks)
    c_total_sents = len(c_sent_lengths)
    c_asl = (sum(c_sent_lengths) / c_total_sents) if c_total_sents else 0.0
    c_dial_words = count_quoted_words(cl_b, word_re, chapter.analysis.spans)
    c_dial_pct = (c_dial_words / n_cw) * 100.0

    sticky_sents, sticky_denom = (
        _sticky_counts(body, c_sent_tokens, word_re, lang_key, function_words, cfg)
        if sticky_available else (0, 0)
    )

    ind_words = 0
    ind_hits = 0
    if ind_speech_available:
        ind_words = n_cw
        for start, end in chapter.regions:
            analysis = chapter.slice_analysis(start, end)
            excluded = merge_quotation_spans((*analysis.quote_ranges, *analysis.unclear))
            ind_hits += len(find_indirect_speech_spans(cl_b[start:end], excluded, lang_key))

    return _ChapterMeasurement(
        n_cw,
        round(float(c_asl), 2) if c_total_sents > 0 else None,
        round(float(c_dial_pct), 2) if n_cw > 0 else None,
        tuple(sig),
        text_hash,
        c_lower,
        c_sent_lengths,
        c_dial_words,
        sticky_sents,
        sticky_denom,
        ind_words,
        ind_hits,
    )


def _chapter_prefix(main_text: str, cfg: CorpusConfig, chapter_count: int) -> str | None:
    """Return prose before reusable chapters, or None when the full text must be measured."""
    if cfg.word_regex is not None:
        return None
    headings = chapter_heading_spans(main_text, cfg)
    if not headings:
        return "" if chapter_count == 1 else None
    if chapter_count != len(headings):
        return None
    prefix = main_text[:headings[0][0]]
    lines = _without_comments(prefix).splitlines(keepends=True)
    first = "".join(lines[_front_matter_end(lines):]).strip()
    if not first:
        return ""
    return prefix if first.startswith("# ") else None


def _snapshot_prose(
    text: str, cfg: CorpusConfig, resolved: ResolvedLanguage,
) -> tuple[list[str], list[int], int]:
    word_re = compile_word_pattern(resolved.word_regex)
    projection = quoted_prose(text, cfg, language=resolved)
    tokens = [token.lower() for token in word_re.findall(projection.text)]
    sentences = split_prose_sentences(projection.text, resolved.key)
    lengths = [n for n in (len(word_re.findall(sentence)) for sentence in sentences) if n > 0]
    dialogue = count_quoted_words(projection.text, word_re, projection.analysis.spans)
    return tokens, lengths, dialogue


def _snapshot_metrics(
    lower_tokens: list[str], sent_lengths: list[int], dialog_words: int,
) -> dict[str, int | float | None]:
    n_tokens = len(lower_tokens)
    mattr_score = mattr_value(lower_tokens) if lower_tokens else None
    total_sentences = len(sent_lengths)
    if total_sentences > 0:
        asl = sum(sent_lengths) / total_sentences
        variance = sum((x - asl) ** 2 for x in sent_lengths) / total_sentences
        sentence_cv = (math.sqrt(variance) / asl) if asl else 0.0
    else:
        asl = 0.0
        sentence_cv = 0.0

    dialog_ratio = (dialog_words / n_tokens) * 100.0 if n_tokens else 0.0

    return {
        "sentences": int(total_sentences),
        "asl": round(float(asl), 3) if total_sentences > 0 else None,
        "asl_cv": round(float(sentence_cv), 4) if total_sentences > 0 else None,
        "dialogue_ratio": round(float(dialog_ratio), 3) if n_tokens > 0 else None,
        "mattr": round(float(mattr_score), 4) if mattr_score is not None else None,
    }


def analyze_manuscript_snapshot(
    text: str,
    *,
    language: str = "en",
    project_config: Mapping[str, Any] | None = None,
    config: CorpusConfig | None = None,
) -> dict[str, Any]:
    """Compute deterministic offline stylometric metrics for a manuscript snapshot."""
    if config is None:
        cfg, resolved = resolve_document_config(
            text, language or "en", project_config=project_config
        )
    else:
        cfg = config
        resolved = resolve_language(cfg, sample_text=text)
    lang_key = resolved.key
    cfg_json = cfg.model_dump_json()

    main_text = before_appendix(text, cfg)
    clean_words = len(legacy_whitespace_text(main_text, cfg).split())

    ch_list = split_chapters(main_text, cfg)

    chapters: list[dict[str, Any]] = []
    all_corpus_sentence_lengths: list[int] = []
    total_sticky_sentences = 0
    total_sticky_denom = 0
    indirect_speech_words = 0
    all_indirect_speech = 0
    chapter_lower_tokens: list[str] = []
    chapter_dial_words = 0

    for number, title, body in ch_list:
        content_hash = hashlib.sha256((title + "\0" + body).encode()).hexdigest()
        measured = _measure_chapter_body(body, cfg_json, lang_key)
        if measured is None:
            chapters.append({
                "num": int(number),
                "title": str(title),
                "words": 0,
                "asl": None,
                "dialog_pct": None,
                "sig": [],
                "text_hash": "", "content_sha256": content_hash,
            })
            continue

        chapters.append({
            "num": int(number),
            "title": str(title),
            "words": measured.words,
            "asl": measured.asl,
            "dialog_pct": measured.dialogue_pct,
            "sig": list(measured.signature),
            "text_hash": measured.text_hash, "content_sha256": content_hash,
        })
        chapter_lower_tokens.extend(measured.tokens)
        chapter_dial_words += measured.dialogue_words
        all_corpus_sentence_lengths.extend(measured.sentence_lengths)
        total_sticky_sentences += measured.sticky_sentences
        total_sticky_denom += measured.sticky_total
        indirect_speech_words += measured.indirect_words
        all_indirect_speech += measured.indirect_hits

    prefix = _chapter_prefix(main_text, cfg, len(ch_list))
    if prefix is None:
        lower_tokens, sent_lengths, dialog_words = _snapshot_prose(main_text, cfg, resolved)
    elif prefix:
        lower_tokens, sent_lengths, dialog_words = _snapshot_prose(prefix, cfg, resolved)
        lower_tokens.extend(chapter_lower_tokens)
        sent_lengths.extend(all_corpus_sentence_lengths)
        dialog_words += chapter_dial_words
    else:
        lower_tokens, sent_lengths, dialog_words = chapter_lower_tokens, all_corpus_sentence_lengths, chapter_dial_words

    rhythm = compute_rhythm_profile(
        all_corpus_sentence_lengths, short_sentence_max=cfg.short_sentence_max
    )
    raw_entropy = rhythm.get("length_entropy")
    return {
        "words": int(clean_words),
        **_snapshot_metrics(lower_tokens, sent_lengths, dialog_words),
        "length_entropy": round(float(raw_entropy), 4) if raw_entropy is not None else None,
        "sticky_pct": (
            round(total_sticky_sentences / total_sticky_denom * 100.0, 2)
            if total_sticky_denom else None
        ),
        "indirect_speech_per_1000": (
            round(all_indirect_speech / indirect_speech_words * 1000.0, 2)
            if indirect_speech_words else None
        ),
        "flags_count": None,
        "chapter_metrics": chapters,
    }


_GENERIC_CHAPTER_TITLE_RE = re.compile(
    r"^(?:(?:chapter|kapitel|chapitre|cap[ií]tulo|capitolo|hoofdstuk)\s+)?"
    r"(?:\d+|[ivxlcdm]+)$",
    re.IGNORECASE,
)


def _chapter_signature(tokens: list[str]) -> tuple[list[str], str]:
    """Build a compact, non-reversible content signature for chapter matching."""
    if not tokens:
        return [], ""
    text_hash = hashlib.blake2b(
        " ".join(tokens).encode("utf-8"), digest_size=8, person=b"lixityc2"
    ).hexdigest()
    if len(tokens) >= 6:
        shingles = {" ".join(tokens[i : i + 3]) for i in range(len(tokens) - 2)}
    else:
        shingles = set(tokens)
    hashes = sorted(
        hashlib.blake2b(s.encode("utf-8"), digest_size=8, person=b"lixityc1").hexdigest()
        for s in shingles
    )
    return hashes[:32], text_hash


def _norm_chapter_title(title: Any) -> str:
    return " ".join(str(title or "").strip().casefold().split())


def _is_generic_chapter_title(norm_title: str) -> bool:
    return not norm_title or bool(_GENERIC_CHAPTER_TITLE_RE.fullmatch(norm_title))


def _chapter_similarity(base_ch: Mapping[str, Any], target_ch: Mapping[str, Any]) -> float | None:
    b_hash = str(base_ch.get("text_hash") or "")
    t_hash = str(target_ch.get("text_hash") or "")
    if b_hash and t_hash and b_hash == t_hash:
        return 1.0
    b_sig = base_ch.get("sig")
    t_sig = target_ch.get("sig")
    if not isinstance(b_sig, list) or not isinstance(t_sig, list) or not b_sig or not t_sig:
        return None
    set_b = set(b_sig)
    set_t = set(t_sig)
    union = len(set_b | set_t)
    return (len(set_b & set_t) / union) if union else 0.0


def _content_index(chapters: list[dict[str, Any]]) -> dict[str, list[int]]:
    index: dict[str, list[int]] = defaultdict(list)
    for i, chapter in enumerate(chapters):
        if digest := chapter.get("text_hash"):
            index[digest].append(i)
    return index


def _mutual_chapter_matches(
    base_chapters: list[dict[str, Any]], target_chapters: list[dict[str, Any]],
    remaining_b: list[int], remaining_t: list[int],
) -> dict[int, int]:
    base_candidates: dict[int, list[tuple[float, int]]] = defaultdict(list)
    target_candidates: dict[int, list[tuple[float, int]]] = defaultdict(list)
    for bi in remaining_b:
        for ti in remaining_t:
            score = _chapter_similarity(base_chapters[bi], target_chapters[ti])
            if score:
                base_candidates[bi].append((score, ti))
                target_candidates[ti].append((score, bi))
    for candidates in (*base_candidates.values(), *target_candidates.values()):
        candidates.sort(reverse=True)
    inferred: dict[int, int] = {}
    for bi, candidates in base_candidates.items():
        score, ti = candidates[0]
        target_choices = target_candidates[ti]
        base_runner_up = candidates[1][0] if len(candidates) > 1 else 0.0
        target_runner_up = target_choices[1][0] if len(target_choices) > 1 else 0.0
        if (target_choices[0][1] == bi and score >= 0.35
                and score - max(base_runner_up, target_runner_up) >= 0.12):
            inferred[ti] = bi
    return inferred


def _distinct_chapter_titles(titles: list[str]) -> bool:
    return len(titles) == 1 or (
        len(set(titles)) == len(titles)
        and not any(_is_generic_chapter_title(title) for title in titles)
    )


def _exact_chapter_matches(
    base_chapters: list[dict[str, Any]], target_chapters: list[dict[str, Any]],
) -> dict[int, int]:
    """Pair only content hashes that occur exactly once in both revisions."""
    matches = {}
    base_by_content = _content_index(base_chapters)
    for digest, targets in _content_index(target_chapters).items():
        bases = base_by_content.get(digest, [])
        if len(bases) == len(targets) == 1:
            matches[targets[0]] = bases[0]
    return matches


def _match_chapters(
    base_chapters: list[dict[str, Any]],
    target_chapters: list[dict[str, Any]],
) -> list[tuple[dict[str, Any] | None, str]]:
    """Pair target chapters with base chapters only when correspondence is clear."""
    n_b = len(base_chapters)
    n_t = len(target_chapters)
    if not n_t or not n_b:
        return [(None, "unmatched")] * n_t

    matched_t = _exact_chapter_matches(base_chapters, target_chapters)
    matched_b = set(matched_t.values())
    remaining_b = [bi for bi in range(n_b) if bi not in matched_b]
    remaining_t = [ti for ti in range(n_t) if ti not in matched_t]
    base_titles = [_norm_chapter_title(ch.get("title")) for ch in base_chapters]
    target_titles = [_norm_chapter_title(ch.get("title")) for ch in target_chapters]
    stable_layout = base_titles == target_titles and all(bi == ti for ti, bi in matched_t.items())
    # Compare signatures only within a bounded remainder and require mutual leads.
    if stable_layout and len(remaining_b) * len(remaining_t) <= _MAX_CHAPTER_SIMILARITY_PAIRS:
        inferred = _mutual_chapter_matches(base_chapters, target_chapters, remaining_b, remaining_t)
        stable_layout = all(bi == ti for ti, bi in inferred.items())
        if stable_layout:
            matched_t.update(inferred)

    # Titles alone cannot support a match through a structural change.
    if stable_layout and _distinct_chapter_titles(base_titles):
        return [(chapter, "matched") for chapter in base_chapters]

    has_unmatched_base = len(matched_t) < n_b
    results: list[tuple[dict[str, Any] | None, str]] = []
    for ti in range(n_t):
        if ti in matched_t:
            results.append((base_chapters[matched_t[ti]], "matched"))
        elif has_unmatched_base:
            results.append((None, "ambiguous"))
        else:
            results.append((None, "unmatched"))
    return results


def summarize_chapter_matching(chapter_deltas: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize how many target chapters have clear correspondence."""
    matched = sum(1 for ch in chapter_deltas if ch.get("match_status") == "matched")
    unmatched = sum(1 for ch in chapter_deltas if ch.get("match_status") == "unmatched")
    ambiguous = sum(1 for ch in chapter_deltas if ch.get("match_status") == "ambiguous")
    changed = sum(1 for ch in chapter_deltas if ch.get("changed"))
    return {
        "clear": ambiguous == 0,
        "matched": matched,
        "changed": changed,
        "unmatched": unmatched,
        "ambiguous": ambiguous,
    }


def diff_snapshots(
    base: dict[str, Any],
    target: dict[str, Any],
) -> tuple[dict[str, float | int | None], list[dict[str, Any]]]:
    """Compute exact global and per-chapter metric deltas between two snapshots."""
    def _diff(key: str, digits: int) -> float | int | None:
        a, b = base.get(key), target.get(key)
        if a is None or b is None:
            return None
        val = b - a
        return int(val) if digits == 0 else round(float(val), digits)

    deltas: dict[str, float | int | None] = {
        "words": _diff("words", 0),
        "sentences": _diff("sentences", 0),
        "asl": _diff("asl", 2),
        "asl_cv": _diff("asl_cv", 4),
        "dialogue_ratio": _diff("dialogue_ratio", 2),
        "mattr": _diff("mattr", 4),
        "length_entropy": _diff("length_entropy", 4),
        "sticky_pct": _diff("sticky_pct", 2),
        "indirect_speech_per_1000": _diff("indirect_speech_per_1000", 2),
        "flags_count": _diff("flags_count", 0),
    }
    base_chapters = list(base.get("chapter_metrics", []))
    target_chapters = list(target.get("chapter_metrics", []))
    pairings = _match_chapters(base_chapters, target_chapters)
    chapter_deltas: list[dict[str, Any]] = []
    for target_chapter, (base_chapter, match_status) in zip(target_chapters, pairings, strict=True):
        sentence_length_delta = (
            round(float(target_chapter["asl"]) - float(base_chapter["asl"]), 2)
            if base_chapter is not None and target_chapter.get("asl") is not None and base_chapter.get("asl") is not None
            else None
        )
        dialogue_share_delta = (
            round(float(target_chapter["dialog_pct"]) - float(base_chapter["dialog_pct"]), 2)
            if base_chapter is not None and target_chapter.get("dialog_pct") is not None and base_chapter.get("dialog_pct") is not None
            else None
        )
        word_count_delta = int(target_chapter["words"]) - int(base_chapter["words"]) if base_chapter is not None else None
        moved = metrics_changed = text_changed = None
        if base_chapter is not None:
            moved = int(base_chapter["num"]) != int(target_chapter["num"])
            metrics_changed = any(delta for delta in (word_count_delta, sentence_length_delta, dialogue_share_delta))
            if base_chapter.get("content_sha256") and target_chapter.get("content_sha256"):
                text_changed = base_chapter["content_sha256"] != target_chapter["content_sha256"]
            elif (base_chapter.get("text_hash") and target_chapter.get("text_hash")
                  and base_chapter["text_hash"] != target_chapter["text_hash"]):
                text_changed = True
        changed = bool(text_changed or moved or metrics_changed)
        chapter_deltas.append({
            "num": int(target_chapter["num"]),
            "title": str(target_chapter["title"]),
            "base_num": int(base_chapter["num"]) if base_chapter is not None else None,
            "base_title": str(base_chapter["title"]) if base_chapter is not None else None,
            "match_status": match_status,
            "changed": changed, "text_changed": text_changed, "metrics_changed": metrics_changed, "moved": moved,
            "words": int(target_chapter["words"]),
            "words_delta": word_count_delta,
            "asl": target_chapter.get("asl"),
            "asl_delta": sentence_length_delta,
            "dialog_pct": target_chapter.get("dialog_pct"),
            "dialog_pct_delta": dialogue_share_delta,
        })
    return deltas, chapter_deltas


def _comparison_fields(base: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    """Project comparable snapshots into the shared delta fields."""
    deltas, chapter_deltas = diff_snapshots(base, target)
    return {
        "deltas": deltas,
        "chapter_deltas": chapter_deltas,
        "chapter_matching": summarize_chapter_matching(chapter_deltas),
    }


def _chapter_word_changes(before_text: str, after_text: str) -> list[dict[str, str]] | None:
    """Compare small word spans, using unchanged lines to partition larger edits."""
    budget = 4_000_000
    changes: list[dict[str, str]] = []

    def compare_words(before: list[str], after: list[str]) -> bool:
        nonlocal budget
        start = 0
        left, right = len(before), len(after)
        while start < min(left, right) and before[start] == after[start]:
            start += 1
        while min(left, right) > start and before[left - 1] == after[right - 1]:
            left -= 1
            right -= 1
        cost = (left - start) * (right - start)
        if cost > budget:
            return False
        budget -= cost
        before, after = before[start:left], after[start:right]
        for op, a, b, c, d in SequenceMatcher(None, before, after).get_opcodes():
            if op != "equal":
                changes.append({"before": " ".join(before[a:b]), "after": " ".join(after[c:d])})
        return True

    if compare_words(before_text.split(), after_text.split()):
        return changes
    old_lines, new_lines = before_text.splitlines(), after_text.splitlines()
    line_cost = len(old_lines) * len(new_lines)
    if line_cost > budget:
        return None
    budget -= line_cost
    for op, a, b, c, d in SequenceMatcher(None, old_lines, new_lines).get_opcodes():
        if op != "equal" and not compare_words(" ".join(old_lines[a:b]).split(), " ".join(new_lines[c:d]).split()):
            return None
    return changes


def compare_texts(
    base_text: str,
    target_text: str,
    *,
    language: str = "en",
    project_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare two manuscript Markdown strings and return enriched stylometric deltas."""
    config, _ = resolve_document_config(target_text, language or "en", project_config=project_config)
    base_snap = analyze_manuscript_snapshot(base_text, config=config)
    target_snap = analyze_manuscript_snapshot(target_text, config=config)
    comparison = _comparison_fields(base_snap, target_snap)
    if any(ch["text_changed"] for ch in comparison["chapter_deltas"]):
        base_bodies = {n: body for n, _, body in split_chapters(base_text, config)}
        target_bodies = {n: body for n, _, body in split_chapters(target_text, config)}
        for chapter in comparison["chapter_deltas"]:
            if chapter["text_changed"]:
                changes = _chapter_word_changes(base_bodies[chapter["base_num"]], target_bodies[chapter["num"]])
                if changes is None:
                    chapter["word_changes_limited"] = True
                else:
                    chapter["word_changes"] = changes
    return {
        "schema_version": "lixity-diff/1",
        "has_baseline": True,
        "base": base_snap,
        "current": target_snap,
        **comparison,
    }
