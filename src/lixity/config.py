"""lixity.config – project and user configuration files ([tool.lixity] / lixity.toml).

Resolution order (first match wins per key):
  CLI flag / API kwarg  >  UI server session  >  project pyproject.toml
  >  ~/.config/lixity.toml  >  code defaults.

Known settings use their owning component's validation. Unknown keys are ignored
so forward-compatible configs stay loadable.
"""

from __future__ import annotations

import json
import math
import os
import re
import stat
import sys
import warnings
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover - exercised on Python 3.10 in CI
    import tomli as tomllib

from .dossier_draft_settings import (
    AUTOMATIC_LOCATION_NAMES,
    DOSSIER_DRAFT_SETTINGS_KEY,
    parse_location_names,
    resolve_dossier_draft_settings,
)
from .io import FileUtils
from .models import CORPUS_DETAIL_KEYS, CUE_REGEX_FIELDS, CorpusConfig
from .project_metadata import validate_metadata_text
from .publication_metadata import PublicationSettings, publication_configuration_schema
from .speech_recording_settings import AUDIO_RECORDING_SETTINGS_KEY, AudioRecordingSettings
from .status import DEFAULT_HOST as DEFAULT_HOST
from .status import DEFAULT_PORT as DEFAULT_PORT

if TYPE_CHECKING:
    from .style_fingerprint import FingerprintThresholds

PROJECT_CONFIG_FILENAME = "lixity.toml"
# Root-local settings files in discovery order: the later file overrides.
PROJECT_CONFIG_FILENAMES = ("pyproject.toml", PROJECT_CONFIG_FILENAME)
CUE_PATTERNS_BY_LANGUAGE = "cue_patterns_by_language"
SIGNAL_KEYWORDS_BY_LANGUAGE = "signal_keywords_by_language"
# Edition overlays carry the original language of the unscoped project rules.
SIGNAL_KEYWORDS_ROOT_LANGUAGE = "_signal_keywords_root_language"
UNINTERPRETED_KEYS = frozenset({"phrases", "capabilities"})
PROJECT_ONLY_KEYS = (
    "quotation_cues", "motif_regexes_by_language", "frequent_word_exclusions", "author_name", "draft_notice", "publication", "site_publications", "dossier_collections",
    "word_bank", "terms", "register_profiles", "chapter_registers", "characters", "locations", "collaboration",
    DOSSIER_DRAFT_SETTINGS_KEY, "manuscript_editions", "manuscript", "audio", AUDIO_RECORDING_SETTINGS_KEY,
    CUE_PATTERNS_BY_LANGUAGE, SIGNAL_KEYWORDS_BY_LANGUAGE, "excerpt",
)
PERSISTED_SETTINGS_KEYS = (
    "preserve_line_breaks", "collaboration",
    "motif_regexes_by_language", "frequent_word_exclusions",
    "title", "author_name", "publication", "site_publications", "dossier_collections", "manuscript_editions",
    "word_bank", "terms", "locations", DOSSIER_DRAFT_SETTINGS_KEY, "register_profiles", "chapter_registers", "audio",
    AUDIO_RECORDING_SETTINGS_KEY, "excerpt", "genre_corridor",
    *CORPUS_DETAIL_KEYS,
)

# Keys that may appear in [tool.lixity] (documented schema).
TOOL_KEYS = frozenset(
    {
        "title",
        "author_name",
        "draft_notice",
        "quotation_cues",
        "motif_regexes_by_language",
        CUE_PATTERNS_BY_LANGUAGE,
        SIGNAL_KEYWORDS_BY_LANGUAGE,
        "publication",
        "site_publications",
        "collaboration",
        "dossier_collections",
        DOSSIER_DRAFT_SETTINGS_KEY,
        "word_bank",
        "terms",
        "audio",
        AUDIO_RECORDING_SETTINGS_KEY,
        "z_mild",
        "z_strong",
        "fdr_q",
        "fdr_method",
        "dim_score_threshold",
        "flag_min_severity",
        "min_chapters",
        "names",
        "characters",
        "locations",
        "motifs",
        "nda",
        "scene_analysis",
        "manuscript",
        "manuscript_editions",
        "excerpt",
    }
) | frozenset(CorpusConfig.model_fields) | UNINTERPRETED_KEYS


def project_motif_tables(raw: Any) -> dict[str, dict[str, str]]:
    """Validate every edition consistently when reading or saving project settings."""
    from .motifs import resolve_motif_settings
    from .status import LANGUAGE_CODES

    if not isinstance(raw, Mapping):
        raise ValueError("motif_regexes_by_language must be a table keyed by language")
    tables = {}
    for language, patterns in raw.items():
        if language not in LANGUAGE_CODES:
            raise ValueError(f"Unsupported language in motif_regexes_by_language: {language}")
        try:
            tables[language] = resolve_motif_settings(None, {"motifs": patterns})
        except ValueError as exc:
            raise ValueError(f"Invalid motif_regexes_by_language.{language}: {exc}") from exc
    return tables


def project_language_cues(raw: Any, language: str) -> dict[str, Any]:
    """Validate all editions but apply only explicitly configured fields for this language."""
    from .status import LANGUAGE_CODES

    if not isinstance(raw, Mapping):
        raise ValueError(f"{CUE_PATTERNS_BY_LANGUAGE} must be a table keyed by language")
    selected = {}
    for key, fields in raw.items():
        path = f"{CUE_PATTERNS_BY_LANGUAGE}.{key}"
        if key not in LANGUAGE_CODES or not isinstance(fields, Mapping):
            raise ValueError(f"{path} must be a pattern table for a supported language")
        for field in fields:
            if field not in CUE_REGEX_FIELDS and field != "first_person_starters":
                raise ValueError(f"Unknown cue setting {path}.{field}")
        try:
            cues = CorpusConfig.model_validate(fields)
        except ValueError as exc:
            raise ValueError(f"Invalid {path}: {exc}") from exc
        if key == language:
            selected = cues.model_dump(include=set(fields))
    return selected


def apply_starter_preset(settings: Mapping[str, Any], choice: Any) -> dict[str, Any]:
    """Merge one explicit word list or a preset without changing other language rules."""
    from .language import starter_preset_index, starter_presets
    from .language_data import FIRST_PERSON_PLURAL

    if not isinstance(choice, dict) or len(choice) != 1:
        raise ValueError("Expected one starter preset")
    language, inclusive = next(iter(choice.items()))
    if language not in FIRST_PERSON_PLURAL or not isinstance(inclusive, (bool, list)):
        raise ValueError("Invalid starter preset")
    tables = settings.get(CUE_PATTERNS_BY_LANGUAGE, {})
    fields = project_language_cues(tables, language)
    presets = starter_presets(language)
    current = fields.get("first_person_starters", settings.get("first_person_starters"))
    if isinstance(inclusive, list):
        if any(not isinstance(word, str) or not word or any(c.isspace() for c in word) for word in inclusive):
            raise ValueError("Expected one sentence starter per entry")
        words = list(dict.fromkeys(inclusive))
    else:
        if starter_preset_index(presets, current) is None:
            raise ValueError("Custom sentence starters cannot be replaced with a preset")
        words = list(presets[inclusive])
    return {**tables, language: {**fields, "first_person_starters": words}}


def project_signal_keywords(
    settings: Mapping[str, Any], language: str, legacy: dict[str, str] | None,
) -> dict[str, str] | None:
    """Resolve the selected language's table, with a matching legacy default."""
    from .status import LANGUAGE_CODES

    tables = settings.get(SIGNAL_KEYWORDS_BY_LANGUAGE, {})
    if not isinstance(tables, Mapping):
        raise ValueError(f"{SIGNAL_KEYWORDS_BY_LANGUAGE} must be a table keyed by language")
    selected = None
    for key, value in tables.items():
        if key not in LANGUAGE_CODES or not isinstance(value, Mapping):
            raise ValueError(f"{SIGNAL_KEYWORDS_BY_LANGUAGE} must map supported languages to pattern tables")
        try:
            patterns = CorpusConfig.model_validate({"signal_keywords": value}).signal_keywords
        except ValueError as exc:
            raise ValueError(f"Invalid {SIGNAL_KEYWORDS_BY_LANGUAGE}.{key}: {exc}") from exc
        if key == language:
            selected = patterns
    if selected is not None:
        return selected
    owner = settings.get(SIGNAL_KEYWORDS_ROOT_LANGUAGE, settings.get("language"))
    if isinstance(owner, str):
        owner = owner.strip().lower()
    if owner is None or owner == language or (owner == "auto" and SIGNAL_KEYWORDS_ROOT_LANGUAGE not in settings):
        return legacy
    return None


MAX_AUTHOR_NAME_CHARS = 500
MAX_PROJECT_TITLE_CHARS = 500
MAX_DRAFT_NOTICE_CHARS = 500


def validate_author_name(value: object) -> str:
    """Validate explicit author data without changing spelling or inner spacing."""
    return validate_metadata_text(value, "Author name", MAX_AUTHOR_NAME_CHARS)


def validate_project_title(value: object) -> str:
    """Validate the same bounded title used by UI and PDF metadata."""
    return validate_metadata_text(value, "Title", MAX_PROJECT_TITLE_CHARS)


def validate_draft_notice(value: object) -> str:
    """Validate an optional running-header notice (e.g. 'Confidential draft')."""
    return validate_metadata_text(value, "Draft notice", MAX_DRAFT_NOTICE_CHARS)


def _same_toml(left: Any, right: Any) -> bool:
    """Compare parsed settings, including unchanged TOML NaN values."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_same_toml(value, right[key]) for key, value in left.items())
    if isinstance(left, list):
        return len(left) == len(right) and all(_same_toml(a, b) for a, b in zip(left, right, strict=True))
    return (isinstance(left, float) and math.isnan(left) and math.isnan(right)) or bool(left == right)


def load_strict_json(raw: str | bytes, *, context: str = "JSON") -> Any:
    """Parse JSON while rejecting duplicate keys, non-finite constants and float overflow."""
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, item in pairs:
            if key in result:
                raise ValueError(f"Duplicate key in {context}")
            result[key] = item
        return result

    def reject_constant(value: str) -> None:
        raise ValueError(f"Nonfinite number in {context}: {value}")

    def finite_float(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"Number exceeds finite range in {context}")
        return number

    try:
        return json.loads(
            raw,
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
            parse_float=finite_float,
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError(f"Malformed {context}") from exc


def _parse_project_toml(content: str) -> dict[str, Any]:
    try:
        return dict(tomllib.loads(content))
    except tomllib.TOMLDecodeError as exc:
        raise ValueError("Project config could not be parsed; nothing was changed") from exc


class ProjectConfigTooLargeError(ValueError):
    """A bounded project inspection cannot safely read this configuration."""


def project_config_snapshot(
    path: Path, *, maximum_bytes: int | None = None,
) -> tuple[tuple[int, ...] | None, bytes]:
    """Read only a regular root config, without blocking on special file nodes."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None, b""
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Project configuration must be a regular nonsymlink file")
    # NONBLOCK also protects a POSIX regular-file→FIFO race; NOFOLLOW refuses a
    # replacement symlink where supported. fstat checks the opened node again.
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode):
            raise ValueError("Project configuration must be a regular nonsymlink file")
        if (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
            raise ValueError("Project config changed while reading; nothing was changed")
        content = stream.read() if maximum_bytes is None else stream.read(maximum_bytes + 1)
        if maximum_bytes is not None and len(content) > maximum_bytes:
            raise ProjectConfigTooLargeError("Project configuration exceeds the inspection byte limit")
    return (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_ctime_ns, info.st_size, info.st_mode), content


@dataclass(frozen=True)
class PreparedProjectSettings:
    """A validated candidate, committed only if both root configs are unchanged."""

    path: Path
    original: tuple[tuple[int, ...] | None, bytes]
    pyproject_original: tuple[tuple[int, ...] | None, bytes]
    content: bytes

    def commit(self) -> None:
        def unchanged() -> None:
            if (project_config_snapshot(self.path) != self.original
                    or project_config_snapshot(self.path.parent / "pyproject.toml") != self.pyproject_original):
                raise ValueError("Project config changed while saving; nothing was overwritten")
        unchanged()
        FileUtils.atomic_write_bytes_if_changed(str(self.path), self.content, before_replace=unchanged)


def _remove_project_setting(content: str, key: str, settings: Mapping[str, Any]) -> str:
    """Remove one scalar assignment while leaving every other setting intact."""
    if key not in settings:
        return content
    if isinstance(settings[key], (dict, list)):
        raise ValueError(f"Cannot remove structured project setting: {key}")
    quoted = r'(?:"(?:[^"\\\r\n]|\\.)*"|\'[^\'\r\n]*\')'
    scalar = rf'(?:{quoted}|true|false|[+-]?(?:[\d_]+(?:\.[\d_]+)?(?:[eE][+-]?[\d_]+)?|inf|nan))'
    assignment = re.compile(
        rf"^[ \t]*(?:{key}|\"{key}\"|'{key}')[ \t]*=[ \t]*{scalar}[ \t]*(?:#[^\r\n]*)?(?:\r?\n|$)",
        re.MULTILINE,
    )
    updated, count = assignment.subn("", content)
    if not count or key in _parse_project_toml(updated):
        raise ValueError(f"Could not remove project setting: {key}")
    return updated


def _collection_table(name: str, item: dict[str, Any], newline: str) -> str:
    ids = "".join(f"  {_toml_literal(did)},{newline}" for did in item["dossier_ids"])
    return (f"[dossier_collections.{json.dumps(name)}]{newline}name = {_toml_literal(item['name'])}{newline}"
            f"dossier_ids = [{newline}{ids}]{newline}")


def _table_body(value: dict[str, Any], newline: str) -> str:
    return newline.join(
        f"{json.dumps(name, ensure_ascii=False)} = {_toml_literal(item)}" for name, item in value.items()
    )


def _assignment_edits(content: str, key: str, value: Any, newline: str, *, is_list: bool) -> Iterator[str]:
    quoted = r'(?:"(?:[^"\\\r\n]|\\.)*"|\'[^\'\r\n]*\')'
    scalar = (rf'(?:{quoted}|true|false|'
              r'[+-]?(?:[\d_]+(?:\.[\d_]+)?(?:[eE][+-]?[\d_]+)?|inf|nan))')
    value_pattern = r"\{[^\r\n]*\}" if isinstance(value, dict) else scalar
    if is_list:
        value_pattern = rf"\[(?:{scalar}|#[^\r\n]*|[ \t\r\n,])*\]"
    assignments = re.compile(
        rf"^([ \t]*(?:{key}|\"{key}\"|'{key}')[ \t]*=[ \t]*)(?P<value>{value_pattern})"
        r"([ \t]*(?:#[^\r\n]*)?)(\r?\n|$)", re.MULTILINE)
    for match in assignments.finditer(content):
        comments = ""
        if is_list:
            comments = "".join(comment + newline for comment in re.findall(rf"{quoted}|(#[^\r\n]*)", match["value"])
                               if comment)
        replacement = _toml_literal(value)
        if key == "dossier_ids" and isinstance(value, list) and "\n" in match["value"]:
            indent = re.match(r"[ \t]*", match[1])
            prefix = indent[0] if indent else ""
            replacement = "[" + newline + "".join(prefix + "  " + _toml_literal(item) + "," + newline
                                                   for item in value) + prefix + "]"
        yield (content[:match.start()] + comments + match[1] + replacement + match[3] + match[4]
                  + content[match.end():])


def _edit_collection_tables(
    content: str, headers: list[re.Match[str]], current: dict[str, Any], value: dict[str, Any], newline: str,
) -> str | None:
    """Preserve comments and the order of existing named collections."""
    updated = content
    covered = set()
    for index in reversed(range(len(headers))):
        header = headers[index]
        try:
            section = _parse_project_toml(header[0]).get("dossier_collections", {})
        except ValueError:
            continue
        if not isinstance(section, dict) or len(section) != 1:
            continue
        name = next(iter(section))
        if section[name] != {} or name not in current:
            continue
        covered.add(name)
        if current[name] == value.get(name):
            continue
        end = headers[index + 1].start() if index + 1 < len(headers) else len(content)
        body = content[header.end():end]
        # Comments between tables can introduce the following table.
        replacement = "".join(line for line in body.splitlines(keepends=True)
                              if not line.strip() or line.lstrip().startswith("#"))
        if name in value:
            for field, item in value[name].items():
                body = _edit_project_setting(body, field, item)
            replacement = header[0] + body
        updated = updated[:header.start()] + replacement + updated[end:]
    if covered == set(current):
        for name, item in value.items():
            if name not in current:
                updated += newline + _collection_table(name, item, newline)
        return updated
    return None


def _table_edits(
    content: str, headers: list[re.Match[str]], key: str, value: dict[str, Any], newline: str,
) -> Iterator[str]:
    block = _table_body(value, newline)
    for header in headers:
        if not re.fullmatch(rf"[ \t]*\[(?:{key}|\"{key}\"|'{key}')\][ \t]*(?:#[^\r\n]*)?(?:\r?\n|$)", header[0]):
            continue
        # Parsed equality identifies real boundaries even if a multiline
        # string elsewhere happens to contain something like a header.
        for end in [match.start() for match in headers if match.start() > header.start()] + [len(content)]:
            comments = "".join(line for line in content[header.end():end].splitlines(keepends=True)
                               if line.lstrip().startswith("#"))
            yield (content[:header.end()] + comments + block + newline + content[end:])


def _replace_nested_tables(
    content: str, headers: list[re.Match[str]], key: str, value: dict[str, Any], newline: str,
) -> str | None:
    # Nested project tables may omit the parent header entirely. Replace
    # only their own sections; parsed equality guards unrelated data and
    # header-like lines inside multiline strings.
    spans: list[tuple[int, int]] = []
    for index, header in enumerate(headers):
        try:
            roots = _parse_project_toml(header[0])
        except ValueError:
            continue
        if set(roots) == {key}:
            spans.append((header.start(), headers[index + 1].start() if index + 1 < len(headers) else len(content)))
    if not spans:
        return None
    block = f"[{key}]" + newline + _table_body(value, newline) + newline
    updated = content
    for index in range(len(spans) - 1, -1, -1):
        start, end = spans[index]
        comments = "".join(line for line in content[start:end].splitlines(keepends=True)
                           if line.lstrip().startswith("#"))
        updated = updated[:start] + (block if index == 0 else "") + comments + updated[end:]
    return updated


def _new_setting(content: str, key: str, value: Any, newline: str) -> str:
    if key == "dossier_collections" and value:
        return content + newline + newline.join(_collection_table(name, item, newline) for name, item in value.items())
    if isinstance(value, dict):
        separator = newline if content and not content.endswith("\n") else ""
        return content + separator + f"[{key}]" + newline + _table_body(value, newline) + newline
    return f"{key} = {_toml_literal(value)}" + newline + content


def _edit_project_setting(content: str, key: str, value: Any) -> str:
    settings = _parse_project_toml(content)
    if value is None:
        return _remove_project_setting(content, key, settings)
    expected = {**settings, key: value}
    if key in settings and _same_toml(settings[key], value) and (
        key != "dossier_collections" or list(settings[key].keys()) == list(value.keys())
    ):
        return content
    newline = "\r\n" if "\r\n" in content else "\n"
    candidates: list[str] = []

    def candidate(updated: str | None) -> None:
        if updated is None:
            return
        try:
            parsed = _parse_project_toml(updated)
        except ValueError:
            # Header-like lines inside strings can yield invalid edit boundaries.
            return
        if _same_toml(expected, parsed) and (
            key != "dossier_collections" or list(parsed.get(key, {}).keys()) == list(value.keys())
        ):
            candidates.append(updated)

    if key not in settings:
        candidate(_new_setting(content, key, value, newline))
    else:
        for edit in _assignment_edits(content, key, value, newline, is_list=isinstance(settings[key], list)):
            candidate(edit)
        if isinstance(value, dict):
            headers = list(re.finditer(r"^[ \t]*\[[^\r\n]+\][ \t]*(?:#[^\r\n]*)?(?:\r?\n|$)", content, re.MULTILINE))
            if key == "dossier_collections" and isinstance(settings[key], dict):
                candidate(_edit_collection_tables(content, headers, settings[key], value, newline))
                if candidates:
                    return candidates[0]
            for edit in _table_edits(content, headers, key, value, newline):
                candidate(edit)
            if not candidates:
                candidate(_replace_nested_tables(content, headers, key, value, newline))
    if len(set(candidates)) != 1:
        raise ValueError(f"Project {key} assignment cannot be safely updated; nothing was changed")
    return candidates[0]


def _toml_literal(value: Any) -> str:
    if isinstance(value, Mapping):
        return "{ " + ", ".join(f"{json.dumps(name, ensure_ascii=False)} = {_toml_literal(item)}"
                                 for name, item in value.items()) + " }"
    if isinstance(value, list):
        return "[" + ", ".join(_toml_literal(item) for item in value) + "]"
    return ("true" if value else "false") if isinstance(value, bool) else json.dumps(value, ensure_ascii=False)


def _analysis_updates(root: Path, changes: Mapping[str, Any]) -> dict[str, Any]:
    """Validate related thresholds and corpus options against the same project."""
    analysis_changes = {key: raw for key, raw in changes.items() if key in ANALYSIS_SETTINGS_KEYS}
    if "language" in analysis_changes:
        from .language import LANGUAGE_CHOICES

        if analysis_changes["language"] not in LANGUAGE_CHOICES:
            raise ValueError(f"Unknown language: {analysis_changes['language']}")
    candidate_thresholds = (resolve_thresholds(project_config={**load_project_config(root), **analysis_changes})
                            if any(key in analysis_changes for key in THRESHOLD_KEYS) else None)
    corpus_changes = {key: changes[key] for key in CORPUS_DETAIL_KEYS if key in changes}
    corpus_values: dict[str, Any] = {}
    if corpus_changes:
        if any(type(value) not in (int, float) for value in corpus_changes.values()):
            raise ValueError("Corpus detail settings must be numbers")
        current_corpus = {key: value for key, value in read_explicit_project_config(root).items()
                          if key in CORPUS_DETAIL_KEYS}
        corpus_values = CorpusConfig.model_validate(current_corpus | corpus_changes).model_dump(include=set(corpus_changes))
    if candidate_thresholds is not None:
        for key in analysis_changes:
            if key in THRESHOLD_KEYS:
                analysis_changes[key] = getattr(candidate_thresholds, key)
    return analysis_changes | corpus_values


def _register_update(root: Path, changes: Mapping[str, Any], key: str) -> Any:
    from .registers import validate_register_settings

    current = load_project_config(root)
    profiles, assignments = validate_register_settings(
        changes.get("register_profiles", current.get("register_profiles", {})),
        changes.get("chapter_registers", current.get("chapter_registers", {})),
    )
    return ({name: {feature: {bound: number for bound, number in zip(("lower", "upper"), bounds, strict=True)
                              if number is not None} for feature, bounds in targets.items()}
              for name, targets in profiles.items()} if key == "register_profiles" else assignments)


def _project_metadata(root: Path, key: str, raw: Any) -> Any:
    if key == "preserve_line_breaks":
        if not isinstance(raw, bool):
            raise ValueError("preserve_line_breaks must be a boolean")
        value: Any = raw
    elif key == "author_name":
        value = validate_author_name(raw)
    elif key == "title":
        value = validate_project_title(raw)
    elif key == "publication":
        value = PublicationSettings.model_validate(raw).model_dump()
    elif key == "collaboration":
        from .collaboration import CollaborationSettings

        value = CollaborationSettings.model_validate(raw).model_dump()
    elif key == "excerpt":
        from .excerpt import resolve_excerpt_options

        if not isinstance(raw, dict):
            raise ValueError("excerpt must be a table")
        resolved = resolve_excerpt_options(raw)
        normalized = resolved.model_dump(mode="json", exclude={"language"})
        value = {name: normalized[name] for name in raw if name in normalized}
    elif key == "site_publications":
        from .site_publications import parse_site_publications

        # TOML has no null value: omitted optionals retain their exact
        # JSON defaults when the owning model reads this table again.
        value = {name: profile.model_dump(exclude_none=True)
                 for name, profile in parse_site_publications(raw).items()}
    elif key == "manuscript_editions":
        from .manuscript_editions import edition_file, parse_editions

        value = parse_editions(raw)
        for entry in value.values():
            edition_file(root.resolve(), entry)
    elif key == "dossier_collections":
        from .dossier_collections import parse_dossier_collections

        value = {name: collection.model_dump(exclude_none=True)
                 for name, collection in parse_dossier_collections(raw).items()}
    else:
        raise ValueError(f"Unsupported project metadata: {key}")
    return value


def _project_option(root: Path, key: str, raw: Any) -> Any:
    value: Any
    if key == CUE_PATTERNS_BY_LANGUAGE:
        project_language_cues(raw, "")
        value = raw
    elif key == "motif_regexes_by_language":
        value = project_motif_tables(raw)
    elif key == "frequent_word_exclusions":
        value = CorpusConfig.model_validate({key: raw}).frequent_word_exclusions
    elif key == "genre_corridor":
        if raw is None:
            value = None
        else:
            from .corridors import resolve_genre_corridor

            value = resolve_genre_corridor(raw).key
    elif key == "word_bank":
        from .word_bank import parse_word_bank

        value = parse_word_bank(raw)
    elif key == "terms":
        from .terms import parse_terms

        value = {name: profile.model_dump(exclude_none=True)
                 for name, profile in parse_terms(raw).items()}
    elif key == "locations":
        names = parse_location_names(raw)
        value = AUTOMATIC_LOCATION_NAMES if names is None else names
    elif key == DOSSIER_DRAFT_SETTINGS_KEY:
        value = resolve_dossier_draft_settings({key: raw}).model_dump(exclude_defaults=True)
    elif key == "audio":
        from .speech_profiles import AudioSettings

        value = AudioSettings.model_validate(raw).model_dump(by_alias=True)
    elif key == AUDIO_RECORDING_SETTINGS_KEY:
        value = AudioRecordingSettings.model_validate(raw).model_dump(exclude_none=True)
    else:
        return _project_metadata(root, key, raw)
    return value


def prepare_project_settings(
    project_root: str | Path | None, changes: Mapping[str, Any],
) -> PreparedProjectSettings:
    """Prepare one root-only project update, preserving other data.

    Unsupported assignment syntax fails closed. Optimistic stat/byte checks are
    protection against observed external edits, not a cross-process file lock.
    """
    if project_root is None:
        raise ValueError("An explicit active project directory is required")
    root = Path(project_root).expanduser()
    if root.is_symlink() or not root.is_dir():
        raise ValueError("An existing nonsymlink project directory is required")
    path = root / PROJECT_CONFIG_FILENAME
    original = project_config_snapshot(path)
    pyproject_original = project_config_snapshot(root / "pyproject.toml")
    try:
        content = original[1].decode("utf-8")
    except UnicodeError as exc:
        raise ValueError("Project config could not be parsed; nothing was changed") from exc
    _parse_project_toml(content)
    analysis = _analysis_updates(root, changes)
    for key, raw in changes.items():
        if key in analysis:
            value = analysis[key]
        elif key in {"register_profiles", "chapter_registers"}:
            value = _register_update(root, changes, key)
        else:
            value = _project_option(root, key, raw)
        content = _edit_project_setting(content, key, value)
    return PreparedProjectSettings(path, original, pyproject_original, content.encode("utf-8"))


def save_project_author(project_root: str | Path | None, author_name: object) -> None:
    """Persist author identity through the shared prepared metadata writer."""
    prepare_project_settings(project_root, {"author_name": author_name}).commit()


class _ConfigParseError(ValueError):
    """Invalid TOML or tool table in an explicitly selected configuration."""


def _load_toml(path: Path, *, text: str | None = None, strict: bool = False) -> dict[str, Any]:
    try:
        if text is None:
            with path.open("rb") as fh:
                data = tomllib.load(fh)
        else:
            data = tomllib.loads(text)
    except OSError as exc:
        if strict:
            raise
        warnings.warn(
            f"Could not read {path}: {exc}. Its settings are ignored.",
            stacklevel=2,
        )
        return {}
    except tomllib.TOMLDecodeError as exc:
        if strict:
            raise _ConfigParseError(f"Could not parse {path}: {exc}") from exc
        # A malformed config silently reverts language, thresholds and corpus
        # patterns to defaults, so the analysis runs and reports numbers that
        # do not match what the project asked for. Unreadable is not the same
        # as absent, and only one of the two may be quiet.
        warnings.warn(
            f"Could not parse {path}: {exc}. Its settings are ignored and code "
            f"defaults apply -- check the reported language and thresholds, they "
            f"are probably not the ones you configured.",
            stacklevel=2,
        )
        return {}
    if path.name == "pyproject.toml":
        section = data
        for key in ("tool", "lixity"):
            section = section.get(key, {})
            if not isinstance(section, dict):
                name = "tool" if key == "tool" else "tool.lixity"
                if strict:
                    raise _ConfigParseError(f"Could not read {path}: {name} must be a table.")
                warnings.warn(
                    f"Could not read {path}: {name} must be a table. Its settings "
                    "are ignored and code defaults apply.",
                    stacklevel=2,
                )
                return {}
        return dict(section)
    return dict(data) if isinstance(data, dict) else {}


def _config_file_stat(path: Path) -> os.stat_result | None:
    """Probe configuration files without treating failed metadata reads as absence."""
    try:
        info = path.stat()
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        warnings.warn(
            f"Could not read {path}: {exc}. Its settings are ignored.",
            stacklevel=2,
        )
        return None
    return info if stat.S_ISREG(info.st_mode) else None


def _walk_up(start: Path, name: str) -> Path | None:
    for directory in [start, *start.parents]:
        candidate = directory / name
        if _config_file_stat(candidate) is not None:
            return candidate
    return None


def read_project_config(directory: str | Path) -> dict[str, Any]:
    """Read the ``lixity.toml`` beside ``directory`` without walking up.

    Read-only probes (the Open Project chooser) need exactly this folder's
    configuration; ancestor or user settings must not leak into that answer.
    Oversized files are ignored instead of parsed.
    """
    path = Path(directory) / PROJECT_CONFIG_FILENAME
    info = _config_file_stat(path)
    if info is not None and info.st_size <= 65536:
        return _load_toml(path)
    return {}


def read_explicit_project_config(
    directory: str | Path, *, maximum_bytes: int | None = None,
) -> dict[str, Any]:
    """Read only this root's settings; selection must not ignore invalid config.

    Unlike ordinary analysis loading, this strict read never consults user or
    ancestor files. Existing TOML/stat warnings become actionable errors.
    An optional ceiling bounds the actual nonsymlink descriptor read per file.
    """
    settings: dict[str, Any] = {}
    try:
        for name in ("pyproject.toml", PROJECT_CONFIG_FILENAME):
            path = Path(directory) / name
            identity, content = project_config_snapshot(path, maximum_bytes=maximum_bytes)
            if identity is not None:
                # Match FileUtils.read_file's universal-newline semantics.
                text = content.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
                settings.update(_load_toml(path, text=text, strict=True))
    except (OSError, UnicodeDecodeError, _ConfigParseError) as exc:
        raise ValueError(f"Could not resolve project configuration: {exc}") from exc
    return {key: value for key, value in settings.items() if key in TOOL_KEYS}


def load_project_config(start: str | Path | None = None) -> dict[str, Any]:
    """
    Merge user config under project config under nothing else.
    Returns only known keys present in either file. Identity, publication and
    chapter registers and character profiles are explicit project data, never inherited from user
    settings, ancestor folders or an implicit cwd.
    """
    here = Path(start).resolve() if start else Path.cwd()
    if here.is_file():
        here = here.parent

    merged: dict[str, Any] = {}
    user = Path(os.path.expanduser(f"~/.config/{PROJECT_CONFIG_FILENAME}"))
    if _config_file_stat(user) is not None:
        merged.update(_load_toml(user))
        for key in PROJECT_ONLY_KEYS:
            merged.pop(key, None)

    project = _walk_up(here, "pyproject.toml")
    if project is not None:
        settings = _load_toml(project)
        if start is None or project.parent != here:
            for key in PROJECT_ONLY_KEYS:
                settings.pop(key, None)
        merged.update(settings)

    local = _walk_up(here, PROJECT_CONFIG_FILENAME)
    if local is not None and local != project:
        settings = _load_toml(local)
        if start is None or local.parent != here:
            for key in PROJECT_ONLY_KEYS:
                settings.pop(key, None)
        merged.update(settings)

    return {k: v for k, v in merged.items() if k in TOOL_KEYS}



#: Threshold keys shared by config resolution and the research analysis.
THRESHOLD_KEYS: tuple[str, ...] = (
    "z_mild",
    "z_strong",
    "fdr_q",
    "fdr_method",
    "min_chapters",
    "dim_score_threshold",
    "flag_min_severity",
)

ANALYSIS_SETTINGS_KEYS = ("language", *THRESHOLD_KEYS)


def configuration_metadata() -> dict[str, Any]:
    """Describe installed configuration without discovering any project values.

    The component schemas expose defaults and local field constraints. They do
    not replace the existing validators or model the entire project file.
    """
    from .characters import character_configuration_schema
    from .collaboration import CollaborationSettings
    from .dossier_collections import dossier_collections_schema
    from .dossier_draft_settings import DossierDraftSettings
    from .registers import REGISTER_PROFILE_TEMPLATES
    from .site_publications import site_publications_schema
    from .speech_profiles import AudioSettings
    from .style_fingerprint import THRESHOLD_PRESETS, FingerprintThresholds
    from .terms import terms_configuration_schema
    from .word_bank import word_bank_schema

    corpus_schema = CorpusConfig.model_json_schema()
    for key, value in CorpusConfig().model_dump().items():
        corpus_schema["properties"][key].setdefault("default", value)
    properties: dict[str, dict[str, Any]] = {}
    defaults = asdict(FingerprintThresholds())
    for key in THRESHOLD_KEYS:
        value = defaults[key]
        kind = "number" if key in FingerprintThresholds.numeric_inputs else "integer" if isinstance(value, int) else "string"
        field: dict[str, Any] = {"type": kind, "default": value}
        if key in FingerprintThresholds.numeric_inputs:
            policy = FingerprintThresholds.numeric_inputs[key]
            field["exclusiveMinimum" if policy.minimum_exclusive else "minimum"] = policy.minimum
            if policy.maximum is not None:
                field["exclusiveMaximum" if policy.maximum_exclusive else "maximum"] = policy.maximum
        properties[key] = field
    properties["min_chapters"]["minimum"] = FingerprintThresholds.minimum_chapters
    properties["flag_min_severity"]["enum"] = list(FingerprintThresholds.flag_severities)
    properties["fdr_method"]["enum"] = list(FingerprintThresholds.fdr_methods)
    return {
        "schema_version": "lixity-configuration/1",
        "accepted_keys": sorted(TOOL_KEYS),
        "uninterpreted_keys": sorted(UNINTERPRETED_KEYS),
        "project_only_keys": list(PROJECT_ONLY_KEYS),
        "scope": (
            "Accepted keys describe the project loader, not one validation schema. "
            "The component schemas cover CorpusConfig, FingerprintThresholds, PublicationSettings and character profiles; "
            "component validators also enforce rules such as valid register assignments. "
            "Other keys use their owning component's validation. Defaults are annotations, "
            "not effective project or server-session values. Project-only keys require an "
            "explicit root selection and exclude user or ancestor defaults."
        ),
        "corpus_schema": corpus_schema,
        "publication_schema": publication_configuration_schema(),
        "site_publications_schema": site_publications_schema(),
        "dossier_collections_schema": dossier_collections_schema(),
        "dossier_drafts_schema": DossierDraftSettings.model_json_schema(),
        "terms_schema": terms_configuration_schema(),
        "word_bank_schema": word_bank_schema(),
        "characters_schema": character_configuration_schema(),
        "audio_schema": AudioSettings.model_json_schema(by_alias=True),
        "audio_recording_schema": AudioRecordingSettings.model_json_schema(),
        "collaboration_schema": CollaborationSettings.model_json_schema(),
        "threshold_schema": {
            "type": "object", "properties": properties, "additionalProperties": False,
            "$comment": (
                "Numeric thresholds must be finite. Defaults are annotations. "
                "FingerprintThresholds also validates z_mild <= z_strong after applying "
                "defaults; this cross-field rule is not encoded in JSON Schema."
            ),
        },
        "threshold_presets": {name: dict(values) for name, values in THRESHOLD_PRESETS.items()},
        "register_templates": {
            name: {feature: dict(bounds) for feature, bounds in profile.items()}
            for name, profile in REGISTER_PROFILE_TEMPLATES.items()
        },
        "native_settings": {
            "persisted_keys": list(PERSISTED_SETTINGS_KEYS),
            "session_keys": list(ANALYSIS_SETTINGS_KEYS),
            "optional_persistence": {
                "flag": "save_analysis_defaults", "default": False,
                "keys": list(ANALYSIS_SETTINGS_KEYS), "requires_project_token": True,
                "scope": (
                    "When explicitly true, saves only posted language and threshold fields "
                    "to the selected project's lixity.toml in the existing settings transaction. "
                    "Requires an explicit project and its current project_token; absent or "
                    "false preserves session-only analysis settings."
                ),
            },
            "scope": (
                "Editable POST /api/settings fields, not a list of rendered controls. "
                "Persistence requires the selected project; publication and chapter registers "
                "also require its current project token. Language and thresholds remain in the "
                "session unless optional persistence is explicitly requested."
            ),
        },
    }


def apply_config_to_thresholds(config: dict[str, Any]) -> dict[str, Any]:
    """Extract threshold-related keys (for FingerprintThresholds builders)."""
    return {key: config[key] for key in THRESHOLD_KEYS if key in config}


def resolve_thresholds(
    z_mild: float | None = None,
    z_strong: float | None = None,
    fdr_q: float | None = None,
    fdr_method: str | None = None,
    dim_score_threshold: float | None = None,
    flag_min_severity: int | None = None,
    min_chapters: int | None = None,
    *,
    preset: str | None = None,
    use_project_config: bool = True,
    project_config: Mapping[str, Any] | None = None,
) -> FingerprintThresholds:
    """Single threshold builder for CLI, API and embedders.

    Precedence (first wins per key): explicit non-``None`` argument →
    explicit ``preset`` → project/user config (``[tool.lixity]`` /
    ``lixity.toml`` / ``~/.config/lixity.toml``) → ``FingerprintThresholds``
    code default.
    Local imports avoid a module-level cycle with ``style_fingerprint``.
    """
    from .style_fingerprint import THRESHOLD_PRESETS
    from .style_fingerprint import FingerprintThresholds as _FT

    values: dict[str, Any] = asdict(_FT())
    if project_config is not None:
        values.update(apply_config_to_thresholds(dict(project_config)))
    elif use_project_config:
        values.update(apply_config_to_thresholds(load_project_config()))
    if preset is not None:
        if preset not in THRESHOLD_PRESETS:
            raise ValueError(f"Unknown threshold preset: {preset}")
        values.update(THRESHOLD_PRESETS[preset])
    overrides = {
        "z_mild": z_mild,
        "z_strong": z_strong,
        "fdr_q": fdr_q,
        "fdr_method": fdr_method,
        "dim_score_threshold": dim_score_threshold,
        "flag_min_severity": flag_min_severity,
        "min_chapters": min_chapters,
    }
    values.update({k: v for k, v in overrides.items() if v is not None})
    return _FT(**values)
