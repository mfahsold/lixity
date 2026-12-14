"""Explicit project bundles reusing the authoritative research archive transport."""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path, PurePosixPath
from typing import Any

from .config import PROJECT_CONFIG_FILENAMES
from .io import FileUtils
from .manuscript_editing import (
    MAX_TEXT_BYTES,
    RECOVERY_BACKUP_VERSION_LIMIT,
    RECOVERY_DRAFT_LIMIT,
    RECOVERY_ID,
    ManuscriptStore,
)
from .research import api
from .research.repository import ResearchError
from .site_export import _publish_new_directory

SCHEMA = 'lixity-project-backup/1'
EDITION_SCHEMA = 'lixity-project-backup/3'
RECOVERY_SCHEMA = 'lixity-project-backup/2'
MAX_BYTES = 10 * 1024 * 1024 * 1024
MAX_FILES = 10000
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
EXCLUSIONS = [
    'Unselected files and external linked attachments',
    'Hidden directories, credentials, browser drafts, recovery and undo history',
    'Application profiles, caches, generated exports and Zotero databases',
]

RECOVERY_EXCLUSIONS = [
    EXCLUSIONS[0],
    'Other hidden data, credentials, browser drafts, live undo history, measurements and save receipts',
    EXCLUSIONS[2],
]


def _exclusions(recovery: bool, editions: bool) -> list[str]:
    if editions:
        return [EXCLUSIONS[0], 'Other hidden files, credentials, microphone drafts and live editor history',
                'Application profiles, caches, exports outside the selected chapter recordings and Zotero databases']
    return RECOVERY_EXCLUSIONS if recovery else EXCLUSIONS


def _plain_path(path: Path) -> Path:
    path = path.expanduser().absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ResearchError('Symlink paths are not supported')
    return path.resolve()


def _destination(path: str | Path) -> Path:
    target = _plain_path(Path(path))
    if target.exists():
        raise ResearchError('Destination must not exist')
    return target


def _selection(name: str) -> str:
    path = PurePosixPath(name)
    if (not name or not path.parts or path.is_absolute() or str(path) != name or '\\' in name
            or ':' in name or any(p.startswith('.') for p in path.parts)
            or path.parts[0].lower() in {'research', 'exports', 'node_modules'}):
        raise ResearchError('Select a visible project-relative file outside managed directories')
    return name


def _digest(path: Path) -> dict[str, Any]:
    _plain_path(path)
    if not path.is_file():
        raise ResearchError('Backup input must be a regular file')
    size = 0
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(65536):
            size += len(chunk)
            if size > MAX_BYTES:
                raise ResearchError('Project backup exceeds size limit')
            digest.update(chunk)
    return {'sha256': digest.hexdigest(), 'bytes': size}


def _inventory(root: Path, *, reserved_entries: int = 0) -> dict[str, dict[str, Any]]:
    _plain_path(root)
    if not root.is_dir():
        raise ResearchError('Bundle must be a directory')
    result: dict[str, dict[str, Any]] = {}
    total = 0
    entries = reserved_entries
    for path in root.rglob('*'):
        entries += 1
        if entries > MAX_FILES * 2:
            raise ResearchError('Project backup exceeds entry limit')
        _plain_path(path)
        if path.is_dir():
            continue
        record = _digest(path)
        total += record['bytes']
        if total > MAX_BYTES or len(result) >= MAX_FILES:
            raise ResearchError('Project backup exceeds size or file limit')
        result[path.relative_to(root).as_posix()] = record
    return result


def _recovery_inventory(records: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(records, list) or len(records) > RECOVERY_DRAFT_LIMIT + RECOVERY_BACKUP_VERSION_LIMIT:
        raise ResearchError('Invalid backup recovery inventory')
    files: dict[str, dict[str, Any]] = {}
    drafts = 0
    for row in records:
        if not isinstance(row, dict) or set(row) != {'id', 'kind', 'created'}:
            raise ResearchError('Invalid backup recovery entry')
        identifier = row['id']
        kind = row['kind']
        if not isinstance(identifier, str) or not RECOVERY_ID.fullmatch(identifier) or kind not in ('draft', 'version'):
            raise ResearchError('Invalid backup recovery entry')
        name = f'recovery/{identifier}.bin'
        if name in files:
            raise ResearchError('Duplicate backup recovery entry')
        files[name] = row
        drafts += kind == 'draft'
    if drafts > RECOVERY_DRAFT_LIMIT or len(files) - drafts > RECOVERY_BACKUP_VERSION_LIMIT:
        raise ResearchError('Backup recovery inventory exceeds the editor retention limits')
    return files


def _capture_recovery(root: Path, manuscript: str, stage: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        store = ManuscriptStore(root, root / manuscript)
        with closing(store.recovery_copies()) as copies:
            for identifier, kind, created, content in copies:
                path = stage / 'recovery' / f'{identifier}.bin'
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(content)
                records.append({'id': identifier, 'kind': kind, 'created': created})
        _recovery_inventory(records)
    except ResearchError:
        raise
    except (sqlite3.Error, ValueError) as exc:
        raise ResearchError('Could not capture valid manuscript recovery copies') from exc
    return records


def _restore_recovery(source: Path, stage: Path, target: Path, manuscript: str,
                      entries: dict[str, dict[str, Any]], inventory: dict[str, dict[str, Any]]) -> None:
    def copies() -> Iterator[tuple[str, str, float, bytes]]:
        for name, row in entries.items():
            path = source / name
            _plain_path(path)
            content, _ = FileUtils.read_bounded_regular_bytes(path, maximum=MAX_TEXT_BYTES, verify_stable=True)
            if {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()} != inventory[name]:
                raise ResearchError('Recovery copy checksum mismatch')
            yield row['id'], row['kind'], row['created'], content

    try:
        ManuscriptStore(stage, stage / manuscript).restore_recovery_copies(copies(), destination=target)
    except ResearchError:
        raise
    except (sqlite3.Error, ValueError) as exc:
        raise ResearchError('Could not restore valid manuscript recovery copies') from exc


def backup(project: str | Path, output: str | Path, *, manuscript: str,
           settings: list[str] | None = None,
           attachments: list[str] | None = None, include_recovery: bool = False,
           include_audio_editions: bool = False, include_manuscript_editions: bool = False) -> dict[str, Any]:
    """Capture selected files and research; require writers to be stopped by caller."""
    root = _plain_path(Path(project))
    target = _destination(output)
    if not root.is_dir() or target == root or root in target.parents:
        raise ResearchError('Backup output must be outside the existing project')
    selected = {'manuscript': [_selection(manuscript)],
                'settings': [_selection(n) for n in settings or []],
                'attachments': [_selection(n) for n in attachments or []]}
    if include_manuscript_editions:
        from .config import read_explicit_project_config
        from .manuscript_editions import edition_file, parse_editions

        try:
            editions = parse_editions(read_explicit_project_config(root).get("manuscript_editions", {}))
            if not editions:
                raise ValueError("No manuscript editions registered")
            edition_files = [edition_file(root, entry).relative_to(root).as_posix() for entry in editions.values()]
        except ValueError as exc:
            raise ResearchError(str(exc)) from exc
        for config in reversed(PROJECT_CONFIG_FILENAMES):
            if (root / config).is_file() and config not in selected["settings"]:
                selected["settings"].append(config)
        reviews = _plain_path(root / "edition-reviews")
        if reviews.exists():
            edition_files.extend(path.relative_to(root).as_posix() for path in sorted(reviews.iterdir())
                         if re.fullmatch(r"[a-f0-9]{64}\.json", path.name))
        for name in edition_files:
            if name != manuscript and name not in selected["attachments"]:
                selected["attachments"].append(_selection(name))
    if any(n not in set(PROJECT_CONFIG_FILENAMES) for n in selected['settings']):
        raise ResearchError('Settings must be root-local lixity.toml or pyproject.toml')
    names = [n for group in selected.values() for n in group]
    if len(set(names)) != len(names) or len(names) >= MAX_FILES:
        raise ResearchError('Duplicate selections or file limit exceeded')
    schema = EDITION_SCHEMA if include_audio_editions else RECOVERY_SCHEMA if include_recovery else SCHEMA
    exclusions = _exclusions(include_recovery, include_audio_editions)
    before = {n: _digest(root / n) for n in names}
    if sum(item['bytes'] for item in before.values()) > MAX_BYTES:
        raise ResearchError('Project backup exceeds size limit')
    research = root / 'research'
    _plain_path(research)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.lixity-backup-', dir=target.parent) as directory:
        stage = Path(directory) / 'bundle'
        stage.mkdir(mode=0o700)
        for name in names:
            dest = stage / 'files' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, dest)
            if _digest(dest) != before[name] or _digest(root / name) != before[name]:
                raise ResearchError('Selected file changed during backup')
        research_info = None
        if research.exists():
            research_info = api.export_archive(root, stage / 'research.tar.gz', include_project_config=False)
            api.restore_archive(stage / 'research.tar.gz', Path(directory) / 'verified')
            research_info.pop('output_path', None)
        if include_audio_editions:
            from .audio_editions import backup_editions

            try:
                backup_editions(root, manuscript, stage / "audio-editions")
            except (ValueError, sqlite3.Error) as exc:
                raise ResearchError("Could not back up the listening edition catalog") from exc
        recovery = _capture_recovery(root, manuscript, stage) if include_recovery else []
        if {n: _digest(root / n) for n in names} != before:
            raise ResearchError('Selected files changed during backup')
        files = _inventory(stage, reserved_entries=1)
        manifest: dict[str, Any] = {'schema_version': schema, 'selected': selected,
                    'research': research_info, 'exclusions': exclusions,
                    'files': files}
        if include_recovery:
            manifest['recovery'] = recovery
        content = json.dumps(manifest, indent=2).encode('utf-8')
        if len(content) > MAX_MANIFEST_BYTES:
            raise ResearchError('Project backup manifest exceeds limit')
        if len(files) >= MAX_FILES or sum(item['bytes'] for item in files.values()) + len(content) > MAX_BYTES:
            raise ResearchError('Project backup exceeds size or file limit')
        (stage / 'BACKUP.json').write_bytes(content)
        _destination(target)
        _publish_new_directory(stage, target)
    result: dict[str, Any] = {'schema_version': schema, 'ok': True, 'output': str(target),
              'selected': selected, 'research_included': research_info is not None,
              'exclusions': exclusions}
    if include_audio_editions:
        result['audio_editions_included'] = True
    if include_recovery:
        result['recovery_count'] = len(recovery)
    return result


def restore(bundle: str | Path, output: str | Path) -> dict[str, Any]:
    """Verify the complete bundle before publishing a newly restored project."""
    source = _plain_path(Path(bundle))
    target = _destination(output)
    if source in target.parents:
        raise ResearchError('Restore output must be outside the backup bundle')
    marker = source / 'BACKUP.json'
    _plain_path(marker)
    if not marker.is_file() or marker.stat().st_size > MAX_MANIFEST_BYTES:
        raise ResearchError('Missing or oversized project backup manifest')
    try:
        manifest = json.loads(marker.read_text(encoding='utf-8'))
    except (ValueError, UnicodeError) as exc:
        raise ResearchError('Invalid project backup manifest') from exc
    actual = _inventory(source)
    marker_digest = actual.pop('BACKUP.json', None)
    if (not isinstance(manifest, dict) or manifest.get('schema_version') not in (SCHEMA, RECOVERY_SCHEMA, EDITION_SCHEMA)
            or manifest.get('files') != actual):
        raise ResearchError('Project backup checksum or inventory mismatch')
    schema = manifest['schema_version']
    recovery = _recovery_inventory(manifest.get('recovery')) if schema == RECOVERY_SCHEMA or (schema == EDITION_SCHEMA and 'recovery' in manifest) else {}
    selected = manifest.get('selected')
    if not isinstance(selected, dict) or set(selected) != {'manuscript', 'settings', 'attachments'}:
        raise ResearchError('Invalid project backup selection')
    names: list[str] = []
    for group in selected.values():
        if not isinstance(group, list) or any(not isinstance(n, str) for n in group):
            raise ResearchError('Invalid project backup selection')
        names.extend(_selection(n) for n in group)
    if (len(selected['manuscript']) != 1 or len(set(names)) != len(names)
            or any(n not in {'lixity.toml', 'pyproject.toml'} for n in selected['settings'])):
        raise ResearchError('Invalid manuscript or settings selection')
    has_research = manifest.get('research') is not None
    expected = {'files/' + n for n in names} | recovery.keys()
    if has_research:
        expected.add('research.tar.gz')
    if schema == EDITION_SCHEMA:
        expected.add('audio-editions/catalog.json')
        expected.update(n for n in actual if re.fullmatch(r'audio-editions/[a-f0-9]{64}\.wav', n))
    if set(actual) != expected:
        raise ResearchError('Unexpected project backup file inventory')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.lixity-restore-', dir=target.parent) as directory:
        stage = Path(directory) / 'project'
        if has_research:
            api.restore_archive(source / 'research.tar.gz', stage)
            if (stage / 'lixity.toml').exists():
                raise ResearchError('Project bundle research archive must not include root settings')
        else:
            stage.mkdir()
        if os.name != 'nt':
            stage.chmod(0o700)
        for name in names:
            dest = stage / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / 'files' / name, dest)
            if _digest(dest) != actual['files/' + name]:
                raise ResearchError('Project restore checksum mismatch')
        if schema == EDITION_SCHEMA:
            from .audio_editions import restore_editions

            try:
                restore_editions(stage, selected["manuscript"][0], source / "audio-editions")
            except (ValueError, TypeError, KeyError, sqlite3.Error) as exc:
                raise ResearchError("Invalid listening edition backup") from exc
        if recovery:
            _restore_recovery(source, stage, target, selected['manuscript'][0], recovery, actual)
        if _inventory(source) != {**actual, 'BACKUP.json': marker_digest}:
            raise ResearchError('Project bundle changed during restoration')
        if has_research and not api.audit(stage)['ok']:
            raise ResearchError('Restored research integrity audit failed')
        _destination(target)
        _publish_new_directory(stage, target)
    result: dict[str, Any] = {'schema_version': schema, 'ok': True, 'output': str(target),
              'research_included': has_research, 'exclusions': EXCLUSIONS}
    if schema == RECOVERY_SCHEMA or (schema == EDITION_SCHEMA and "recovery" in manifest):
        result['recovery_count'] = len(recovery)
        result['exclusions'] = RECOVERY_EXCLUSIONS
    if schema == EDITION_SCHEMA:
        result['audio_editions_included'] = True
        result['exclusions'] = _exclusions('recovery' in manifest, True)
    return result
