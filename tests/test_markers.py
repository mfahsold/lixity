"""
tests/test_markers.py
=====================
Tests for the editor-visible work markers: parse, add, resolve, update,
idempotency, sanitising and the agent facade wrappers.
"""

import os
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, os.path.join(BASE_DIR, "src"))

from lixity import api  # noqa: E402
from lixity.markers import (  # noqa: E402
    add_marker,
    count_open_markers,
    list_markers,
    marker_id,
    remove_marker,
    reopen_marker,
    resolve_marker,
    update_marker,
)

SAMPLE = (
    "## Kapitel 1\n\n"
    "Ich trinke Kaffee. Ich gehe zum Fenster.\n\n"
    "Ich trinke Tee. Ich sehe den Regen.\n"
)


class TestMarkerParsing(unittest.TestCase):
    def test_list_markers_finds_anchors(self):
        text, marker = add_marker(SAMPLE, "pruefen", "Tempus prüfen", 5)
        found = list_markers(text)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].id, marker.id)
        self.assertEqual(found[0].kind, "pruefen")
        self.assertEqual(found[0].note, "Tempus prüfen")
        self.assertEqual(found[0].line, 5)

    def test_marker_line_is_inserted_above_anchor(self):
        text, marker = add_marker(SAMPLE, "todo", "", 5)
        lines = text.splitlines()
        self.assertIn(marker.render(), lines[4])  # 0-based line 4 = 1-based line 5

    def test_count_open_markers(self):
        text, _ = add_marker(SAMPLE, "pruefen", "", 5)
        text, _ = add_marker(text, "todo", "", 7)
        self.assertEqual(count_open_markers(text), 2)


class TestMarkerLifecycle(unittest.TestCase):
    def test_add_is_idempotent(self):
        once, marker = add_marker(SAMPLE, "pruefen", "Notiz", 5)
        twice, marker2 = add_marker(once, "pruefen", "Notiz", 5)
        self.assertEqual(once, twice)
        self.assertEqual(marker.id, marker2.id)
        self.assertEqual(count_open_markers(twice), 1)

    def test_ids_are_deterministic(self):
        self.assertEqual(marker_id("pruefen", "x", 5), marker_id("pruefen", "x", 5))
        self.assertNotEqual(marker_id("pruefen", "x", 5), marker_id("pruefen", "y", 5))

    def test_resolve_completes_only_that_marker_and_keeps_its_line(self):
        text, marker = add_marker(SAMPLE, "pruefen", "", 5)
        text, other = add_marker(text, "todo", "", 7)
        before = {m.id: m.line for m in list_markers(text)}
        resolved = resolve_marker(text, marker.id)
        found = {m.id: m for m in list_markers(resolved)}
        self.assertEqual(set(found), {marker.id, other.id})
        self.assertEqual(found[marker.id].state, "done")
        self.assertEqual(found[other.id].state, "open")
        self.assertEqual(count_open_markers(resolved), 1)
        self.assertEqual({m.id: m.line for m in list_markers(resolved)}, before)

    def test_reopen_and_remove_are_explicit(self):
        text, marker = add_marker(SAMPLE, "pruefen", "", 5)
        done = resolve_marker(text, marker.id)
        self.assertEqual(list_markers(done)[0].state, "done")
        reopened = reopen_marker(done, marker.id)
        self.assertEqual(list_markers(reopened)[0].state, "open")
        self.assertEqual(remove_marker(reopened, marker.id), SAMPLE)

    def test_update_can_change_state(self):
        text, marker = add_marker(SAMPLE, "todo", "x", 5)
        updated, changed = update_marker(text, marker.id, state="done")
        self.assertEqual(changed.state, "done")
        self.assertEqual(list_markers(updated)[0].state, "done")
        with self.assertRaises(ValueError):
            update_marker(text, marker.id, state="unknown")

    def test_update_changes_note_and_kind_but_keeps_id(self):
        text, marker = add_marker(SAMPLE, "pruefen", "alt", 5)
        updated, changed = update_marker(text, marker.id, kind="sachcheck", note="neu")
        self.assertIsNotNone(changed)
        if changed is None:
            self.fail("update_marker returned None")
        self.assertEqual(changed.id, marker.id)
        self.assertEqual(changed.kind, "sachcheck")
        self.assertEqual(changed.note, "neu")
        found = list_markers(updated)
        self.assertEqual(found[0].kind, "sachcheck")

    def test_unknown_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            add_marker(SAMPLE, "quatsch", "", 5)

    def test_note_cannot_break_the_comment(self):
        text, marker = add_marker(SAMPLE, "todo", "böse --> Notiz", 5)
        self.assertEqual(marker.note, "böse -> Notiz")
        self.assertEqual(list_markers(text)[0].note, "böse -> Notiz")

    def test_note_round_trip_preserves_quotes_and_literal_entities(self):
        note = 'Check "this" & keep &quot; and &#34; as written.'
        text, marker = add_marker(SAMPLE, "todo", note, 5)
        self.assertEqual(list_markers(text), [marker])
        self.assertEqual(add_marker(text, "todo", note, 5)[0], text)
        updated, changed = update_marker(text, marker.id, note='"A different note"')
        self.assertEqual(list_markers(updated), [changed])
        self.assertEqual(remove_marker(updated, marker.id), SAMPLE)

    def test_recover_legacy_quoted_note_and_normalize_on_explicit_edit(self):
        raw = '<!-- LIXITY-MARKER id="ab123456" kind="todo" note="Check "this" &quot;" -->'
        source = "Heading\r\n" + raw + "\r\nParagraph"
        marker, = list_markers(source)
        self.assertEqual(marker.note, 'Check "this" &quot;')
        updated, changed = update_marker(source, marker.id, kind="achtung")
        self.assertEqual(list_markers(updated), [changed])
        self.assertIn('note_encoding="html"', updated)
        self.assertEqual(remove_marker(updated, marker.id), "Heading\r\nParagraph")

    def test_complete_legacy_attributes_are_not_reinterpreted_as_note_text(self):
        raw = '<!-- LIXITY-MARKER id="ab123456" kind="todo" note="Check" created="earlier" -->'
        self.assertEqual(list_markers(raw)[0].note, "Check")

    def test_legacy_entities_keep_their_literal_meaning(self):
        text = '<!-- LIXITY-MARKER id="old" kind="todo" note="Keep &quot; &amp;" -->'
        self.assertEqual(list_markers(text)[0].note, "Keep &quot; &amp;")

    def test_end_of_file_and_bom_survive_marker_round_trip(self):
        for source in ("", "No final newline", "\ufeffText\r\n", "Text\r\nLast line"):
            for target in (1, 10):
                with self.subTest(source=source, target=target):
                    marked, marker = add_marker(source, "todo", '"Check"', target)
                    self.assertEqual(remove_marker(marked, marker.id), source)
                    if source.startswith("\ufeff"):
                        self.assertTrue(marked.startswith("\ufeff"))

    def test_inline_marker_changes_leave_surrounding_prose_intact(self):
        source = 'Before<!-- LIXITY-MARKER id="old" kind="todo" note="Old" -->after.\r\n'
        updated, marker = update_marker(source, "old", note='"New"')
        self.assertEqual(list_markers(updated), [marker])
        self.assertEqual(remove_marker(updated, "old"), "Beforeafter.\r\n")

    def test_prose_is_untouched(self):
        text, _ = add_marker(SAMPLE, "pruefen", "", 5)
        self.assertIn("Ich trinke Kaffee. Ich gehe zum Fenster.", text)
        removed = remove_marker(text, list_markers(text)[0].id)
        self.assertEqual(removed, SAMPLE)


class TestMarkerFacade(unittest.TestCase):
    def test_api_markers_and_add_resolve(self):
        listed = api.markers(SAMPLE)
        self.assertEqual(listed, [])
        new_text, marker = api.add_marker(SAMPLE, "todo", "Noch was", 5)
        self.assertEqual(api.markers(new_text)[0]["id"], marker["id"])
        resolved = api.resolve_marker(new_text, marker["id"])
        self.assertEqual(api.markers(resolved)[0]["state"], "done")
        reopened = api.reopen_marker(resolved, marker["id"])
        self.assertEqual(api.markers(reopened)[0]["state"], "open")
        self.assertEqual(api.remove_marker(reopened, marker["id"]), SAMPLE)


if __name__ == "__main__":
    unittest.main()
