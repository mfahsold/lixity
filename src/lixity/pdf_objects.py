"""Serialize the objects common to Lixity's PDF writers."""

from collections.abc import Iterable


def serialize_pdf_objects(
    objects: Iterable[bytes], *, comment: bytes, root: int, info: int | None = None,
) -> bytes:
    """Write contiguous, one-based objects and their classic cross-reference table."""
    out = bytearray(b"%PDF-1.4\n% " + comment + b"\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode("ascii")
        out += body
        out += b"\nendobj\n"

    xref_at = len(out)
    size = len(offsets) + 1
    out += f"xref\n0 {size}\n".encode("ascii")
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode("ascii")
    info_entry = f" /Info {info} 0 R" if info is not None else ""
    out += (
        f"trailer\n<< /Size {size} /Root {root} 0 R{info_entry} >>\n"
        f"startxref\n{xref_at}\n%%EOF\n"
    ).encode("ascii")
    return bytes(out)
