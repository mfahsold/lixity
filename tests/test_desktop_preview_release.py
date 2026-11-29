"""Immutable desktop previews bind release assets and generated docs to one run."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from desktop.scripts import verify_desktop_artifacts as verifier
from scripts import desktop_downloads

VERSION = "0.9.3"
TAG = f"desktop-preview-v{VERSION}-12345"
SOURCE = "a" * 40
RUN_ID = 123456789


@pytest.fixture
def preview_candidate(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "checkout"
    package = root / "src" / "lixity"
    package.mkdir(parents=True)
    (package / "_version.py").write_text(f'__version__ = "{VERSION}"\n', encoding="utf-8")
    candidate = tmp_path / "candidate"
    prototypes = {
        "aarch64-apple-darwin": {"dmg/Lixity_0.9.3_aarch64.dmg": b"x\x01"},
        "x86_64-apple-darwin": {"dmg/Lixity_0.9.3_x64.dmg": b"x\x01"},
        "x86_64-pc-windows-msvc": {
            "msi/Lixity_0.9.3_x64_de-DE.msi": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
            "msi/Lixity_0.9.3_x64_en-US.msi": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
            "nsis/Lixity_0.9.3_x64-setup.exe": b"MZ",
        },
        "x86_64-unknown-linux-gnu": {
            "deb/Lixity_0.9.3_amd64.deb": b"!<arch>\n",
            "appimage/Lixity_0.9.3_amd64.AppImage": b"\x7fELF",
        },
    }
    for target, entries in prototypes.items():
        bundle = tmp_path / target
        for name, signature in entries.items():
            path = bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(signature.ljust(512, b"\0"))
        assert verifier.main([
            str(bundle), "--target", target, "--out-dir", str(candidate), "--copy-to", str(candidate),
        ]) == 0
    artifacts = verifier.load_verified_artifacts(candidate)
    (candidate / verifier.DESKTOP_CHECKSUMS).write_bytes(verifier.desktop_checksums(artifacts))
    return root, candidate


def _release(candidate: Path) -> dict:
    artifacts = verifier.load_verified_artifacts(candidate)
    names = {item.filename for item in artifacts} | {
        verifier.DESKTOP_CHECKSUMS, *verifier.PUBLIC_INSTALLER_MANIFESTS,
    }
    assets = []
    for name in sorted(names):
        path = candidate / name
        assets.append({
            "name": name,
            "size": path.stat().st_size,
            "digest": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
            "state": "uploaded",
            "browser_download_url": f"{desktop_downloads.RELEASES}/download/{TAG}/{name}",
        })
    return {
        "tag_name": TAG,
        "html_url": f"{desktop_downloads.RELEASES}/tag/{TAG}",
        "target_commitish": SOURCE,
        "draft": False,
        "prerelease": True,
        "immutable": True,
        "published_at": "2026-11-29T12:00:00Z",
        "assets": assets,
    }


def _run_artifacts() -> dict:
    expirations = {
        "aarch64-apple-darwin": "2026-12-26T15:58:56Z",
        "x86_64-apple-darwin": "2026-12-27T15:58:56Z",
        "x86_64-pc-windows-msvc": "2026-12-28T15:58:56Z",
        "x86_64-unknown-linux-gnu": "2026-12-29T15:58:56Z",
    }
    entries = []
    for index, (target, name) in enumerate(desktop_downloads.TEST_ARTIFACT_NAMES.items(), start=101):
        entries.append({
            "id": index,
            "name": name,
            "expired": False,
            "expires_at": expirations[target],
            "workflow_run": {"id": RUN_ID, "head_sha": SOURCE},
        })
    entries.append({
        "id": 105,
        "name": desktop_downloads.TEST_BUNDLE_ARTIFACT_NAME,
        "expired": False,
        "expires_at": "2026-12-30T15:58:56Z",
        "workflow_run": {"id": RUN_ID, "head_sha": SOURCE},
    })
    entries.append({
        "id": 106,
        "name": f"lixity-desktop-preview-docs-{RUN_ID}-1",
        "expired": False,
        "expires_at": "2026-12-30T15:58:56Z",
        "workflow_run": {"id": RUN_ID, "head_sha": SOURCE},
    })
    return {"total_count": len(entries), "artifacts": entries}


def test_preview_record_binds_exact_release_assets_run_and_expiration(preview_candidate, tmp_path):
    root, candidate = preview_candidate
    release = _release(candidate)
    run_artifacts = _run_artifacts()

    preview_tag, artifacts = desktop_downloads.verify_preview_release(
        release, candidate, SOURCE, SOURCE, root=root,
    )
    record = desktop_downloads.record_preview_build(
        release, run_artifacts, candidate, SOURCE, SOURCE, RUN_ID, root=root,
    )

    assert preview_tag == TAG
    assert len(artifacts) == 7
    assert record["preview_release_tag"] == TAG
    assert record["tag"] == f"v{VERSION}"
    assert record["commit"] == SOURCE
    assert record["run_id"] == RUN_ID
    assert record["expires_at"] == "2026-12-26T15:58:56Z"
    assert record["artifacts"] == {
        "aarch64-apple-darwin": 101,
        "x86_64-apple-darwin": 102,
        "x86_64-pc-windows-msvc": 103,
        "x86_64-unknown-linux-gnu": 104,
    }
    assert {item["filename"] for item in record["installers"]} == {item.filename for item in artifacts}
    output = tmp_path / "desktop-test-build.json"
    desktop_downloads.write_test_build(record, output)
    assert json.loads(output.read_text(encoding="utf-8")) == record


@pytest.mark.parametrize(("field", "value"), (
    ("tag_name", f"desktop-preview-v{VERSION}"),
    ("tag_name", f"desktop-preview-v{VERSION}-preview"),
    ("tag_name", f"desktop-preview-v{VERSION}-0"),
    ("tag_name", "desktop-preview-v0.9.4-12345"),
    ("html_url", f"{desktop_downloads.RELEASES}/tag/other"),
    ("target_commitish", "b" * 40),
    ("draft", True),
    ("prerelease", False),
    ("immutable", False),
    ("published_at", None),
))
def test_preview_verification_rejects_wrong_identity_or_mutable_state(preview_candidate, field, value):
    root, candidate = preview_candidate
    release = {**_release(candidate), field: value}

    with pytest.raises(ValueError, match="immutable numeric-suffix preview"):
        desktop_downloads.verify_preview_release(release, candidate, SOURCE, SOURCE, root=root)


def test_preview_verification_requires_the_tag_to_resolve_to_the_source_commit(preview_candidate):
    root, candidate = preview_candidate

    with pytest.raises(ValueError, match="tag commit differs"):
        desktop_downloads.verify_preview_release(
            _release(candidate), candidate, SOURCE, "b" * 40, root=root,
        )


@pytest.mark.parametrize("change", ("missing", "extra", "digest", "size", "state", "url", "duplicate"))
def test_preview_verification_requires_the_exact_published_asset_set(preview_candidate, change):
    root, candidate = preview_candidate
    release = _release(candidate)
    assets = release["assets"]
    if change == "missing":
        assets.pop()
    elif change == "extra":
        assets.append({**assets[0], "name": "unexpected.txt"})
    elif change == "digest":
        assets[0]["digest"] = "sha256:" + "0" * 64
    elif change == "size":
        assets[0]["size"] += 1
    elif change == "state":
        assets[0]["state"] = "new"
    elif change == "url":
        assets[0]["browser_download_url"] = assets[0]["browser_download_url"].replace(TAG, "other")
    else:
        assets.append(copy.deepcopy(assets[0]))

    with pytest.raises(ValueError):
        desktop_downloads.verify_preview_release(release, candidate, SOURCE, SOURCE, root=root)


@pytest.mark.parametrize("change", (
    "total", "name", "bundle", "duplicate_id", "bool_id", "expired", "expiration", "run", "source",
))
def test_preview_record_requires_exact_actions_artifact_metadata(preview_candidate, change):
    root, candidate = preview_candidate
    run_artifacts = _run_artifacts()
    entry = run_artifacts["artifacts"][0]
    if change == "total":
        run_artifacts["total_count"] = 3
    elif change == "name":
        entry["name"] = "Lixity-Desktop-Unknown"
    elif change == "bundle":
        run_artifacts["artifacts"] = [
            item for item in run_artifacts["artifacts"]
            if item["name"] != desktop_downloads.TEST_BUNDLE_ARTIFACT_NAME
        ]
        run_artifacts["total_count"] = len(run_artifacts["artifacts"])
    elif change == "duplicate_id":
        run_artifacts["artifacts"][1]["id"] = entry["id"]
    elif change == "bool_id":
        entry["id"] = True
    elif change == "expired":
        entry["expired"] = "unknown"
    elif change == "expiration":
        entry["expires_at"] = "2026-02-30T15:58:56Z"
    elif change == "run":
        entry["workflow_run"]["id"] = RUN_ID + 1
    else:
        entry["workflow_run"]["head_sha"] = "b" * 40

    with pytest.raises(ValueError):
        desktop_downloads.record_preview_build(
            _release(candidate), run_artifacts, candidate, SOURCE, SOURCE, RUN_ID, root=root,
        )


def test_preview_record_retains_expired_archive_metadata_for_a_non_expiring_release(preview_candidate):
    root, candidate = preview_candidate
    run_artifacts = _run_artifacts()
    run_artifacts["artifacts"][0]["expired"] = True
    run_artifacts["artifacts"][0]["expires_at"] = "2026-01-01T00:00:00Z"

    record = desktop_downloads.record_preview_build(
        _release(candidate), run_artifacts, candidate, SOURCE, SOURCE, RUN_ID, root=root,
    )

    assert record["expires_at"] == "2026-01-01T00:00:00Z"
    assert record["preview_release_tag"] == TAG


def test_preview_record_write_is_atomic_and_validated(preview_candidate, tmp_path):
    root, candidate = preview_candidate
    record = desktop_downloads.record_preview_build(
        _release(candidate), _run_artifacts(), candidate, SOURCE, SOURCE, RUN_ID, root=root,
    )
    output = tmp_path / "desktop-test-build.json"
    output.write_text("previous record\n", encoding="utf-8")
    invalid = {**record, "preview_release_tag": "desktop-preview-v0.9.4-12345"}

    with pytest.raises(ValueError, match="matching desktop-preview"):
        desktop_downloads.write_test_build(invalid, output)
    assert output.read_text(encoding="utf-8") == "previous record\n"

    for suffix in ("-0", "-01", "-preview"):
        with pytest.raises(ValueError, match="matching desktop-preview"):
            desktop_downloads.validate_test_build({
                **record, "preview_release_tag": f"desktop-preview-v{VERSION}{suffix}",
            })


def test_public_home_generator_uses_the_exact_recorded_preview_tag(preview_candidate):
    from scripts import build_public_site

    root, candidate = preview_candidate
    record = desktop_downloads.record_preview_build(
        _release(candidate), _run_artifacts(), candidate, SOURCE, SOURCE, RUN_ID, root=root,
    )
    path = root / desktop_downloads.TEST_BUILD
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(record), encoding="utf-8")

    assert build_public_site.preview_release_tag(root, VERSION) == TAG


def test_rendered_homepages_replace_the_unsuffixed_preview_placeholder(monkeypatch):
    from scripts import build_public_site

    monkeypatch.setattr(build_public_site, "preview_release_tag", lambda _root, _version: TAG)
    pages = build_public_site.render_pages()

    assert len(pages) == 7
    for page in pages.values():
        assert f"/releases/tag/{TAG}" in page
        assert f"/releases/tag/desktop-preview-v{VERSION}\"" not in page
