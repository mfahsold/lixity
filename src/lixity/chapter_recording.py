"""Recoverable mono PCM chapter drafts, bound to an exact source and sample offset."""
from __future__ import annotations

import hashlib
import io
import os
import wave
from pathlib import Path
from typing import Any

from .audio_editions import _catalog, _record
from .research.repository import Repository
from .speech_artifacts import MAX_CHAPTER_AUDIO_BYTES, _measure
from .speech_references import read_reference_input

RATE = 24000


def draft(root: Path, source: str, digest: str, slot: dict[str, Any], action: str, *,
          offset: int | None = None, chunk: bytes = b'') -> dict[str, Any]:
    repo = Repository(root)
    key = hashlib.sha256(f"{source}\0{digest}\0{slot['slot']}".encode()).hexdigest()
    folder = repo.safe(root / '.lixity/audio/recordings' / key)
    if action == "status" and not folder.exists():
        return {"bytes": 0, "rate": RATE, "duration": 0.0}
    with repo.locked():
        paths = sorted(folder.iterdir()) if folder.exists() else []
        size = 0
        for path in paths:
            if path.name != f'{size:012}.pcm' or not repo.safe(path).is_file():
                raise ValueError('Chapter recording draft has an invalid or missing chunk')
            size += path.stat().st_size
        if size > MAX_CHAPTER_AUDIO_BYTES - 44:
            raise ValueError('Chapter recording exceeds the WAV size limit')
        if action == 'append':
            if not chunk or len(chunk) % 2 or len(chunk) > 1024 * 1024 or type(offset) is not int or offset < 0:
                raise ValueError('Supply a bounded mono PCM chunk and its observed byte offset')
            if offset != size:
                raise ValueError('Chapter recording changed; reopen the draft')
            if size + len(chunk) > MAX_CHAPTER_AUDIO_BYTES - 44:
                raise ValueError('Chapter recording is full; save this take')
            folder.mkdir(parents=True, exist_ok=True)
            from .io import FileUtils

            FileUtils.atomic_write_bytes_if_changed(str(repo.safe(folder / f'{size:012}.pcm')), chunk)
            size += len(chunk)
        elif action in ('preview', 'save', 'discard'):
            if not size or offset != size:
                raise ValueError('Chapter recording changed; reopen the draft')
            if action != 'discard':
                output = io.BytesIO()
                with wave.open(output, 'wb') as wav:
                    wav.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
                    for path in paths:
                        wav.writeframesraw(read_reference_input(repo.safe(path), 1024 * 1024))
                content = output.getvalue()
                if action == "preview":
                    return {"audio": content}
                entry = _measure(content, digest, slot['chapter'], 'imported')
                with _catalog(repo) as db:
                    if not db.execute('SELECT 1 FROM edition WHERE source=?', (source,)).fetchone():
                        raise ValueError('Create a listening edition before recording')
                    take = _record(repo, db, source, slot, entry, content, origin='recorded')
            # Detach the entire draft before cleanup; interruption cannot leave a partial active take.
            import tempfile

            with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
                os.replace(folder, Path(temp) / 'finished')
            size = 0
        elif action != 'status':
            raise ValueError('Unknown chapter recording operation')
    return {**({'take': take} if action == 'save' else {}), 'bytes': size, 'rate': RATE, 'duration': size / (RATE * 2)}
