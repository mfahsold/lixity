"""Minimal project-language NDA drafts; no recipient registry or agreement storage."""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass
from datetime import date as CalendarDate
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import load_project_config, validate_author_name
from .io import FileSizeLimitError, FileUtils
from .nda_templates import NDA_DOCUMENT_LABELS, NDA_TEMPLATES
from .pdf_objects import serialize_pdf_objects

_MAX_TEMPLATE_BYTES = 2 * 1024 * 1024
_TEMPLATE_FIELD = re.compile(r"\{\{([^{}]*)\}\}")


@dataclass(frozen=True)
class NdaDraft:
    """A local editable draft, not legal advice or evidence of consent."""

    title: str
    text: str
    language: str

    def pdf(self) -> bytes:
        return _minimal_pdf(self.title, self.text.splitlines())


def _field(name: str, value: Any, *, maximum: int = 500, multiline: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"NDA {name} must be text")
    clean = value.strip()
    controls = any(
        (ord(char) < 32 or 127 <= ord(char) <= 159)
        and not (multiline and char in "\r\n") for char in clean
    )
    if len(clean) > maximum or controls or (not multiline and any(c in clean for c in "\r\n\u2028\u2029")):
        raise ValueError(f"NDA {name} is too long or contains unsupported line/control characters")
    return clean


def _load_template(root: Path | None, template: Any, language: str) -> str:
    if template is None:
        return NDA_TEMPLATES[language]
    if root is None or not isinstance(template, str) or not template.strip():
        raise ValueError("NDA template must name a project-owned UTF-8 text file")
    path = (root / template).resolve()
    if not path.is_relative_to(root):
        raise ValueError("NDA template must remain inside the project")
    try:
        raw, _ = FileUtils.read_bounded_regular_bytes(
            path, maximum=_MAX_TEMPLATE_BYTES, verify_stable=True,
        )
    except FileSizeLimitError as exc:
        raise ValueError("NDA template exceeds 2 MiB") from exc
    except OSError as exc:
        raise ValueError("NDA template must be a readable, stable regular file") from exc
    text = raw.decode("utf-8")
    if not text.strip() or "\0" in text:
        raise ValueError("NDA template must contain nonempty UTF-8 text without NUL bytes")
    return text


def draft_document(
    project_root: str | Path | None = None, *, name: str, address: str = "",
    project_name: str | None = None, date: str | None = None, place: str = "",
    language: str | None = None,
) -> NdaDraft:
    """Render five requested fields without writing files or tracking people."""
    root = Path(project_root).resolve() if project_root is not None else None
    config = load_project_config(root) if root is not None else {}
    settings = config.get("nda")
    if settings is not None and not isinstance(settings, dict):
        raise ValueError("NDA settings must be a table with document language or template options")
    settings = settings or {}
    chosen = settings.get("language", language or config.get("language", "en"))
    if not isinstance(chosen, str) or chosen not in NDA_TEMPLATES:
        raise ValueError("Choose a supported explicit NDA language for automatic/generic analysis")
    recipient = _field("name", name)
    project = _field("project name", project_name if project_name is not None else
                     str(config.get("title") or (root.name if root else "")))
    location = _field("place", place)
    if not recipient or not project or not location:
        raise ValueError("NDA name, project name and place are required")
    date_text = _field("date", date if date is not None else datetime.now(timezone.utc).date().isoformat())
    try:
        if CalendarDate.fromisoformat(date_text).isoformat() != date_text:
            raise ValueError("Noncanonical date")
    except ValueError:
        raise ValueError("NDA date must be a valid YYYY-MM-DD calendar date") from None
    values = {
        "recipient_name": recipient,
        "recipient_address": _field("address", address, maximum=2000, multiline=True),
        "project_title": project,
        "project_author": validate_author_name(config.get("author_name", "")) or "________________________",
        "date": date_text,
        "place": location,
    }
    text = _load_template(root, settings.get("template"), chosen)

    return NdaDraft(
        NDA_DOCUMENT_LABELS[chosen]["title"], _render_template(text, values), chosen,
    )


def _render_template(text: str, values: dict[str, str]) -> str:
    """Validate fields and bound their expansion before joining the draft."""
    pieces: list[str] = []
    fields = {key: (value, len(value.encode("utf-8"))) for key, value in values.items()}
    cursor = total = 0
    for match in _TEMPLATE_FIELD.finditer(text):
        key = match.group(1).strip()
        if key not in fields:
            raise ValueError(f"Unknown NDA template field: {key}")
        value, byte_length = fields[key]
        literal = text[cursor:match.start()]
        total += len(literal.encode("utf-8")) + byte_length
        if total > _MAX_TEMPLATE_BYTES:
            raise ValueError("Rendered NDA text exceeds 2 MiB")
        pieces.extend((literal, value))
        cursor = match.end()
    tail = text[cursor:]
    if total + len(tail.encode("utf-8")) > _MAX_TEMPLATE_BYTES:
        raise ValueError("Rendered NDA text exceeds 2 MiB")
    pieces.append(tail)
    return "".join(pieces)


def _pdf_escape(text: str) -> str:
    """Escape a string for use inside a PDF literal string object."""
    return text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def _minimal_pdf(title: str, lines: list[str]) -> bytes:
    """Build a paginated A4 PDF, preserving supported text without truncation.

    Object offsets and the ``startxref`` value are computed from the assembled
    bytes. A hardcoded cross-reference table silently breaks as soon as the
    content length changes.
    """
    wrapper = textwrap.TextWrapper(width=75, replace_whitespace=False)
    wrapped = [part for line in lines for part in (wrapper.wrap(line) or [""])]
    page_count = max(1, (len(wrapped) + 43) // 44)
    # Courier has a fixed 600-unit glyph width: 75 characters at 10.5pt fit
    # the 483pt body width. WinAnsi covers the seven supported Latin locales.
    font_number = 3 + 2 * page_count
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        (f"<< /Type /Pages /Kids [{' '.join(f'{3 + 2 * n} 0 R' for n in range(page_count))}] "
         f"/Count {page_count} >>").encode("ascii"),
    ]
    heading = textwrap.wrap(title, width=67) or [""]
    for index in range(page_count):
        page = wrapped[index * 44:(index + 1) * 44]
        content_ops = ["BT", "/F1 12 Tf", "56 792 Td"]
        for part in heading:
            content_ops += [f"({_pdf_escape(part)}) Tj", "0 -15 Td"]
        content_ops += ["0 -12 Td", "/F1 10.5 Tf"]
        for line in page:
            content_ops += [f"({_pdf_escape(line)}) Tj", "0 -15 Td"]
        content_ops += ["ET", "BT", "/F1 9 Tf", "56 30 Td", f"({index + 1} / {page_count}) Tj", "ET"]
        try:
            stream = "\n".join(content_ops).encode("cp1252")
        except UnicodeEncodeError as exc:
            raise ValueError("Native NDA PDF cannot encode this character; download the UTF-8 text instead") from exc
        objects.extend([
            (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
             f"/Resources << /Font << /F1 {font_number} 0 R >> >> "
             f"/Contents {4 + 2 * index} 0 R >>").encode("ascii"),
            b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
        ])
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")

    return serialize_pdf_objects(objects, comment=b"Lixity project document", root=1)
