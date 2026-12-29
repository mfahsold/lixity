"""Non-destructive manuscript importer and converter for Word (.docx) documents.

Converts Word (.docx) documents into clean, structurally valid Markdown manuscripts
suitable for Lixity analysis and research workflows. Emits an explicit preview and
loss report detailing any non-text or unsupported elements (such as embedded drawings,
complex tables, or track changes). Original source files are never modified or replaced.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import stat
import zipfile
import zlib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .docx_content import (
    ImportLossItem,
    TrackedChanges,
    TrackedChangesRequired,
    UnsupportedDocxContent,
    WordContent,
)
from .io import FileUtils, manuscript_write_lock

__all__ = [
    "DocxSourceChanged", "ImportHeading", "ImportLossItem", "ImportPreview", "TrackedChanges",
    "TrackedChangesRequired", "UnsupportedDocxContent", "convert_docx", "preview_docx",
]

SCHEMA_VERSION = "manuscript-import-preview-local/1"

# Independent ceilings bound source reads, ZIP inventory, decompression and output.
# Highly compressible prose remains valid; no compression-ratio heuristic is used.
MAX_DOCX_SOURCE_BYTES = 32 * 1024 * 1024
MAX_DOCX_MEMBERS = 4096
MAX_DOCX_XML_BYTES = 32 * 1024 * 1024
MAX_DOCX_OUTPUT_BYTES = 16 * 1024 * 1024

_HEADING_STYLES: dict[str, int] = {
    "title": 1,
    "heading1": 1,
    "heading 1": 1,
    "überschrift 1": 1,
    "ueberschrift 1": 1,
    "heading2": 2,
    "heading 2": 2,
    "überschrift 2": 2,
    "ueberschrift 2": 2,
    "subtitle": 2,
    "heading3": 3,
    "heading 3": 3,
    "überschrift 3": 3,
    "ueberschrift 3": 3,
    "heading4": 4,
    "heading 4": 4,
    "heading5": 5,
    "heading 5": 5,
    "heading6": 6,
    "heading 6": 6,
}

_SCENE_BREAK_PATTERNS = re.compile(r"^\s*(?:\*\s*\*\s*\*|-{3,}|_{3,}|#\s*#\s*#|⁂)\s*$")


class DocxSourceChanged(ValueError):
    """The Word source changed after the author reviewed the preview."""


@dataclass(frozen=True)
class ImportHeading:
    """Detected chapter or section heading in the converted document."""

    level: int
    text: str
    line: int


@dataclass
class ImportPreview:
    """Structured result of inspecting and converting a manuscript document."""

    source_filename: str
    source_format: str
    source_sha256: str
    markdown: str
    headings: list[ImportHeading] = field(default_factory=list)
    paragraph_count: int = 0
    word_count: int = 0
    loss_report: list[ImportLossItem] = field(default_factory=list)
    schema_version: str = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable dictionary."""
        return {
            "schema_version": self.schema_version,
            "source_filename": self.source_filename,
            "source_format": self.source_format,
            "source_sha256": self.source_sha256,
            "markdown": self.markdown,
            "headings": [asdict(h) for h in self.headings],
            "paragraph_count": self.paragraph_count,
            "word_count": self.word_count,
            "loss_report": [asdict(item) for item in self.loss_report],
        }


def _read_docx(source: str | Path | bytes) -> bytes:
    if isinstance(source, (str, Path)):
        source_path = Path(source)
        expected = source_path.stat()
        if not stat.S_ISREG(expected.st_mode):
            raise ValueError("Word document source must be a regular file")
        opened = os.open(
            source_path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0),
        )
        descriptor: int | None = opened
        try:
            actual = os.fstat(opened)
            if (not stat.S_ISREG(actual.st_mode)
                    or (actual.st_dev, actual.st_ino) != (expected.st_dev, expected.st_ino)):
                raise ValueError("Word document source changed or is not a regular file")
            if actual.st_size > MAX_DOCX_SOURCE_BYTES:
                raise ValueError("Word document source exceeds byte safety ceiling")
            stream = os.fdopen(opened, "rb")
            descriptor = None
            with stream:
                source_bytes = stream.read(MAX_DOCX_SOURCE_BYTES + 1)
        finally:
            if descriptor is not None:
                os.close(descriptor)
    else:
        source_bytes = source

    if len(source_bytes) > MAX_DOCX_SOURCE_BYTES:
        raise ValueError("Word document source exceeds byte safety ceiling")
    return source_bytes


def preview_docx(
    source: str | Path | bytes,
    *,
    filename: str = "manuscript.docx",
    tracked_changes: TrackedChanges | None = None,
    expected_source_sha256: str | None = None,
) -> ImportPreview:
    """Inspect and convert a Word (.docx) document into Markdown with a loss report.

    Args:
        source: File path (str/Path) or raw byte content of a valid .docx file.
        filename: Optional display name for the document when passing bytes.
        tracked_changes: Explicit final or original text when Word revisions are present.
        expected_source_sha256: Require the exact bytes previously previewed.

    Returns:
        An ImportPreview containing the generated Markdown, detected chapter headings,
        structural metrics, and any warnings for unsupported/omitted elements.

    Raises:
        ValueError: Input is not a regular file/valid DOCX, or exceeds the
            32 MiB source, 4096 ZIP entries, 32 MiB document XML or 16 MiB
            converted UTF-8 output safety ceilings.
    """
    if isinstance(source, (str, Path)):
        filename = Path(source).name
    source_bytes = _read_docx(source)
    source_hash = hashlib.sha256(source_bytes).hexdigest()
    if expected_source_sha256 is not None and source_hash != expected_source_sha256:
        raise DocxSourceChanged("The Word source changed. Preview it again before converting.")

    try:
        with zipfile.ZipFile(io.BytesIO(source_bytes)) as zf:
            if len(zf.infolist()) > MAX_DOCX_MEMBERS:
                raise ValueError("Word document ZIP member count exceeds safety ceiling")
            if "word/document.xml" not in zf.namelist():
                raise ValueError("Document does not contain 'word/document.xml'; not a valid .docx file")
            if zf.namelist().count("word/document.xml") != 1:
                raise UnsupportedDocxContent("Ambiguous Word document body")
            # Bound actual decompressed bytes, independently of ZIP size metadata.
            with zf.open("word/document.xml") as xml_stream:
                document_xml = xml_stream.read(MAX_DOCX_XML_BYTES + 1)
            if len(document_xml) > MAX_DOCX_XML_BYTES:
                raise ValueError("Word document XML exceeds byte safety ceiling")
    except (zipfile.BadZipFile, OSError, EOFError, RuntimeError, zlib.error) as exc:
        raise ValueError("Invalid, encrypted or unsupported Word document (.docx)") from exc
    content = WordContent(document_xml, tracked_changes)
    paragraphs_out: list[str] = []
    headings: list[ImportHeading] = []
    line_number = 1
    total_words = 0
    output_bytes = 0

    for style_val, paragraph_text in content.paragraphs():
        if not paragraph_text.strip():
            continue

        # Count words (simple whitespace split)
        words = len(paragraph_text.split())
        total_words += words

        # Determine if this is a heading
        heading_level = _HEADING_STYLES.get(style_val, 0)
        if heading_level > 0:
            prefix = "#" * heading_level + " "
            clean_heading = re.sub(r"^[#\s]+", "", paragraph_text)
            md_line = f"{prefix}{clean_heading}"
            headings.append(
                ImportHeading(
                    level=heading_level,
                    text=clean_heading,
                    line=line_number,
                )
            )
        elif _SCENE_BREAK_PATTERNS.match(paragraph_text):
            md_line = "* * *"
        elif style_val in ("quote", "blockquote", "zitat"):
            md_line = f"> {paragraph_text}"
        else:
            md_line = paragraph_text

        # Account for UTF-8 and paragraph separators before retaining output.
        output_bytes += len(md_line.encode("utf-8")) + (2 if paragraphs_out else 1)
        if output_bytes > MAX_DOCX_OUTPUT_BYTES:
            raise ValueError("Word document converted output exceeds byte safety ceiling")
        paragraphs_out.append(md_line)
        line_number += md_line.count("\n") + 2

    final_markdown = "\n\n".join(paragraphs_out) + ("\n" if paragraphs_out else "")

    return ImportPreview(
        source_filename=filename,
        source_format="docx",
        source_sha256=source_hash,
        markdown=final_markdown,
        headings=headings,
        paragraph_count=len(paragraphs_out),
        word_count=total_words,
        loss_report=content.loss_report,
    )


def convert_docx(
    source_path: str | Path,
    output_path: str | Path | None = None,
    *,
    overwrite: bool = False,
    tracked_changes: TrackedChanges | None = None,
    expected_source_sha256: str | None = None,
) -> ImportPreview:
    """Convert a Word document to a clean Markdown manuscript file.

    Args:
        source_path: Path to the input .docx file.
        output_path: Optional destination path for the .md file (defaults to same stem).
        overwrite: When False (default), prevents overwriting existing files.
        tracked_changes: Choose the final or original Word text when revisions are present.
        expected_source_sha256: Require the exact source bytes previously previewed.

    Returns:
        The ImportPreview describing the conversion.
    """
    src = Path(source_path).expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Source file not found: {src}")

    if output_path is None:
        out = src.with_suffix(".md")
    else:
        out = Path(output_path).expanduser().resolve()

    def check_output() -> None:
        FileUtils.require_distinct_output(str(src), str(out))
        if out.exists() and not overwrite:
            raise FileExistsError(
                f"Destination file already exists: {out}. Use overwrite=True or choose a different name."
            )

    check_output()
    preview = preview_docx(
        src, tracked_changes=tracked_changes, expected_source_sha256=expected_source_sha256,
    )

    def check_replacement() -> None:
        check_output()
        if hashlib.sha256(_read_docx(src)).hexdigest() != preview.source_sha256:
            raise DocxSourceChanged("The Word source changed. Preview it again before converting.")

    out.parent.mkdir(parents=True, exist_ok=True)
    with manuscript_write_lock(out):
        check_output()
        FileUtils.atomic_write_if_changed(str(out), preview.markdown, before_replace=check_replacement)
    return preview
