"""Contract tests for lixity-excerpt/1 (selection, identity, marks, formats)."""

from __future__ import annotations

import unittest

from lixity.excerpt import (
    EXCERPT_SCHEMA,
    ExcerptError,
    excerpt,
    render_excerpt,
    resolve_excerpt_options,
    span_text,
)
from lixity.markers import add_marker
from lixity.pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config

TEXT = (
    "## Kapitel 1\n\n"
    "Ich trinke Kaffee. Ich gehe zum Fenster.\n\n"
    "Ich trinke Tee. Ich sehe den Regen.\n\n"
    "## Kapitel 2\n\n"
    "Der letzte Satz bleibt stehen.\n"
)


def paragraphs(text: str = TEXT):
    config, _ = resolve_document_config(text, "de")
    return document_paragraph_texts(text, config)


def select_user(paragraph, start: int, end: int) -> dict:
    identity = paragraph_identity(paragraph)
    return {
        "kind": "user_selection",
        **identity,
        "start": start,
        "end": end,
        "quote": paragraph.text[start:end],
    }


class SelectionTests(unittest.TestCase):
    def test_paragraph_ordinals_are_one_based_and_echo_zero_based_index(self):
        result = excerpt(TEXT, {"kind": "paragraph", "paragraph": 2}, {"language": "de"})
        self.assertEqual(result.selection.kind, "paragraph")
        self.assertEqual(result.selection.resolved[0]["index"], 1)
        self.assertEqual(result.selection.resolved[0]["start_line"], paragraphs()[1].start_line)
        self.assertEqual(result.text, paragraphs()[1].text)

    def test_range_is_inclusive(self):
        result = excerpt(TEXT, {"kind": "range", "start": 1, "end": 3})
        self.assertEqual([span.index for span in result.spans], [0, 1, 2])
        self.assertEqual(result.text, "\n\n".join(p.text for p in paragraphs()[:3]))

    def test_chapter_selection_includes_every_paragraph(self):
        result = excerpt(TEXT, {"kind": "chapter", "chapter": 2})
        self.assertTrue(all(span.chapter == 2 for span in result.spans))
        self.assertEqual(len(result.selection.resolved), 1)

    def test_out_of_range_selections(self):
        for selection in (
            {"kind": "paragraph", "paragraph": 0},
            {"kind": "paragraph", "paragraph": 99},
            {"kind": "range", "start": 3, "end": 1},
            {"kind": "chapter", "chapter": -1},
            {"kind": "chapter", "chapter": 9},
        ):
            with self.subTest(selection=selection), self.assertRaises(ExcerptError) as caught:
                excerpt(TEXT, selection)
            self.assertEqual(caught.exception.code, "selection_out_of_range")

    def test_selection_kind_requires_exactly_its_fields(self):
        for selection in (
            {"kind": "paragraph"},
            {"kind": "paragraph", "paragraph": 1, "start": 1},
            {"kind": "range", "start": 1},
            {"kind": "user_selection", "start_line": 3},
        ):
            with self.subTest(selection=selection), self.assertRaises(ExcerptError) as caught:
                excerpt(TEXT, selection)
            self.assertEqual(caught.exception.code, "invalid_selection")

    def test_user_selection_resolves_exactly(self):
        paragraph = paragraphs()[0]
        result = excerpt(TEXT, select_user(paragraph, 3, 12))
        self.assertEqual(result.text, paragraph.text[3:12])
        span = next(span for span in result.spans if span.role == "selection")
        self.assertEqual(span.offsets.start, 3)
        self.assertEqual(span.offsets.end, 12)
        self.assertEqual(span.offsets.unit, "unicode_codepoint")

    def test_user_selection_uses_codepoint_offsets_with_emoji(self):
        text = "## Eins\n\nHallo 😀 Welt, schön.\n"
        paragraph = paragraphs(text)[0]
        start, end = paragraph.text.index("😀"), paragraph.text.index(" Welt")
        result = excerpt(text, select_user(paragraph, start, end))
        self.assertEqual(result.text, "😀")
        self.assertEqual(len(result.text), 1)

    def test_user_selection_is_never_normalized(self):
        text = "## Eins\n\nEin Satz mit Leerzeichen.  \n"
        paragraph = paragraphs(text)[0]
        selection = select_user(paragraph, 0, len(paragraph.text))
        self.assertEqual(excerpt(text, selection).text, paragraph.text)

    def test_user_selection_mismatch_is_stale(self):
        paragraph = paragraphs()[0]
        wrong_quote = {**select_user(paragraph, 0, 5), "quote": "anders"}
        wrong_hash = {**select_user(paragraph, 0, 5), "paragraph_sha256": "0" * 64}
        for selection in (wrong_quote, wrong_hash):
            with self.subTest(selection=selection), self.assertRaises(ExcerptError) as caught:
                excerpt(TEXT, selection)
            self.assertEqual(caught.exception.code, "selection_stale")

    def test_user_selection_bounds(self):
        paragraph = paragraphs()[0]
        for start, end in ((-1, 2), (5, 5), (5, 4), (0, len(paragraph.text) + 1)):
            with self.subTest(start=start, end=end), self.assertRaises(ExcerptError) as caught:
                excerpt(TEXT, select_user(paragraph, start, end))
            self.assertEqual(caught.exception.code, "invalid_selection")

    def test_context_is_clamped_and_reported_by_role(self):
        result = excerpt(TEXT, {"kind": "paragraph", "paragraph": 1}, {"context": 5})
        roles = [span.role for span in result.spans]
        self.assertEqual(roles[0], "selection")
        self.assertNotIn("context_before", roles)
        self.assertIn("context_after", roles)
        self.assertEqual(result.context.before, "")
        self.assertTrue(result.context.after)


class MarkTests(unittest.TestCase):
    def test_markers_attach_inside_and_above_paragraphs(self):
        text, above = add_marker(TEXT, "todo", "über Absatz 2", 5)
        start = paragraph_identity(paragraphs(text)[1])["start_line"]
        lines = text.splitlines()
        lines[start - 1] += ' <!-- LIXITY-MARKER id="inl12345" kind="pruefen" note="im Absatz" -->'
        text = "\n".join(lines) + "\n"
        result = excerpt(text, {"kind": "paragraph", "paragraph": 2}, {"marks": ["markers"]})
        by_id = {mark.data["id"]: mark for mark in result.marks}
        self.assertEqual(by_id[above.id].data["anchor"], "preceding")
        self.assertEqual(by_id["inl12345"].data["anchor"], "inline")
        self.assertTrue(all(mark.kind == "marker" for mark in result.marks))

    def test_marker_of_unselected_paragraph_is_not_attached(self):
        text, marker = add_marker(TEXT, "todo", "gehört zu Absatz 1", 3)
        result = excerpt(text, {"kind": "paragraph", "paragraph": 2}, {"marks": ["markers"]})
        self.assertNotIn(marker.id, [mark.data["id"] for mark in result.marks])

    def test_marker_states_filter_completed_work(self):
        text, marker = add_marker(TEXT, "todo", "erledigt", 5)
        from lixity.markers import resolve_marker

        text = resolve_marker(text, marker.id)
        open_only = excerpt(text, {"kind": "paragraph", "paragraph": 2}, {"marks": ["markers"]})
        both = excerpt(
            text, {"kind": "paragraph", "paragraph": 2},
            {"marks": ["markers"], "marker_states": ["open", "done"]},
        )
        self.assertEqual(open_only.marks, [])
        self.assertEqual(both.marks[0].state, "done")

    def test_marks_never_change_the_text(self):
        text, _ = add_marker(TEXT, "todo", "Notiz", 6)
        plain = excerpt(text, {"kind": "paragraph", "paragraph": 2})
        marked = excerpt(text, {"kind": "paragraph", "paragraph": 2}, {"marks": ["markers"]})
        self.assertEqual(plain.text, marked.text)

    def test_analysis_marks_short_and_evidenced(self):
        short = excerpt(TEXT, {"kind": "paragraph", "paragraph": 1}, {"marks": ["analysis"]})
        full = excerpt(
            TEXT, {"kind": "paragraph", "paragraph": 1},
            {"marks": ["analysis"], "evidence": True},
        )
        self.assertEqual(set(short.marks[0].data), {"dominant_tense", "severity"})
        self.assertIn("asl", full.marks[0].data)
        self.assertEqual(full.availability.state, "available")

    def test_research_marks_are_optional_and_reported(self):
        paragraph = paragraphs()[1]
        identity = paragraph_identity(paragraph)
        unavailable = excerpt(TEXT, {"kind": "paragraph", "paragraph": 2}, {"marks": ["research"]})
        self.assertEqual(unavailable.availability.state, "unknown")
        self.assertEqual(unavailable.availability.reasons[0].code, "research_not_initialized")
        available = excerpt(
            TEXT, {"kind": "paragraph", "paragraph": 2}, {"marks": ["research"]},
            research_marks=[],
        )
        self.assertEqual(available.availability.state, "available")
        supplied = excerpt(
            TEXT, {"kind": "paragraph", "paragraph": 2}, {"marks": ["research"], "evidence": True},
            research_marks=[{
                "paragraph_sha256": identity["paragraph_sha256"], "line": identity["start_line"],
                "summary": {"claim_id": "clm1", "title": "These"},
                "evidence": {"revision": 3},
            }],
        )
        self.assertEqual(supplied.marks[0].data, {"claim_id": "clm1", "title": "These", "revision": 3})

    def test_research_marks_respect_user_selection_overlap(self):
        paragraph = paragraphs()[0]
        selection = select_user(paragraph, 0, 4)
        identity = paragraph_identity(paragraph)
        base = {"paragraph_sha256": identity["paragraph_sha256"], "line": identity["start_line"],
                "summary": {"claim_id": "clm1"}}
        overlapping = excerpt(
            TEXT, selection, {"marks": ["research"]},
            research_marks=[{**base, "start": 1, "end": 3}],
        )
        outside = excerpt(
            TEXT, selection, {"marks": ["research"]},
            research_marks=[{**base, "start": 8, "end": 12}],
        )
        self.assertEqual(len(overlapping.marks), 1)
        self.assertEqual(overlapping.marks[0].scope, "selection")
        self.assertEqual(outside.marks, [])

    def test_research_marks_follow_the_anchored_paragraph_when_text_repeats(self):
        text = "## One\n\nSame paragraph.\n\nSame paragraph.\n"
        _first, second = paragraphs(text)
        identity = paragraph_identity(second)
        supplied = [{
            "paragraph_sha256": identity["paragraph_sha256"],
            "line": identity["start_line"],
            "summary": {"claim_id": "clm1"},
        }]
        both = excerpt(
            text, {"kind": "range", "start": 1, "end": 2}, {"marks": ["research"]},
            research_marks=supplied,
        )
        self.assertEqual([(mark.span, mark.line) for mark in both.marks], [(1, 5)])
        elsewhere = excerpt(
            text, {"kind": "paragraph", "paragraph": 1}, {"marks": ["research"]},
            research_marks=supplied,
        )
        self.assertEqual(elsewhere.marks, [])


class BoundaryTests(unittest.TestCase):
    def test_core_never_imports_the_research_package(self):
        import ast
        from pathlib import Path

        source = Path(__file__).resolve().parents[1] / "src/lixity/excerpt.py"
        imported: set[str] = set()
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
        self.assertEqual(
            {name for name in imported
             if name == "research" or name.startswith(("research.", "lixity.research"))},
            set(),
        )


class OptionTests(unittest.TestCase):
    def test_project_defaults_and_explicit_precedence(self):
        config = {"excerpt": {"context": 2, "marks": ["research"], "format": "markdown"}}
        resolved = resolve_excerpt_options({"context": 1}, config)
        self.assertEqual(resolved.context, 1)
        self.assertEqual(resolved.marks, ("research",))
        self.assertEqual(resolved.format, "markdown")

    def test_marks_normalize_order_and_none(self):
        self.assertEqual(resolve_excerpt_options({"marks": ["research", "markers"]}).marks,
                         ("markers", "research"))
        self.assertEqual(resolve_excerpt_options({"marks": "none"}).marks, ())
        with self.assertRaises(ExcerptError):
            resolve_excerpt_options({"marks": ["none", "markers"]})

    def test_invalid_options(self):
        for options in (
            {"context": -1}, {"context": 21}, {"marks": ["unknown"]},
            {"marker_states": ["closed"]}, {"language": "xx"}, {"format": "pdf"},
        ):
            with self.subTest(options=options), self.assertRaises(ExcerptError) as caught:
                resolve_excerpt_options(options)
            self.assertEqual(caught.exception.code, "invalid_options")

    def test_strict_types_reject_coercion(self):
        with self.assertRaises(ExcerptError):
            resolve_excerpt_options({"context": "2"})
        with self.assertRaises(ExcerptError):
            resolve_excerpt_options({"evidence": 1})

    def test_source_identity_is_explicit(self):
        computed = excerpt("## Eins\n\nText.\n", {"kind": "paragraph", "paragraph": 1})
        explicit = excerpt(
            "## Eins\n\nText.\n", {"kind": "paragraph", "paragraph": 1},
            source_path="m.md", source_sha256="a" * 64,
        )
        self.assertIsNone(computed.source.path)
        self.assertEqual(len(computed.source.sha256), 64)
        self.assertEqual(explicit.source.path, "m.md")
        self.assertEqual(explicit.source.sha256, "a" * 64)


class RenderTests(unittest.TestCase):
    def test_json_is_the_contract_and_is_deterministic(self):
        first = excerpt(TEXT, {"kind": "range", "start": 1, "end": 2}, {"marks": ["markers"]})
        second = excerpt(TEXT, {"kind": "range", "start": 1, "end": 2}, {"marks": ["markers"]})
        self.assertEqual(first.model_dump_json(), second.model_dump_json())
        payload = first.model_dump(mode="json")
        self.assertEqual(payload["schema_version"], EXCERPT_SCHEMA)
        self.assertEqual(set(payload), {
            "schema_version", "selection", "options", "source", "spans",
            "text", "context", "marks", "availability",
        })

    def test_text_markdown_and_html_carry_the_same_content(self):
        result = excerpt(TEXT, {"kind": "paragraph", "paragraph": 1}, {"marks": ["markers"]})
        plain = render_excerpt(result, "text")
        markdown = render_excerpt(result, "markdown")
        page = render_excerpt(result, "html")
        self.assertIn(result.text, plain)
        self.assertIn(result.text, markdown)
        self.assertIn(result.text, page)
        self.assertIn("lixity-excerpt/1", plain)
        self.assertIn('data-paragraph-sha256="', page)

    def test_html_escapes_manuscript_text(self):
        text = '## Eins\n\nEin Satz mit <script>alert("x")</script> & Co.\n'
        result = excerpt(text, {"kind": "paragraph", "paragraph": 1})
        page = render_excerpt(result, "html")
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>", page)

    def test_span_text_is_exact_for_selection_and_context(self):
        result = excerpt(TEXT, {"kind": "paragraph", "paragraph": 2}, {"context": 1})
        self.assertEqual(span_text(result, result.spans[0]), result.context.before)
        self.assertEqual(span_text(result, result.spans[1]), result.text)

    def test_unknown_render_format(self):
        result = excerpt(TEXT, {"kind": "paragraph", "paragraph": 1})
        with self.assertRaises(ExcerptError):
            render_excerpt(result, "pdf")


class PerformanceTests(unittest.TestCase):
    def test_projection_is_parsed_once_per_call(self):
        from unittest.mock import patch

        import lixity.excerpt as module

        original = module.document_paragraph_texts
        calls = []
        with patch.object(module, "document_paragraph_texts", side_effect=lambda *a, **k: (calls.append(1), original(*a, **k))[1]):
            excerpt(TEXT, {"kind": "range", "start": 1, "end": 3}, {"context": 1})
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
