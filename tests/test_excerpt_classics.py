"""Realistic excerpt calibration on full public-domain novels.

The synthetic contract tests pin edge cases; these runs check that the same
projection, identity and mark separation hold on complete 19th-century prose
in English and German.
"""

from pathlib import Path

import pytest

from lixity.excerpt import excerpt, span_text
from lixity.pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config

ROOT = Path(__file__).resolve().parents[1]
NOVELS = (("pride-and-prejudice", "en"), ("effi-briest", "de"))


@pytest.mark.parametrize(("slug", "language"), NOVELS, ids=[slug for slug, _ in NOVELS])
def test_chapter_excerpt_matches_the_reader_projection(slug: str, language: str):
    text = (ROOT / "samples" / f"{slug}.md").read_text(encoding="utf-8")
    config, _resolved = resolve_document_config(text, language)
    paragraphs = document_paragraph_texts(text, config)
    chapter = [(index, paragraph) for index, paragraph in enumerate(paragraphs)
               if paragraph.chapter_num == 1]
    assert len(chapter) > 5

    options = {"language": language, "context": 1}
    plain = excerpt(text, {"kind": "chapter", "chapter": 1}, options)
    marked = excerpt(text, {"kind": "chapter", "chapter": 1}, {**options, "marks": ["markers", "analysis"]})

    assert plain.text == marked.text == "\n\n".join(paragraph.text for _index, paragraph in chapter)
    selected = [(span.index, span) for span in marked.spans if span.role == "selection"]
    assert [index for index, _span in selected] == [index for index, _paragraph in chapter]
    assert [span_text(marked, span) for _index, span in selected] == [
        paragraph.text for _index, paragraph in chapter]
    for _index, span in selected:
        paragraph = paragraphs[span.index]
        assert paragraph_identity(paragraph) == {
            "start_line": span.start_line, "end_line": span.end_line,
            "paragraph_sha256": span.paragraph_sha256,
        }
    # Analysis is a separate projection: one mark per selected paragraph,
    # each anchored to that paragraph's exact identity.
    analysis = [mark for mark in marked.marks if mark.kind == "analysis"]
    assert len(analysis) == len(chapter)
    assert {mark.paragraph_sha256 for mark in analysis} == {
        span.paragraph_sha256 for _index, span in selected}
    assert marked.model_dump_json() == excerpt(
        text, {"kind": "chapter", "chapter": 1}, {**options, "marks": ["markers", "analysis"]}
    ).model_dump_json()


@pytest.mark.parametrize(("slug", "language"), NOVELS, ids=[slug for slug, _ in NOVELS])
def test_user_selection_roundtrip_on_a_classic_paragraph(slug: str, language: str):
    text = (ROOT / "samples" / f"{slug}.md").read_text(encoding="utf-8")
    config, _resolved = resolve_document_config(text, language)
    paragraph = document_paragraph_texts(text, config)[2]
    identity = paragraph_identity(paragraph)
    start, end = 3, min(len(paragraph.text), 40)
    selection = {
        "kind": "user_selection", **identity,
        "start": start, "end": end, "quote": paragraph.text[start:end],
    }
    result = excerpt(text, selection, {"language": language})
    assert result.text == paragraph.text[start:end]
    assert result.selection.resolved == [{"index": 2, **identity}]
    span = next(span for span in result.spans if span.role == "selection")
    assert span.offsets is not None and (span.offsets.start, span.offsets.end) == (start, end)
