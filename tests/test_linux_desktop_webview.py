"""Check that the optional WebKitGTK smoke rejects an unpainted capture."""

from types import SimpleNamespace

from desktop.scripts.smoke_linux_webview import _has_painted_detail, _has_returned_highlight


def test_graphical_smoke_requires_paints_inside_pixels():
    white_pixel = bytes([255, 255, 255])
    black_pixel = bytes([0, 0, 0])
    padding = bytes(4)
    white_row = white_pixel * 4 + padding
    pixels = white_row * 4
    pixbuf = SimpleNamespace(
        get_pixels=lambda: pixels,
        get_n_channels=lambda: 3,
        get_rowstride=lambda: 16,
        get_width=lambda: 4,
        get_height=lambda: 4,
    )

    assert not _has_painted_detail(pixbuf)
    pixels = (black_pixel + white_pixel * 3 + padding) + white_row * 3
    assert not _has_painted_detail(pixbuf)
    pixels = (black_pixel * 2 + white_pixel * 2 + padding) * 4
    assert _has_painted_detail(pixbuf)


def test_return_highlight_requires_a_row_of_highlight_pixels():
    tint = bytes([252, 232, 230])
    white = bytes([255, 255, 255])
    row_padding = bytes(4)
    pixels = (tint * 10 + white * 10 + row_padding) * 2
    pixbuf = SimpleNamespace(
        get_pixels=lambda: pixels,
        get_n_channels=lambda: 3,
        get_rowstride=lambda: 64,
        get_width=lambda: 20,
        get_height=lambda: 2,
    )
    assert not _has_returned_highlight(pixbuf)
    pixels = tint * 20 + row_padding + white * 20 + row_padding
    assert _has_returned_highlight(pixbuf)
    dark_tint = bytes([63, 15, 13])
    pixels = dark_tint * 20 + row_padding + white * 20 + row_padding
    assert _has_returned_highlight(pixbuf)
