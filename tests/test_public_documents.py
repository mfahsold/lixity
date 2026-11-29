"""Documentation tools share one boundary for reserved local material."""

from pathlib import Path

import pytest

from scripts.public_documents import is_public_document_path, iter_public_documents

PRIVATE_DOCUMENTS = (
    "private/notes.md",
    "guides/Confidential/notes.html",
    "research/SECRETS/notes.txt",
    "research/credentials.json",
    "research/CrEdEnTiAlS-local/settings.html",
    "research/client_secret.json",
    "research/CLIENT_SECRET_DEMO.json",
)
PUBLIC_DOCUMENTS = (
    "guides/private-writing.md",
    "research/client-secret.json",
    "research/client_secret_notes.txt",
    "guides/public.HTML",
)


def _document_tree(root: Path) -> tuple[Path, set[Path], set[Path]]:
    docs = root / "docs"
    private = set()
    public = set()
    for relative in (*PRIVATE_DOCUMENTS, *PUBLIC_DOCUMENTS):
        path = docs / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The current release is **v1.0.0**.\n", encoding="utf-8")
        (private if relative in PRIVATE_DOCUMENTS else public).add(path)
    return docs, private, public


def test_public_document_iterator_prunes_case_insensitive_reserved_paths(tmp_path, monkeypatch):
    docs, private, public = _document_tree(tmp_path)
    visited = []
    original_iterdir = Path.iterdir

    def guarded_iterdir(directory):
        try:
            relative = directory.relative_to(docs)
        except ValueError:
            pass
        else:
            visited.append(relative)
            assert is_public_document_path(relative)
        return original_iterdir(directory)

    monkeypatch.setattr(Path, "iterdir", guarded_iterdir)
    found = set(iter_public_documents(docs, suffixes=(".md", ".html", ".txt", ".json")))
    assert found == public
    assert not found & private
    assert all(is_public_document_path(Path(relative)) for relative in PUBLIC_DOCUMENTS)
    assert not any(is_public_document_path(Path(relative)) for relative in PRIVATE_DOCUMENTS)


def test_public_document_iterator_rejects_symlinked_roots_and_files(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    private = tmp_path / "private.md"
    private.write_text("private", encoding="utf-8")
    try:
        (docs / "linked.md").symlink_to(private)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks unavailable on this platform")
    assert list(iter_public_documents(docs, suffixes=(".md",))) == []

    linked_root = tmp_path / "linked-docs"
    try:
        linked_root.symlink_to(docs, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks unavailable on this platform")
    with pytest.raises(ValueError, match="source root must not be a symlink"):
        list(iter_public_documents(linked_root, suffixes=(".md",)))


def test_current_version_scan_does_not_read_or_report_private_documents(tmp_path, monkeypatch):
    from scripts import sync_docs

    docs, private, public = _document_tree(tmp_path)
    original_read_text = Path.read_text

    def guarded_read_text(path, *args, **kwargs):
        if path in private:
            raise AssertionError(f"private documentation was read: {path.relative_to(docs)}")
        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", guarded_read_text)
    scanned = {path for path in public if path.suffix.casefold() in {".md", ".html", ".txt"}}
    assert set(sync_docs.current_doc_files(tmp_path)) == scanned
    findings = sync_docs.find_version_drift("2.0.0", root=tmp_path)
    assert len(findings) == len(scanned)
    assert {finding.split(":", 1)[0] for finding in findings} == {
        path.relative_to(tmp_path).as_posix() for path in scanned
    }
    assert all(path.relative_to(docs).as_posix() not in finding for path in private for finding in findings)
