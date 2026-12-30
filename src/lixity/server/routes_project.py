"""Project lifecycle routes: browsing, creation, opening, loading and settings."""

from __future__ import annotations

import base64
import json
import os
import re
import secrets
import warnings
from bisect import insort
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from ..config import (
    ANALYSIS_SETTINGS_KEYS,
    CUE_PATTERNS_BY_LANGUAGE,
    PERSISTED_SETTINGS_KEYS,
    PROJECT_CONFIG_FILENAME,
    PROJECT_CONFIG_FILENAMES,
    PreparedProjectSettings,
    apply_config_to_thresholds,
    apply_starter_preset,
    prepare_project_settings,
    read_explicit_project_config,
    read_project_config,
    resolve_thresholds,
    validate_author_name,
    validate_project_title,
)
from ..example_backup import EXAMPLE_BUNDLE, EXAMPLE_BUNDLE_DE, restore_example
from ..io import FileSizeLimitError, FileUtils, manuscript_write_lock
from ..manuscript_editions import edition_file, parse_editions, selected_edition
from ..manuscript_import import (
    DocxSourceChanged,
    TrackedChangesRequired,
    UnsupportedDocxContent,
    convert_docx,
    preview_docx,
)
from ..project_structure import MAX_CONFIG_BYTES, inspect_project
from ..research import api as research_api
from ..research.repository import Repository, ResearchError
from ..speech_direction import VoiceProfileInUse, check_profile_removals
from ..speech_profiles import requires_audio_migration
from ..word_bank import parse_word_bank, review_word_bank
from ..workspace import (
    AmbiguousManuscriptError,
    ConfiguredManuscriptMissingError,
    ProjectTarget,
    resolve_project_target,
)
from ..workspace_labels import workspace_labels_for
from ._base import ResponseMixin
from .constants import LANGUAGE_CHOICES
from .pdf_context import manuscript_pdf_token, project_settings_token
from .views import build_server_dashboard, sanitize_filename

_MANUSCRIPT_SUFFIXES = frozenset({".md", ".markdown", ".txt"})


def _project_markers(directory: Path) -> bool:
    """Cheap marker check used while listing one directory level."""
    try:
        return (directory / "lixity.toml").is_file() or (directory / "research" / "HEAD.json").is_file()
    except OSError:
        return False


def _project_probe(directory: Path) -> dict[str, Any]:
    """Minimal read-only detection: config, research archive, title, language."""
    try:
        config = (directory / "lixity.toml").is_file()
        research = (directory / "research" / "HEAD.json").is_file()
    except OSError:
        config = research = False
    probe: dict[str, Any] = {"detected": bool(config or research), "config": config,
                             "research": research, "title": None, "language": None}
    if config:
        settings = read_project_config(directory)
        title = settings.get("title")
        language = settings.get("language")
        if isinstance(title, str) and title.strip():
            probe["title"] = title.strip()[:200]
        if isinstance(language, str) and language in LANGUAGE_CHOICES:
            probe["language"] = language
    return probe


def _new_copy_folder(source: Path, parent: Any, *, restoring: bool) -> Path:
    """Accept an existing parent only. Never let a request name a file to replace."""
    if not isinstance(parent, str):
        raise ValueError("Expected a directory")
    folder = Path(parent).expanduser() if parent else source.parent
    if not folder.is_absolute() or not folder.is_dir():
        raise ValueError("Choose an existing folder")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%SZ")
    prefix = "Lixity-Restore" if restoring else "Lixity"
    return folder / f"{prefix}-{stamp}-{secrets.token_hex(4)}"


class ProjectRoutesMixin(ResponseMixin):
    """Handlers for the non-research workspace actions."""

    def _handle_edition_review(self, payload: dict[str, Any]) -> None:
        from ..edition_review import review
        from ..research.repository import ResearchConflictError

        expected_token = payload.get("project_token")
        stale_message = "Project settings changed; reopen the comparison"
        try:
            with self._workspace_lock:
                root, source = self.get_author_project_root(), self.source_input
                if root is None or not source:
                    self._error("Open a manuscript edition")
                    return
                if expected_token != project_settings_token(root, source):
                    self._error(stale_message, 409)
                    return
                settings = read_explicit_project_config(root)
            result = review(root, source, settings, payload)
        except ResearchConflictError as exc:
            self._error(str(exc), 409)
            return
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self._error(str(exc))
            return
        with self._workspace_lock:
            if expected_token != project_settings_token(self.get_author_project_root(), self.source_input):
                self._error(stale_message, 409)
                return
        self._ok(result)

    def _handle_project_backup(self, payload: dict[str, Any]) -> None:
        """Create a fresh directory for the displayed saved manuscript."""
        from ..project_backup import backup

        options = {"settings", "recovery", "submissions", "edition_proofs"}
        token, revision = payload.get("project_token"), payload.get("source_sha256")
        if (set(payload) - {"parent"} != options | {"project_token", "source_sha256"} or
                any(type(payload[key]) is not bool for key in options) or
                not all(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value)
                        for value in (token, revision))):
            self._error("Invalid project backup selection", 400)
            return
        ctx = self._capture_manuscript_context(token)
        if ctx is None:
            return
        try:
            root = Path(ctx.root).resolve(strict=True)
            manuscript = Path(ctx.source).resolve(strict=True).relative_to(root).as_posix()
            target = _new_copy_folder(root, payload.get("parent", ""), restoring=False)
            settings = [name for name in PROJECT_CONFIG_FILENAMES if (root / name).exists()] if payload["settings"] else []
            result = backup(root, target, manuscript=manuscript, settings=settings,
                            include_recovery=payload["recovery"], include_submissions=payload["submissions"],
                            include_edition_proofs=payload["edition_proofs"], expected_source_sha256=revision)
        except (OSError, ValueError, RuntimeError):
            self._error("Check the saved manuscript and project directory before backing up", 400)
            return
        self._json(result)

    def _handle_project_restore(self, payload: dict[str, Any]) -> None:
        """Restore without opening the resulting project or modifying the active selection."""
        from ..project_backup import restore_with_manuscript

        path = payload.get("path")
        if set(payload) - {"parent"} != {"path"} or not isinstance(path, str) or not path.strip():
            self._error("Select one backup folder", 400)
            return
        try:
            source = Path(path).expanduser()
            if not source.is_absolute():
                raise ValueError("Choose an absolute backup path")
            target = _new_copy_folder(source, payload.get("parent", ""), restoring=True)
            result, manuscript = restore_with_manuscript(source, target)
        except (OSError, ValueError, RuntimeError):
            self._error("Check the backup and destination folders", 400)
            return
        # A saved translation can differ from the configured default manuscript.
        try:
            settings = read_explicit_project_config(target)
            editions = parse_editions(settings.get("manuscript_editions", {}))
            result["edition"] = next((key for key, entry in editions.items() if entry["path"] == manuscript), None)
        except (ValueError, OSError):
            # The verified copy exists even if the settings cannot be opened.
            result["edition"] = None
        self._json(result)

    def _handle_chapter_brief(self) -> None:
        """Review one saved chapter outside the workspace lock and reject stale tabs."""
        from ..chapter_brief import chapter_brief

        if not self._require_same_origin():
            return
        query = self._parse_query(required=("project_token", "research_token", "chapter"))
        if query is None:
            return
        if not re.fullmatch(r"[1-9][0-9]{0,8}", query["chapter"]):
            self._error("Choose one chapter number")
            return
        try:
            with self._workspace_lock:
                context = self._capture_manuscript_context(query["project_token"])
                if context is None or not self._research_context_matches(query["research_token"]):
                    return
                store = self._editor_store()
                expected = context.info.get("manuscript_source_sha256") or ""
                selected = self.get_research_root()
            report = chapter_brief(store, int(query["chapter"]), expected=expected,
                                   include_research=selected is None or selected.resolve() == store.root.resolve())
            with self._workspace_lock:
                if not self._manuscript_context_still_current(context) or not self._research_context_matches(query["research_token"]):
                    return
                if self._editor_store().project_config != store.project_config:
                    self._error("Project settings changed", 409)
                    return
                self._ok(report)
        except (OSError, RuntimeError, ValueError) as error:
            self._research_error(error, message="Cannot review the selected chapter")

    def _handle_project_structure(self) -> None:
        """Observe the explicitly selected root only, guarded against stale tabs."""
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        tokens = query.get("project_token", [])
        if len(tokens) != 1 or not tokens[0]:
            self._json({"ok": False, "message": "Choose one current project context token"}, 400)
            return
        with self._workspace_lock:
            root = self.get_author_project_root()
            if root is None:
                self._json({"ok": False, "message": "Open a project before inspecting its structure"}, 400)
                return
            if tokens[0] != project_settings_token(root, self.source_input, maximum_config_bytes=MAX_CONFIG_BYTES):
                self._json({"ok": False, "message": "Project context changed; reopen the project view"}, 409)
                return
            try:
                report = inspect_project(root, selected_manuscript=self.source_input)
            except (OSError, ValueError, RuntimeError):
                self._json({"ok": False, "message": "Selected project could not be inspected"}, 400)
                return
            self._json(report)

    def _handle_project_paths(self) -> None:
        """List one local directory level for the Open Project chooser."""
        requested = parse_qs(urlparse(self.path).query, keep_blank_values=True).get("path", [""])[0]
        try:
            target = Path(requested).expanduser().resolve() if requested else Path.home().resolve()
            if not target.exists():
                self._error("Path does not exist", 404, error_code="path-missing")
                return
            if target.is_file():
                if target.suffix.lower() not in _MANUSCRIPT_SUFFIXES:
                    self._error("Unsupported manuscript file type", error_code="unsupported-manuscript-type")
                    return
                target = target.parent
            if not target.is_dir():
                self._error("Path is not a directory", error_code="invalid-project-path")
                return

            selected: list[tuple[int, str, str, str, str, bool]] = []
            manuscripts: list[str] = []
            truncated = False
            with os.scandir(target) as iterator:
                for entry in iterator:
                    if entry.name.startswith("."):
                        continue
                    try:
                        entry.name.encode("utf-8")
                    except UnicodeEncodeError:
                        # POSIX undecodable byte names cannot round-trip through
                        # the browser's UTF-8 URL and JSON path contract.
                        continue
                    try:
                        if entry.is_dir():
                            kind = "directory"
                        elif entry.is_file() and Path(entry.name).suffix.lower() in _MANUSCRIPT_SUFFIXES:
                            kind = "manuscript"
                        else:
                            continue
                    except OSError:
                        # A broken or inaccessible entry should not hide the
                        # rest of an otherwise readable directory.
                        continue
                    is_project = _project_markers(Path(entry.path)) if kind == "directory" else False
                    if kind == "manuscript":
                        manuscripts.append(entry.name)
                    insort(selected, (0 if kind == "directory" else 1, entry.name.casefold(),
                                      entry.name, entry.path, kind, is_project))
                    if len(selected) > 200:
                        selected.pop()
                        truncated = True
        except PermissionError:
            self._error("Directory is not readable", 403, error_code="path-unreadable")
            return
        except (OSError, RuntimeError, ValueError):
            self._error("Invalid project path", error_code="invalid-project-path")
            return

        probe = _project_probe(target)
        probe["manuscript"] = sorted(manuscripts, key=str.casefold)[0] if manuscripts else None
        probe["manuscripts"] = len(manuscripts)
        self._json({
            "ok": True, "path": str(target),
            "parent": str(target.parent) if target.parent != target else None,
            "project": probe,
            "entries": [
                {"name": name, "path": path, "kind": kind,
                 **({"project": project} if kind == "directory" else {})}
                for _, _, name, path, kind, project in selected
            ],
            "truncated": truncated,
        })

    @staticmethod
    def _audio_profile_removal(root: Path | None, changes: dict[str, Any]) -> bool:
        """Protect legacy profiles and identify removals that need a locked reference check."""
        if "audio" not in changes or root is None:
            return False
        existing_audio = read_explicit_project_config(root).get("audio")
        if requires_audio_migration(existing_audio):
            if changes["audio"] != existing_audio:
                raise ValueError("Existing Piper profiles require the reviewed, backed-up audio-migrate command; "
                                 "normal settings saves cannot replace them")
            changes.pop("audio")
            return False
        from ..speech_profiles import parse_audio_settings

        return bool(parse_audio_settings(existing_audio).profiles.keys()
                    - parse_audio_settings(changes["audio"]).profiles.keys())

    def _settings_context_valid(
        self, payload: dict[str, Any], changes: dict[str, Any], current_token: str,
    ) -> bool:
        requires_token = (payload.get("save_analysis_defaults") or "starter_preset" in payload
                          or changes.keys() - {"title", "author_name"} or "project_token" in payload)
        if not requires_token or (current_token and payload.get("project_token") == current_token):
            return True
        if "site_publications" in payload:
            self._log.warning("Publication profiles stage=save_rejected reason=context_changed")
        self._error("The selected project or its settings changed; reload before saving", 409,
                    error_code="stale-context")
        return False

    def _commit_settings(
        self, prepared: PreparedProjectSettings, root: Path | None, changes: dict[str, Any], *,
        audio_profile_removal: bool, payload: dict[str, Any], source_sha256: str | None,
    ) -> bool:
        """Check source-bound previews and retained speech references before committing."""
        if "terms" in changes and "expected_source_sha256" in payload and (
                not source_sha256 or source_sha256 != payload["expected_source_sha256"]
                or not self.source_input or FileUtils.read_source_snapshot(self.source_input)[1] != source_sha256):
            self._error("The manuscript changed. Preview the term again.", 409, error_code="stale-context")
            return False
        if root is not None and (audio_profile_removal or "manuscript_editions" in changes):
            # Direction writes use this same project lock. Validate all
            # retained references while it is held through commit.
            with Repository(root).locked():
                if audio_profile_removal:
                    check_profile_removals(root, changes["audio"])
                prepared.commit()
        else:
            prepared.commit()
        return True

    @staticmethod
    def _apply_language_lists(root: Path | None, changes: dict[str, Any], payload: dict[str, Any]) -> None:
        """Merge edited languages with the other editions in this root only."""
        if "word_bank" not in changes and "starter_preset" not in payload:
            return
        if root is None:
            raise ValueError("Language lists require a selected project")
        saved = read_explicit_project_config(root, maximum_bytes=MAX_CONFIG_BYTES)
        if "word_bank" in changes:
            changes["word_bank"] = {
                **parse_word_bank(saved.get("word_bank", {})), **parse_word_bank(changes["word_bank"]),
            }
        if "starter_preset" in payload:
            changes[CUE_PATTERNS_BY_LANGUAGE] = apply_starter_preset(saved, payload["starter_preset"])

    def _handle_word_bank_review(self, payload: dict[str, Any]) -> None:
        """Review a local check file against the selected project's saved spellings."""
        with self._workspace_lock:
            root = self.get_author_project_root()
            try:
                if root is None:
                    raise ValueError("Select a project before reviewing spellings")
                token = project_settings_token(root, self.source_input)
                if not token or token != payload.get("project_token"):
                    self._error("Reload the selected project", 409, error_code="stale-context")
                    return
                settings = read_explicit_project_config(root, maximum_bytes=MAX_CONFIG_BYTES)
                result = review_word_bank(settings.get("word_bank", {}), payload.get("language", ""), payload.get("report"))
                if project_settings_token(root, self.source_input) != token:
                    self._error("Reload the selected project", 409, error_code="stale-context")
                    return
            except (OSError, ValueError, RuntimeError) as exc:
                self._error(str(exc))
                return
            self._json({"ok": True, **result})

    def _handle_settings(self, payload: dict[str, Any]) -> None:
        publication_save = "site_publications" in payload
        if publication_save:
            self._log.info("Publication profiles stage=save_requested")
        save_defaults = payload.get("save_analysis_defaults", False)
        if not isinstance(save_defaults, bool):
            if publication_save:
                self._log.warning("Publication profiles stage=save_rejected reason=invalid_defaults")
            self._error("save_analysis_defaults must be a boolean")
            return
        if save_defaults and "language" in payload and (
                not isinstance(payload["language"], str) or not payload["language"].strip()):
            if publication_save:
                self._log.warning("Publication profiles stage=save_rejected reason=invalid_language")
            self._error("language must be a supported language code", error_code="invalid-language")
            return
        lang = str(payload.get("language") or self.language).strip().lower()
        if lang not in LANGUAGE_CHOICES:
            if publication_save:
                self._log.warning("Publication profiles stage=save_rejected reason=invalid_language")
            self._error(f"Unknown language: {lang}", error_code="invalid-language")
            return

        try:
            root = self.get_author_project_root()
            current_token = project_settings_token(root, self.source_input)
            changes: dict[str, Any] = {key: payload[key] for key in PERSISTED_SETTINGS_KEYS if key in payload}
            if not self._settings_context_valid(payload, changes, current_token):
                return
            title = validate_project_title(payload["title"]) or None if "title" in payload else self.title
            title_custom = title is not None if "title" in payload else self.title_custom
            thresholds = replace(self.thresholds, **apply_config_to_thresholds(payload))
            self._apply_language_lists(root, changes, payload)
            audio_profile_removal = self._audio_profile_removal(root, changes)
            active_edition = None
            if root is not None and self.source_input and (save_defaults or "title" in payload):
                project_settings = read_explicit_project_config(root)
                entries = parse_editions(project_settings.get("manuscript_editions", {}))
                active_edition = selected_edition(root, self.source_input, project_settings)
                if active_edition is not None:
                    if "title" in changes:
                        active_edition["title"] = changes.pop("title") or Path(self.source_input).stem
                        title = active_edition["title"]
                    if save_defaults and "language" in payload:
                        active_edition["language"] = lang
                    changes["manuscript_editions"] = entries
            if save_defaults:
                changes.update({key: lang if key == "language" else payload[key]
                                for key in ANALYSIS_SETTINGS_KEYS if key in payload and (key != "language" or active_edition is None)})
            if root is None:
                changes.pop("title", None)
            prepared = prepare_project_settings(root, changes) if changes else None
            if "word_bank" in changes and prepared and len(prepared.content) > MAX_CONFIG_BYTES:
                raise ValueError("Word bank exceeds the project configuration size limit")
            if "project_token" in payload and project_settings_token(root, self.source_input) != current_token:
                if publication_save:
                    self._log.warning("Publication profiles stage=save_rejected reason=context_changed")
                self._error("Project settings changed while preparing; reload before saving", 409,
                            error_code="stale-context")
                return
            with warnings.catch_warnings():
                warnings.filterwarnings("error", category=UserWarning, module=r"lixity\.config")
                html, info = build_server_dashboard(
                    self.source_input, language=lang, title=title, thresholds=thresholds,
                    controls=True, api_base=self.api_base, exports_dir=self.exports_dir, debug=self.debug,
                    project_root=root, research_root=self.get_research_root(),
                    project_create_base=self.project_create_base,
                    identity_settings_override={**changes, **{key: value for key, value in self.project_open_overrides.items()
                                                              if key in ("tense_model", "tense_scope")}},
                    project_config_bytes=prepared.content if prepared else None,
                    strict_source=True,
                    encode_html=True,
                )
            if prepared and not self._commit_settings(
                prepared, root, changes, audio_profile_removal=audio_profile_removal, payload=payload,
                source_sha256=info.get("manuscript_source_sha256"),
            ):
                return
        except FileSizeLimitError as exc:
            self._error(str(exc), 413)
            return
        except (OSError, TypeError, ValueError, RuntimeError, UserWarning) as exc:
            if publication_save:
                self._log.warning("Publication profiles stage=save_failed error=%s errno=%s",
                                  type(exc).__name__, exc.errno if isinstance(exc, OSError) else None)
            self._error(str(exc), error_code="voice-profile-in-use" if isinstance(exc, VoiceProfileInUse) else None)
            return

        self.__class__.language = lang
        self.__class__.title = title
        self.__class__.title_custom = title_custom
        self.__class__.thresholds = thresholds
        self.publish_dashboard(html, info)
        if publication_save:
            self._log.info("Publication profiles stage=saved profiles=%d", len(payload["site_publications"]))
        response = {
            "ok": True,
            "message": f"Settings applied · Language: {lang} · z* ≥ {thresholds.z_mild:.1f} / {thresholds.z_strong:.1f}",
            "reload": True,
            "project_token": project_settings_token(root, self.source_input),
        }
        manuscript_token = manuscript_pdf_token(
            self.source_input, project_root=self.workspace_root, language=lang, title=title, thresholds=thresholds,
        )
        if manuscript_token:
            response["manuscript_project_token"] = manuscript_token
        self._json(response)

    def _handle_load(self, payload: dict[str, Any]) -> None:
        name = sanitize_filename(payload.get("name"))
        content = payload.get("content")
        if not isinstance(content, str) or not content.strip():
            self._json({"ok": False, "message": "Empty or missing manuscript content"}, 400)
            return

        target_dir = os.path.join(self.exports_dir, "manuscripts")
        os.makedirs(target_dir, exist_ok=True)
        target = os.path.join(target_dir, name)
        try:
            with open(target, "x", encoding="utf-8") as f:
                f.write(content)
        except FileExistsError:
            self._json({"ok": False, "message": "A loaded manuscript with this filename already exists. Choose a different filename or open the existing project."}, 409)
            return
        except OSError as exc:
            self._json({"ok": False, "message": f"Failed to save manuscript: {exc}"}, 500)
            return

        self.__class__.source_input = target
        if not self.title_custom:
            self.__class__.title = None
        self.refresh()
        info = self.dashboard_info
        self._json({
            "ok": True,
            "message": f"Manuscript loaded: {name} · {info.get('chapters')} chapters",
            "reload": True,
        })

    def _select_example_bundle(self, template: str) -> Path:
        if template == EXAMPLE_BUNDLE_DE.name and EXAMPLE_BUNDLE_DE.is_dir():
            return EXAMPLE_BUNDLE_DE
        if template == EXAMPLE_BUNDLE.name and (self.language or "").strip().lower() == "de" and EXAMPLE_BUNDLE_DE.is_dir():
            return EXAMPLE_BUNDLE_DE
        return EXAMPLE_BUNDLE

    def _open_example_copy(self, template: str = "warehouse-4") -> None:
        bundle = self._select_example_bundle(template)
        target = Path(self.project_create_base or (Path.home() / "Lixity")).resolve() / bundle.name
        try:
            restore_example(bundle, target)
        except (OSError, ResearchError, ValueError) as exc:
            if target.exists() or target.is_symlink():
                self._error(str(exc), 409, error_code="example-folder-exists")
            else:
                self._error(str(exc), 500, error_code="example-unavailable")
            return
        self._handle_project_open({"path": str(target)})

    def _handle_project_create(self, payload: dict[str, Any]) -> None:
        template = payload.get("template")
        if template in {EXAMPLE_BUNDLE.name, EXAMPLE_BUNDLE_DE.name}:
            self._open_example_copy(str(template))
            return
        title = str(payload.get("title") or "Untitled Project").strip()
        language_value = payload.get("language", self.language or "en")
        if not isinstance(language_value, str):
            self._json({"ok": False, "message": "Choose a supported project language"}, 400)
            return
        lang = language_value.strip().lower()
        if lang not in LANGUAGE_CHOICES or lang == "auto":
            self._json({"ok": False, "message": "Choose a supported project language other than auto"}, 400)
            return

        author_value = ""
        author_input = payload.get("author_name")
        if isinstance(author_input, str) and author_input.strip():
            try:
                author_value = validate_author_name(author_input)
            except ValueError as exc:
                self._json({"ok": False, "message": str(exc)}, 400)
                return

        folder_input = str(payload.get("path") or "").strip()
        use_desktop_default = not folder_input and bool(self.project_create_base)
        if folder_input:
            target_path = Path(folder_input)
        else:
            slug = re.sub(r"[^\w\-]+", "-", title.lower()).strip("-") or "new-project"
            target_path = Path(self.project_create_base or self.workspace_root or Path.cwd()) / slug

        try:
            # Resolve a selected path, but do not follow a link on a derived name.
            target_path = (target_path.expanduser().resolve() if folder_input
                           else target_path.parent.resolve() / target_path.name)
            # Desktop automatic names share one parent. Claim the new folder
            # before writing so a repeated title never opens an older draft.
            target_path.mkdir(parents=True, exist_ok=not use_desktop_default)
        except FileExistsError as exc:
            if use_desktop_default:
                self._error("A folder or file already uses this project name. Choose another title or folder.",
                            409, error_code="project-folder-exists")
            else:
                self._error(f"Failed to create directory {target_path}: {exc}", 500)
            return
        except (OSError, RuntimeError, ValueError) as exc:
            if use_desktop_default:
                self._error("The default project folder could not be created. Choose another destination or"
                            " check write permissions.", 500, error_code="project-folder-unavailable")
            else:
                self._error(f"Failed to create directory {target_path}: {exc}", 500)
            return

        template_key = str(payload.get("template") or "minimal").strip().lower()
        init_research = bool(payload.get("init_research", False) or template_key == "research")

        manuscript_file = target_path / "manuscript.md"
        custom_content = payload.get("content")
        if isinstance(custom_content, str) and custom_content.strip():
            has_custom_content = True
            ms_content = custom_content
        else:
            has_custom_content = False
            template_labels = workspace_labels_for(lang)
            if template_key == "three_act":
                sections = [(f"template_act_{act}", f"template_act_{act}_body") for act in ("one", "two", "three")]
            elif template_key == "research":
                sections = [("template_research_chapter", "template_research_body")]
            else:
                sections = [("template_minimal_chapter", "template_minimal_body")]
            ms_content = f"# {title}\n\n" + "\n\n".join(
                f"## {template_labels[heading]}\n\n{template_labels[body]}" for heading, body in sections
            ) + "\n"
            ms_content = ms_content.replace("\n", os.linesep)

        try:
            with manuscript_write_lock(manuscript_file):
                if manuscript_file.exists() or manuscript_file.is_symlink():
                    if has_custom_content:
                        self._json({"ok": False, "message": "A manuscript already exists here. Open the project or choose a new import folder."}, 409)
                        return
                else:
                    FileUtils.atomic_write_bytes_if_changed(str(manuscript_file), ms_content.encode("utf-8"))
        except OSError as exc:
            self._json({"ok": False, "message": f"Failed to write manuscript: {exc}"}, 500)
            return

        try:
            configuration = prepare_project_settings(target_path, {})
            if configuration.original[0] is None:
                cfg_lines = [f'title = {json.dumps(title, ensure_ascii=False)}',
                             f'language = {json.dumps(lang)}']
                if author_value:
                    cfg_lines.append(f'author_name = {json.dumps(author_value, ensure_ascii=False)}')
                # Keep creation's existing title encoding; metadata edits have
                # stricter title validation. Reuse its guarded atomic commit.
                replace(configuration, content=("\n".join(cfg_lines) + "\n").encode("utf-8")).commit()
        except (OSError, ValueError) as exc:
            self._json({"ok": False, "message": (
                f"Project setup incomplete: could not read or save configuration: {exc}. "
                f"Files in {target_path} were retained. Save lixity.toml there, "
                "then use Open Project to continue."
            )}, 500 if isinstance(exc, OSError) else 400)
            return

        if init_research:
            try:
                if (target_path / "research").exists():
                    Repository(target_path).snapshot()
                else:
                    research_api.init(target_path, title=title, language=lang)
            except (ResearchError, OSError, ValueError) as exc:
                self._research_error(exc, 500 if isinstance(exc, OSError) else 400, message=(
                    f"Project setup incomplete: could not initialize or open Research: {exc}. "
                    f"Files in {target_path} were retained. Correct the Research setup, "
                    "then use Open Project and initialize Research if needed."
                ))
                return

        self.__class__.workspace_root = str(target_path)
        self.__class__.source_input = str(manuscript_file)
        self.__class__.exports_dir = str(target_path / "exports")
        self.__class__.research_dir = str(target_path) if (target_path / "research").is_dir() else None
        self.__class__.language = lang
        self.__class__.title = title
        # A newly created project's title belongs to its config, not to the
        # server session; a later open must load the next project's title.
        self.__class__.title_custom = False
        self.refresh()

        self._json({
            "ok": True,
            "message": f"Project '{title}' created and loaded",
            "path": str(target_path),
            "manuscript": str(manuscript_file),
            "reload": True,
        })

    def _open_target_path(self, payload: dict[str, Any]) -> Path | None:
        target_raw = str(payload.get("path") or "").strip()
        if not target_raw:
            self._json({"ok": False, "message": "Project or manuscript path is required"}, 400)
            return None

        try:
            target_path = Path(target_raw).expanduser().resolve()
            if not target_path.exists():
                self._error(f"Path does not exist: {target_path}", 404, error_code="path-missing")
                return None
            if target_path.is_dir() and (target_path / "BACKUP.json").is_file():
                self._error("Restore this backup before opening it", 400, error_code="restore-backup")
                return None
            if (target_path.is_file() and target_path.name != PROJECT_CONFIG_FILENAME
                    and target_path.suffix.lower() not in _MANUSCRIPT_SUFFIXES):
                self._error("Unsupported manuscript file type (use .md, .markdown, or .txt)",
                            error_code="unsupported-manuscript-type")
                return None
            return target_path
        except PermissionError as exc:
            self._error(str(exc), 403, error_code="path-unreadable")
            return None
        except (OSError, RuntimeError, ValueError) as exc:
            self._error(f"Invalid project path: {exc}", error_code="invalid-project-path")
            return None

    def _handle_project_open(self, payload: dict[str, Any]) -> None:
        target_path = self._open_target_path(payload)
        if target_path is None:
            return
        try:
            if "edition" in payload:
                if not target_path.is_dir() or not isinstance(payload["edition"], str):
                    raise ValueError("Select an edition from its project folder")
                settings = read_explicit_project_config(target_path)
                entry = parse_editions(settings.get("manuscript_editions", {})).get(payload["edition"])
                if entry is None:
                    self._error("Unknown manuscript edition; reopen the project folder", error_code="unknown-manuscript-edition")
                    return
                target = ProjectTarget(str(target_path), str(edition_file(target_path, entry)))
            else:
                target = resolve_project_target(target_path, empty="research")
        except AmbiguousManuscriptError as exc:
            self._error(str(exc), error_code="ambiguous-manuscript")
            return
        except ConfiguredManuscriptMissingError as exc:
            self._error(str(exc), error_code="configured-manuscript-missing")
            return
        except FileNotFoundError as exc:
            self._error(str(exc), error_code="manuscript-missing")
            return
        except PermissionError as exc:
            self._error(str(exc), error_code="path-unreadable")
            return
        except (OSError, RuntimeError, ValueError) as exc:
            self._error(str(exc))
            return

        try:
            ws_root, manuscript = target.root, target.manuscript
            if target.research_only:
                research_api.list_sources(ws_root)

            settings = read_explicit_project_config(ws_root)
            overrides = self.project_open_overrides
            same_project = (
                bool(self.workspace_root)
                and Path(ws_root).resolve() == Path(self.workspace_root).resolve()
            )
            edition = selected_edition(Path(ws_root), manuscript, settings)
            language = edition["language"] if edition else overrides.get("language", settings.get("language", "en"))
            if language not in LANGUAGE_CHOICES:
                raise ValueError(f"Unknown project language: {language}")
            # Titles identify a project; startup/session titles must not label a different book or NDA.
            reuse_title = same_project and self.title_custom and not selected_edition(Path(ws_root), self.source_input, settings)
            title = edition["title"] if edition else self.title if reuse_title else settings.get("title")
            thresholds = resolve_thresholds(
                project_config=settings,
                **{
                    key: overrides[key]
                    for key in (
                        "z_mild",
                        "z_strong",
                        "fdr_q",
                        "fdr_method",
                        "min_chapters",
                        "dim_score_threshold",
                        "flag_min_severity",
                    )
                    if key in overrides
                },
            )
            exports_dir = str(Path(ws_root) / "exports")
            html, info = build_server_dashboard(
                manuscript,
                language=language,
                title=title,
                thresholds=thresholds,
                controls=True,
                api_base=self.api_base,
                exports_dir=exports_dir,
                project_root=ws_root,
                research_root=ws_root,
                project_create_base=self.project_create_base,
                identity_settings_override={key: value for key, value in overrides.items()
                                            if key in ("tense_model", "tense_scope")},
                strict_source=True,
                encode_html=True,
            )
        except FileSizeLimitError as exc:
            self._error(str(exc), 413)
            return
        except (
            OSError,
            UnicodeError,
            FileNotFoundError,
            ValueError,
            TypeError,
            ResearchError,
        ) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)
            return

        self.__class__.workspace_root = ws_root
        self.__class__.source_input = manuscript
        self.__class__.exports_dir = exports_dir
        self.__class__.research_dir = (
            str(Path(ws_root)) if (Path(ws_root) / "research").is_dir() else None
        )
        self.__class__.language = language
        self.__class__.title = title
        self.__class__.title_custom = edition is None and reuse_title
        self.__class__.thresholds = thresholds
        self.publish_dashboard(html, info)

        self._json(
            {
                "ok": True,
                "message": f"Workspace loaded: {Path(manuscript).name if manuscript else Path(ws_root).name}",
                "workspace_root": ws_root,
                "title": info.get("title", title),
                "language": language,
                "manuscript": manuscript,
                "reload": True,
            }
        )

    def _handle_manuscript_import_preview(self, payload: dict[str, Any]) -> None:
        source_path = payload.get("path")
        content_b64 = payload.get("content_base64")
        filename = payload.get("filename", "manuscript.docx")
        if (source_path is None) == (content_b64 is None) or not isinstance(filename, str):
            self._error("Provide exactly one document path or content_base64 and an optional filename")
            return
        try:
            source: bytes | str
            if isinstance(content_b64, str) and content_b64:
                source = base64.b64decode(content_b64, validate=True)
            elif isinstance(source_path, str) and source_path:
                source = source_path
            else:
                self._error("Expected a non-empty document path or base64 string")
                return
            preview = preview_docx(source, filename=filename, tracked_changes=payload.get("tracked_changes"))
            self._ok(preview.to_dict())
        except (ValueError, OSError) as exc:
            self._docx_error(exc)

    def _docx_error(self, exc: ValueError | OSError) -> None:
        if isinstance(exc, TrackedChangesRequired):
            self._error("Choose final or original for tracked changes", 409, error_code="docx-choice-required")
        elif isinstance(exc, UnsupportedDocxContent):
            self._error("Resolve unsupported Word content before import", 422, error_code="docx-unsupported")
        elif isinstance(exc, DocxSourceChanged):
            self._error("Preview the changed Word file again", 409, error_code="docx-source-changed")
        elif isinstance(exc, FileExistsError):
            self._error("The destination already exists. Choose a different name or confirm overwrite.")
        else:
            self._error("Word conversion failed. Check the document and file permissions.")

    def _handle_manuscript_import_convert(self, payload: dict[str, Any]) -> None:
        source_path = payload.get("path")
        output_path = payload.get("output_path")
        overwrite = payload.get("overwrite", False)
        if not source_path or not isinstance(source_path, str):
            self._json({"ok": False, "message": "Source document path is required"}, 400)
            return
        if type(overwrite) is not bool:
            self._error("Overwrite must be a boolean")
            return
        if output_path is not None and (not isinstance(output_path, str) or not output_path.strip()):
            self._error("Output path must be a nonblank string or omitted")
            return
        try:
            preview = convert_docx(
                source_path, output_path, overwrite=overwrite,
                tracked_changes=payload.get("tracked_changes"),
                expected_source_sha256=payload.get("expected_source_sha256"),
            )
            self._ok(preview.to_dict())
        except (ValueError, OSError) as exc:
            self._docx_error(exc)
