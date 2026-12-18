"""Synthetic project backups preserve bytes and fail closed on damaged inputs."""
import json
import os
import stat
from pathlib import Path

import pytest

from lixity import project_backup
from lixity.cli import main
from lixity.research import api
from lixity.research.repository import ResearchError


def test_roundtrip(tmp_path: Path) -> None:
    project = tmp_path / 'project'
    api.init(project, title='Synthetic project')
    source = tmp_path / 'source.txt'
    source.write_text('The synthetic register dates the crossing to June.')
    captured = api.ingest(project, source, allow_retention=True)
    passage = api.get_source(project, captured['source_id'])['passages'][0]['id']
    dossier = api.create_dossier(project, 'Crossing', 'First reading.', evidence_ids=[passage])['dossier_id']
    api.revise_record(project, 'dossier', dossier, changes={'body': 'Revised reading.'},
                      expected_revision=1, change_kind='correction', reason='Clarify the reading.')
    (project / 'novel.md').write_bytes('Synthetic prose. ä\r\n'.encode())
    (project / 'lixity.toml').write_text('language = "de"\n')
    (project / 'image.png').write_bytes(b'Synthetic image')
    (project / '.env').write_text('EXCLUDED=synthetic')
    bundle = tmp_path / 'bundle'
    result = project_backup.backup(project, bundle, manuscript='novel.md',
                                   settings=['lixity.toml'], attachments=['image.png'])
    assert result['ok']
    restored = tmp_path / 'restored'
    assert project_backup.restore(bundle, restored)['ok']
    assert api.audit(restored)['ok']
    for revision in (1, 2):
        original = api.get_dossier(project, dossier, revision=revision)
        recovered = api.get_dossier(restored, dossier, revision=revision)
        assert recovered == original
    assert api.get_source(restored, captured['source_id']) == api.get_source(project, captured['source_id'])
    if os.name != 'nt':
        assert stat.S_IMODE(bundle.stat().st_mode) == 0o700
        assert stat.S_IMODE(restored.stat().st_mode) == 0o700
    for name in ['novel.md', 'lixity.toml', 'image.png']:
        assert (restored / name).read_bytes() == (project / name).read_bytes()
    assert not (restored / '.env').exists()
    (bundle / 'files/novel.md').write_bytes(b'Tampered')
    with pytest.raises(ResearchError, match='checksum'):
        project_backup.restore(bundle, tmp_path / 'bad')
    assert not (tmp_path / 'bad').exists()


@pytest.mark.parametrize('name', ['../outside.md', '.env', 'research/source.md', 'link.md'])
def test_unsafe_selection(tmp_path: Path, name: str) -> None:
    project = tmp_path / 'project'
    project.mkdir()
    (tmp_path / 'outside.md').write_text('Synthetic')
    (project / 'link.md').symlink_to(tmp_path / 'outside.md')
    with pytest.raises(ResearchError):
        project_backup.backup(project, tmp_path / 'bundle', manuscript=name)
    assert not (tmp_path / 'bundle').exists()


def test_restore_inventory_and_limits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'novel.md').write_text('Synthetic prose')
    bundle = tmp_path / 'bundle'
    project_backup.backup(project, bundle, manuscript='novel.md')
    with pytest.raises(ResearchError):
        project_backup.restore(bundle, project)
    with pytest.raises(ResearchError, match='outside the backup bundle'):
        project_backup.restore(bundle, bundle / 'nested' / 'restore')
    assert not (bundle / 'nested').exists()
    marker = bundle / 'BACKUP.json'
    manifest = json.loads(marker.read_text())
    manifest['files']['../escape'] = manifest['files']['files/novel.md']
    marker.write_text(json.dumps(manifest))
    with pytest.raises(ResearchError):
        project_backup.restore(bundle, tmp_path / 'bad')
    assert not (tmp_path / 'bad').exists()
    monkeypatch.setattr(project_backup, 'MAX_BYTES', 2)
    with pytest.raises(ResearchError, match='limit'):
        project_backup.backup(project, tmp_path / 'large', manuscript='novel.md')


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'novel.md').write_text('Synthetic prose')
    bundle = tmp_path / 'bundle'
    assert main(['project-backup', '--project', str(project), '--manuscript', 'novel.md',
                 '--output', str(bundle)]) == 0
    assert json.loads(capsys.readouterr().out)['ok']
    assert main(['project-restore', '--from', str(bundle), '--to', str(tmp_path / 'new')]) == 0
    assert json.loads(capsys.readouterr().out)['ok']


def test_nested_research_verification(tmp_path: Path) -> None:
    import hashlib

    project = tmp_path / 'project'
    api.init(project, title='Synthetic')
    (project / 'novel.md').write_text('Synthetic prose')
    bundle = tmp_path / 'bundle'
    project_backup.backup(project, bundle, manuscript='novel.md')
    damaged = b'Not a research archive'
    (bundle / 'research.tar.gz').write_bytes(damaged)
    marker = bundle / 'BACKUP.json'
    manifest = json.loads(marker.read_text())
    manifest['files']['research.tar.gz'] = {
        'sha256': hashlib.sha256(damaged).hexdigest(), 'bytes': len(damaged)}
    marker.write_text(json.dumps(manifest))
    with pytest.raises(ResearchError, match='archive'):
        project_backup.restore(bundle, tmp_path / 'bad')
    assert not (tmp_path / 'bad').exists()


def test_bundle_symlink_and_unlisted_files(tmp_path: Path) -> None:
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'novel.md').write_text('Synthetic prose')
    bundle = tmp_path / 'bundle'
    project_backup.backup(project, bundle, manuscript='novel.md')
    extra = bundle / 'extra'
    extra.symlink_to(project / 'novel.md')
    with pytest.raises(ResearchError, match='Symlink'):
        project_backup.restore(bundle, tmp_path / 'bad')
    extra.unlink()
    extra.write_text('Unlisted synthetic file')
    with pytest.raises(ResearchError, match='inventory'):
        project_backup.restore(bundle, tmp_path / 'bad')
    assert not (tmp_path / 'bad').exists()


def test_cli_failure_is_not_success(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(['project-restore', '--from', str(tmp_path / 'missing'),
                 '--to', str(tmp_path / 'new')]) == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert 'failed' in captured.err
    assert not (tmp_path / 'new').exists()


def test_unselected_settings_not_in_research_archive(tmp_path: Path) -> None:
    import tarfile

    project = tmp_path / 'project'
    api.init(project, title='Synthetic')
    (project / 'novel.md').write_text('Synthetic prose')
    (project / 'lixity.toml').write_text('language = "de"\n')
    bundle = tmp_path / 'bundle'
    project_backup.backup(project, bundle, manuscript='novel.md')
    with tarfile.open(bundle / 'research.tar.gz') as archive:
        assert 'lixity.toml' not in archive.getnames()
    project_backup.restore(bundle, tmp_path / 'restored')
    assert not (tmp_path / 'restored/lixity.toml').exists()
    api.export_archive(project, tmp_path / 'standalone.tar.gz')
    with tarfile.open(tmp_path / 'standalone.tar.gz') as archive:
        assert 'lixity.toml' in archive.getnames()


def test_dot_selection_and_normalized_output(tmp_path: Path) -> None:
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'novel.md').write_text('Synthetic prose')
    with pytest.raises(ResearchError):
        project_backup.backup(project, tmp_path / 'bundle', manuscript='.')
    alias = project / '..' / 'project' / 'bundle'
    with pytest.raises(ResearchError, match='outside'):
        project_backup.backup(project, alias, manuscript='novel.md')
    assert not (project / 'bundle').exists()


def test_concurrent_destination_is_not_replaced(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'novel.md').write_text('Synthetic prose')
    bundle = tmp_path / 'bundle'
    original = project_backup._destination
    calls = 0

    def race(path: str | Path) -> Path:
        nonlocal calls
        result = original(path)
        calls += 1
        if calls == 2:
            result.mkdir()
        return result

    monkeypatch.setattr(project_backup, '_destination', race)
    with pytest.raises(ResearchError, match='destination'):
        project_backup.backup(project, bundle, manuscript='novel.md')
    assert bundle.is_dir()
    assert list(bundle.iterdir()) == []


def test_restore_rejects_nested_unselected_settings(tmp_path: Path) -> None:
    import hashlib

    project = tmp_path / 'project'
    api.init(project, title='Synthetic')
    (project / 'novel.md').write_text('Synthetic prose')
    (project / 'lixity.toml').write_text('language = "de"\n')
    bundle = tmp_path / 'bundle'
    project_backup.backup(project, bundle, manuscript='novel.md')
    api.export_archive(project, bundle / 'research.tar.gz')
    payload = (bundle / 'research.tar.gz').read_bytes()
    marker = bundle / 'BACKUP.json'
    manifest = json.loads(marker.read_text())
    manifest['files']['research.tar.gz'] = {
        'sha256': hashlib.sha256(payload).hexdigest(), 'bytes': len(payload)}
    marker.write_text(json.dumps(manifest))
    with pytest.raises(ResearchError, match='settings'):
        project_backup.restore(bundle, tmp_path / 'bad')
    assert not (tmp_path / 'bad').exists()


def test_recovery_roundtrip_rebinds_selected_document(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    import sqlite3
    from contextlib import closing

    from lixity.manuscript_editing import EditConflict, ManuscriptStore

    project = tmp_path / 'project'
    project.mkdir()
    manuscript = project / 'novel.md'
    manuscript.write_text('## Chapter\n\nOriginal synthetic prose.\n')
    unrelated = project / 'other.md'
    unrelated.write_text('A separate synthetic manuscript.')
    other_store = ManuscriptStore(project, unrelated)
    other = other_store.open()
    with pytest.raises(EditConflict):
        other_store.save(other['document'], '0' * 64, 'a' * 32, 'Omit this draft.')
    store = ManuscriptStore(project, manuscript)
    opened = store.open()

    # Hold a reader open so journaled writes stay in the WAL during capture.
    path = project / '.lixity/editing/recovery.sqlite3'
    with closing(sqlite3.connect(path)) as reader:
        reader.execute('BEGIN')
        reader.execute('SELECT count(*) FROM recovery').fetchone()
        store.save(opened['document'], opened['revision'], 'b' * 32, 'Updated synthetic prose.')
        with pytest.raises(EditConflict):
            store.save(opened['document'], opened['revision'], 'c' * 32, 'Unresolved synthetic draft.')
        assert path.with_name(path.name + '-wal').stat().st_size > 0
        bundle = tmp_path / 'bundle'
        default = tmp_path / 'default-bundle'
        assert project_backup.backup(project, default, manuscript='novel.md')['schema_version'] == project_backup.SCHEMA
        assert not (default / 'recovery').exists()
        assert main(['project-backup', '--project', str(project), '--manuscript', 'novel.md',
                     '--include-recovery', '--output', str(bundle)]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result['schema_version'] == project_backup.RECOVERY_SCHEMA
        assert result['recovery_count'] == 2

    restored = tmp_path / 'restored'
    assert project_backup.restore(bundle, restored)['recovery_count'] == 2
    reopened = ManuscriptStore(restored, restored / manuscript.name)
    assert reopened.document != opened['document']
    assert reopened.open()['text'] == 'Updated synthetic prose.'
    assert reopened.recover('c' * 32)['text'] == 'Unresolved synthetic draft.'
    assert reopened.recover(opened['revision'])['text'] == opened['text']
    assert not (bundle / 'recovery' / ('a' * 32 + '.bin')).exists()

    marker = bundle / 'BACKUP.json'
    manifest = json.loads(marker.read_text())
    manifest['recovery'][0]['created'] = 'invalid'
    marker.write_text(json.dumps(manifest))
    rejected = tmp_path / 'rejected'
    with pytest.raises(ResearchError, match='valid manuscript recovery'):
        project_backup.restore(bundle, rejected)
    assert not rejected.exists()


def test_private_submissions_require_explicit_selection(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from lixity.submissions import Activity, Requirements, SubmissionHistory

    project = tmp_path / "book"
    (project / "drafts").mkdir(parents=True)
    name = "drafts/novel.md"
    plan = Requirements(recipient="Private recipient", pages=2, synopsis_required=True, instructions="By mail")
    for path in (project / "other.md", project / name):
        path.write_text("# Draft\n\nSynthetic prose.", encoding="utf-8")
        history = SubmissionHistory(project, path)
        key = history.retain(plan, "a" * 64, "b" * 64, b"%PDF-sample", b"%PDF-summary", b"%PDF-bio")
        history.record(key, Activity(kind="reply", day="2025-01-01", note="Private correspondence"))
    default = tmp_path / "standard"
    project_backup.backup(project, default, manuscript=name)
    assert not (default / "files/.lixity").exists()
    bundle, restored = tmp_path / "private", tmp_path / "restored"
    assert main(["project-backup", "--project", str(project), "--manuscript", name,
                 "--include-submissions", "--include-recovery", "--output", str(bundle)]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["schema_version"] == "lixity-project-backup/4"
    assert receipt["submission_count"] == 1
    assert receipt["recovery_count"] == 0
    assert "Private recipient" not in json.dumps(receipt)
    assert len(list(bundle.rglob("receipt.json"))) == 1
    assert main(["project-restore", "--from", str(bundle), "--to", str(restored)]) == 0
    assert json.loads(capsys.readouterr().out)["submission_count"] == 1
    copy = SubmissionHistory(restored, restored / name)
    assert copy.entries() == history.entries()
    assert copy.activity(key) == history.activity(key)
    for part in ("sample", "synopsis", "bio"):
        assert copy.download(key, part) == history.download(key, part)
    assert not (restored / "other.md").exists()
    (copy.directory / key / "bio.pdf").write_bytes(b"%PDF-wrong")
    with pytest.raises(ResearchError):
        project_backup.backup(restored, tmp_path / "bad", manuscript=name, include_submissions=True)
    assert not (tmp_path / "bad").exists()
    # Even a recomputed outer inventory cannot authorize undeclared private files.
    next(bundle.rglob("receipt.json")).with_name("notes.txt").write_text("extra", encoding="utf-8")
    marker = bundle / "BACKUP.json"
    manifest = json.loads(marker.read_bytes())
    marker.unlink()
    manifest["files"] = project_backup._inventory(bundle)
    marker.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ResearchError):
        project_backup.restore(bundle, tmp_path / "unexpected")
    assert not (tmp_path / "unexpected").exists()


def test_empty_submissions_with_audio_backup(tmp_path: Path) -> None:
    project = tmp_path / "book"
    project.mkdir()
    (project / "book.md").write_text("# Novel\n\nA story.", encoding="utf-8")
    bundle = tmp_path / "backup"
    project_backup.backup(project, bundle, manuscript="book.md", include_audio_editions=True, include_submissions=True)
    result = project_backup.restore(bundle, tmp_path / "restored")
    assert result["submission_count"] == 0
    assert result["audio_editions_included"]
    assert not (project / ".lixity/submissions").exists()


def test_submission_backup_covers_older_history_and_rejects_bad_count(tmp_path: Path) -> None:
    from lixity.submissions import HISTORY_LIMIT, Requirements, SubmissionHistory

    project = tmp_path / "book"
    project.mkdir()
    source = project / "story.md"
    source.write_text("A synthetic manuscript.", encoding="utf-8")
    history = SubmissionHistory(project, source)
    for index in range(HISTORY_LIMIT + 1):
        plan = Requirements(recipient=str(index), pages=2, synopsis_required=False, instructions="")
        history.retain(plan, "a" * 64, "b" * 64, b"%PDF-sample", None)
    assert history.entries()[1]
    bundle = tmp_path / "backup"
    result = project_backup.backup(project, bundle, manuscript=source.name, include_submissions=True)
    assert result["submission_count"] == HISTORY_LIMIT + 1
    restored = tmp_path / "restored"
    project_backup.restore(bundle, restored)
    copy = SubmissionHistory(restored, restored / source.name)
    assert copy.entries() == history.entries()
    marker = bundle / "BACKUP.json"
    manifest = json.loads(marker.read_bytes())
    manifest["submission_count"] = HISTORY_LIMIT
    marker.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ResearchError, match="count"):
        project_backup.restore(bundle, tmp_path / "incomplete")
    assert not (tmp_path / "incomplete").exists()


def test_portable_edition_reviews_are_separate_from_private_submissions(tmp_path, capsys):
    from lixity.server.pdf_context import manuscript_pdf_token
    from lixity.style_fingerprint import FingerprintThresholds
    from lixity.submissions import EditionProof, SubmissionHistory

    def identity(root, portable=True):
        return manuscript_pdf_token(str(root / "book.md"), project_root=root, language="en",
                                    title="Book", thresholds=FingerprintThresholds(), portable_receipt=portable)

    project = tmp_path / "original"
    project.mkdir()
    (project / "lixity.toml").write_text('language = "en"\n')
    proof = EditionProof(kind="print", source_sha256="a" * 64, book_sha256="b" * 64, cover_sha256="c" * 64)
    for name in ("other.md", "book.md"):
        (project / name).write_text("Synthetic prose.")
        history = SubmissionHistory(project, project / name)
        history.edition_proof(proof, identity(project), save=True)
    history.edition_proof(proof.model_copy(update={"kind": "digital"}), identity(project), save=True)
    default = tmp_path / "default"
    project_backup.backup(project, default, manuscript="book.md", include_submissions=True)
    assert not (default / "files/.lixity/edition-proofs").exists()
    bundle, restored = tmp_path / "private", tmp_path / "restored"
    assert main(["project-backup", "--project", str(project), "--manuscript", "book.md",
                 "--settings", "lixity.toml", "--include-edition-proofs", "--output", str(bundle)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["schema_version"] == "lixity-project-backup/5"
    assert result["edition_proof_count"] == 2 and "submission_count" not in result
    assert project_backup.restore(bundle, restored)["edition_proof_count"] == 2
    assert identity(project, False) != identity(restored, False)
    copy = SubmissionHistory(restored, restored / "book.md")
    assert copy.edition_proof(proof, identity(restored), save=False)
    guard = identity(restored, False)
    (restored / "lixity.toml").write_text('language = "en"\n[frequent_word_exclusions]\nde = ["Rose"]\n')
    assert guard != identity(restored, False)
    assert copy.edition_proof(proof, identity(restored), save=False)
    (restored / "lixity.toml").write_text('language = "de"\n')
    assert not copy.edition_proof(proof, identity(restored), save=False)
    marker = bundle / "BACKUP.json"
    manifest = json.loads(marker.read_bytes())
    manifest["edition_proof_count"] = True
    marker.write_text(json.dumps(manifest))
    with pytest.raises(ResearchError, match="count"):
        project_backup.restore(bundle, tmp_path / "incomplete")
    assert not (tmp_path / "incomplete").exists()


def test_edition_backup_validates_receipts_even_with_updated_checksums(tmp_path):
    from lixity.submissions import EditionProof, SubmissionHistory

    project = tmp_path / "original"
    project.mkdir()
    source = project / "story.md"
    source.write_text("Synthetic manuscript.")
    history = SubmissionHistory(project, source)
    proof = EditionProof(kind="digital", source_sha256="a" * 64, book_sha256="b" * 64, cover_sha256="c" * 64)
    history.edition_proof(proof, "d" * 64, save=True)
    bundle = tmp_path / "bundle"
    project_backup.backup(project, bundle, manuscript=source.name, include_edition_proofs=True,
                          include_submissions=True, include_audio_editions=True, include_recovery=True)
    result = project_backup.restore(bundle, tmp_path / "restored")
    assert result["edition_proof_count"] == 1 and result["submission_count"] == 0
    assert result["audio_editions_included"] and result["recovery_count"] == 0
    receipt, = (bundle / "files/.lixity/edition-proofs").glob("*/*.json")
    receipt.write_bytes(receipt.read_bytes().replace(b"b" * 64, b"a" * 64))
    marker = bundle / "BACKUP.json"
    manifest = json.loads(marker.read_bytes())
    manifest["files"][receipt.relative_to(bundle).as_posix()] = project_backup._digest(receipt)
    marker.write_text(json.dumps(manifest))
    with pytest.raises(ResearchError, match="proof"):
        project_backup.restore(bundle, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_dashboard_backup_is_bound_to_selection_and_never_takes_an_output_path(tmp_path):
    import hashlib

    from lixity.server.pdf_context import manuscript_pdf_token
    from tests.support import LoopbackServer, make_handler, send

    root = tmp_path / "synthetic"
    root.mkdir()
    source = root / "draft.md"
    source.write_text("# A synthetic chapter\n\nSome words.")
    (root / "lixity.toml").write_text('language = "en"')
    handler = make_handler(root, source_input=source)
    handler.refresh()
    token = manuscript_pdf_token(handler.source_input, project_root=handler.workspace_root, language=handler.language,
                                 title=handler.title, thresholds=handler.thresholds)
    payload = {"project_token": token, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
               "settings": False, "recovery": False, "submissions": False, "edition_proofs": False}
    with LoopbackServer(handler) as server:
        def post(**fields):
            return send(server.port, "/api/project-backup", payload={**payload, **fields})

        assert post(output=str(tmp_path / "private")).status == 400
        assert post(submissions=1).status == 400
        assert post(project_token="a" * 64).status == 409
        assert post(source_sha256="b" * 64).status == 400
        assert set(tmp_path.iterdir()) == {root}
        first = json.loads(post().body)
        second = json.loads(post(settings=True, submissions=True, edition_proofs=True, recovery=True).body)
    assert first["output"] != second["output"]
    assert Path(first["output"]).parent == tmp_path.resolve()
    assert first["selected"]["settings"] == []
    assert first["schema_version"] == project_backup.SCHEMA
    assert second["selected"]["settings"] == ["lixity.toml"]
    assert second["edition_proof_count"] == second["submission_count"] == second["recovery_count"] == 0


def test_dashboard_restore_validates_bundle_before_creating_a_fresh_copy(tmp_path):
    from tests.support import LoopbackServer, make_handler, send

    root = tmp_path / "synthetic"
    root.mkdir()
    (root / "draft.md").write_text("Saved manuscript.")
    bundle = tmp_path / "backup"
    project_backup.backup(root, bundle, manuscript="draft.md")
    parent = tmp_path / "copies"
    parent.mkdir()
    handler = make_handler(root)
    with LoopbackServer(handler) as server:
        def restore(**fields):
            return send(server.port, "/api/project-restore", payload={"path": str(bundle), **fields})

        assert restore(output=str(root)).status == 400
        assert restore(parent="relative").status == 400
        assert restore(parent=str(bundle)).status == 400
        assert restore(parent=str(parent / "missing")).status == 400
        assert not list(parent.iterdir())
        direct = send(server.port, "/api/project-open", payload={"path": str(bundle)})
        assert json.loads(direct.body)["code"] == "restore-backup"
        for _ in range(2):
            restored = Path(json.loads(restore(parent=str(parent)).body)["output"])
            assert restored.parent == parent.resolve()
            assert (restored / "draft.md").read_text() == "Saved manuscript."
            assert handler.source_input is None
        (bundle / "files/draft.md").write_text("Damaged.")
        assert restore(parent=str(parent)).status == 400
        assert len(list(parent.iterdir())) == 2


def test_edition_tasks_roundtrip_and_reject_orphans(tmp_path):
    from lixity.submissions import EditionProof, ReviewTasks, SubmissionHistory, TaskChange

    project = tmp_path / "book"
    project.mkdir()
    source = project / "story.md"
    source.write_text("Synthetic manuscript.")
    history = SubmissionHistory(project, source)
    proof = EditionProof(kind="digital", source_sha256="a" * 64, book_sha256="b" * 64, cover_sha256="c" * 64)
    identity = "d" * 64
    history.edition_proof(proof, identity, save=True)
    review = ReviewTasks(kind="digital", source_sha256=proof.source_sha256)
    key = history.review_tasks(review, identity, identity)["receipt_id"]
    review.change = TaskChange(receipt_id=key, task="sample", done=True)
    saved = history.review_tasks(review, identity, identity)
    assert saved["tasks"]["sample"]
    bundle = tmp_path / "backup"
    report = project_backup.backup(project, bundle, manuscript=source.name, include_edition_proofs=True)
    assert report["schema_version"] == "lixity-project-backup/6"
    assert report["edition_proof_count"] == report["edition_task_count"] == 1
    restored = tmp_path / "restored"
    assert project_backup.restore(bundle, restored)["edition_task_count"] == 1
    review.change = None
    copy = SubmissionHistory(restored, restored / source.name)
    assert copy.review_tasks(review, identity, identity) == saved
    (history.proof_directory / f"{key}.json").unlink()
    with pytest.raises(ResearchError):
        project_backup.backup(project, tmp_path / "bad", manuscript=source.name, include_edition_proofs=True)
    assert not (tmp_path / "bad").exists()
