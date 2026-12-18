"""Named manuscript files in one explicitly selected author project."""

from pathlib import Path
from typing import Any

from .config import (
    PROJECT_CONFIG_FILENAMES,
    SIGNAL_KEYWORDS_ROOT_LANGUAGE,
    load_project_config,
    validate_draft_notice,
    validate_project_title,
)
from .models import CUE_REGEX_FIELDS
from .status import LANGUAGE_CODES

_REQUIRED_FIELDS = {"title", "language", "path"}
_OPTIONAL_FIELDS = {"draft_notice", "appendix_marker"}


def parse_editions(raw: Any) -> dict[str, dict[str, str]]:
    if not isinstance(raw, dict):
        raise ValueError("Manuscript editions must be a table")
    if len(raw) > 256:
        raise ValueError("A project supports up to 256 named manuscript editions")
    paths = set()
    for key, entry in raw.items():
        if (not isinstance(key, str) or not key.strip() or len(key) > 128 or not isinstance(entry, dict)
                or set(entry) - _OPTIONAL_FIELDS != _REQUIRED_FIELDS):
            raise ValueError("Each manuscript edition needs an identifier, title, language and path")
        title, path = entry["title"], entry["path"]
        if not isinstance(title, str) or not title.strip() or entry["language"] not in LANGUAGE_CODES:
            raise ValueError("Choose an edition title and a supported text language")
        validate_project_title(title)
        if "draft_notice" in entry:
            validate_draft_notice(entry["draft_notice"])
        if "appendix_marker" in entry and not isinstance(entry["appendix_marker"], str):
            raise ValueError("Edition appendix_marker must be a string")
        if not isinstance(path, str) or not path or "\\" in path or ":" in path or "\x00" in path:
            raise ValueError("Use a project-relative manuscript path")
        file = Path(path)
        if (file.is_absolute() or path != file.as_posix() or ".." in file.parts
                or any(part.startswith(".") for part in file.parts)
                or not file.parts or file.parts[0].lower() in {"research", "exports", "edition-reviews", "node_modules"} or file.suffix.lower() not in {".md", ".markdown", ".txt"}):
            raise ValueError("Use a manuscript file inside the author project")
        if path in paths:
            raise ValueError("This manuscript already belongs to an edition")
        paths.add(path)
    return raw


def edition_file(root: Path, entry: dict[str, str]) -> Path:
    path = root / entry["path"]
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"Edition file missing or redirected: {entry['path']}")
    return path


def _selected_edition_item(
    root: Path, source: str | Path | None, settings: dict[str, Any],
) -> tuple[str, dict[str, str]] | None:
    if source is None:
        return None
    return next(((key, entry) for key, entry in parse_editions(settings.get("manuscript_editions", {})).items()
                 if root / entry["path"] == Path(source)), None)


def selected_edition(root: Path, source: str | Path | None, settings: dict[str, Any]) -> dict[str, str] | None:
    edition = _selected_edition_item(root, source, settings)
    return edition[1] if edition is not None else None


def apply_edition_settings(settings: dict[str, Any], edition: dict[str, str]) -> dict[str, Any]:
    """Overlay edition fields and preserve the language of root signal rules."""
    effective = {**settings, **{key: value for key, value in edition.items() if key != "path"}}
    if effective.get("language", "en") != settings.get("language", "en"):
        for field in (*CUE_REGEX_FIELDS, "first_person_starters"):
            effective.pop(field, None)
    if "signal_keywords" in settings:
        effective.setdefault(SIGNAL_KEYWORDS_ROOT_LANGUAGE, settings.get("language", "en"))
    return effective


def resolve_edition_settings(
    source: str | Path, settings: dict[str, Any], *, root: str | Path | None = None,
) -> tuple[dict[str, Any], tuple[str, dict[str, str]] | None]:
    """Apply the exact registered edition and return its identity with the settings."""
    file = Path(source).resolve()
    for folder in ((Path(root).resolve(),) if root else file.parents):
        if not any((folder / name).is_file() for name in PROJECT_CONFIG_FILENAMES):
            continue
        if folder == file.parent or root is not None:
            project = settings
        else:
            project = load_project_config(folder)
        selection = _selected_edition_item(folder, file, project)
        if selection:
            _, edition = selection
            return apply_edition_settings({**settings, **project}, edition), selection
        if project or (folder / "lixity.toml").exists():
            break
    return settings, None


def edition_settings(source: str | Path, settings: dict[str, Any], *, root: str | Path | None = None) -> dict[str, Any]:
    return resolve_edition_settings(source, settings, root=root)[0]
