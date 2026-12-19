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
from .research.repository import Repository, ResearchError
from .site_export import _publish_new_directory
from .submissions import EditionReceipt, SubmissionHistory, read_review_tasks

SCHEMA = 'lixity-project-backup/1'
TASK_SCHEMA = 'lixity-project-backup/6'
PROOF_SCHEMA = 'lixity-project-backup/5'
SUBMISSION_SCHEMA = 'lixity-project-backup/4'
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


def _exclusions(recovery: bool, editions: bool, submissions: bool = False) -> list[str]:
    if editions:
        return [EXCLUSIONS[0], 'Other hidden files, credentials, microphone drafts and live editor history',
                'Application profiles, caches, exports outside the selected chapter recordings and Zotero databases']
    if submissions and not recovery:
        return [EXCLUSIONS[0], 'Other hidden data, credentials, browser drafts, recovery and undo history', EXCLUSIONS[2]]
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


def _copy_proofs(source: Path, destination: Path, manuscript: str) -> dict[str, int]:
    """Verify canonical receipts without accessing a book or cover outside the project."""
    try:
        folder = SubmissionHistory(source, source / manuscript).proof_directory
        if not folder.exists():
            return {"edition_proof_count": 0}
        before = _inventory(folder)
        target = SubmissionHistory(destination, destination / manuscript).proof_directory
        task_count = 0
        for path in folder.iterdir():
            if re.fullmatch(r"tasks-[a-f0-9]{64}\.json", path.name):
                receipt = EditionReceipt.read(folder / path.name.removeprefix("tasks-"))
                _, data = read_review_tasks(path, receipt)
                task_count += 1
            else:
                data = EditionReceipt.read(path).content()
            target.mkdir(mode=0o700, parents=True, exist_ok=True)
            (target / path.name).write_bytes(data)
        if _inventory(folder) != before or (before and _inventory(target) != before):
            raise ResearchError("Edition proofs changed during copying")
        counts = {"edition_proof_count": len(before) - task_count}
        if task_count:
            counts["edition_task_count"] = task_count
        return counts
    except ResearchError:
        raise
    except (OSError, ValueError, RuntimeError) as exc:
        raise ResearchError("Could not verify edition proofs") from exc


def _copy_submissions(source: Path, destination: Path, manuscript: str) -> int:
    """Copy only verified submissions for the selected relative manuscript path."""
    try:
        history = SubmissionHistory(source, source / manuscript)
        folder = history.directory
        if not folder.exists():
            return 0
        before = _inventory(folder)
        target = SubmissionHistory(destination, destination / manuscript).directory
        keys = {path.name for path in folder.iterdir()}
        for key in keys:
            files = history.verify_documents(key)
            if files != {path.name for path in (folder / key).iterdir()}:
                raise ResearchError("Unexpected submission files")
            saved = target / key
            saved.mkdir(mode=0o700, parents=True)
            for name in files:
                shutil.copyfile(folder / key / name, saved / name, follow_symlinks=False)
            # History order depends on the date of the last manual activity.
            modified = (folder / key).stat().st_mtime_ns
            os.utime(saved, ns=(modified, modified))
        if _inventory(folder) != before or (keys and _inventory(target) != before):
            raise ResearchError("Submission files changed during copying")
        return len(keys)
    except ResearchError:
        raise
    except (OSError, ValueError, RuntimeError) as exc:
        raise ResearchError("Could not verify private submissions") from exc


def _select_editions(root: Path, manuscript: str, selected: dict[str, list[str]]) -> None:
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


def _backup_schema(counts: dict[str, int], *, audio: bool, recovery: bool) -> str:
    if "edition_task_count" in counts:
        return TASK_SCHEMA
    if "edition_proof_count" in counts:
        return PROOF_SCHEMA
    if "submission_count" in counts:
        return SUBMISSION_SCHEMA
    return EDITION_SCHEMA if audio else RECOVERY_SCHEMA if recovery else SCHEMA


def _proof_counts(manifest: dict[str, Any]) -> dict[str, int]:
    if manifest["schema_version"] == TASK_SCHEMA:
        return {key: manifest[key] for key in ("edition_proof_count", "edition_task_count")}
    if manifest["schema_version"] == PROOF_SCHEMA:
        return {"edition_proof_count": manifest["edition_proof_count"]}
    return {}


def _restore_options(manifest: dict[str, Any]) -> tuple[bool, bool, bool, bool]:
    schema = manifest['schema_version']
    proofs = schema in (PROOF_SCHEMA, TASK_SCHEMA)
    if schema == TASK_SCHEMA and (type(manifest.get("edition_task_count")) is not int or manifest["edition_task_count"] < 1):
        raise ResearchError("Invalid edition task count")
    submissions = schema == SUBMISSION_SCHEMA or (proofs and "submission_count" in manifest)
    if proofs and type(manifest.get("edition_proof_count")) is not int:
        raise ResearchError("Invalid edition proof count")
    if submissions and type(manifest.get("submission_count")) is not int:
        raise ResearchError("Invalid submission backup manifest")
    if (proofs or submissions) and type(manifest.get("audio_editions")) is not bool:
        raise ResearchError("Invalid audio edition flag")
    audio = schema == EDITION_SCHEMA or ((proofs or submissions) and manifest["audio_editions"])
    recover = schema == RECOVERY_SCHEMA or ((audio or submissions or proofs) and "recovery" in manifest)
    return proofs, submissions, audio, recover


def _selected_inventory(
    root: Path, names: list[str], manuscript: str, expected_source_sha256: str | None,
) -> dict[str, dict[str, Any]]:
    before = {n: _digest(root / n) for n in names}
    if expected_source_sha256 is not None and before[manuscript]["sha256"] != expected_source_sha256:
        raise ResearchError("Manuscript changed before backup")
    if sum(item["bytes"] for item in before.values()) > MAX_BYTES:
        raise ResearchError("Project backup exceeds size limit")
    return before


def _select_passage_reviews(root: Path, selected: dict[str, list[str]]) -> None:
    from .quotation_review import decision_path, read_decisions
    from .trace_reviews import read_reviews, review_path

    for source_name in [*selected["manuscript"], *selected["attachments"]]:
        traces = review_path(source_name)
        if _plain_path(root / traces).is_file() and traces not in selected["attachments"]:
            read_reviews(Repository(root), source_name)
            selected["attachments"].append(traces)
        review = decision_path(source_name)
        if _plain_path(root / review).is_file() and review not in selected["attachments"]:
            read_decisions(Repository(root), source_name)
            selected["attachments"].append(review)


def backup(project: str | Path, output: str | Path, *, manuscript: str,
           settings: list[str] | None = None,
           attachments: list[str] | None = None, include_recovery: bool = False,
           include_audio_editions: bool = False, include_manuscript_editions: bool = False,
           include_submissions: bool = False, include_edition_proofs: bool = False,
           expected_source_sha256: str | None = None) -> dict[str, Any]:
    """Capture selected files and research; require writers to be stopped by caller."""
    root = _plain_path(Path(project))
    target = _destination(output)
    if not root.is_dir() or target == root or root in target.parents:
        raise ResearchError('Backup output must be outside the existing project')
    selected = {'manuscript': [_selection(manuscript)],
                'settings': [_selection(n) for n in settings or []],
                'attachments': [_selection(n) for n in attachments or []]}
    if include_manuscript_editions:
        _select_editions(root, manuscript, selected)
    _select_passage_reviews(root, selected)
    if any(n not in set(PROJECT_CONFIG_FILENAMES) for n in selected['settings']):
        raise ResearchError('Settings must be root-local lixity.toml or pyproject.toml')
    names = [n for group in selected.values() for n in group]
    if len(set(names)) != len(names) or len(names) >= MAX_FILES:
        raise ResearchError('Duplicate selections or file limit exceeded')
    exclusions = _exclusions(include_recovery, include_audio_editions, include_submissions or include_edition_proofs)
    before = _selected_inventory(root, names, manuscript, expected_source_sha256)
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
        counts = {}
        if include_edition_proofs:
            counts.update(_copy_proofs(root, stage / "files", manuscript))
        if include_submissions:
            counts["submission_count"] = _copy_submissions(root, stage / "files", manuscript)
        recovery = _capture_recovery(root, manuscript, stage) if include_recovery else []
        if {n: _digest(root / n) for n in names} != before:
            raise ResearchError('Selected files changed during backup')
        files = _inventory(stage, reserved_entries=1)
        schema = _backup_schema(counts, audio=include_audio_editions, recovery=include_recovery)
        manifest: dict[str, Any] = {'schema_version': schema, 'selected': selected,
                    'research': research_info, 'exclusions': exclusions,
                    'files': files}
        if counts:
            manifest.update(counts)
            manifest["audio_editions"] = include_audio_editions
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
    result.update(counts)
    if include_audio_editions:
        result['audio_editions_included'] = True
    if include_recovery:
        result['recovery_count'] = len(recovery)
    return result


def _restore_selection(selected: Any) -> tuple[str, list[str]]:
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
    return selected["manuscript"][0], names


def _private_inventory(
    actual: dict[str, dict[str, Any]], manuscript: str, *, proofs: bool, submissions: bool,
) -> set[str]:
    document = SubmissionHistory.document_id(manuscript)
    paths: set[str] = set()
    for area, enabled in (("submissions", submissions), ("edition-proofs", proofs)):
        if enabled:
            prefix = f"files/.lixity/{area}/{document}/"
            paths.update(name for name in actual if name.startswith(prefix))
    return paths


def _verified_manifest(source: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]]:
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
    if (marker_digest is None or not isinstance(manifest, dict) or manifest.get('schema_version') not in (SCHEMA, RECOVERY_SCHEMA, EDITION_SCHEMA, SUBMISSION_SCHEMA, PROOF_SCHEMA, TASK_SCHEMA)
            or manifest.get('files') != actual):
        raise ResearchError('Project backup checksum or inventory mismatch')
    return manifest, actual, marker_digest


def _check_bundle_inventory(
    actual: dict[str, dict[str, Any]], manuscript: str, names: list[str], recovery: dict[str, dict[str, Any]],
    *, has_research: bool, proofs: bool, submissions: bool, audio: bool,
) -> None:
    expected = {'files/' + n for n in names} | recovery.keys()
    if has_research:
        expected.add('research.tar.gz')
    expected.update(_private_inventory(actual, manuscript, proofs=proofs, submissions=submissions))
    if audio:
        expected.add('audio-editions/catalog.json')
        expected.update(n for n in actual if re.fullmatch(r'audio-editions/[a-f0-9]{64}\.wav', n))
    if set(actual) != expected:
        raise ResearchError('Unexpected project backup file inventory')


def _restore_selected_files(
    source: Path, stage: Path, names: list[str], actual: dict[str, dict[str, Any]], *, has_research: bool,
) -> None:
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


def restore(bundle: str | Path, output: str | Path) -> dict[str, Any]:
    """Preserve the CLI receipt while the UI also uses the verified manuscript selection."""
    return restore_with_manuscript(bundle, output)[0]


def restore_with_manuscript(bundle: str | Path, output: str | Path) -> tuple[dict[str, Any], str]:
    """Verify the complete bundle before publishing a newly restored project."""
    source = _plain_path(Path(bundle))
    target = _destination(output)
    if source in target.parents:
        raise ResearchError('Restore output must be outside the backup bundle')
    manifest, actual, marker_digest = _verified_manifest(source)
    schema = manifest['schema_version']
    proofs, submissions, audio, recover = _restore_options(manifest)
    recovery = _recovery_inventory(manifest.get('recovery')) if recover else {}
    manuscript, names = _restore_selection(manifest.get("selected"))
    has_research = manifest.get('research') is not None
    _check_bundle_inventory(actual, manuscript, names, recovery, has_research=has_research,
                            proofs=proofs, submissions=submissions, audio=audio)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.lixity-restore-', dir=target.parent) as directory:
        stage = Path(directory) / 'project'
        _restore_selected_files(source, stage, names, actual, has_research=has_research)
        proof_counts = _copy_proofs(source / "files", stage, manuscript) if proofs else {}
        if proof_counts != _proof_counts(manifest):
            raise ResearchError("Edition proof or task count mismatch")
        if submissions and _copy_submissions(source / "files", stage, manuscript) != manifest["submission_count"]:
            raise ResearchError("Submission count mismatch")
        if audio:
            from .audio_editions import restore_editions

            try:
                restore_editions(stage, manuscript, source / "audio-editions")
            except (ValueError, TypeError, KeyError, sqlite3.Error) as exc:
                raise ResearchError("Invalid listening edition backup") from exc
        if recovery:
            _restore_recovery(source, stage, target, manuscript, recovery, actual)
        if _inventory(source) != {**actual, 'BACKUP.json': marker_digest}:
            raise ResearchError('Project bundle changed during restoration')
        if has_research and not api.audit(stage)['ok']:
            raise ResearchError('Restored research integrity audit failed')
        _destination(target)
        _publish_new_directory(stage, target)
    result: dict[str, Any] = {'schema_version': schema, 'ok': True, 'output': str(target),
              'research_included': has_research, 'exclusions': _exclusions(recover, audio, submissions or proofs)}
    result.update(proof_counts)
    if submissions:
        result["submission_count"] = manifest["submission_count"]
    if recover:
        result['recovery_count'] = len(recovery)
    if audio:
        result['audio_editions_included'] = True
    return result, manuscript
