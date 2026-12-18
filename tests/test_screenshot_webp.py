"""Screenshot capture stages PNG input for reviewed WebP output."""

import struct
from pathlib import Path

import pytest

from scripts import make_screenshots
from scripts.make_screenshots import _queue_capture, _reviewed_capture_name


def test_webp_capture_uses_png_staging_and_keeps_reviewed_name(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("scripts.make_screenshots.WORK_DIR", tmp_path)
    monkeypatch.setattr("scripts.make_screenshots.CAPTURES", [])
    import scripts.make_screenshots as screenshots

    _queue_capture(tmp_path / "input.html", tmp_path / "dashboard-dossier-photo.webp", 100, 100)
    capture = screenshots.CAPTURES[0]
    assert Path(str(capture["target"])).suffix == ".png"
    assert _reviewed_capture_name(capture) == "dashboard-dossier-photo.webp"


def _png(width: int, height: int) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\0" * 8 + struct.pack(">II", width, height)


@pytest.mark.parametrize("source", [
    "../screenshots/review%20image.png?rev=2&amp;size=large#preview",
    "https://lixity.de/screenshots/review%20image.png?rev=2&amp;size=large#preview",
])
def test_embedded_image_sizes_use_only_the_decoded_url_path(tmp_path, monkeypatch, source):
    docs = tmp_path / "docs"
    (docs / "screenshots").mkdir(parents=True)
    (docs / "screenshots/review image.png").write_bytes(_png(640, 480))
    document = docs / "guides/review.html"
    document.parent.mkdir()
    document.write_text(f'<html><head></head><body><img src="{source}" width="1" height="2"></body></html>',
                        encoding="utf-8")
    monkeypatch.setattr(make_screenshots, "BASE_DIR", tmp_path)

    assert make_screenshots.sync_embedded_image_sizes() == 1
    updated = document.read_text(encoding="utf-8")
    assert f'src="{source}"' in updated
    assert 'width="640"' in updated and 'height="480"' in updated


def test_embedded_image_size_rejects_an_encoded_path_escape(tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    document = docs / "guides/review.html"
    document.parent.mkdir(parents=True)
    source = "../screenshots/%2e%2e/%2e%2e/private/review%20image.png?rev=2#preview"
    markup = f'<img src="{source}" width="1" height="2">'
    document.write_text(markup, encoding="utf-8")
    outside = tmp_path / "private/review image.png"
    outside.parent.mkdir()
    outside.write_bytes(_png(640, 480))
    original_open = Path.open

    def guarded_open(path, *args, **kwargs):
        if path == outside:
            raise AssertionError("image path escaped the documentation root")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded_open)
    monkeypatch.setattr(make_screenshots, "BASE_DIR", tmp_path)
    assert make_screenshots.sync_embedded_image_sizes() == 0
    assert document.read_text(encoding="utf-8") == markup


def test_embedded_image_sync_does_not_read_or_modify_private_documents(tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    (docs / "screenshots").mkdir(parents=True)
    (docs / "screenshots/review image.png").write_bytes(_png(640, 480))
    public = docs / "guides/public.html"
    public.parent.mkdir()
    public.write_text('<img src="../screenshots/review%20image.png" width="1" height="2">', encoding="utf-8")
    private_paths = {
        docs / "private/notes.html",
        docs / "guides/Confidential/notes.html",
        docs / "research/CrEdEnTiAlS-local/notes.html",
        docs / "research/SECRETS/notes.html",
    }
    original = '<img src="../screenshots/review%20image.png" width="1" height="2">'
    for path in private_paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(original, encoding="utf-8")
    original_read_text = Path.read_text

    def guarded_read_text(path, *args, **kwargs):
        if path in private_paths:
            raise AssertionError(f"private document was read: {path.relative_to(docs)}")
        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", guarded_read_text)
    monkeypatch.setattr(make_screenshots, "BASE_DIR", tmp_path)
    assert make_screenshots.sync_embedded_image_sizes() == 1
    assert 'width="640"' in public.read_text(encoding="utf-8")
    assert all(path.read_bytes() == original.encode() for path in private_paths)


def test_lazy_guide_preview_reserves_the_encoded_webp_dimensions(tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    (docs / "screenshots").mkdir(parents=True)
    (docs / "guides").mkdir()
    image = docs / "screenshots/preview.webp"
    image.write_bytes(b"RIFF" + bytes(4) + b"WEBPVP8 " + bytes(7) + b"\x9d\x01\x2a" + struct.pack("<HH", 1668, 1549))
    guide = docs / "guides/research.html"
    guide.write_text('<img src="../screenshots/preview.webp" width="1698" height="1549" loading="lazy">', encoding="utf-8")
    monkeypatch.setattr(make_screenshots, "BASE_DIR", tmp_path)

    assert make_screenshots.sync_embedded_image_sizes() == 1
    assert 'width="1668" height="1549"' in guide.read_text(encoding="utf-8")
    assert make_screenshots.sync_embedded_image_sizes() == 0
