"""Project-local listening editions and immutable chapter takes."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import stat
import uuid
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, BinaryIO

from .io import FileUtils
from .research.repository import Repository
from .speech_artifacts import MAX_CHAPTER_AUDIO_BYTES, ChapterAudioArtifact
from .speech_references import read_reference_input


class EditionChanged(ValueError):
    """The chapter selection was updated by another caller."""


def chapter_slots(chapters: list[tuple[int, str, str]]) -> list[dict[str, Any]]:
    counts = Counter(title for _, title, _ in chapters)
    slots: list[dict[str, Any]] = []
    for number, title, body in chapters:
        fingerprint = hashlib.sha256(body.encode()).hexdigest()
        # A duplicate heading requires an exact text match. Indistinguishable
        # duplicates are kept separate and cannot follow an edit automatically.
        key = title if counts[title] == 1 else f'{title}\0{fingerprint}'
        slots.append({'chapter': number, 'title': title, 'fingerprint': fingerprint,
                      'slot': hashlib.sha256(key.encode()).hexdigest()})
    duplicates = Counter(row['slot'] for row in slots)
    for row in slots:
        if duplicates[row['slot']] > 1:
            row['slot'] += '-' + str(row['chapter'])
    return slots


def _folder(repo: Repository) -> Path:
    return repo.safe(repo.root / '.lixity/audio/editions')


@contextmanager
def _catalog(repo: Repository, *, create: bool = False, readonly: bool = False) -> Iterator[sqlite3.Connection]:
    folder = _folder(repo)
    if create:
        folder.mkdir(parents=True, exist_ok=True)
    path = repo.safe(folder / 'catalog.sqlite3')
    for suffix in ('-journal', '-wal', '-shm'):
        repo.safe(Path(str(path) + suffix))
    if not create and not path.is_file():
        raise ValueError('Listening edition catalog is unavailable')
    mode = "ro" if readonly else "rwc" if create else "rw"
    with closing(sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version == 0 and create:
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE edition(id TEXT PRIMARY KEY, source TEXT NOT NULL, name TEXT NOT NULL,
                    language TEXT NOT NULL, profile TEXT, UNIQUE(source,name));
                CREATE TABLE take(id TEXT PRIMARY KEY, source TEXT NOT NULL, slot TEXT NOT NULL,
                    fingerprint TEXT NOT NULL, digest TEXT NOT NULL, duration REAL NOT NULL,
                    origin TEXT NOT NULL, UNIQUE(source,slot,fingerprint,digest,origin));
                CREATE TABLE choice(edition TEXT REFERENCES edition(id), slot TEXT, take TEXT REFERENCES take(id),
                    revision INTEGER NOT NULL DEFAULT 1, PRIMARY KEY(edition,slot));
                PRAGMA user_version=1;
                COMMIT;
            """)
        elif version != 1:
            raise ValueError('Unsupported listening edition catalog')
        yield db


def _record(repo: Repository, db: sqlite3.Connection, source: str, slot: dict[str, Any],
            entry: ChapterAudioArtifact, audio: bytes, *, origin: str | None = None) -> str:
    path = repo.safe(_folder(repo) / (entry.audio_sha256 + '.wav'))
    FileUtils.atomic_write_bytes_if_changed(str(path), audio)
    return _take_id(db, source, slot['slot'], slot['fingerprint'], entry.audio_sha256,
                    origin or entry.origin, entry.duration_seconds)


def _take_id(db: sqlite3.Connection, source: str, slot: str, fingerprint: str, digest: str,
             origin: str, duration: float) -> str:
    values = (source, slot, fingerprint, digest, origin)
    db.execute('INSERT OR IGNORE INTO take(id,source,slot,fingerprint,digest,origin,duration) VALUES(?,?,?,?,?,?,?)',
               (uuid.uuid4().hex, *values, duration))
    return str(db.execute('SELECT id FROM take WHERE source=? AND slot=? AND fingerprint=? AND digest=? AND origin=?',
                          values).fetchone()[0])


def manuscript_slots(text: str, language: str, settings: dict[str, Any]) -> list[dict[str, Any]]:
    from .markdown_parser import split_chapters
    from .pipeline import resolve_document_config

    config, _ = resolve_document_config(text, language, project_config=settings)
    return chapter_slots(split_chapters(text, config) or [(1, '', text)])


def remember_take(repo: Repository, manuscript: Path, entry: ChapterAudioArtifact, audio: bytes,
                  fill_edition: str | None = None) -> None:
    """Capture a completed recording for enrolled sources under the caller's writer lock."""
    if not repo.safe(_folder(repo) / 'catalog.sqlite3').exists():
        return
    from .config import read_explicit_project_config
    from .manuscript_editions import apply_edition_settings, selected_edition

    manuscript = manuscript.resolve()
    source = manuscript.relative_to(repo.root).as_posix()
    with _catalog(repo) as db:
        if db.execute('SELECT 1 FROM edition WHERE source=?', (source,)).fetchone():
            text, digest = FileUtils.read_source_snapshot(str(manuscript))
            if digest != entry.source_sha256:
                raise ValueError('Manuscript changed before take retention')
            settings = read_explicit_project_config(repo.root)
            if edition := selected_edition(repo.root, manuscript, settings):
                settings = apply_edition_settings(settings, edition)
            slots = manuscript_slots(text, settings.get('language', 'en'), settings)
            slot = next((row for row in slots if row['chapter'] == entry.chapter), None)
            if slot is None:
                raise ValueError('Unknown chapter for this manuscript')
            take = _record(repo, db, source, slot, entry, audio)
            if fill_edition:
                if not db.execute('SELECT 1 FROM edition WHERE id=? AND source=?', (fill_edition, source)).fetchone():
                    raise ValueError('Unknown listening edition')
                db.execute('INSERT OR IGNORE INTO choice(edition,slot,take) VALUES(?,?,?)', (fill_edition, slot['slot'], take))


def create_edition(root: Path, source: str, name: str, language: str, *, digest: str,
                   slots: list[dict[str, Any]], duplicate: str | None = None, profile: str | None = None,
                   import_current: bool = True, validate_context: Callable[[], None] | None = None) -> str:
    from .speech_artifacts import chapter_metadata, read_project_audio

    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120:
        raise ValueError('Choose an edition name of 1–120 characters')
    if not isinstance(language, str) or not 1 <= len(language.strip()) <= 48:
        raise ValueError('Choose the language of this reading')
    repo = Repository(root)
    edition = uuid.uuid4().hex
    with repo.locked(), _catalog(repo, create=True) as db:
        if db.execute('SELECT 1 FROM edition WHERE source=? AND name=?', (source, name.strip())).fetchone():
            raise ValueError('An edition with this name already exists')
        db.execute('INSERT INTO edition VALUES(?,?,?,?,?)', (edition, source, name.strip(), language.strip(), profile))
        if duplicate:
            if not db.execute('SELECT 1 FROM edition WHERE id=? AND source=?', (duplicate, source)).fetchone():
                raise ValueError('Choose an edition belonging to this manuscript')
            db.execute('INSERT INTO choice(edition,slot,take) SELECT ?,slot,take FROM choice WHERE edition=?', (edition, duplicate))
        elif import_current:
            by_number = {row['chapter']: row for row in slots}
            for entry in chapter_metadata(root, source_sha256=digest, max_chapter=max(by_number, default=0)):
                audio = read_project_audio(root, entry)
                slot = by_number[entry.chapter]
                take = _record(repo, db, source, slot, entry, audio)
                db.execute('INSERT INTO choice(edition,slot,take) VALUES(?,?,?)', (edition, slot['slot'], take))
        if validate_context:
            validate_context()
    return edition


def inventory(root: Path, source: str) -> dict[str, Any]:
    repo = Repository(root)
    result: dict[str, Any] = {'editions': [], 'takes': [], 'choices': []}
    if not repo.safe(_folder(repo) / 'catalog.sqlite3').exists():
        return result
    with _catalog(repo, readonly=True) as db:
        db.execute('BEGIN')
        for key, query in (
            ('editions', 'SELECT id,name,language,profile FROM edition WHERE source=? ORDER BY rowid'),
            ('takes', 'SELECT id,slot,fingerprint,origin,duration FROM take WHERE source=? ORDER BY rowid'),
            ('choices', 'SELECT edition,slot,take,revision FROM choice JOIN edition ON edition.id=choice.edition WHERE source=?'),
        ):
            result[key] = [dict(row) for row in db.execute(query, (source,))]
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mix_recipe'").fetchone():
            takes = {row["id"]: row for row in result["takes"]}
            for row in db.execute("SELECT mix_recipe.take,recipe FROM mix_recipe JOIN take ON take.id=mix_recipe.take "
                                  "WHERE take.source=? ORDER BY mix_recipe.rowid", (source,)):
                takes[row["take"]].setdefault("recipes", []).append(json.loads(row["recipe"]))
    return result


def _store_recipe(db: sqlite3.Connection, take: str, recipe: dict[str, Any]) -> None:
    db.execute("CREATE TABLE IF NOT EXISTS mix_recipe(take TEXT REFERENCES take(id), "
               "recipe TEXT NOT NULL, PRIMARY KEY(take,recipe))")
    db.execute("INSERT OR IGNORE INTO mix_recipe VALUES(?,?)",
               (take, json.dumps(recipe, sort_keys=True, allow_nan=False)))


def store_mix(root: Path, source: str, slot: dict[str, Any], inputs: list[dict[str, Any]],
              start: object, end: object, validate_context: Callable[[], None]) -> str:
    from .soundcraft_mix import render_mix
    from .speech_artifacts import _measure

    ids = [row["take"] for row in inputs]
    if len(ids) not in (1, 2) or not all(isinstance(item, str) for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("Select one or two distinct chapter takes")
    repo = Repository(root)
    with _catalog(repo, readonly=True) as db:
        rows = [db.execute("SELECT slot,fingerprint FROM take WHERE id=? AND source=?", (item, source)).fetchone()
                for item in ids]
    if any(row is None or row["slot"] != slot["slot"] or row["fingerprint"] != slot["fingerprint"] for row in rows):
        raise ValueError("Choose takes for the current chapter revision")
    audio, recipe = render_mix(root, source, inputs, start, end)
    entry = _measure(audio, slot["fingerprint"], slot["chapter"], "imported")
    if (entry.channels, entry.sample_rate_hz, entry.frames) != (2, recipe["rate"], recipe["end_frame"] - recipe["start_frame"]):
        raise ValueError("SoundCraft returned a different format or range")
    with repo.locked(), _catalog(repo) as db:
        validate_context()
        result = _record(repo, db, source, slot, entry, audio, origin="mixed")
        _store_recipe(db, result, recipe)
        return result


def choose(root: Path, source: str, edition: str, slot: str, take: str, expected: str | None,
           *, current_slots_for_reassignment: set[str] | None = None, expected_revision: int | None = None) -> None:
    repo = Repository(root)
    with repo.locked(), _catalog(repo) as db:
        row = db.execute('SELECT take.* FROM edition,take WHERE edition.id=? AND edition.source=? '
                         'AND take.id=? AND take.source=edition.source', (edition, source, take)).fetchone()
        if not row:
            raise ValueError('Take and edition must belong to this manuscript')
        if current_slots_for_reassignment is not None:
            if row['slot'] in current_slots_for_reassignment or slot not in current_slots_for_reassignment:
                raise ValueError('Choose an unassigned take and a current chapter')
            previous = take
            take = _take_id(db, source, slot, row['fingerprint'], row['digest'], row['origin'], row['duration'])
            if row['origin'] == 'mixed':
                db.execute("INSERT OR IGNORE INTO mix_recipe SELECT ?,recipe FROM mix_recipe WHERE take=?",
                           (take, previous))
        elif row['slot'] != slot:
            raise ValueError('Choose a take belonging to this chapter')
        current = db.execute('SELECT take,revision FROM choice WHERE edition=? AND slot=?', (edition, slot)).fetchone()
        revision = current['revision'] if current else 0
        if (current['take'] if current else None) != expected or (
                expected_revision is not None and expected_revision != revision):
            raise EditionChanged('Chapter selection changed; reload the edition')
        db.execute('INSERT INTO choice VALUES(?,?,?,?) ON CONFLICT(edition,slot) DO UPDATE SET '
                   'take=excluded.take, revision=excluded.revision', (edition, slot, take, revision + 1))


@contextmanager
def open_take(root: Path, source: str, take: str) -> Iterator[BinaryIO]:
    """Verify one bounded regular WAV, then rewind the same descriptor for playback."""
    repo = Repository(root)
    with _catalog(repo, readonly=True) as db:
        row = db.execute('SELECT digest FROM take WHERE id=? AND source=?', (take, source)).fetchone()
    if not row:
        raise ValueError('Unknown take for this manuscript')
    path = repo.safe(_folder(repo) / (row[0] + '.wav'))
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_CHAPTER_AUDIO_BYTES:
            raise ValueError('Invalid listening edition WAV')
        digest = hashlib.sha256()
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
        if digest.hexdigest() != row[0]:
            raise ValueError('Listening edition audio checksum mismatch')
        stream.seek(0)
        yield stream


def take_audio(root: Path, source: str, take: str) -> bytes:
    with open_take(root, source, take) as stream:
        return stream.read()


def export_playlist(root: Path, source: str, edition: str, slots: list[dict[str, Any]], output: Any) -> None:
    """Write a portable, ordered M3U and WAVs from one selection snapshot."""
    import json
    from zipfile import ZipFile

    state = inventory(root, source)
    selected = next((row for row in state['editions'] if row['id'] == edition), None)
    if selected is None:
        raise ValueError('Choose an edition for this manuscript')
    choices = {row['slot']: row['take'] for row in state['choices'] if row['edition'] == edition}
    by_id = {row['id']: row for row in state['takes']}
    playlist, tracks = [], []
    with ZipFile(output, 'w', allowZip64=True) as archive:
        for slot in slots:
            take = choices.get(slot['slot'])
            name = None
            if take:
                name = f"chapter-{slot['chapter']:04}.wav"
                with open_take(root, source, take) as stream, archive.open(name, "w", force_zip64=True) as member:
                    shutil.copyfileobj(stream, member, length=1024 * 1024)
                playlist.append(name)
            tracks.append({'chapter': slot['chapter'], 'title': slot['title'], 'take': take, 'file': name,
                           'origin': by_id[take]['origin'] if take else None,
                           'text_changed': by_id[take]['fingerprint'] != slot['fingerprint'] if take else None})
        if not playlist:
            raise ValueError('Choose at least one take before exporting')
        archive.writestr('reading.m3u8', '\n'.join(playlist) + '\n')
        archive.writestr('edition.json', json.dumps({'schema_version': 'lixity-edition-export/1',
                                                    'edition': selected, 'chapters': tracks}, ensure_ascii=False))


def backup_editions(root: Path, source: str, folder: Path) -> None:
    """Capture only the chosen manuscript's logical catalog and referenced WAV files."""
    import json

    from .speech_artifacts import chapter_metadata, read_project_audio

    repo = Repository(root)
    with repo.locked():
        state = inventory(root, source)
        folder.mkdir()
        for row in state['takes']:
            data = take_audio(root, source, row['id'])
            row['digest'] = hashlib.sha256(data).hexdigest()
            path = folder / (row['digest'] + '.wav')
            if not path.exists():
                path.write_bytes(data)
        legacy = []
        _, source_digest = FileUtils.read_source_snapshot(str(root / source))
        for entry in chapter_metadata(root, source_sha256=source_digest, max_chapter=999999):
            audio = read_project_audio(root, entry)
            path = folder / (entry.audio_sha256 + '.wav')
            if not path.exists():
                path.write_bytes(audio)
            legacy.append({'chapter': entry.chapter, 'origin': entry.origin, 'digest': entry.audio_sha256})
        state['legacy'] = legacy
        (folder / 'catalog.json').write_text(json.dumps(state), encoding='utf-8')


def restore_editions(root: Path, source: str, folder: Path) -> None:
    """Rebuild a catalog in a new staging project from checksummed logical rows."""
    import json
    import re

    from .speech_artifacts import _measure, retain_chapter_audio

    state = json.loads(read_reference_input(folder / 'catalog.json', 4 * 1024**2))
    repo = Repository(root)
    expected_files = {'catalog.json'}
    with _catalog(repo, create=True) as db:
        for edition in state['editions']:
            if not re.fullmatch('[a-f0-9]{32}', edition['id']):
                raise ValueError('Invalid backed-up edition ID')
            db.execute('INSERT INTO edition VALUES(?,?,?,?,?)', (edition['id'], source, edition['name'], edition['language'], edition.get('profile')))
        for take in state['takes']:
            digest = take['digest']
            if not re.fullmatch('[a-f0-9]{64}', digest) or not re.fullmatch('[a-f0-9]{32}', take['id']):
                raise ValueError('Invalid backed-up take identity')
            filename = digest + '.wav'
            data = read_reference_input(folder / filename, MAX_CHAPTER_AUDIO_BYTES)
            if take['origin'] not in ('generated', 'recorded', 'imported', 'mixed'):
                raise ValueError('Unknown take origin')
            measured = _measure(data, take['fingerprint'], 1, 'imported')
            if measured.audio_sha256 != digest or measured.duration_seconds != take['duration']:
                raise ValueError('Backed-up take does not match the catalog')
            expected_files.add(filename)
            FileUtils.atomic_write_bytes_if_changed(str(repo.safe(_folder(repo) / filename)), data)
            db.execute('INSERT INTO take VALUES(?,?,?,?,?,?,?)', (take['id'], source, take['slot'],
                       take['fingerprint'], digest, measured.duration_seconds, take['origin']))
        for take in state['takes']:
            for recipe in take.get("recipes", []):
                _store_recipe(db, take["id"], recipe)
        for choice in state['choices']:
            if not db.execute('SELECT 1 FROM take WHERE id=? AND slot=?', (choice['take'], choice['slot'])).fetchone():
                raise ValueError('Invalid backed-up chapter selection')
            db.execute('INSERT INTO choice VALUES(?,?,?,?)', (choice['edition'], choice['slot'], choice['take'], choice['revision']))
        _, source_digest = FileUtils.read_source_snapshot(str(root / source))
        chapters = set()
        for row in state['legacy']:
            if not re.fullmatch('[a-f0-9]{64}', row['digest']) or row['chapter'] in chapters:
                raise ValueError('Invalid backed-up chapter recording')
            chapters.add(row['chapter'])
            filename = row['digest'] + '.wav'
            data = read_reference_input(folder / filename, MAX_CHAPTER_AUDIO_BYTES)
            if hashlib.sha256(data).hexdigest() != row['digest']:
                raise ValueError('Legacy chapter audio checksum mismatch')
            retain_chapter_audio(root, data, source_sha256=source_digest, chapter=row['chapter'], origin=row['origin'])
            expected_files.add(filename)
        if {path.name for path in folder.iterdir()} != expected_files:
            raise ValueError('Unexpected edition backup contents')
