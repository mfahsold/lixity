"""Dependency evidence describes the packages and bytes the project ships."""

import hashlib
import json
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
from uuid import UUID

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import dependency_inventory as inventory  # noqa: E402


def test_inventory_distinguishes_bundled_code_from_build_packages():
    components = inventory.browser_components(ROOT)
    packages = {component.get("purl") for component in components}
    assert {
        "pkg:npm/%40mermaid-js/tiny@12.4.1", "pkg:npm/preact@11.3.0",
        "pkg:npm/photoswipe@5.4.4", "pkg:npm/htm@3.1.1", "pkg:npm/leaflet@1.9.4",
    } <= packages
    mermaid = next(component for component in components if component["name"] == "tiny")
    assert "pkg:npm/dompurify@3.4.17" in {
        component.get("purl") for component in mermaid["components"]
    }
    editor = next(component for component in components if component["name"] == "codemirror-editor.js")
    embedded = {component["name"] for component in editor["components"]}
    assert "state" in embedded
    assert {"esbuild", "lint", "streamparser"}.isdisjoint(embedded)
    bundle = ROOT / "src/lixity/ui/assets/vendor/codemirror-editor.js"
    assert editor["hashes"] == [{"alg": "SHA-256", "content": hashlib.sha256(bundle.read_bytes()).hexdigest()}]


def test_partition_advisories_accepts_only_unexpired_baseline_entries():
    from datetime import date

    advisories = {
        "dompurify": [
            {"severity": "high", "title": "accepted one", "url": "https://github.com/advisories/GHSA-aaaa-bbbb-cccc"},
            {"severity": "high", "title": "expired one", "url": "https://github.com/advisories/GHSA-dddd-eeee-ffff"},
            {"severity": "low", "title": "unlisted one", "url": "https://github.com/advisories/GHSA-gggg-hhhh-iiii"},
        ],
    }
    accepted = {
        ("dompurify", "GHSA-aaaa-bbbb-cccc"): {"reason": "test", "review_by": "2027-01-01"},
        ("dompurify", "GHSA-dddd-eeee-ffff"): {"reason": "test", "review_by": "2026-01-01"},
        ("dompurify", "GHSA-zzzz-yyyy-xxxx"): {"reason": "stale", "review_by": "2027-01-01"},
    }
    blocking, stale = inventory.partition_advisories(advisories, accepted, date(2026, 12, 11))
    assert [item["title"] for _name, item in blocking] == ["expired one", "unlisted one"]
    assert stale == [("dompurify", "GHSA-zzzz-yyyy-xxxx")]


def test_python_inventory_requires_a_single_runtime_resolution():
    project = {"metadata": {"name": "Lixity", "version": "0.8.2"}, "requested": True}
    dependency = {
        "metadata": {"name": "Typing_Extensions", "version": "4.16.0"},
        "requested": False,
        "download_info": {"archive_info": {"hashes": {"sha256": "a" * 64}}},
    }
    report = {"version": "1", "install": [project, dependency]}
    selected, [component] = inventory.python_resolution(report, "0.8.2")
    assert selected == project
    assert component["purl"] == "pkg:pypi/typing-extensions@4.16.0"
    assert component["hashes"] == [{"alg": "SHA-256", "content": "a" * 64}]
    project["requested_extras"] = ["dev"]
    with pytest.raises(ValueError, match="exactly one Lixity runtime target"):
        inventory.python_resolution(report, "0.8.2")


def test_vendor_catalog_must_cover_every_shipped_vendor_file(tmp_path):
    catalog = tmp_path / "scripts/browser-vendor.json"
    catalog.parent.mkdir()
    catalog.write_text(json.dumps([]), encoding="utf-8")
    asset = tmp_path / "src/lixity/ui/assets/vendor/uncataloged.js"
    asset.parent.mkdir(parents=True)
    asset.write_text("var example = 1;\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"uncataloged\.js"):
        inventory.vendor_packages(tmp_path)


def _git(root: Path, *arguments: str) -> None:
    subprocess.run(  # noqa: S603 - synthetic local Git fixture
        ["git", *arguments], cwd=root, check=True, capture_output=True, text=True,  # noqa: S607
    )


@pytest.fixture
def inventory_source(tmp_path: Path, monkeypatch):
    root = tmp_path / "source"
    files = {
        "src/lixity/_version.py": '__version__ = "0.8.2"\n',
        "pyproject.toml": (
            '[project]\nname = "lixity"\nversion = "0.8.2"\n'
            'readme = "README.rst"\nlicense = "AGPL-3.0-or-later"\n'
            'license-files = ["LICENSE", "licenses/*.txt"]\n'
        ),
        "README.md": "Package readme fallback\n",
        "README.rst": "Declared package readme\n",
        "LICENSE": "Synthetic license\n",
        "licenses/NOTICE.txt": "Synthetic declared license notice\n",
        ".gitattributes": "*.txt text\n",
        "MANIFEST.in": "include README.rst\n",
    }
    for relative, contents in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "--all")
    _git(
        root, "-c", "user.name=Synthetic Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "Synthetic inventory source",
    )
    monkeypatch.setattr(inventory, "browser_components", lambda _root: [])
    report = {
        "version": "1",
        "environment": {
            "python_full_version": "3.12.10", "implementation_name": "cpython",
            "sys_platform": "linux", "platform_machine": "x86_64",
        },
        "install": [
            {"metadata": {"name": "lixity", "version": "0.8.2"}, "requested": True},
            {"metadata": {"name": "rich", "version": "15.0.0"}, "requested": False},
        ],
    }
    return root, report


@pytest.mark.parametrize("relative", [
    "README.md", "README.rst", "LICENSE", "licenses/NOTICE.txt", ".gitattributes", "MANIFEST.in",
])
def test_inventory_provenance_detects_package_metadata_mutations(inventory_source, relative: str) -> None:
    root, report = inventory_source
    target = root / relative
    target.write_bytes(target.read_bytes() + b"\nsynthetic mutation\n")

    bom, _ = inventory.create_sbom(root, report, None)
    properties = {item["name"]: item["value"] for item in bom["metadata"]["properties"]}
    assert properties["lixity:source:working-tree"] == "modified"

    source_sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True,  # noqa: S607 - synthetic local Git fixture
    ).strip()
    with pytest.raises(ValueError, match="explicit source SHA requires unchanged"):
        inventory.create_sbom(root, report, source_sha)


@pytest.fixture
def release_installation_report(tmp_path):
    version = inventory.source_version(ROOT)
    wheel = tmp_path / f"lixity-{version}-py3-none-any.whl"
    sdist = tmp_path / f"lixity-{version}.tar.gz"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("lixity/__init__.py", "# release fixture\n")
    with tarfile.open(sdist, "w:gz"):
        pass
    (tmp_path / "SHA256SUMS").write_text("".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
        for path in (wheel, sdist)
    ), encoding="utf-8")
    return {
        "version": "1",
        "environment": {
            "python_full_version": "3.12.10", "implementation_name": "cpython",
            "sys_platform": "linux", "platform_machine": "x86_64",
        },
        "install": [
            {
                "metadata": {"name": "lixity", "version": version}, "requested": True,
                "download_info": {"archive_info": {"hashes": {"sha256": hashlib.sha256(wheel.read_bytes()).hexdigest()}}},
            },
            {"metadata": {"name": "rich", "version": "15.0.0"}, "requested": False},
        ],
    }


def test_release_inventory_has_cyclonedx_serial_for_attestation(tmp_path, release_installation_report):
    bom, _ = inventory.create_sbom(ROOT, release_installation_report, None, tmp_path)
    serial = UUID(bom["serialNumber"])
    assert (bom["bomFormat"], bom["specVersion"], bom["serialNumber"]) == ("CycloneDX", "1.6", serial.urn)
    assert serial.version == 4


def test_release_inventory_rejects_pip_report_for_different_wheel(tmp_path, release_installation_report):
    release_installation_report["install"][0]["download_info"]["archive_info"]["hashes"]["sha256"] = "a" * 64
    with pytest.raises(ValueError, match="not resolved from the exact release wheel"):
        inventory.create_sbom(ROOT, release_installation_report, None, tmp_path)
