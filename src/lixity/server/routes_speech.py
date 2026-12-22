"""Project-bound speech previews/jobs; browser prose and paths are never inputs."""

from __future__ import annotations

import base64
import binascii
import hashlib
import io
import re
import sqlite3
import threading
import warnings
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any, BinaryIO
from urllib.parse import parse_qs, urlparse

from ..audio_editions import EditionChanged
from ..config import load_project_config, read_explicit_project_config
from ..io import FileUtils
from ..log import get_logger, log_event
from ..manuscript_editions import edition_settings
from ..markdown_parser import split_chapters
from ..pipeline import document_paragraph_texts, resolve_document_config
from ..speech import MAX_SEGMENT_CHARS
from ..speech_artifacts import (
    MAX_CHAPTER_AUDIO_BYTES,
    ChapterAudioChanged,
    delete_chapter_audio,
    list_project_audio,
    retain_chapter_audio,
)
from ..speech_cache import project_audio_cache
from ..speech_direction import (
    BaseDirectionConflict,
    CoquiDirectionConflict,
    Direction,
    MLXDirectionConflict,
    NarratorConflict,
    PassageAnchor,
    SpeechSegment,
    UnsupportedDirection,
    build_speech_plan,
    direction_id,
    direction_snapshot,
    direction_state,
    plan_json,
    render_direction_snapshot,
    save_direction,
    saved_directions,
)
from ..speech_export import ssml_export, timeline_json
from ..speech_jobs import SpeechJobs, SpeechStaleReason, prepare_speech_source
from ..speech_probe import (
    DEFAULT_PROBE_SECONDS,
    DURATION_METHOD,
    MAX_PROBE_SECONDS,
    MIN_PROBE_SECONDS,
    PROBE_METHOD_VERSION,
    PROBE_SCHEMA,
)
from ..speech_profiles import (
    CURRENT_AUDIO_SCHEMA,
    DEFAULT_PARAGRAPH_PAUSE,
    DEFAULT_SCENE_PAUSE,
    EXTERNAL_ENGINES,
    MAX_AUDIO_PROFILES,
    AudioProfile,
    audio_capabilities,
    audio_schema_number,
    parse_audio_settings,
    requires_audio_migration,
    resolve_audio_profile,
)
from ..speech_recording_settings import MAX_REFERENCE_SECONDS, resolve_audio_recording_settings
from ..speech_references import (
    SpeechReference,
    VoiceReference,
    read_reference_input,
    references_for_plan,
    references_unchanged,
)
from ..speech_status import native_worker_inventory
from ..speech_trim import MAX_TRIM_INPUT_SECONDS, configured_soundcraft, trim_audio_take
from ..speech_worker import reference_format
from ..workspace_labels import workspace_labels_for
from ._base import ResponseMixin
from .pdf_context import manuscript_pdf_token, project_settings_token


class _SpeechStale(ValueError):
    pass


class _VoiceProbeError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


_PROBE_IDENTITY = re.compile(r"[0-9a-f]{64}\Z")


_AUDIO_CLIENT_EVENTS = frozenset({
    "render_blocked_context", "render_blocked_profile", "render_blocked_direction",
    "render_submit_failed", "render_poll_failed", "render_error_shown",
    "generated_audio_playing", "generated_audio_failed",
    "recording_preflight_failed", "recording_start_failed", "recording_capture_failed",
    "recording_finish_failed", "author_recording_ready", "reference_save_failed",
    "teleprompter_capture_ready", "teleprompter_capture_failed",
})


class SpeechRoutesMixin(ResponseMixin):
    _speech_manager_lock = threading.Lock()

    def _handle_audio_client_diagnostic(self, payload: dict[str, Any]) -> None:
        """Retain enumerated observations from the same-origin audio interface."""
        event = payload.get("event")
        correlation = payload.get("diagnostic_id")
        if (payload.keys() - {"event", "diagnostic_id"}
                or not isinstance(event, str) or event not in _AUDIO_CLIENT_EVENTS
                or ("diagnostic_id" in payload and (
                    not isinstance(correlation, str) or re.fullmatch(r"[0-9a-f]{16}", correlation) is None
                ))):
            self._json({"ok": False, "message": "Invalid audio diagnostic event"}, 400)
            return
        log_event(get_logger("server"), "audio_client", id=correlation, observation=event)
        self._send(204, b"", "text/plain")

    def _handle_audio_take_trim(self, payload: dict[str, Any]) -> None:
        """Return a verified audio excerpt for review without writing to the project."""
        try:
            if set(payload) != {"project_token", "source_sha256", "audio", "start_frame", "end_frame"}:
                raise ValueError("Supply a WAV, a sample range and the selected manuscript context")
            with self._workspace_lock:
                _text, _digest, _settings, key = self._speech_bound(payload)
            executable = configured_soundcraft()
            if executable is None:
                raise ValueError("SoundCraft CLI is not configured")
            audio = trim_audio_take(executable, payload["audio"], payload["start_frame"], payload["end_frame"])
            with self._workspace_lock:
                if self._speech_bound(payload)[3] != key:
                    raise _SpeechStale("The selected audio context has changed; try again")
                self._json({"ok": True, "audio": audio})
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _handle_speech_audio_import(self, payload: dict[str, Any]) -> None:
        """Retain an explicitly selected chapter WAV, without transcript assumptions."""
        maximum = 48 * 1024 * 1024
        try:
            if set(payload) != {"project_token", "source_sha256", "chapter", "audio"}:
                raise ValueError("Supply one chapter WAV and its selected manuscript context")
            encoded = payload["audio"]
            if not isinstance(encoded, str) or len(encoded) > 4 * ((maximum + 2) // 3):
                raise ValueError("Chapter WAV import exceeds the 48 MiB browser limit; use audio-import CLI")
            audio = base64.b64decode(encoded, validate=True)
            if len(audio) > maximum:
                raise ValueError("Chapter WAV import exceeds the 48 MiB browser limit; use audio-import CLI")
            with self._workspace_lock:
                text, digest, settings, _key = self._speech_bound(payload)
                root = self.get_author_project_root()
                if root is None:
                    raise ValueError("Open a manuscript project before importing chapter audio")
                prepare_speech_source(text, language=self.language, mode="chapter", chapter=payload["chapter"],
                                     project_config=settings, for_export=True)

                def valid() -> bool:
                    self._speech_bound(payload)
                    return True

                artifact = retain_chapter_audio(root, audio, source_sha256=digest, chapter=payload["chapter"],
                                                origin="imported", manuscript=self.source_input, valid=valid)
            self._json({"ok": True, "schema_version": "lixity-chapter-audio/1", "artifact": asdict(artifact)})
        except (OSError, ValueError, RuntimeError, UserWarning, binascii.Error) as exc:
            self._speech_error(exc)

    def _handle_speech_audio_delete(self, payload: dict[str, Any]) -> None:
        """Delete the chapter recording the author reviewed in the current workspace."""
        try:
            if set(payload) != {"project_token", "source_sha256", "chapter", "audio_sha256"}:
                raise ValueError("Supply the selected chapter recording and manuscript context")
            with self._workspace_lock:
                _, digest, _, _ = self._speech_bound(payload)
                root = self.get_author_project_root()
                if root is None:
                    raise ValueError("Open a manuscript project before deleting chapter audio")
                cleaned = delete_chapter_audio(root, source_sha256=digest, chapter=payload["chapter"],
                                               audio_sha256=payload["audio_sha256"])
            self._json({"ok": True, "cleanup_pending": not cleaned})
        except ChapterAudioChanged:
            self._json({"ok": False, "code": "chapter-audio-changed",
                        "message": workspace_labels_for(self.language)["speech_chapter_audio_changed"]}, 409)
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _mix_edition(self, params: dict[str, Any]) -> None:
        from .. import audio_editions as editions

        with self._workspace_lock:
            text, _, settings, bound = self._speech_bound(params)
            root = self.get_author_project_root()
            if root is None or not self.source_input:
                raise ValueError("Open a manuscript project")
            source = Path(self.source_input).resolve().relative_to(root).as_posix()
            slots = editions.manuscript_slots(text, settings.get("language", self.language), settings)
            slot = next((row for row in slots if row["slot"] == params.get("slot")), None)
            if slot is None or not isinstance(params.get("tracks"), list):
                raise ValueError("Choose a chapter and its takes")

        def still_current() -> None:
            if self._speech_bound(params)[3] != bound:
                raise _SpeechStale("The manuscript changed during mixing")

        mixed = editions.store_mix(root, source, slot, params["tracks"], params.get("start", 0),
                                   params.get("end"), still_current)
        self._json({"ok": True, "mixed": mixed})

    def _handle_audio_editions(self, payload: Any = None) -> None:
        from .. import audio_editions as editions

        try:
            writing = self.command == "POST"
            params: dict[str, Any] = payload if writing else self._speech_query()
            if writing and params.get("action") == "mix":
                self._mix_edition(params)
                return
            with self._workspace_lock:
                text, digest, settings, _ = self._speech_bound(params)
                root = self.get_author_project_root()
                if root is None or not self.source_input:
                    raise ValueError("Open a manuscript project")
                source = Path(self.source_input).resolve().relative_to(root).as_posix()
                slots = editions.manuscript_slots(text, settings.get("language", self.language), settings)
                created = None
                if writing:
                    revision = params.get("expected_revision")
                    if revision is not None and (type(revision) is not int or revision < 0):
                        raise ValueError("Supply the observed nonnegative selection revision")
                    if params.get("action") == "create":
                        def validate_context() -> None:
                            self._speech_bound(params)

                        created = editions.create_edition(root, source, params["name"], params["language"],
                                                          digest=digest, slots=slots, duplicate=params.get("duplicate"),
                                                          profile=settings.get("audio", {}).get("selected"),
                                                          import_current=params.get("import_current") is True,
                                                          validate_context=validate_context)
                    elif params.get("action") == "preview":
                        from ..speech_artifacts import preview_chapter_audio

                        self._json({"ok": True, "entries": preview_chapter_audio(root, digest)})
                        return
                    elif params.get("action") == "reassign":
                        editions.choose(root, source, params["edition"], params["slot"], params["take"],
                                        params["expected"], current_slots_for_reassignment={s["slot"] for s in slots},
                                        expected_revision=params.get("expected_revision"))
                    elif params.get("action") == "select" and params.get("slot") in [s["slot"] for s in slots]:
                        editions.choose(root, source, params["edition"], params["slot"], params["take"], params["expected"],
                                        expected_revision=params.get("expected_revision"))
                    else:
                        raise ValueError("Unknown edition action or chapter")
                self._json({"ok": True, "schema_version": "lixity-audio-editions/1", "created": created,
                            "chapters": slots, "can_mix": configured_soundcraft() is not None, **editions.inventory(root, source)})
        except (KeyError, OSError, TypeError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self._speech_error(exc)

    def _handle_chapter_recording(self, payload: dict[str, Any]) -> None:
        from ..audio_editions import manuscript_slots
        from ..chapter_recording import draft

        try:
            with self._workspace_lock:
                text, digest, settings, _ = self._speech_bound(payload)
                root = self.get_author_project_root()
                if root is None or not self.source_input:
                    raise ValueError("Open a manuscript project")
                source = Path(self.source_input).resolve().relative_to(root).as_posix()
                slots = manuscript_slots(text, settings.get("language", self.language), settings)
                slot = next((s for s in slots if s["slot"] == payload.get("slot")), None)
                if slot is None:
                    raise ValueError("Choose an existing chapter")
                result = draft(root, source, digest, slot, payload["action"], offset=payload.get("offset"),
                               chunk=base64.b64decode(payload.get("chunk", ""), validate=True))
            if payload["action"] == "preview":
                self._send(200, result["audio"], "audio/wav", headers={"Cache-Control": "no-store"})
            else:
                self._json({"ok": True, **result})
        except (KeyError, OSError, TypeError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self._speech_error(exc)

    def _handle_edition_export(self) -> None:
        from tempfile import TemporaryFile

        from ..audio_editions import export_playlist, manuscript_slots

        try:
            params = self._speech_query(job=True)
            with self._workspace_lock:
                text, _, settings, key = self._speech_bound(params)
                root = self.get_author_project_root()
                if root is None or not self.source_input:
                    raise ValueError("Open a manuscript project")
                source = Path(self.source_input).resolve().relative_to(root).as_posix()
                slots = manuscript_slots(text, settings.get("language", self.language), settings)
            with TemporaryFile() as output:
                export_playlist(root, source, params["id"], slots, output)
                size = output.tell()
                output.seek(0)
                with self._workspace_lock:
                    if self._speech_bound(params)[3] != key:
                        raise _SpeechStale("The manuscript changed during export")
                self._send_stream(200, output, size, "application/zip", headers={
                    "Content-Disposition": 'attachment; filename="edition.zip"'})
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self._speech_error(exc)

    def _handle_edition_take(self, _query: Any = None) -> None:
        from ..audio_editions import open_take

        try:
            params = self._speech_query(job=True)
            with self._workspace_lock:
                _, _, _, key = self._speech_bound(params)
                root = self.get_author_project_root()
                if root is None or not self.source_input:
                    raise ValueError("Open a manuscript project")
                source = Path(self.source_input).resolve().relative_to(root).as_posix()
            with open_take(root, source, params["id"]) as stream:
                with self._workspace_lock:
                    if self._speech_bound(params)[3] != key:
                        raise _SpeechStale("The manuscript changed before playback")
                self._send_wav(stream)
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self._speech_error(exc)

    def _send_wav(self, stream: BinaryIO, filename: str | None = None) -> None:
        size = stream.seek(0, 2)
        start, end = 0, size - 1
        headers = {"Accept-Ranges": "bytes"}
        if filename:
            headers["Content-Disposition"] = f'inline; filename="{filename}"'
        requested = self.headers.get("Range")
        if requested:
            match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", requested)
            if match and any(match.groups()):
                first, last = match.groups()
                start = int(first) if first else max(0, size - int(last))
                end = min(int(last), size - 1) if first and last else size - 1
            else:
                start = size
            if start > end:
                self._send(416, b"", "audio/wav", headers={"Content-Range": f"bytes */{size}"})
                return
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        stream.seek(start)
        self._send_stream(206 if requested else 200, stream, end - start + 1, "audio/wav", headers=headers)

    def _handle_speech_audio_artifacts(self, _query: Any = None) -> None:
        try:
            query = self._speech_query()
            with self._workspace_lock:
                text, digest, settings, key = self._speech_bound(query)
                root = self.get_author_project_root()
                if root is None:
                    raise ValueError("Open a manuscript project before inspecting chapter audio")
                document, _resolved = resolve_document_config(text, self.language, project_config=settings)
                chapters = split_chapters(text, document) or [(1, "", text)]
            artifacts = list_project_audio(root, source_sha256=digest, max_chapter=max(row[0] for row in chapters))
            with self._workspace_lock:
                if self._speech_bound(query)[3] != key:
                    raise _SpeechStale("The audio workspace changed during verification; reload the inventory")
                self._json({"ok": True, "schema_version": "lixity-chapter-audio/1",
                            "artifacts": [asdict(entry) for entry in artifacts]})
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _handle_audio_schema(self, payload: dict[str, Any]) -> None:
        """Preview or explicitly apply the backed-up provider schema upgrade."""
        from contextlib import nullcontext
        from secrets import token_hex

        from ..env import xdg_data_home
        from ..research.repository import Repository
        from ..speech_migration import (
            prepare_schema4_migration,
            prepare_schema5_migration,
            prepare_schema6_migration,
        )

        try:
            if set(payload) - {"project_token", "source_sha256", "apply", "snapshot", "schema_version"}:
                raise ValueError("Supply the selected project and reviewed migration snapshot")
            schema = payload.get("schema_version", "lixity-audio-settings/4")
            schema_num = audio_schema_number(schema)
            if schema_num not in (4, 5, 6):
                raise ValueError("Choose a supported audio settings schema")
            apply = payload.get("apply", False)
            if type(apply) is not bool:
                raise ValueError("Apply must be a boolean")
            with self._workspace_lock:
                self._speech_bound(payload)
                root = self.get_author_project_root()
                if root is None:
                    raise ValueError("Open a manuscript project first")
                with Repository(root).locked() if apply else nullcontext():
                    prepare = {
                        4: prepare_schema4_migration,
                        5: prepare_schema5_migration,
                        6: prepare_schema6_migration,
                    }[schema_num]
                    prepared = prepare(root, source_input=self.source_input)
                    if not apply:
                        self._json({"ok": True, "migration": prepared.public_dict()})
                        return
                    if payload.get("snapshot") != prepared.snapshot:
                        raise ValueError("Migration snapshot changed; preview the upgrade again")
                    next_token = project_settings_token(root, self.source_input, config_bytes=prepared.candidate_config_bytes)
                    next_manuscript_token = manuscript_pdf_token(
                        self.source_input, project_root=self.workspace_root,
                        language=self.language, title=self.title, thresholds=self.thresholds,
                        config_bytes=prepared.candidate_config_bytes,
                    )
                    data_root = xdg_data_home()
                    backup_dir = data_root / "lixity" / "audio-backups"
                    backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
                    backup = backup_dir / f"audio-schema-{token_hex(12)}.zip"
                    result = prepared.apply(backup)
                self.refresh()
                response: dict[str, Any] = {
                    "ok": True, "migration": result, "backup": str(backup), "settings": prepared.schema_audio,
                    "project_token": next_token,
                }
                if next_manuscript_token:
                    response["manuscript_project_token"] = next_manuscript_token
                self._json(response)
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    @staticmethod
    def _audit_upload(payload: dict[str, Any]) -> tuple[str, bytes]:
        allowed = {"project_token", "source_sha256", "audio", "filename", "transcript",
                   "mode", "chapter", "profile", "ignore_direction"}
        if set(payload) - allowed:
            raise ValueError("Supply an audio file and the selected manuscript scope")
        encoded = payload.get("audio")
        name = payload.get("filename")
        if not isinstance(encoded, str) or len(encoded) > 128 * 1024**2 or not isinstance(name, str):
            raise ValueError("Choose an audio file of at most 96 MiB; use the CLI for larger files")
        suffix = Path(name).suffix.lower()
        if suffix not in {".wav", ".flac", ".mp3"}:
            raise ValueError("Choose a WAV, FLAC or MP3 file")
        content = base64.b64decode(encoded, validate=True)
        if not content or len(content) > 96 * 1024**2:
            raise ValueError("Choose a nonempty audio file of at most 96 MiB")
        if type(payload.get("ignore_direction", False)) is not bool:
            raise ValueError("Ignore direction must be a boolean")
        return suffix, content

    def _handle_audio_audit(self, payload: dict[str, Any]) -> None:
        """Inspect an explicitly selected upload without retaining source bytes."""
        import tempfile

        from ..audio_audit import inspect_audio

        try:
            suffix, content = self._audit_upload(payload)
            with self._workspace_lock:
                text, _digest, settings, _key = self._speech_bound(payload)
                if payload.get("mode") == "manuscript":
                    if payload.get("chapter") is not None:
                        raise ValueError("Manuscript audit cannot select a chapter")
                elif payload.get("mode") == "chapter":
                    chapter = payload.get("chapter")
                    if type(chapter) is not int:
                        raise ValueError("Choose an existing chapter")
                    prepare_speech_source(text, language=self.language, mode="chapter",
                                          chapter=chapter, project_config=settings, for_export=True)
                else:
                    raise ValueError("Choose a chapter or manuscript audit")
                plan = None
                direction_hash = None
                if payload.get("transcript") is not None:
                    profile = (AudioProfile.model_validate(payload["profile"]) if "profile" in payload
                               else resolve_audio_profile(settings, language=self.language))
                    view = None if payload.get("ignore_direction") else self._direction_view(source_sha256=_digest)
                    direction_hash = view["direction_sha256"] if view else None
                    profiles = ({"narrator": profile} if settings.get("audio") is None and profile.engine in (*EXTERNAL_ENGINES, "pokka")
                                else parse_audio_settings(settings.get("audio"), language=self.language).profiles)
                    plan = build_speech_plan(text, profile, directions=saved_directions(view) if view else [],
                        profiles=profiles,
                        chapter=payload.get("chapter"), project_config=settings, for_export=True)
                language = self.language
            with tempfile.TemporaryDirectory(prefix="lixity-audio-audit-") as folder:
                audio = Path(folder) / ("chapter" + suffix)
                audio.write_bytes(content)
                result = inspect_audio(audio, expected_plan=plan, transcript=payload.get("transcript"), language=language)
            with self._workspace_lock:
                self._speech_bound(payload)
                root = self.get_author_project_root()
                if direction_hash is not None and (root is None or direction_snapshot(root) != direction_hash):
                    raise _SpeechStale("Speech direction changed during the audit; retry")
                result["context"] = {"source_sha256": payload["source_sha256"],
                                     "direction_sha256": direction_hash,
                                     "mode": payload["mode"], "chapter": payload.get("chapter")}
                self._json({"ok": True, "audit": result})
        except (OSError, ValueError, RuntimeError, UserWarning, binascii.Error) as exc:
            self._speech_error(exc)

    def _speech_manager(self) -> SpeechJobs:
        with self._speech_manager_lock:
            manager = getattr(self.server, "speech_jobs", None)
            if not isinstance(manager, SpeechJobs):
                manager = SpeechJobs()
                self.server.speech_jobs = manager
            return manager

    def _speech_bound(self, supplied: dict[str, Any]) -> tuple[str, str, dict[str, Any], str]:
        root, source = self.get_author_project_root(), self.source_input
        if not root or not source:
            raise ValueError("Open a manuscript project before using audio")
        Path(source).resolve().relative_to(root.resolve())
        expected = project_settings_token(root, source)
        if not expected or supplied.get("project_token") != expected:
            raise _SpeechStale("The selected project/settings changed; reload before using audio")
        text, digest = FileUtils.read_source_snapshot(source)
        if supplied.get("source_sha256") != digest:
            raise _SpeechStale("The manuscript changed; reload before using audio")
        with warnings.catch_warnings():
            warnings.simplefilter("error", UserWarning)
            settings = edition_settings(source, load_project_config(root), root=root)
        key = hashlib.sha256(
            (self.api_base + expected + digest + self.language + str(self._speech_generation)).encode()
        ).hexdigest()
        return text, digest, settings, key

    def _speech_query(self, *, job: bool = False, allow_engine: bool = False) -> dict[str, str]:
        if not self._same_origin():
            raise PermissionError("Cross-origin request forbidden")
        raw = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        required = {"project_token", "source_sha256", *(("id",) if job else ())}
        allowed = required | ({"engine"} if allow_engine else set())
        if not required <= set(raw) <= allowed or any(len(value) != 1 or not value[0] for value in raw.values()):
            raise ValueError("Supply one selected audio context and job ID when required")
        return {key: value[0] for key, value in raw.items()}

    def _speech_error(self, exc: Exception) -> None:
        code = (
            403
            if isinstance(exc, PermissionError)
            else 409
            if isinstance(exc, (_SpeechStale, EditionChanged))
            else 400
        )
        key = ("speech_base_direction_conflict" if isinstance(exc, BaseDirectionConflict) else
               "speech_coqui_direction_conflict" if isinstance(exc, CoquiDirectionConflict) else
               "speech_narrator_conflict" if isinstance(exc, NarratorConflict) else
               "speech_instructions_export_only" if isinstance(exc, (MLXDirectionConflict, UnsupportedDirection)) else None)
        message = workspace_labels_for(self.language)[key] if key else str(exc)
        response: dict[str, Any] = {"ok": False, "message": message}
        probe_code = getattr(exc, "code", None)
        if isinstance(probe_code, str) and re.fullmatch(r"[a-z0-9-]{1,64}", probe_code):
            response["code"] = probe_code
        elif isinstance(exc, (_SpeechStale, EditionChanged)):
            response["code"] = "stale-context"
        self._json(response, code)

    def _probe_for_context(self, text: str, config: dict[str, Any], target_seconds: int, source_sha256: str) -> Any:
        from ..speech_probe import build_voice_probe_script

        language = config.get("language", self.language)
        return build_voice_probe_script(
            text,
            language=language,
            project_config=config,
            target_seconds=target_seconds,
            source_sha256=source_sha256,
        )

    def _handle_voice_reference_take(self, payload: dict[str, Any]) -> None:
        """Suggest one contiguous passage from the selected manuscript."""
        from ..speech_take import select_reference_take

        try:
            if set(payload) - {"project_token", "source_sha256", "target_seconds", "words_per_minute"}:
                raise ValueError("Supply the selected manuscript context, duration and reading rate")
            seconds = payload.get("target_seconds", 60)
            rate = payload.get("words_per_minute", 130)
            if type(seconds) not in (int, float) or not 1 <= seconds <= 60:
                raise ValueError("A reference take must target between 1 and 60 seconds")
            if type(rate) not in (int, float) or not 60 <= rate <= 250:
                raise ValueError("Calibration rate must be between 60 and 250 words per minute")
            with self._workspace_lock:
                text, digest, settings, key = self._speech_bound(payload)
                root = self.get_author_project_root()
                if root is None:
                    raise _SpeechStale("The manuscript project closed while deriving the reference take")
                language = settings.get("language", self.language)
            take = select_reference_take(
                text, language=language, settings=settings, seconds=seconds, words_per_minute=rate,
            )
            with self._workspace_lock:
                if self._speech_bound(payload)[3] != key:
                    raise _SpeechStale("The selected audio context changed while deriving the reference take")
                self._json({"ok": True, "take": {**take, "source_sha256": digest}})
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _handle_voice_probe(self, payload: dict[str, Any]) -> None:
        """Derive a private script from the selected manuscript without writing it."""
        try:
            if set(payload) - {"project_token", "source_sha256", "target_seconds"}:
                raise ValueError("Supply the selected manuscript context and an optional probe duration")
            target = payload.get("target_seconds", DEFAULT_PROBE_SECONDS)
            if type(target) is not int or not MIN_PROBE_SECONDS <= target <= MAX_PROBE_SECONDS:
                raise _VoiceProbeError("invalid-probe-duration", "Probe duration must be between 120 and 180 seconds")
            with self._workspace_lock:
                text, digest, config, key = self._speech_bound(payload)
                probe = self._probe_for_context(text, config, target, digest)
                if self._speech_bound(payload)[3] != key:
                    raise _SpeechStale("The selected audio context changed while deriving the probe")
                self._json({"ok": True, "probe": probe.to_dict()})
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    @staticmethod
    def _reference_set_inspection(reference: Any) -> dict[str, Any]:
        from ..audio_pcm import read_pcm_wav
        from ..speech_reference_quality import assess_reference

        parts = []
        total = 0.0
        for index, part in enumerate(reference.parts, 1):
            (channels, width, rate), frames = read_pcm_wav(part.audio)
            duration = len(frames) / (channels * width * rate)
            total += duration
            parts.append({
                "index": index,
                "id": part.id,
                "transcript": part.transcript,
                "duration_seconds": round(duration, 3),
                "quality": assess_reference(part.audio),
                "fallback": index == reference.fallback_part_index,
            })
        return {
            "id": reference.id,
            "kind": "set",
            "part_count": len(parts),
            "duration_seconds": round(total, 3),
            "language": reference.language,
            "source_sha256": reference.source_sha256,
            "settings_sha256": reference.settings_sha256,
            "probe_sha256": reference.probe_sha256,
            "fallback_part_index": reference.fallback_part_index,
            "terms": list(reference.terms),
            "probe": reference.probe,
            "parts": parts,
        }

    def _activate_reference_set(self, root: Path, reference_id: str, profile_id: Any) -> dict[str, str]:
        from ..config import load_project_config, prepare_project_settings
        from ..speech_engines import NATIVE_ENGINES, native_engine
        from ..speech_profiles import parse_audio_settings

        if profile_id is None:
            return {"state": "not_requested", "message": ""}
        try:
            if not isinstance(profile_id, str) or not profile_id:
                raise ValueError("Choose an existing voice profile")
            settings = parse_audio_settings(load_project_config(root).get("audio"), language=self.language)
            if profile_id not in settings.profiles:
                raise ValueError("Choose an existing voice profile")
            current = settings.profiles[profile_id]
            capability = audio_capabilities().get(current.engine, {})
            modes = capability.get("reference_modes")
            if current.engine == "mlx-audio":
                if isinstance(modes, list) and "set" not in modes:
                    raise ValueError("This engine does not support voice probe sets")
                updated = {**current.model_dump(), "voice": "reference", "reference_id": reference_id}
            elif current.engine in NATIVE_ENGINES and native_engine(current.engine).reference_required:
                if isinstance(modes, list) and "set" not in modes:
                    raise ValueError("This engine does not support voice probe sets")
                updated = {**current.model_dump(), "reference_id": reference_id}
            else:
                raise ValueError("Choose a reference voice profile")
            settings.profiles[profile_id] = AudioProfile.model_validate(updated)
            prepare_project_settings(root, {"audio": settings.model_dump(by_alias=True)}).commit()
            return {"state": "activated", "message": ""}
        except ValueError:
            return {"state": "failed", "message": "Voice probe saved; activation failed. Choose a supported reference voice profile and try again."}
        except OSError:
            return {"state": "failed", "message": "Voice probe saved; project settings could not be written. Retry activation from the recordings list."}

    @staticmethod
    def _prepare_probe_parts(rows: object, part_count: int) -> list[SpeechReference]:
        if not isinstance(rows, list) or len(rows) != part_count:
            raise _VoiceProbeError("invalid-reference-set", "Every voice probe part requires one confirmed recording")
        from ..speech_references import prepare_reference
        from ..speech_worker import MAX_REFERENCE_BYTES

        prepared = []
        maximum_encoded = 4 * ((MAX_REFERENCE_BYTES + 2) // 3)
        for expected, row in enumerate(rows, 1):
            if not isinstance(row, dict) or set(row) != {"index", "audio", "transcript", "confirmed"}:
                raise _VoiceProbeError("invalid-reference-set", "Invalid voice probe part")
            if type(row["index"]) is not int or row["index"] != expected or row["confirmed"] is not True:
                raise _VoiceProbeError("invalid-reference-set", "Confirm every part transcript in probe order")
            encoded = row["audio"]
            transcript = row["transcript"]
            if (not isinstance(encoded, str) or not encoded or len(encoded) > maximum_encoded
                    or not isinstance(transcript, str) or not transcript.strip()):
                raise _VoiceProbeError("invalid-reference-set", "Invalid voice probe audio or transcript")
            try:
                audio = base64.b64decode(encoded, validate=True)
            except (binascii.Error, ValueError) as exc:
                raise _VoiceProbeError("invalid-reference-set", "Invalid voice probe audio encoding") from exc
            prepared.append(prepare_reference(audio, transcript))
        return prepared

    def _save_reference_set(self, payload: dict[str, Any]) -> None:
        from ..speech_references import save_reference_set

        required = {"action", "project_token", "source_sha256", "probe_sha256", "target_seconds", "allow_retention", "fallback_part_index", "parts"}
        if payload.keys() - required - {"profile_id"} or not required <= set(payload):
            raise _VoiceProbeError("invalid-reference-set", "Supply the reviewed probe, confirmed parts and retention permission")
        with self._workspace_lock:
            text, digest, config, key = self._speech_bound(payload)
            root = self.get_author_project_root()
            if root is None:
                raise ValueError("Open a manuscript project before saving a voice probe")
            target = payload["target_seconds"]
            if type(target) is not int or not MIN_PROBE_SECONDS <= target <= MAX_PROBE_SECONDS:
                raise _VoiceProbeError("invalid-probe-duration", "Probe duration must be between 120 and 180 seconds")
            probe = self._probe_for_context(text, config, target, digest)
            supplied_hash = payload["probe_sha256"]
            if not isinstance(supplied_hash, str) or not _PROBE_IDENTITY.fullmatch(supplied_hash):
                raise _VoiceProbeError("invalid-probe", "Invalid voice probe identity")
            if supplied_hash != probe.probe_sha256:
                raise _VoiceProbeError("stale-probe", "The voice probe changed; review the new script before recording")
            if probe.status != "ready":
                raise _VoiceProbeError("probe-not-ready", "The manuscript does not yet provide a complete 120–180 second probe")
            if payload["allow_retention"] is not True:
                raise _VoiceProbeError("retention-required", "Explicit permission to retain the private voice probe is required")
            fallback = payload["fallback_part_index"]
            if type(fallback) is not int or not 1 <= fallback <= len(probe.parts):
                raise _VoiceProbeError("invalid-reference-set", "Choose a fallback part from this voice probe")
            prepared = self._prepare_probe_parts(payload["parts"], len(probe.parts))
            if self._speech_bound(payload)[3] != key:
                raise _SpeechStale("The selected audio context changed before saving the voice probe")
            reference = save_reference_set(
                root,
                prepared,
                source_sha256=probe.source_sha256,
                settings_sha256=probe.settings_sha256,
                probe_sha256=probe.probe_sha256,
                language=probe.language,
                terms=probe.covered_terms,
                fallback_part_index=fallback,
                probe=probe.to_dict(),
            )
            inspection = self._reference_set_inspection(reference)
            activation = self._activate_reference_set(root, reference.id, payload.get("profile_id"))
        refresh_warning = ""
        if activation["state"] == "activated":
            try:
                self.refresh()
            except (OSError, ValueError, RuntimeError, UserWarning):
                refresh_warning = "Voice probe activated; the dashboard could not refresh. Reload to view the saved settings."
        from ..speech_references import list_reference_sets, list_references

        log_event(get_logger("server"), "audio_reference_set_saved", part_count=len(prepared),
                  activation=activation["state"], dashboard_reload_required=bool(refresh_warning))
        self._json({
            "ok": True,
            "schema_version": "lixity-audio-reference-set-created/1",
            "reference_set": inspection,
            "activation": activation,
            "reload_required": bool(refresh_warning),
            "refresh_warning": refresh_warning,
            "references": list_references(root),
            "reference_sets": list_reference_sets(root),
        })

    def _handle_audio_reference_set(self, payload: dict[str, Any]) -> None:
        """Save, inspect or delete an immutable project voice probe set."""
        action = payload.get("action")
        try:
            if action not in ("save", "inspect", "delete"):
                raise _VoiceProbeError("invalid-reference-set", "Choose save, inspect or delete")
            common = {"action", "project_token", "source_sha256", "reference_id"}
            if action == "save":
                self._save_reference_set(payload)
                return
            if set(payload) != common:
                raise _VoiceProbeError("invalid-reference-set", "Supply the saved voice probe ID and selected manuscript context")
            reference_id = payload["reference_id"]
            if not isinstance(reference_id, str) or not _PROBE_IDENTITY.fullmatch(reference_id):
                raise _VoiceProbeError("invalid-reference-set", "Invalid voice probe identity")
            with self._workspace_lock:
                self._speech_bound(payload)
                root = self.get_author_project_root()
                if root is None:
                    raise ValueError("Open a manuscript project before accessing voice probes")
                from ..speech_references import delete_reference_set, load_reference_set

                if action == "inspect":
                    reference = load_reference_set(root, reference_id)
                    self._json({
                        "ok": True,
                        "schema_version": "lixity-audio-reference-set-inspection/1",
                        "reference_set": self._reference_set_inspection(reference),
                    })
                    return

                def check_context() -> None:
                    self._speech_bound(payload)

                delete_reference_set(root, reference_id, before_delete=check_context)
            from ..speech_references import list_reference_sets, list_references

            self._json({
                "ok": True,
                "reference_id": reference_id,
                "references": list_references(root),
                "reference_sets": list_reference_sets(root),
            })
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            from ..speech_references import VoiceReferenceInUse

            if isinstance(exc, VoiceReferenceInUse):
                self._json({
                    "ok": False,
                    "code": "reference-in-use",
                    "message": workspace_labels_for(self.language)["speech_reference_delete_in_use"],
                }, 409)
                return
            self._speech_error(exc)

    @classmethod
    def _direction_view(cls, *, source_sha256: str | None = None) -> dict[str, Any]:
        root, source = cls.get_author_project_root(), cls.source_input
        if root is None or source is None:
            raise ValueError("Open a manuscript project before using direction")
        view = direction_state(root, source, language=cls.language)
        if source_sha256 is not None and view["source_sha256"] != source_sha256:
            raise _SpeechStale("The manuscript changed while preparing speech; reload and try again")
        return view

    @staticmethod
    def _speech_workers(requested_engine: str | None, selected_profile: AudioProfile | None) -> list[dict[str, Any]]:
        # Probe fixed loopback endpoints without holding the workspace lock.
        # A worker status is a snapshot, not a promise of later readiness.
        probe_engine = requested_engine or (selected_profile.engine if selected_profile is not None else None)
        if probe_engine == "pokka":
            from ..speech_pokka import pokka_status

            return [{**pokka_status(), "engines": ["pokka"]}]
        if probe_engine in EXTERNAL_ENGINES:
            from ..speech_providers import external_provider_status

            probe_profile = (
                selected_profile
                if selected_profile is not None and selected_profile.engine == probe_engine
                else None
            )
            worker = (
                external_provider_status(probe_profile)
                if probe_profile is not None
                else external_provider_status(None, engine=probe_engine)
            )
            return [{**worker, "engines": [probe_engine]}]
        else:
            workers = native_worker_inventory()
            if requested_engine is None:
                from ..speech_pokka import pokka_status
                from ..speech_providers import external_provider_status

                mlx_worker = external_provider_status(None, engine="mlx-audio")
                workers.append({**mlx_worker, "engines": ["mlx-audio"]})
                workers.append({**pokka_status(), "engines": ["pokka"]})
            return workers

    def _recording_status(self, root: Path | None, language: str) -> dict[str, Any]:
        from ..speech_record import get_microphone_status
        from ..speech_references import CALIBRATION_TEXTS, list_reference_sets, list_references

        response: dict[str, Any] = {}
        response["microphone"] = get_microphone_status()
        response["can_trim_take"] = configured_soundcraft() is not None
        response["take_trim_limit_seconds"] = MAX_TRIM_INPUT_SECONDS
        response["reference_format"] = reference_format()
        response["references"] = list_references(root) if root else []
        response["reference_sets"] = list_reference_sets(root) if root else []
        response["voice_probe_format"] = {
            "schema_version": PROBE_SCHEMA,
            "minimum_seconds": MIN_PROBE_SECONDS,
            "maximum_seconds": MAX_PROBE_SECONDS,
            "default_seconds": DEFAULT_PROBE_SECONDS,
            "minimum_parts": 3,
            "maximum_parts": 6,
            "method_version": PROBE_METHOD_VERSION,
            "duration_method": DURATION_METHOD,
        }
        response["reference_set_format"] = "lixity-audio-reference-set/1"
        response["calibration_texts"] = CALIBRATION_TEXTS.get(language, CALIBRATION_TEXTS.get("de", {}))
        return response

    def _handle_speech(self, _query: Any = None) -> None:
        try:
            query = self._speech_query(allow_engine=True)
            requested_engine = query.get("engine")
            if requested_engine is not None and requested_engine not in audio_capabilities():
                raise ValueError("Unknown audio engine")
            self._speech_manager().cancel_stale()
            with self._workspace_lock:
                text, digest, config, key = self._speech_bound(query)
                raw_audio = config.get("audio")
                settings = None
                selected_profile = None
                configuration_error = ""
                try:
                    settings = parse_audio_settings(
                        raw_audio, language=self.language
                    ).model_dump(by_alias=True)
                    selected_profile = resolve_audio_profile(config, language=self.language)
                except ValueError as exc:
                    configuration_error = str(exc)
                reference_recording: dict[str, int | str | None] = {
                    "default_seconds": MAX_REFERENCE_SECONDS,
                    "reference_seconds": None,
                    "duration_seconds": None,
                    "configuration_error": "",
                }
                try:
                    recording_settings = resolve_audio_recording_settings(config)
                    reference_recording["reference_seconds"] = recording_settings.reference_seconds
                    reference_recording["duration_seconds"] = recording_settings.duration_seconds()
                except ValueError as exc:
                    reference_recording["configuration_error"] = str(exc)
                document, _resolved = resolve_document_config(
                    text, self.language, project_config=config
                )
                paragraphs = document_paragraph_texts(text, document)
                chapters = [
                    {
                        "number": number,
                        "title": title,
                        "start_line": min(
                            (p.start_line for p in paragraphs if p.chapter_num == number), default=0
                        ),
                        "end_line": max(
                            (p.end_line for p in paragraphs if p.chapter_num == number), default=0
                        ),
                    }
                    for number, title, _body in (split_chapters(text, document) or [(1, "", text)])
                ]
                response = {
                    "ok": True,
                    "schema_version": "lixity-speech-local/1",
                    "settings": settings,
                    "audio_settings_present": raw_audio is not None,
                    "configuration_error": configuration_error,
                    "reference_recording": reference_recording,
                    "requires_migration": requires_audio_migration(raw_audio),
                    "current_audio_schema": CURRENT_AUDIO_SCHEMA,
                    "capabilities": audio_capabilities(),
                    "profile_constraints": {
                        "maximum": MAX_AUDIO_PROFILES,
                        "default_paragraph_pause": DEFAULT_PARAGRAPH_PAUSE,
                        "default_scene_pause": DEFAULT_SCENE_PAUSE,
                    },
                    "direction": self._direction_view(),
                    "chapters": chapters,
                    "project_token": query["project_token"],
                    "source_sha256": digest,
                }
                root = self.get_author_project_root()
                language = self.language
            from ..local_providers import LocalProviderError, local_provider

            try:
                response["quick_preview"] = _resolved.key == "de" and local_provider("tiny_voca") is not None
            except LocalProviderError as exc:
                response["quick_preview_error"] = str(exc)
            response["workers"] = self._speech_workers(requested_engine, selected_profile)
            response.update(self._recording_status(root, language))
            with self._workspace_lock:
                if self._speech_bound(query)[3] != key:
                    raise _SpeechStale(workspace_labels_for(self.language)["settings_stale_context"])
                self._json(response)
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _handle_speech_direction(self, payload: dict[str, Any]) -> None:
        try:
            allowed = {"project_token", "source_sha256", "expected_settings_sha256", "expected_direction_sha256", "direction", "remove_id", "replace_id"}
            if set(payload) - allowed or not {"project_token", "source_sha256", "expected_settings_sha256", "expected_direction_sha256"} <= set(payload):
                raise ValueError("Supply the selected direction and its observed snapshots")
            with self._workspace_lock:
                self._speech_bound(payload)
                root, source = self.get_author_project_root(), self.source_input
                if root is None or source is None:
                    raise ValueError("Open a manuscript project before saving direction")
                result = save_direction(root, source, payload.get("direction"),
                    expected_source_sha256=payload["source_sha256"],
                    expected_settings_sha256=payload["expected_settings_sha256"],
                    expected_direction_sha256=payload["expected_direction_sha256"],
                    language=self.language, remove_id=payload.get("remove_id"), replace_id=payload.get("replace_id"))
            self._speech_manager().cancel_stale()
            self._json({"ok": True, "direction": result})
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            from ..research.repository import ResearchConflictError
            if isinstance(exc, ResearchConflictError):
                exc = _SpeechStale(str(exc))
            self._speech_error(exc)

    def _handle_speech_plan(self, payload: dict[str, Any]) -> None:
        self._handle_speech_render(payload, plan_only=True)

    @staticmethod
    def _validate_render_request(payload: dict[str, Any]) -> None:
        allowed = {
            "project_token",
            "source_sha256",
            "mode",
            "chapter",
            "profile",
            "profile_id",
            "fill_edition",
            "fresh_audio",
            "target",
            "paragraph",
            "draft_direction",
            "draft_replace_id",
            "ignore_direction",
            "quick_voice",
        }
        if set(payload) - allowed or not {
            "project_token",
            "source_sha256",
            "mode",
            "chapter",
        } <= set(payload):
            raise ValueError("Supply selected audio scope, not browser text or paths")
        if payload.get("target", "local") not in ("local", "jetson"):
            raise ValueError("Unknown speech execution target")
        if type(payload.get("fresh_audio", False)) is not bool:
            raise ValueError("Fresh audio must be a boolean")
        if "profile" in payload and "profile_id" in payload:
            raise ValueError("Choose a draft profile or a saved profile, not both")

    def _render_profile(
        self, payload: dict[str, Any], text: str, settings: dict[str, Any], *, plan_only: bool,
    ) -> AudioProfile:
        mode = payload["mode"]
        quick_voice = payload.get("quick_voice")
        if "quick_voice" in payload:
            from ..local_providers import local_provider

            _document, resolved = resolve_document_config(text, self.language, project_config=settings)
            if (mode != "preview" or plan_only or quick_voice not in ("DE-F", "DE-M")
                    or resolved.key != "de" or set(payload) - {
                        "project_token", "source_sha256", "mode", "chapter", "paragraph", "quick_voice",
                    }):
                raise ValueError("Choose a German paragraph and one tiny-voca-de preview voice")
            provider = local_provider("tiny_voca")
            if provider is None:
                raise ValueError("tiny-voca-de is not configured for this installation")
            profile = AudioProfile(
                engine="openai-compatible", language="de", model="tiny-voca-de",
                voice=quick_voice, base_url=provider.url,
            )
            return profile
        return (
            AudioProfile.model_validate(payload["profile"])
            if "profile" in payload
            else resolve_audio_profile(settings, payload.get("profile_id"), language=self.language)
        )

    def _check_render_edition(
        self, payload: dict[str, Any], profile: AudioProfile, *, plan_only: bool,
    ) -> None:
        edition = payload.get("fill_edition")
        if edition is not None:
            from ..audio_editions import inventory

            project = self.get_author_project_root()
            if plan_only or payload["mode"] != "chapter" or project is None or not self.source_input:
                raise ValueError("Choose a chapter for the listening edition")
            source = Path(self.source_input).resolve().relative_to(project).as_posix()
            chosen = next((e for e in inventory(project, source)["editions"] if e["id"] == edition), None)
            if (not chosen or chosen["language"].casefold() != profile.language.casefold()
                    or (chosen["profile"] and chosen["profile"] != payload.get("profile_id"))):
                raise ValueError("Choose an edition matching the saved voice language and manuscript")

    @staticmethod
    def _render_directions(
        payload: dict[str, Any], view: dict[str, Any], *, preview: bool,
    ) -> tuple[list[Direction], Direction | None]:
        if type(payload.get("ignore_direction", False)) is not bool:
            raise ValueError("Ignore direction must be a boolean")
        directions = [] if payload.get("ignore_direction") else saved_directions(view)
        if "draft_replace_id" in payload and "draft_direction" not in payload:
            raise ValueError("Draft replacement requires a direction")
        draft = None
        if "draft_direction" in payload:
            if not preview:
                raise ValueError("Save passage direction before rendering a chapter")
            draft = Direction.model_validate(payload["draft_direction"])
            replacement = payload.get("draft_replace_id", direction_id(draft))
            if "draft_replace_id" in payload and not any(direction_id(d) == replacement for d in directions):
                raise ValueError("Choose an existing direction to replace")
            directions = [d for d in directions if direction_id(d) != replacement]
        return directions, draft

    @staticmethod
    def _preview_passage(
        plan: list[SpeechSegment], view: dict[str, Any], paragraph: dict[str, Any] | None,
        context: dict[str, Any], *, plan_only: bool,
    ) -> str:
        if not plan:
            raise ValueError("Choose a displayed spoken paragraph")
        selected = plan[0].anchor
        passage = next((item["text"] for item in view["passages"] if item["anchor"] == selected), None)
        if not isinstance(passage, str):
            raise ValueError("The selected passage changed; choose it again")
        if paragraph is not None:
            context.update(paragraph)
        context["excerpt"] = (passage[:MAX_SEGMENT_CHARS].rstrip() + "…"
                              if len(passage) > MAX_SEGMENT_CHARS else passage)
        if not plan_only:
            context["preview_segments"] = [segment.text for segment in plan if segment.text]
        context["truncated"] = False
        return passage

    def _prepare_render_plan(
        self, payload: dict[str, Any], text: str, settings: dict[str, Any], profile: AudioProfile,
        source_sha256: str, *, plan_only: bool,
    ) -> tuple[str, dict[str, Any], dict[str, Any], list[SpeechSegment]]:
        mode = payload["mode"]
        preview = mode == "preview"
        paragraph = payload.get("paragraph")
        if paragraph is not None:
            if not preview:
                raise ValueError("A paragraph selection is only valid for previews")
            paragraph = PassageAnchor.model_validate(paragraph).model_dump()
        context: dict[str, Any]
        if plan_only and mode == "manuscript":
            if payload["chapter"] is not None:
                raise ValueError("Manuscript export cannot select a chapter or paragraph")
            prepared, context = text, {"mode": "manuscript", "chapter": None, "title": ""}
        else:
            prepared, context = prepare_speech_source(
                text,
                language=self.language,
                mode=mode,
                chapter=payload["chapter"],
                project_config=settings,
                for_export=plan_only,
            )
        view = self._direction_view(source_sha256=source_sha256)
        directions, draft = self._render_directions(payload, view, preview=preview)
        profiles = ({"narrator": profile} if payload.get("quick_voice") or (settings.get("audio") is None and profile.engine in (*EXTERNAL_ENGINES, "pokka"))
                    else parse_audio_settings(settings.get("audio"), language=self.language).profiles)
        plan = build_speech_plan(text, profile, directions=directions, profiles=profiles,
                                 chapter=payload["chapter"], project_config=settings, for_export=plan_only,
                                 preview_at=(paragraph if paragraph is not None else "first") if preview else None,
                                 draft_direction=draft)
        if preview:
            prepared = self._preview_passage(plan, view, paragraph, context, plan_only=plan_only)
        context["direction_sha256"] = view["direction_sha256"]
        return prepared, context, view, plan

    def _send_render_plan(
        self, payload: dict[str, Any], profile: AudioProfile, plan: list[SpeechSegment],
        view: dict[str, Any], context: dict[str, Any], source_sha256: str,
    ) -> None:
        timeline = timeline_json(plan)
        timeline["source"] = {"sha256": source_sha256, "mode": payload["mode"], "chapter": payload["chapter"]}
        try:
            exported = ssml_export(plan, default_lang=profile.language)
        except ValueError as exc:
            exported = {"ssml": None, "warnings": [{"code": "ssml_unavailable", "message": str(exc)}]}
        legacy_error = None
        try:
            legacy_plan = plan_json(plan, ignore_direction=bool(payload.get("ignore_direction")), direction_view=view)
        except ValueError as exc:
            legacy_plan = None
            legacy_error = str(exc)
        self._json({
            "ok": True,
            "plan": legacy_plan,
            "legacy_plan_error": legacy_error,
            "timeline": timeline,
            "ssml": exported["ssml"],
            "export_warnings": exported["warnings"],
            "context": context,
        })

    def _render_staleness_check(
        self, payload: dict[str, Any], view: dict[str, Any], references: dict[str, VoiceReference],
    ) -> Callable[[], SpeechStaleReason | None]:
        binding = {name: payload[name] for name in ("project_token", "source_sha256")}
        handler = type(self)
        registry = getattr(self.server, "workspaces", None)
        generation = handler._speech_generation

        def stale_reason() -> SpeechStaleReason | None:
            try:
                if registry is not None and not registry.contains(handler):
                    return "workspace_closed"
                with handler._workspace_lock:
                    root = handler.get_author_project_root()
                    if root is None or not handler.source_input:
                        return "workspace_closed"
                    if project_settings_token(root, handler.source_input) != binding["project_token"]:
                        return "settings_changed"
                    if (not payload.get("ignore_direction") and
                            render_direction_snapshot(root, view["source_path"]) != view["render_direction_sha256"]):
                        return "direction_changed"
                    if not references_unchanged(root, references):
                        return "reference_changed"
                    if FileUtils.read_source_snapshot(handler.source_input)[1] != binding["source_sha256"]:
                        return "source_changed"
                    if handler._speech_generation != generation:
                        return "workspace_refreshed"
                    return None
            except (OSError, ValueError):
                return "context_unavailable"

        return stale_reason

    def _handle_speech_render(self, payload: dict[str, Any], *, plan_only: bool = False) -> None:
        try:
            self._validate_render_request(payload)
            self._speech_manager().cancel_stale()
            with self._workspace_lock:
                text, digest, settings, key = self._speech_bound(payload)
                profile = self._render_profile(payload, text, settings, plan_only=plan_only)
                if "quick_voice" in payload:
                    payload = {**payload, "ignore_direction": True}
                self._check_render_edition(payload, profile, plan_only=plan_only)
                prepared, context, view, plan = self._prepare_render_plan(
                    payload, text, settings, profile, digest, plan_only=plan_only,
                )
                root = self.get_author_project_root()
                if root is None:
                    raise ValueError("Open a manuscript project before using audio")
                if plan_only:
                    self._send_render_plan(payload, profile, plan, view, context, digest)
                    return
                references = references_for_plan(root, plan)
                stale_reason = self._render_staleness_check(payload, view, references)
                handler = type(self)

                def valid() -> bool:
                    return stale_reason() is None

                cache_dir = project_audio_cache(root) if payload["mode"] == "chapter" else None

                def retain(output: Path, current: Callable[[], bool]) -> None:
                    # Keep source selection stable through the atomic chapter pointer commit.
                    with handler._workspace_lock:
                        if not current():
                            raise ValueError("Chapter audio context changed before retention; retry")
                        retain_chapter_audio(root, read_reference_input(output, MAX_CHAPTER_AUDIO_BYTES),
                                             source_sha256=digest, chapter=payload["chapter"],
                                             origin="generated", manuscript=handler.source_input,
                                             fill_edition=payload.get("fill_edition"), valid=current)

            reference_options = {"references": references} if references else {}
            job = self._speech_manager().start(key, prepared, profile, context, valid, cache_dir=cache_dir,
                                               fresh_audio=payload.get("fresh_audio", False),
                                               target=payload.get("target", "local"), plan=plan,
                                               retain=retain if payload["mode"] == "chapter" else None,
                                               stale_reason=stale_reason,
                                               **reference_options)
            self._json({"ok": True, "job": job}, 202)
        except (OSError, TypeError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _handle_speech_job(self, _query: Any = None) -> None:
        try:
            query = self._speech_query(job=True)
            self._speech_manager().cancel_stale()
            with self._workspace_lock:
                _text, _digest, _settings, key = self._speech_bound(query)
                self._json({"ok": True, "job": self._speech_manager().status(query["id"], key)})
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _handle_speech_cancel(self, payload: dict[str, Any]) -> None:
        try:
            if set(payload) != {"project_token", "source_sha256", "id"} or not isinstance(
                payload["id"], str
            ):
                raise ValueError("Supply one selected speech job ID")
            self._speech_manager().cancel_stale()
            with self._workspace_lock:
                _text, _digest, _settings, key = self._speech_bound(payload)
                self._json({"ok": True, "job": self._speech_manager().cancel(payload["id"], key)})
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _handle_speech_audio(self, _query: Any = None) -> None:
        try:
            if not self._same_origin():
                raise PermissionError("Cross-origin request forbidden")
            raw = parse_qs(urlparse(self.path).query, keep_blank_values=True)
            allowed = {"project_token", "source_sha256", "id", "reference_id", "part_index"}
            if not set(raw).issubset(allowed) or not {"project_token", "source_sha256"}.issubset(set(raw)):
                raise ValueError("Supply project token, source SHA and either job ID or reference ID")
            query = {key: value[0] for key, value in raw.items()}
            if any(len(value) != 1 or not value[0] for value in raw.values()):
                raise ValueError("Supply one selected audio context and recording")
            if "id" in raw and "part_index" in raw:
                raise ValueError("A speech job has no voice probe parts")
            self._speech_manager().cancel_stale()
            with self._workspace_lock:
                _text, _digest, _settings, key = self._speech_bound(query)
                if "reference_id" in query:
                    root = self.get_author_project_root()
                    if root is None:
                        raise ValueError("Open a manuscript project before accessing references")
                    from ..speech_references import SpeechReferenceSet, load_voice_reference

                    ref = load_voice_reference(root, query["reference_id"])
                    if isinstance(ref, SpeechReferenceSet):
                        raw_index = query.get("part_index", "")
                        if re.fullmatch(r"[1-6]", raw_index) is None or int(raw_index) > len(ref.parts):
                            raise ValueError("Choose a valid voice probe part")
                        part = ref.parts[int(raw_index) - 1]
                        data = part.audio
                        filename = f"voice-probe-{raw_index}-{part.id[:8]}.wav"
                    else:
                        if "part_index" in query:
                            raise ValueError("A single reference recording has no probe parts")
                        data = ref.audio
                        filename = f"reference-{ref.id[:8]}.wav"
                elif "id" in query:
                    data = self._speech_manager().audio(query["id"], key)
                    filename = "lixity-reading.wav"
                else:
                    raise ValueError("Specify either id or reference_id")
            with io.BytesIO(data) as stream:
                self._send_wav(stream, filename)
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _handle_audio_microphone(self, _query: Any = None) -> None:
        """Return current hardware microphone status, gain, and detected devices."""
        from ..speech_record import get_microphone_status

        self._json(get_microphone_status())

    def _save_recorded_reference(self, payload: dict[str, Any]) -> None:
        """Save and optionally activate in the caller's locked, validated workspace."""
        import base64
        import binascii

        from ..config import load_project_config, prepare_project_settings
        from ..speech_profiles import parse_audio_settings
        from ..speech_reference_quality import assess_reference
        from ..speech_references import list_references, save_reference

        root = self.get_author_project_root()
        if root is None:
            self._json({"ok": False, "message": "No open manuscript project"}, 400)
            return
        audio_b64 = str(payload.get("audio", ""))
        transcript = str(payload.get("transcript", "")).strip()
        if not audio_b64 or not transcript:
            self._json({"ok": False, "message": "audio and transcript are required"}, 400)
            return
        if "," in audio_b64:
            audio_b64 = audio_b64.split(",", 1)[1]
        try:
            audio_bytes = base64.b64decode(audio_b64)
        except (binascii.Error, ValueError) as exc:
            self._json({"ok": False, "message": f"Invalid base64 audio: {exc}"}, 400)
            return

        try:
            ref = save_reference(root, audio_bytes, transcript)
            quality = assess_reference(ref.audio)
        except (ValueError, OSError) as exc:
            self._json({"ok": False, "message": f"Failed to save reference: {exc}"}, 400)
            return

        activation = {"state": "not_requested", "message": ""}
        profile_id = payload.get("profile_id")
        if profile_id and root is not None:
            try:
                from ..speech_engines import NATIVE_ENGINES, native_engine

                cfg = load_project_config(root)
                settings = parse_audio_settings(cfg.get("audio"), language=self.language)
                if not isinstance(profile_id, str) or profile_id not in settings.profiles:
                    raise ValueError("Choose an existing voice profile to activate the saved recording")
                current = settings.profiles[profile_id]
                if current.engine in ("mlx-audio", "pokka"):
                    updated_profile = {**current.model_dump(), "voice": "reference", "reference_id": ref.id}
                elif current.engine in NATIVE_ENGINES and native_engine(current.engine).reference_required:
                    updated_profile = {**current.model_dump(), "reference_id": ref.id}
                else:
                    raise ValueError("Recording saved. Choose a reference voice profile to activate it")
                settings.profiles[profile_id] = AudioProfile.model_validate(updated_profile)
                prepared = prepare_project_settings(root, {"audio": settings.model_dump(by_alias=True)})
                prepared.commit()
                activation = {"state": "activated", "message": ""}
            except ValueError:
                activation = {"state": "failed", "message": "Recording saved; activation failed. Choose a valid reference voice profile and try again."}
            except OSError:
                activation = {"state": "failed", "message": "Recording saved; project settings could not be written. Retry activation from the recordings list."}

        refresh_warning = ""
        if activation["state"] == "activated":
            try:
                self.refresh()
            except (OSError, ValueError, RuntimeError, UserWarning):
                # Publication already succeeded. A failed view rebuild must
                # not tell callers that the reference was left inactive.
                refresh_warning = "Recording activated; the dashboard could not refresh. Reload to view the saved settings."
        log_event(get_logger("server"), "audio_reference_saved", activation=activation["state"],
                  dashboard_reload_required=bool(refresh_warning))
        self._json({
            "ok": True,
            "activation": activation,
            "reload_required": bool(refresh_warning),
            "refresh_warning": refresh_warning,
            "reference": {
                "id": ref.id,
                "transcript": ref.transcript,
                "quality": quality,
            },
            "references": list_references(root),
        })
        return

    def _configure_microphone(self, payload: dict[str, Any]) -> None:
        from ..speech_record import (
            DEFAULT_CALIBRATION_COUNTDOWN,
            DEFAULT_CALIBRATION_SECONDS,
            DEFAULT_MIXER_CONTROL,
            get_microphone_status,
            run_calibration,
            set_alsa_gain,
        )

        try:
            raw_gain = payload.get("gain")
            if isinstance(raw_gain, bool) or (isinstance(raw_gain, float) and not raw_gain.is_integer()):
                raise ValueError("Capture gain must be an integer")
            gain = int(raw_gain) if raw_gain is not None else None
            if payload["action"] == "set_gain":
                if gain is None:
                    raise ValueError("A capture gain is required")
                card = payload.get("card")
                control = payload.get("control", DEFAULT_MIXER_CONTROL)
                if card is not None and type(card) not in (int, str):
                    raise ValueError("An ALSA card index or ID is required")
                if not isinstance(control, str) or not control or control.startswith("-"):
                    raise ValueError("An ALSA control name is required")
                if not set_alsa_gain(gain, card=card, control=control):
                    raise RuntimeError("Could not set the selected ALSA capture gain")
                self._json({"ok": True, **get_microphone_status(card=card, control=control)})
            else:
                duration = float(payload.get("duration", DEFAULT_CALIBRATION_SECONDS))
                countdown = float(payload.get("countdown", DEFAULT_CALIBRATION_COUNTDOWN))
                device = payload.get("device")
                if device is not None and (not isinstance(device, str) or not device):
                    raise ValueError("Choose a recording device")
                result = run_calibration(gain=gain, duration=duration, countdown=countdown, device=device)
                self._json({"ok": True, "calibration": result})
        except (OSError, RuntimeError, ValueError) as exc:
            self._speech_error(exc)
        except (OverflowError, TypeError):
            self._speech_error(ValueError("Capture gain, duration and countdown must be numeric"))

    def _record_reference(self, payload: dict[str, Any]) -> None:
        from ..speech_record import record_and_save_reference
        from ..speech_reference_quality import assess_reference
        from ..speech_references import get_calibration_text, list_references

        root = self.get_author_project_root()
        if root is None:
            self._json({"ok": False, "message": "No open manuscript project"}, 400)
            return
        transcript = str(payload.get("transcript", "")).strip()
        full_phonetic = not transcript
        if full_phonetic:
            transcript = get_calibration_text(self.language)
        try:
            if "duration" in payload:
                duration = float(payload["duration"])
            else:
                recording = resolve_audio_recording_settings(read_explicit_project_config(root))
                duration = recording.duration_seconds(full_phonetic=full_phonetic)
            rec_gain = int(payload["gain"]) if payload.get("gain") is not None else None
            device = str(payload["device"]) if payload.get("device") else None
            ref = record_and_save_reference(root, duration, transcript, gain=rec_gain, device=device)
            quality = assess_reference(ref.audio)
        except (ValueError, OverflowError, OSError, RuntimeError, TypeError) as exc:
            self._json({"ok": False, "message": f"Recording failed: {exc}"}, 400)
            return

        log_event(get_logger("server"), "audio_reference_saved", activation="not_requested")
        self._json({
            "ok": True,
            "reference": {
                "id": ref.id,
                "transcript": ref.transcript,
                "quality": quality,
            },
            "references": list_references(root),
        })

    def _inspect_recorded_reference(self, payload: dict[str, Any]) -> None:
        from ..speech_reference_quality import assess_reference
        from ..speech_references import load_reference

        try:
            if set(payload) != {"action", "project_token", "source_sha256", "reference_id"}:
                raise ValueError("Supply the saved recording ID and the selected manuscript context")
            with self._workspace_lock:
                self._speech_bound(payload)
                root = self.get_author_project_root()
                if root is None:
                    raise ValueError("Open a manuscript project before inspecting a recording")
                reference = load_reference(root, payload["reference_id"])
                quality = assess_reference(reference.audio)
            self._json({"ok": True, "reference_id": reference.id, "quality": quality})
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)

    def _handle_audio_microphone_post(self, payload: dict[str, Any]) -> None:
        """Handle microphone gain updates, calibration, and voice references."""
        from ..speech_record import get_microphone_status

        action = payload.get("action", "status")
        if action == "delete_reference":
            self._delete_recorded_reference(payload)
            return
        if action == "status" and payload.get("device") is not None:
            device = payload["device"]
            if not isinstance(device, str) or not device:
                self._speech_error(ValueError("Choose a recording device"))
                return
            self._json({"ok": True, **get_microphone_status(device=device)})
            return
        if action in ("set_gain", "calibrate"):
            self._configure_microphone(payload)
            return
        if action == "save_reference":
            try:
                with self._workspace_lock:
                    binding = {"project_token", "source_sha256"}
                    if binding & payload.keys():
                        if not binding <= payload.keys():
                            raise ValueError("Supply project_token and source_sha256 together for a bound recording")
                        self._speech_bound(payload)
                    # Legacy tokenless callers retain their current-workspace
                    # contract. New browser takes always supply both snapshots.
                    self._save_recorded_reference(payload)
            except (OSError, ValueError, RuntimeError, UserWarning) as exc:
                self._speech_error(exc)
            return
        if action == "record_reference":
            self._record_reference(payload)
            return
        if action == "inspect_reference":
            self._inspect_recorded_reference(payload)
            return
        if action == "list_references":
            from ..speech_references import list_references

            root = self.get_author_project_root()
            refs = list_references(root) if root else []
            self._json({"ok": True, "references": refs})
            return
        self._json({"ok": True, **get_microphone_status()})

    def _delete_recorded_reference(self, payload: dict[str, Any]) -> None:
        from ..speech_references import VoiceReferenceInUse, delete_reference

        try:
            if set(payload) != {"action", "project_token", "source_sha256", "reference_id"}:
                raise ValueError("Supply the saved recording ID and the selected manuscript context")
            with self._workspace_lock:
                self._speech_bound(payload)
                root = self.get_author_project_root()
                if root is None:
                    raise ValueError("Open a manuscript project before removing a recording")

                def check_context() -> None:
                    self._speech_bound(payload)

                delete_reference(root, payload["reference_id"], before_delete=check_context)
            self._json({"ok": True, "reference_id": payload["reference_id"]})
        except VoiceReferenceInUse:
            message = workspace_labels_for(self.language)["speech_reference_delete_in_use"]
            self._json({"ok": False, "code": "reference-in-use", "message": message}, 409)
        except (OSError, ValueError, RuntimeError, UserWarning) as exc:
            self._speech_error(exc)
