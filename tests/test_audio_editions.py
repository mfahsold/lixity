"""A rough reading can be replaced, copied, resumed and exported after reopening."""
import hashlib
import io
import json
import struct
import wave
from zipfile import ZipFile

import pytest

from lixity import audio_editions as ed
from lixity.speech import generate_silence_wav
from lixity.speech_artifacts import retain_chapter_audio


def test_persistent_editions_share_takes_and_keep_independent_selections(tmp_path):
    source = tmp_path / 'draft.md'
    text = '## North\n\nSnow falls.\n\n## South\n\nWaves rise.\n'
    source.write_text(text)
    (tmp_path / 'lixity.toml').write_text('language="en"\nmanuscript="draft.md"\n')
    digest = hashlib.sha256(text.encode()).hexdigest()
    slots = ed.manuscript_slots(text, 'en', {})
    synthetic, human = generate_silence_wav(.1), generate_silence_wav(.2)
    retain_chapter_audio(tmp_path, synthetic, source_sha256=digest, chapter=1, origin='generated', manuscript=source)
    original = ed.create_edition(tmp_path, source.name, 'Draft', 'en', digest=digest, slots=slots)
    other = ed.create_edition(tmp_path, source.name, 'Studio', 'en', digest=digest, slots=slots, duplicate=original)
    retain_chapter_audio(tmp_path, human, source_sha256=digest, chapter=1, origin='imported', manuscript=source)
    state = ed.inventory(tmp_path, source.name)
    first, second = state['takes']
    ed.choose(tmp_path, source.name, original, slots[0]['slot'], second['id'], first['id'])
    with pytest.raises(ValueError, match='changed'):
        ed.choose(tmp_path, source.name, original, slots[0]['slot'], first['id'], first['id'])
    with pytest.raises(ed.EditionChanged):
        ed.choose(tmp_path, source.name, original, slots[0]['slot'], first['id'], second['id'], expected_revision=1)
    retain_chapter_audio(tmp_path, synthetic, source_sha256=digest, chapter=1, origin='generated',
                         manuscript=source, fill_edition=original)
    retain_chapter_audio(tmp_path, human, source_sha256=digest, chapter=2, origin='generated',
                         manuscript=source, fill_edition=original)
    state = ed.inventory(tmp_path, source.name)
    assert ed.inventory(tmp_path, 'other.md')['takes'] == []
    assert ed.take_audio(tmp_path, source.name, first['id']) == synthetic
    assert [c['take'] for c in state['choices'] if c['edition'] == other] == [first['id']]
    changed = ed.manuscript_slots(text.replace('Snow falls.', 'Snow melts.'), 'en', {})
    assert changed[0]['slot'] == slots[0]['slot'] and changed[0]['fingerprint'] != first['fingerprint']
    output = io.BytesIO()
    ed.export_playlist(tmp_path, source.name, original, slots, output)
    with ZipFile(output) as archive:
        assert archive.read('chapter-0001.wav') == human
        assert archive.read('reading.m3u8').splitlines() == [b'chapter-0001.wav', b'chapter-0002.wav']
        assert len(json.loads(archive.read('edition.json'))['chapters']) == 2


def test_microphone_draft_resume_save_and_project_backup(tmp_path):
    from lixity import project_backup
    from lixity.chapter_recording import draft

    root = tmp_path / 'project'
    root.mkdir()
    source = 'draft.md'
    text = '## One\n\nSynthetic prose.'
    (root / source).write_text(text)
    digest = hashlib.sha256(text.encode()).hexdigest()
    slots = ed.manuscript_slots(text, 'en', {})
    edition = ed.create_edition(root, source, 'Reading', 'en', digest=digest, slots=slots)
    slot = slots[0]
    draft(root, source, digest, slot, 'append', offset=0, chunk=b'\x00' * 48000)
    assert draft(root, source, digest, slot, 'status')['duration'] == 1
    with pytest.raises(ValueError, match='changed'):
        draft(root, source, digest, slot, 'append', offset=0, chunk=b'\x00\x00')
    preview = draft(root, source, digest, slot, 'preview', offset=48000)
    assert preview['audio'] == generate_silence_wav(1)
    assert ed.inventory(root, source)['takes'] == []
    with pytest.raises(ValueError, match='changed'):
        draft(root, source, digest, slot, 'preview', offset=24000)
    saved = draft(root, source, digest, slot, 'save', offset=48000)
    take = ed.inventory(root, source)['takes'][0]
    assert take['origin'] == 'recorded' and saved['take'] == take['id']
    ed.choose(root, source, edition, slot['slot'], take['id'], None)
    bundle, restored = tmp_path / 'bundle', tmp_path / 'restored'
    project_backup.backup(root, bundle, manuscript=source, include_audio_editions=True)
    project_backup.restore(bundle, restored)
    assert ed.inventory(restored, source) == ed.inventory(root, source)
    assert ed.take_audio(restored, source, take['id']) == ed.take_audio(root, source, take['id'])


def test_catalog_inventory_does_not_read_audio_and_sources_are_isolated(tmp_path, monkeypatch):
    from lixity import speech_artifacts

    text = ''.join(f'## Chapter {i}\n\nSynthetic line {i}.\n\n' for i in range(100))
    digest = hashlib.sha256(text.encode()).hexdigest()
    slots = ed.manuscript_slots(text, 'en', {})
    assert len(slots) == 100
    source = tmp_path / 'draft.md'
    source.write_text(text)
    (tmp_path / 'lixity.toml').write_text('language="en"\n')
    edition = ed.create_edition(tmp_path, source.name, 'English', 'en', slots=slots, digest=digest)
    other = ed.create_edition(tmp_path, 'translation.md', 'Deutsch', 'de', slots=slots, digest=digest, import_current=False)
    audio = generate_silence_wav(.01)
    for slot in slots:
        retain_chapter_audio(tmp_path, audio, source_sha256=digest, chapter=slot['chapter'], origin='generated',
                             manuscript=source, fill_edition=edition)
    monkeypatch.setattr(speech_artifacts, 'read_project_audio', lambda *_: pytest.fail('inventory opened a WAV'))
    monkeypatch.setattr(ed, 'open_take', lambda *_: pytest.fail('inventory opened a take'))
    current = ed.inventory(tmp_path, source.name)
    assert len(current['choices']) == 100
    assert not ed.inventory(tmp_path, 'translation.md')['takes']
    with pytest.raises(ValueError, match='belong'):
        ed.choose(tmp_path, source.name, other, slots[0]['slot'], current['takes'][0]['id'], None)


def test_failed_legacy_copy_preserves_original_and_allows_clean_retry(tmp_path):
    from lixity.speech_artifacts import preview_chapter_audio

    text = '## North\n\nSnow falls.'
    digest = hashlib.sha256(text.encode()).hexdigest()
    slots = ed.manuscript_slots(text, 'en', {})
    audio = generate_silence_wav(.01)
    entry = retain_chapter_audio(tmp_path, audio, source_sha256=digest, chapter=1, origin='generated')
    path = tmp_path / '.lixity/audio/exports' / f'chapter-1-{entry.audio_sha256}.wav'
    path.write_bytes(b'broken')
    assert preview_chapter_audio(tmp_path, digest)[0]['status'] == 'unavailable'
    with pytest.raises(ValueError):
        ed.create_edition(tmp_path, 'draft.md', 'Draft', 'en', slots=slots, digest=digest)
    assert not ed.inventory(tmp_path, 'draft.md')['editions']
    path.write_bytes(audio)
    assert preview_chapter_audio(tmp_path, '0' * 64)[0]['status'] == 'stale'
    assert preview_chapter_audio(tmp_path, digest)[0]['status'] == 'ready'
    ed.create_edition(tmp_path, 'draft.md', 'Draft', 'en', slots=slots, digest=digest)
    assert path.read_bytes() == audio


def test_reorder_and_explicit_reassignment_preserve_historical_take(tmp_path):
    text = '## North\n\nSnow falls.\n\n## South\n\nWaves rise.\n'
    slots = ed.manuscript_slots(text, 'en', {})
    reordered = ed.manuscript_slots('## South\n\nWaves rise.\n\n## North\n\nSnow falls.\n', 'en', {})
    assert [row['slot'] for row in reordered] == [row['slot'] for row in reversed(slots)]
    digest = hashlib.sha256(text.encode()).hexdigest()
    retain_chapter_audio(tmp_path, generate_silence_wav(.01), source_sha256=digest, chapter=1, origin='generated')
    edition = ed.create_edition(tmp_path, 'draft.md', 'Read', 'en', slots=slots, digest=digest)
    take = ed.inventory(tmp_path, 'draft.md')['takes'][0]
    renamed = ed.manuscript_slots(text.replace('## North', '## Ridge'), 'en', {})
    ed.choose(tmp_path, 'draft.md', edition, renamed[0]['slot'], take['id'], None,
              current_slots_for_reassignment={row['slot'] for row in renamed}, expected_revision=0)
    state = ed.inventory(tmp_path, 'draft.md')
    assert len(state['takes']) == 2
    assert {row['slot'] for row in state['choices']} == {slots[0]['slot'], renamed[0]['slot']}
    assert ed.take_audio(tmp_path, 'draft.md', take['id']) == generate_silence_wav(.01)


def test_soundcraft_mix_never_replaces_selected_take_and_roundtrips(tmp_path, monkeypatch):
    from lixity import project_backup, soundcraft_mix
    from lixity.speech_trim import _wav_bytes, configured_soundcraft

    root = tmp_path / "source"
    root.mkdir()
    text = "## One\n\nSynthetic prose."
    source = "draft.md"
    (root / source).write_text(text)
    digest = hashlib.sha256(text.encode()).hexdigest()
    slot, = ed.manuscript_slots(text, "en", {})
    for origin, duration in (("generated", 0.1), ("imported", 0.2)):
        signal = _wav_bytes(struct.pack("<h", 5000 if origin == "generated" else 10000) * round(24000 * duration))
        retain_chapter_audio(root, signal, source_sha256=digest, chapter=1,
                             origin=origin, manuscript=root/source)
        if origin == "generated":
            ed.create_edition(root, source, "Reading", "en", slots=[slot], digest=digest)
    state = ed.inventory(root, source)
    tracks = [{"take": row["id"], "gain_db": -6} for row in state["takes"]]
    with monkeypatch.context() as disabled:
        disabled.delenv("LIXITY_SOUNDCRAFT_CLI", raising=False)
        with pytest.raises(ValueError, match="Configure LIXITY_SOUNDCRAFT_CLI"):
            ed.store_mix(root, source, slot, tracks, 0, None, lambda: None)
    if configured_soundcraft() is None:
        def fixture_mix(root, source, inputs, start, end):
            return generate_silence_wav(0.1, channels=2), {"rate": 24000, "start_frame": 1200,
                    "end_frame": 3600, "tracks": inputs, "engine": "soundcraft-cli 0.20.1"}
        monkeypatch.setattr(soundcraft_mix, "render_mix", fixture_mix)
    mixed = ed.store_mix(root, source, slot, tracks, 0.05, 0.15, lambda: None)
    after = ed.inventory(root, source)
    assert after["choices"] == state["choices"]
    row, = [r for r in after["takes"] if r["id"] == mixed]
    assert row["origin"] == "mixed" and row["duration"] == 0.1
    assert row["recipes"][0]["tracks"] == tracks
    assert row["recipes"][0]["start_frame"] == 1200
    if configured_soundcraft() is not None:
        with wave.open(io.BytesIO(ed.take_audio(root, source, mixed)), "rb") as wav:
            assert wav.getparams()[:4] == (2, 2, 24000, 2400)
            first = struct.unpack("<hh", wav.readframes(1))[0]
            wav.setpos(1600)
            later = struct.unpack("<hh", wav.readframes(1))[0]
            assert later > 1000 and first / later == pytest.approx(1.5, abs=.01)
    bundle, restored = tmp_path / "backup", tmp_path / "restored"
    project_backup.backup(root, bundle, manuscript=source, include_audio_editions=True)
    project_backup.restore(bundle, restored)
    assert ed.inventory(restored, source) == after
