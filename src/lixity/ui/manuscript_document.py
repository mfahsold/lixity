"""Join source presentation to unchanged analysis owners without copying prose."""

from bisect import bisect_left, bisect_right
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from html import escape
from itertools import groupby
from typing import Literal

from ..manuscript_document import BlockKind, _protected_source, manuscript_blocks
from ..markdown_parser import _chapter_spans, _without_comments, before_appendix
from ..models import CorpusConfig
from ..style_profile import ParagraphProfile


@dataclass(frozen=True)
class ReaderBlock:
    """One source-ordered block or reference to an existing ``p-N`` owner.

    ``profile_index`` is the original input index, never a presentation index.
    Profile text is exact and must not receive inline Markdown normalization.
    Other blocks have no measurements or claim-writing capability. All text is
    data to escape at the HTML boundary, including HTML and TeX-looking input.
    """

    kind: BlockKind | Literal["profile"]
    text: str
    start_line: int
    end_line: int
    level: int = 3
    profile_index: int | None = None
    is_chapter: bool = False
    chapter_num: int | None = None
    in_appendix: bool = False


def reader_blocks_with_coverage(
    blocks: Sequence[ReaderBlock], *, preface_end: int | None,
) -> Iterator[tuple[ReaderBlock, str | None]]:
    """Place one notice at the first content block of each excluded area."""
    def area(block: ReaderBlock) -> str | None:
        if block.profile_index is not None:
            return None
        if block.in_appendix:
            return "reading_coverage_appendix"
        if preface_end is not None and block.start_line < preface_end:
            return "reading_coverage_preface"
        if block.kind == "note":
            return "reading_coverage_footnotes"
        if block.kind in {"paragraph", "quote", "code", "list_item"}:
            return "reading_coverage"
        return None

    for key, group in groupby(blocks, key=area):
        notice = key
        for block in group:
            if block.kind in {"heading", "scene_break", "page_break"}:
                yield block, None
            else:
                yield block, notice
                notice = None


def reader_block_html(block: ReaderBlock, *, heading_level: int = 3,
                      published_notes: set[str] | None = None, counters: dict[str, int] | None = None) -> str:
    """Render one literal source block through the shared safe reading boundary."""
    tag = (f"h{max(2, min(6, heading_level))}" if block.kind == "heading" else
           "blockquote" if block.kind == "quote" else "pre" if block.kind == "code" else
           "p" if block.kind == "profile" else "div")
    content = escape(block.text)
    anchor = ""
    if published_notes is not None and block.kind in ("paragraph", "profile", "quote", "list_item", "heading", "note"):
        from ..markdown_parser import inline_markdown_to_html
        if block.kind == "note":
            note = block.text.partition("]")[0][1:]
            if note in published_notes:
                anchor = f' id="fn{escape(note, quote=True)}"'
        content = inline_markdown_to_html(block.text, counters, "reader", published_notes=published_notes)
    return (f'<{tag}{anchor} class="reader-structural reader-{escape(block.kind)}" '
            f'data-start="{block.start_line}" data-end="{block.end_line}">'
            f'{content}</{tag}>')


def reader_blocks(
    text: str, config: CorpusConfig, paragraphs: Sequence[ParagraphProfile],
) -> list[ReaderBlock]:
    """Interleave structure around each exact profile once, joined by source span.

    One profile may own several presentation blocks, such as consecutive ordered
    list items. Its single existing DOM owner takes precedence over those blocks.
    A partially owned block keeps uncovered source lines as literal paragraphs;
    it never repeats the profile or silently discards the remaining source.
    Overlapping profile owners are ambiguous and fail explicitly. Presentation
    boundaries and indices cannot expand statistical or research-anchor coverage.
    """
    owners = sorted(enumerate(paragraphs), key=lambda item: item[1].start_line)
    previous_end = 0
    result: list[ReaderBlock] = []
    source_lines = text.splitlines() if config.preserve_line_breaks else []
    for index, profile in owners:
        if profile.start_line < 1 or profile.end_line < profile.start_line:
            raise ValueError("Invalid paragraph profile source span")
        if profile.start_line <= previous_end:
            raise ValueError("Overlapping paragraph profile source spans")
        previous_end = profile.end_line
        display = profile.text
        if source_lines and profile.end_line > profile.start_line:
            wrapped = "\n".join(line.strip() for line in source_lines[profile.start_line - 1:profile.end_line])
            if wrapped.replace("\n", " ") == display.replace("\n", " "):
                display = wrapped
        result.append(ReaderBlock(
            "profile", display, profile.start_line, profile.end_line, profile_index=index,
        ))
    starts = [profile.start_line for _, profile in owners]
    ends = [profile.end_line for _, profile in owners]
    literal_lines: list[str] | None = None
    boundary = len(before_appendix(text, config))
    # Include the marker's first character to count its line with the parser's line endings.
    appendix_line = len(text[:boundary + 1].splitlines()) if boundary < len(text) else None

    def retain_literal(first: int, last: int) -> None:
        nonlocal literal_lines
        if first > last:
            return
        if literal_lines is None:
            protected, sentinel, _literal = _protected_source(text)
            literal_lines = _without_comments(protected).replace(sentinel, "<").splitlines()
        while first <= last and not literal_lines[first - 1].strip():
            first += 1
        while last >= first and not literal_lines[last - 1].strip():
            last -= 1
        if first <= last:
            result.append(ReaderBlock(
                "paragraph", "\n".join(literal_lines[first - 1:last]), first, last,
                in_appendix=appendix_line is not None and first >= appendix_line,
            ))

    chapter_numbers = {line: number for number, _, _, line in _chapter_spans(text, config)}
    for block in manuscript_blocks(text, config):
        first = bisect_left(ends, block.start_line)
        last = bisect_right(starts, block.end_line)
        if first == last:
            result.append(ReaderBlock(
                block.kind, block.text, block.start_line, block.end_line,
                level=block.level, is_chapter=block.is_chapter,
                chapter_num=chapter_numbers.get(block.start_line) if block.is_chapter else None,
                in_appendix=appendix_line is not None and block.start_line >= appendix_line,
            ))
            continue
        cursor = block.start_line
        for _, owner in owners[first:last]:
            retain_literal(cursor, owner.start_line - 1)
            cursor = max(cursor, owner.end_line + 1)
        retain_literal(cursor, block.end_line)
    return sorted(result, key=lambda block: block.start_line)
