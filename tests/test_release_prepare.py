"""Release preparation drafts claims honestly and reports partial local edits."""

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

GIT = shutil.which("git")
SCRIPT = Path(__file__).resolve().parents[1] / "scripts/prepare_release.py"


@pytest.fixture
def prepare_script(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("prepare_release", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    assert GIT is not None
    subprocess.run([GIT, "init", "-q"], cwd=tmp_path, check=True)  # noqa: S603 - fixed Git fixture
    version = tmp_path / "src/lixity/_version.py"
    version.parent.mkdir(parents=True)
    version.write_text('__version__ = "0.3.0"\n')
    return module


@pytest.mark.parametrize("version", ["0.9.5", "0.10.0", "0.3.0"])
def test_current_preview_line_versions_are_accepted(prepare_script, version):
    assert prepare_script.validate_version(version) == tuple(
        int(part) for part in version.split(".")
    )


@pytest.mark.parametrize("version", ["1.0.0", "1.25.0", "2.0.0", "3.0.1"])
def test_burned_historical_lines_are_rejected(prepare_script, version):
    with pytest.raises(ValueError, match="burned"):
        prepare_script.validate_version(version)


def test_stable_line_requires_the_gates_confirmation(prepare_script):
    with pytest.raises(ValueError, match="stable gate"):
        prepare_script.validate_version("4.0.0")
    assert prepare_script.validate_version(
        "4.0.0", stable_gates_confirmed=True
    ) == (4, 0, 0)


def test_main_rejects_a_burned_line_without_touching_the_version_file(
        prepare_script, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "2.0.0"])
    assert prepare_script.main() == 1
    assert "burned" in capsys.readouterr().err
    version_file = prepare_script.ROOT / "src/lixity/_version.py"
    assert version_file.read_text() == '__version__ = "0.3.0"\n'


def test_new_notes_mark_publication_and_verification_pending(prepare_script):
    notes = prepare_script.scaffold_release_notes("0.3.1").read_text()
    assert "Pending release" in notes
    assert "Verification (pending)" in notes
    assert "Publication (pending)" in notes
    assert "Released on" not in notes
    assert "passing" not in notes
    assert "Continuous manuscript reader" not in notes


def test_existing_reviewed_notes_are_preserved(prepare_script):
    target = prepare_script.ROOT / "docs/releases/v0.3.1.md"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"# Reviewed release\n\nActual reviewed changes.\n")
    assert prepare_script.scaffold_release_notes("0.3.1") == target
    assert target.read_bytes() == b"# Reviewed release\n\nActual reviewed changes.\n"


def test_preparation_keeps_release_pending_until_an_explicit_date(
        prepare_script, monkeypatch):
    root = prepare_script.ROOT
    base = "https://github.com/example/lixity/compare/"
    changelog = root / "CHANGELOG.md"
    changelog.write_text(
        "# Changelog\n\n## [Unreleased]\n\n- Candidate change.\n\n"
        "## [0.8.2] - 2026-11-16\n\n- Previous release.\n\n"
        "## [3.0.1] - 2026-10-11\n\n- Historical release before reset.\n\n"
        f"[Unreleased]: {base}v0.8.2...HEAD\n"
        f"[0.8.2]: {base}v0.8.1...v0.8.2\n"
    )
    citation = root / "CITATION.cff"
    citation.write_text('version: "0.8.2"\ndate-released: "2026-11-16"\nauthors: []\n')
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    from sync_docs import check_or_sync_files

    def sync_citation():
        check_or_sync_files("0.9.0", root=root)

    monkeypatch.setattr(prepare_script, "run_sync", sync_citation)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "0.9.0"])
    assert prepare_script.main() == 0
    pending = changelog.read_text()
    assert "## [Unreleased]\n\n## [0.9.0] - Pending release\n\n- Candidate change." in pending
    assert f"[Unreleased]: {base}v0.8.2...HEAD" in pending
    assert f"[0.9.0]: {base}v0.8.2...HEAD" in pending
    assert citation.read_text() == 'version: "0.9.0"\nauthors: []\n'
    assert prepare_script.main() == 0 and changelog.read_text() == pending

    notes = root / "docs/releases/v0.9.0.md"
    notes.write_text("# Reviewed release notes\n")
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "0.9.0", "--release-date", "2026-11-30"])
    assert prepare_script.main() == 0
    finalized = changelog.read_text()
    assert "## [0.9.0] - 2026-11-30\n\n- Candidate change." in finalized
    assert f"[Unreleased]: {base}v0.9.0...HEAD" in finalized
    assert f"[0.9.0]: {base}v0.8.2...v0.9.0" in finalized
    assert citation.read_text() == 'version: "0.9.0"\ndate-released: "2026-11-30"\nauthors: []\n'
    assert notes.read_text() == "# Reviewed release notes\n"
    assert prepare_script.main() == 0 and changelog.read_text() == finalized


def test_invalid_release_date_leaves_source_and_notes_alone(prepare_script, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "0.9.0", "--release-date", "2026-02-30"])
    assert prepare_script.main() == 1
    assert "release date must use YYYY-MM-DD" in capsys.readouterr().err
    root = prepare_script.ROOT
    assert (root / "src/lixity/_version.py").read_text() == '__version__ = "0.3.0"\n'
    assert not (root / "docs/releases/v0.9.0.md").exists()


def test_existing_historical_tag_blocks_preparation_before_edits(prepare_script, monkeypatch, capsys):
    root = prepare_script.ROOT
    subprocess.run(  # noqa: S603 - fixed Git fixture
        [GIT, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", "Synthetic history"],
        cwd=root, check=True,
    )
    subprocess.run([GIT, "-c", "tag.gpgSign=false", "tag", "v0.9.0"], cwd=root, check=True)  # noqa: S603 - fixed Git fixture
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "0.9.0"])
    assert prepare_script.main() == 1
    assert "Git tag v0.9.0 already exists" in capsys.readouterr().err
    assert (root / "src/lixity/_version.py").read_text() == '__version__ = "0.3.0"\n'
    assert not (root / "docs/releases/v0.9.0.md").exists()


@pytest.mark.parametrize("error_type", [OSError, RuntimeError])
def test_sync_failure_lists_edits_already_made(
        prepare_script, monkeypatch, capsys, error_type):
    root = prepare_script.ROOT
    readme = root / "README.md"
    readme.write_text("previous version pin\n")
    (root / "CHANGELOG.md").write_text("## [Unreleased]\n\n- Candidate change.\n")

    def partial_sync():
        readme.write_text("partially synchronized pin\n")
        raise error_type("synthetic sync failure")

    monkeypatch.setattr(prepare_script, "run_sync", partial_sync)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "0.3.1"])
    assert prepare_script.main() == 1
    error = capsys.readouterr().err
    assert "synthetic sync failure" in error
    assert "Changes already made" in error
    assert "src/lixity/_version.py" in error
    assert "docs/releases/v0.3.1.md" in error
    assert "README.md" in error
    assert "CHANGELOG.md" in error
    assert "not rolled back" in error
    assert readme.read_text() == "partially synchronized pin\n"


def test_run_sync_invokes_all_doc_generators_for_root(prepare_script, monkeypatch, capsys):
    root = prepare_script.ROOT
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    import sync_docs

    calls: list[tuple[str, bool, Path | None]] = []

    def make_module(name, fn_name, *, check_result=None):
        import types
        mod = types.ModuleType(name)
        def fn(*args, check_only=False, root=None, **_kwargs):
            calls.append((name, check_only, root))
            if check_only and check_result is not None:
                return list(check_result)
            return []
        setattr(mod, fn_name, fn)
        return mod

    monkeypatch.setitem(sys.modules, "check_release", type("M", (), {"source_version": staticmethod(lambda r: "0.3.0")})())
    monkeypatch.setattr(sync_docs, "check_or_sync_files", make_module("sync_docs", "check_or_sync_files").check_or_sync_files)
    monkeypatch.setitem(sys.modules, "build_blog_feed", make_module("build_blog_feed", "build"))
    monkeypatch.setitem(sys.modules, "build_public_site", make_module("build_public_site", "build"))
    monkeypatch.setitem(sys.modules, "build_metric_reference", make_module("build_metric_reference", "build"))

    prepare_script.run_sync()
    assert "Documentation already synchronized" in capsys.readouterr().out
    assert calls == [
        ("sync_docs", False, root),
        ("build_blog_feed", False, root),
        ("build_public_site", False, root),
        ("build_metric_reference", False, root),
        ("sync_docs", True, root),
        ("build_blog_feed", True, root),
        ("build_public_site", True, root),
        ("build_metric_reference", True, root),
    ]

    monkeypatch.setitem(sys.modules, "build_public_site", make_module("build_public_site", "build", check_result=["index.html"]))
    with pytest.raises(RuntimeError, match=r"index\.html"):
        prepare_script.run_sync()


def test_preparation_snapshot_tracks_feed_without_reading_private_documents(
        prepare_script, monkeypatch, capsys):
    root = prepare_script.ROOT
    feed = root / "docs/blog/feed.xml"
    feed.parent.mkdir(parents=True)
    feed.write_bytes(b"<feed>previous public bytes</feed>\n")
    public = root / "docs/guides/public.html"
    public.parent.mkdir(parents=True)
    public.write_bytes(b"<html>public fixture</html>\n")
    private_paths = {
        root / "docs/private/notes.md",
        root / "docs/guides/Confidential/notes.html",
        root / "docs/research/SECRETS/notes.txt",
        root / "docs/research/credentials.json",
        root / "docs/research/CLIENT_SECRET_DEMO.json",
    }
    for path in private_paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"private fixture\n")
    original_read_bytes = Path.read_bytes

    def guarded_read_bytes(path):
        if path in private_paths:
            raise AssertionError(f"private documentation was read: {path.relative_to(root)}")
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", guarded_read_bytes)
    before = prepare_script.preparation_snapshot("0.3.1")
    assert before[feed] == b"<feed>previous public bytes</feed>\n"
    assert before[public] == b"<html>public fixture</html>\n"
    assert not private_paths & before.keys()

    feed.write_bytes(b"<feed>changed public bytes</feed>\n")
    for path in private_paths:
        path.write_bytes(b"changed private fixture\n")
    prepare_script.report_partial_changes(before)
    error = capsys.readouterr().err
    assert "docs/blog/feed.xml" in error
    assert all(path.relative_to(root).as_posix() not in error for path in private_paths)


def test_desktop_manifest_preserves_recorded_date_unless_explicitly_replaced(prepare_script):
    metainfo = prepare_script.ROOT / "desktop/packaging/linux/io.github.mfahsold.Lixity.metainfo.xml"
    metainfo.parent.mkdir(parents=True)
    original = (
        "<component>\n  <releases>\n"
        '    <release version="0.10.0" date="2026-11-23">\n'
        '      <url type="details">https://github.com/mfahsold/lixity/releases/tag/v0.10.0</url>\n'
        "    </release>\n"
        "  </releases>\n</component>\n"
    )
    metainfo.write_text(original, encoding="utf-8")

    prepare_script.update_desktop_manifests("0.10.0")
    assert metainfo.read_text(encoding="utf-8") == original

    prepare_script.update_desktop_manifests("0.10.0", release_date="2026-12-01")
    dated = metainfo.read_text(encoding="utf-8")
    assert '<release version="0.10.0" date="2026-12-01">' in dated
    prepare_script.update_desktop_manifests("0.10.0")
    assert metainfo.read_text(encoding="utf-8") == dated


def test_prepare_release_synchronizes_desktop_manifests(prepare_script):
    root = prepare_script.ROOT
    (root / "desktop/src-tauri").mkdir(parents=True)
    (root / "desktop/packaging/linux").mkdir(parents=True)
    cargo = root / "desktop/Cargo.toml"
    cargo.write_text('[workspace.package]\nversion = "0.9.1"\nedition = "2021"\n', encoding="utf-8")
    lock = root / "desktop/Cargo.lock"
    locked = 'version = 4\n\n[[package]]\nname = "lixity-desktop"\nversion = "0.9.1"\n\n' \
             '[[package]]\nname = "dependency"\nversion = "0.9.1"\n'
    lock.write_text(locked, encoding="utf-8")
    tauri = root / "desktop/src-tauri/tauri.conf.json"
    tauri.write_text('{\n  "productName": "Lixity",\n  "version": "0.9.1"\n}\n', encoding="utf-8")
    metainfo = root / "desktop/packaging/linux/io.github.mfahsold.Lixity.metainfo.xml"
    metainfo.write_text(
        "<component>\n  <releases>\n"
        '    <release version="0.9.1" date="2026-11-23">\n'
        '      <url type="details">https://github.com/mfahsold/lixity/releases/tag/v0.9.1</url>\n'
        "    </release>\n"
        "  </releases>\n</component>\n",
        encoding="utf-8",
    )

    prepare_script.update_desktop_manifests("0.10.0")
    assert 'version = "0.10.0"' in cargo.read_text(encoding="utf-8")
    assert lock.read_text(encoding="utf-8") == locked.replace('version = "0.9.1"', 'version = "0.10.0"', 1)
    assert '"version": "0.10.0"' in tauri.read_text(encoding="utf-8")
    xml_pending = metainfo.read_text(encoding="utf-8")
    assert '<release version="0.10.0">' in xml_pending
    assert '<release version="0.9.1" date="2026-11-23">' in xml_pending

    # Recording an explicit release date updates the existing 0.10.0 entry idempotently.
    prepare_script.update_desktop_manifests("0.10.0", release_date="2026-12-01")
    xml_dated = metainfo.read_text(encoding="utf-8")
    assert xml_dated.count('version="0.10.0"') == 1
    assert '<release version="0.10.0" date="2026-12-01">' in xml_dated
