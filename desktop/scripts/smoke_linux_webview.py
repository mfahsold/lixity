"""Exercise an installed Lixity WebView with disposable synthetic projects."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

EXAMPLE_BUTTON = "Try the example offline"
WRITING_TITLE = "Lixity Native Writing Journey"
WRITING_FINAL_CHAPTER = "Farewell"
WRITING_ANCHOR = "The lantern hangs low."
WRITING_INSERTION = "A new paragraph."
SCENE_TITLE = "Lixity Native Scene Comparison"
SCENE_WITNESS = "The buoy shines."
SCENE_SPLIT = "Possible scene alignment · 1 → 1 + 2"
SCENE_DESTINATION = f"Show in manuscript · {SCENE_SPLIT} · Chapters 25 · ¶ 28"
LITERARY_TITLE = "The Harbour Light"
LITERARY_WITNESS = "The tally board rattled against the blue door."
LITERARY_SCENE_DESTINATION = f"Show in manuscript · {SCENE_SPLIT} · Chapters 2 · ¶ 4"
LITERARY_MOTIF = "beacon \N{MULTIPLICATION SIGN} 2 · Project motif"
WRITING_SOURCE = f"""# {WRITING_TITLE}

## Arrival

The harbour smells of salt. I can see the ferry.

---

"The light is on."

## The Workshop

I knew the handwriting. The brass key lay on the table.

## {WRITING_FINAL_CHAPTER}

Snow covered the deck. The ferry rocked in the current.

The key stays here.

{WRITING_ANCHOR}
"""


def _writing_fixture() -> Path:
    return Path.home() / "native-writing" / "book.md"


def _create_writing_fixture() -> None:
    source = _writing_fixture()
    source.parent.mkdir()
    source.write_bytes(WRITING_SOURCE.encode())
    source.with_name("lixity.toml").write_text(
        f'language = "en"\ntitle = "{WRITING_TITLE}"\nmanuscript = "book.md"\n',
        encoding="utf-8",
    )


def _scene_fixture() -> Path:
    return Path.home() / "native-scene" / "book.md"


def _scene_texts() -> tuple[str, str]:
    # Leave enough untouched chapters for the reader to lay out content as it scrolls.
    stations = "".join(f"## Station {i}\n\nWe reached station {i}.\n\n" for i in range(24))
    earlier = (
        f"# {SCENE_TITLE}\n\n## Arrival\n\nThe harbour smells of salt. I see the ferry.\n\n"
        '"I see the light."\n\n' + stations + f"Back then.\n\n{SCENE_WITNESS}\n\n"
        "## Farewell\n\n" + "The wind blows. " * 120 + "I see the ferry.\n"
    )
    current = earlier.replace("I see the light.", "I see. The light.").replace(
        "We reached station 23.\n\nBack then.", "We reached station 23.\n\n---\n\nToday.",
    )
    return earlier, current + "\nThe boat is leaving.\n"


def _create_scene_fixture() -> None:
    from lixity.server.middleware import build_manuscript_store

    source = _scene_fixture()
    root = source.parent
    root.mkdir()
    source.with_name("lixity.toml").write_text(
        f'language = "en"\ntitle = "{SCENE_TITLE}"\nmanuscript = "book.md"\n',
        encoding="utf-8",
    )
    earlier, current = _scene_texts()
    source.write_text(earlier, encoding="utf-8")
    # Recovery keys include the resolved path. Record the version at its final path.
    store = build_manuscript_store(root, str(source), project_root=root)
    state = store.open()
    store.save(store.document, state["revision"], "a" * 32, current)
    if source.read_bytes() != current.encode():
        raise AssertionError("The scene fixture could not save its second version")


def _descendants(node: Any, depth: int = 0) -> Iterator[tuple[int, str, str, Any]]:
    if node is None or depth > 32:
        return
    try:
        name = node.name or ""
        role = node.getRoleName()
        if not name and role in ("heading", "label", "page", "paragraph", "static", "suggestion", "text"):
            try:
                text = node.queryText()
                name = text.getText(0, min(text.characterCount, 200)) or ""
            except NotImplementedError:
                pass
    except (LookupError, RuntimeError):
        return
    yield depth, role, name, node
    try:
        for index in range(node.childCount):
            yield from _descendants(node.getChildAtIndex(index), depth + 1)
    except (LookupError, RuntimeError):
        return


def _has_painted_detail(pixbuf: Any) -> bool:
    """Require contrasting pixels in a named control's rectangle, ignoring row padding."""
    data = pixbuf.get_pixels()
    stride = pixbuf.get_rowstride()
    channels = pixbuf.get_n_channels()
    row_bytes = pixbuf.get_width() * channels
    histogram = [0] * 256
    for offset in range(0, stride * pixbuf.get_height(), stride):
        for index in range(offset, offset + row_bytes, channels):
            grey = (data[index] + data[index + 1] + data[index + 2]) // 3
            histogram[grey] += 1
    # A few isolated pixels should not turn an otherwise blank capture into a pass.
    dark = next((tone for tone, count in enumerate(histogram) if count >= 8), None)
    light = next((tone for tone in range(255, -1, -1) if histogram[tone] >= 8), None)
    return dark is not None and light is not None and light - dark >= 32


def _has_returned_highlight(pixbuf: Any) -> bool:
    """Find a run of the rendered return-highlight color in the reopened paragraph."""
    data = pixbuf.get_pixels()
    stride = pixbuf.get_rowstride()
    channels = pixbuf.get_n_channels()
    row_bytes = pixbuf.get_width() * channels
    # Allow for display color transforms of --flag-light (#fce8e6 or #450a0a).
    for offset in range(0, stride * pixbuf.get_height(), stride):
        run = 0
        for index in range(offset, offset + row_bytes, channels):
            red, green, blue = data[index:index + 3]
            light = red >= 244 and 224 <= green <= 240 and 222 <= blue <= 238 and red - green >= 10
            dark = 61 <= red <= 77 and 2 <= green <= 18 and 2 <= blue <= 18
            run = run + 1 if light or dark else 0
            if run >= 20:
                return True
    return False


def _click(node: Any, coordinates: int) -> None:
    try:
        action = node.queryAction()
        if action.nActions and action.doAction(0):
            return
    except (LookupError, NotImplementedError, RuntimeError):
        pass
    _click_at_bounds(node, coordinates)


def _click_at_bounds(node: Any, coordinates: int) -> None:
    bounds = node.queryComponent().getExtents(coordinates)
    x = bounds.x + bounds.width // 2
    y = bounds.y + bounds.height // 2
    _x11_input("mousemove", str(x), str(y), "click", "1")


def _x11_input(*arguments: str) -> None:
    subprocess.run(  # noqa: S603 - fixed QA tool and synthetic input in a private X11 session
        ["/usr/bin/xdotool", *arguments], check=True, timeout=5,
    )


def _require_foreground(title: str) -> None:
    active = subprocess.run(
        ["/usr/bin/xdotool", "getactivewindow", "getwindowname"],
        capture_output=True, text=True, timeout=5, check=True,
    )
    if active.stdout.strip() != title:
        raise AssertionError("Native input requires the verified synthetic window in the foreground")


def _writing_journey(wait_for: Any, click: Any, output: Path) -> None:
    source = _writing_fixture()
    if source.read_bytes() != WRITING_SOURCE.encode():
        raise AssertionError("The synthetic manuscript does not match the baseline before editing")

    click(wait_for("writing-overview", "Analysis overview", exact=True))
    click(wait_for("writing-explore", "Explore patterns", exact=True))
    click(wait_for("writing-sentence-rhythm", "Sentence rhythm", exact=True))
    click(wait_for("writing-rhythm", "Rhythm", exact=True))
    click(wait_for("writing-final-chapter", f"3 · {WRITING_FINAL_CHAPTER} ·", button=True, prefix=True))
    click(wait_for("writing-closing-evidence", "Show in manuscript · Closing · Chapters 3 ·", button=True, prefix=True))
    # WebKitGTK exposes the evidence navigator but can omit the inline prose from the accessibility tree.
    wait_for("writing-anchor", "Closing · 2 / 2", exact=True)
    click(wait_for("writing-enter", "Write", button=True))
    wait_for("writing-opened", "Close writing", button=True)
    wait_for("writing-editor", "Manuscript", exact=True, focused=True, editor=True)

    # Typing without moving the caret proves where the reader placed it.
    _x11_input("type", "--clearmodifiers", "--delay", "15", WRITING_INSERTION)
    _x11_input("key", "--clearmodifiers", "Return", "Return", "Up", "Up", "Home", "Shift+End", "Shift+F10")
    wait_for("writing-format-menu", "Bold", exact=True, focused=True)
    _x11_input("key", "--clearmodifiers", "Return")
    wait_for("writing-editor-after-format", "Manuscript", exact=True, focused=True, editor=True)
    _x11_input("key", "--clearmodifiers", "ctrl+s")

    insertion = f"**{WRITING_INSERTION}**\n\n"
    expected = WRITING_SOURCE.replace(WRITING_ANCHOR, insertion + WRITING_ANCHOR).encode()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and source.read_bytes() != expected:
        time.sleep(0.1)
    if source.read_bytes() != expected:
        (output / "writing-expected.md").write_bytes(expected)
        (output / "writing-unexpected.md").write_bytes(source.read_bytes())
        raise AssertionError("Saved bytes differ from the bold paragraph inserted immediately before the evidence")
    print(json.dumps({"writing_saved_bytes_match": True, "sha256": hashlib.sha256(expected).hexdigest()}), flush=True)

    click(wait_for("writing-close", "Close writing", button=True))
    wait_for("writing-returned-inspector", "Paragraph details", exact=True)
    wait_for("writing-returned-anchor", WRITING_ANCHOR, exact=True, highlight=True)
    line = expected[:expected.index(WRITING_ANCHOR.encode())].count(b"\n") + 1
    print(json.dumps({"writing_expected_return_line": line, "writing_return_highlight_painted": True}), flush=True)


def _scene_journey(wait_for: Any, click: Any, click_at_bounds: Any, verify_witness: Any) -> None:
    wait_for("scene-analysis-off", "Analysis", button=True, pressed=False)
    click(wait_for("scene-overview", "Analysis overview", exact=True))
    click(wait_for("scene-compare", "Compare chapters", exact=True))
    click(wait_for("scene-matrix", "Chapter matrix", exact=True))
    click(wait_for("scene-revisions", "Revisions", exact=True))

    # WebKit's menu items exist before the GTK popup. Wait for its separate, visible rows.
    click(wait_for("scene-chapter", "Chapter changes", exact=True, role_name="combo box"))
    click_at_bounds(wait_for("scene-chapter-option", "25 · Station 23 ·", prefix=True, role_name="table cell"))
    click(wait_for("scene-scope", "Compare by", exact=True, role_name="combo box"))
    click_at_bounds(wait_for("scene-scope-option", SCENE_SPLIT, exact=True, role_name="table cell"))
    click(wait_for("scene-second-witness", SCENE_DESTINATION, button=True, bring_into_view=True))
    navigator = wait_for("scene-reader-position", f"{SCENE_SPLIT} · 2 / 2", exact=True, role_name="article")
    toggle = wait_for("scene-reader-analysis-off", "Analysis", button=True, pressed=False)
    close = wait_for("scene-reader-close", "Close", button=True)
    verify_witness(toggle, navigator)

    click(close)
    # This control exists only with the split selected, and only the second witness has this label.
    wait_for("scene-return", SCENE_DESTINATION, button=True, focused=True)
    if _scene_fixture().read_bytes() != _scene_texts()[1].encode():
        raise AssertionError("Comparing the scene changed the synthetic manuscript")
    print(json.dumps({"scene_witness_returned_to_split": True}), flush=True)


def _literary_journey(
    stage: str, wait_for: Any, click: Any, click_at_bounds: Any, verify_witness: Any, sample: Path,
) -> None:
    seed = json.loads((sample.parent / "desktop-literary-review-receipt.json").read_bytes())["seed"]
    closing = seed["motif"][-1]
    closing_chapter = closing["chapter"]
    closing_paragraph = closing["hit"][0] + 1
    title = f"{LITERARY_TITLE} — Lixity"
    frame = wait_for(f"{stage}-window", title, exact=True, role_name="frame")

    def find(name: str, label: str, *, scope: Any = frame, prefix: bool = False, **kwargs: Any) -> Any:
        return wait_for(f"{stage}-{name}", label, scope=scope, prefix=prefix, exact=not prefix, **kwargs)

    def press(name: str, label: str, **kwargs: Any) -> Any:
        node = find(name, label, bring_into_view=True, **kwargs)
        _require_foreground(title)
        click(node)
        return node

    def choose(name: str, label: str, option: str, *, scope: Any = frame, prefix: bool = False) -> None:
        press(name, label, scope=scope, role_name="combo box")
        # A visible GTK popup row is a stronger selector than an option in the page tree.
        click_at_bounds(find(f"{name}-option", option, scope=None, prefix=prefix, role_name="table cell"))

    def filter_traces(name: str, term: str) -> None:
        field = find(f"{name}-filter", "Filter traces", role_name="embedded", bring_into_view=True)
        _require_foreground(title)
        field.queryComponent().grabFocus()
        find(f"{name}-filter-focus", "Filter traces", role_name="embedded", focused=True)
        _x11_input("key", "--clearmodifiers", "ctrl+a")
        _x11_input("type", "--clearmodifiers", "--delay", "15", term)

    def go(name: str, workflow: str, section: str) -> None:
        press(f"{name}-workflow", workflow)
        press(f"{name}-section", section)

    def destination(group: str, chapter: int, paragraph: int) -> str:
        return f"Show in manuscript · {group} · Chapters {chapter} · ¶ {paragraph}"

    def close_hit(name: str, label: str) -> None:
        navigator = find(f"{name}-reader", label, role_name="article")
        press(f"{name}-close", "Close", button=True, scope=navigator)

    press("overview", "Analysis overview")
    if stage == "literary-reopen":
        go("queue", "Review passages", "Tense findings")
        press("queue-open", "Saved reading decisions")
        choose("needs-review", "Review status", "Review again")
        # Only a row without an exact hit has this action. WebKitGTK omits its static captions,
        # which remain visible in the screenshot and are backed by the bundled revision check.
        find("changed-passage", "Remove old decision", button=True, unique=True, bring_into_view=True)
        choose("reviewed", "Review status", "Reviewed")
        press("reviewed-passage", destination("beacon", closing_chapter, closing_paragraph), button=True)
        close_hit("reviewed-passage", "beacon · 1 / 1")
        print(json.dumps({"saved_reviews_reopened": True, "changed_passage_requires_review": True,
                          "closing_decision_reopened_verified_passage": True}), flush=True)
    else:
        go("scenes", "Compare chapters", "Chapter matrix")
        press("revisions", "Revisions")
        choose("scene-chapter", "Chapter changes", "2 · The Pump House ·", prefix=True)
        choose("scene-comparison", "Compare by", SCENE_SPLIT)
        press("split-witness", LITERARY_SCENE_DESTINATION, button=True)
        navigator = find("scene-reader-position", f"{SCENE_SPLIT} · 2 / 2", role_name="article")
        toggle = find("scene-analysis-off", "Analysis", button=True, pressed=False)
        verify_witness(toggle, navigator, LITERARY_WITNESS, "literary-scene-witness")
        press("scene-reader-close", "Close", button=True, scope=navigator)
        find("scene-return", LITERARY_SCENE_DESTINATION, button=True, focused=True)

        go("phrases", "Explore patterns", "Motifs & repetition")
        press("phrases-open", "Phrase patterns")
        filter_traces("variable-phrase", "harbour")
        choose("variable-phrase", "Occurrences", "harbour … ropes \N{MULTIPLICATION SIGN}", prefix=True)
        find("variable-phrase-earlier", destination("harbour … ropes", 1, 2), button=True, bring_into_view=True)
        # Both repeated phrases occur in the paragraph immediately before the final beacon.
        find("variable-phrase-later", destination("harbour … ropes", closing_chapter, closing_paragraph - 1),
             button=True, bring_into_view=True)
        filter_traces("fixed-phrase", "salt dried")
        find("fixed-phrase-earlier", destination("salt dried", 1, 2), button=True, bring_into_view=True)
        find("fixed-phrase-later", destination("salt dried", closing_chapter, closing_paragraph - 1),
             button=True, bring_into_view=True)
        press("phrases-close", "Phrase patterns")

        go("ending", "Explore patterns", "Scenes & style registers")
        press("ending-open", "Ending echoes")
        filter_traces("ending", "beacon")
        choose("ending-match", "Occurrences", LITERARY_MOTIF)
        find("ending-earlier", destination("beacon", 1, 1), button=True, bring_into_view=True)
        press("ending-later", destination("beacon", closing_chapter, closing_paragraph), button=True)
        close_hit("ending-later", "beacon · 2 / 2")

        go("motif", "Explore patterns", "Motifs & repetition")
        press("motif-open", "Motifs")
        filter_traces("motif", "beacon")
        choose("motif-match", "Occurrences", LITERARY_MOTIF)
        # WebKitGTK exposes the linked Dossier control but omits nearby words from its AT-SPI tree.
        # Keep the native image of both contexts; the bundled fixture checks their words and ranges.
        find("motif-context", "Dossier", button=True, bring_into_view=True)

        def save_decision(name: str, chapter: int, paragraph: int, value: str) -> Any:
            card = find(f"{name}-passage", destination("beacon", chapter, paragraph), button=True,
                        bring_into_view=True).parent
            while card is not None and card.getRoleName() not in ("article", "definition"):
                card = card.parent
            if card is None:
                raise AssertionError(f"No native passage card for the {name} reading")
            press(f"{name}-open", "Open", scope=card)
            choose(f"{name}-status", "Review status", value, scope=card)
            press(f"{name}-save", "Save decision", scope=card, button=True)
            find(f"{name}-saved", value, role_name="page", scope=card, bring_into_view=True)
            return card

        early = save_decision("early-decision", 1, 1, "Keep intentionally")
        save_decision("closing-decision", closing_chapter, closing_paragraph, "Reviewed")
        # The native screenshot includes the live count next to this control.
        find("review-progress", "Dossier", button=True, bring_into_view=True)

        head = sample.parent / "research" / "HEAD.json"
        before = head.read_bytes()
        press("dossier-picker", "Add to dossier", scope=early, button=True)
        choose("dossier-target", "Dossier", "Harbour notes", scope=early)
        press("dossier-preview", "Add to dossier", scope=early, button=True)
        press("dossier-preview-edit", "Edit dossier text", button=True)
        press("dossier-cancel", "Discard draft", button=True)
        if head.read_bytes() != before:
            raise AssertionError("Cancelling the dossier observation changed the archive")
        press("dossier-preview-again", "Add to dossier", scope=early, button=True)
        press("dossier-edit", "Edit dossier text", button=True)
        press("dossier-commit", "Save dossier version", button=True)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and head.read_bytes() == before:
            time.sleep(0.1)
        if head.read_bytes() == before:
            raise AssertionError("The installed app did not save the dossier observation")
        press("linked-dossier", "Dossier", button=True)
        press("dossier-evidence", "Show in manuscript · ¶ 1", button=True)
        close_hit("dossier-evidence", "beacon · 1 / 1")
        print(json.dumps({"variable_and_fixed_phrases": True, "motif_context": True, "ending_return": True,
                          "scene_split_witness": True, "both_readings_saved": True,
                          "dossier_cancel_preserved_archive": True, "dossier_evidence_reopened": True}), flush=True)

    _require_foreground(title)
    _x11_input("key", "--clearmodifiers", "Alt+F4")


def _dossier_state(project: Path) -> dict[str, Any]:
    # This mode runs under the bundled Python, not the AT-SPI observer's Python.
    from lixity.research import api
    from lixity.research.repository import Repository
    from lixity.trace_reviews import review_path

    seed = json.loads((project / "desktop-transition-receipt.json").read_bytes())["state"]
    dossier_id, revision = seed["dossier_id"], seed["dossier_revision"]
    source = seed["source"]
    snapshot = Repository(project).snapshot()
    history = api.get_dossier(project, dossier_id, revision=revision)
    evidence = api.dossier_manuscript_evidence(project, dossier_id, manuscript=project / source)
    link, = [item for item in evidence["quote_links"] if item["link_id"] == seed["evidence_link_id"]]
    return {
        "snapshot": snapshot.digest,
        "archive": {
            path.relative_to(project).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (project / "research").rglob("*") if path.is_file()
        },
        "protected": {
            path: hashlib.sha256((project / path).read_bytes()).hexdigest()
            for path in (source, "lixity.toml", review_path(source))
        },
        "history": {
            **{key: history[key] for key in ("title", "body", "revision")},
            "availability": history.get("availability", "active"),
        },
        "evidence": {key: link[key] for key in ("link_id", "anchor", "anchor_state")},
        "active_ids": sorted(item["id"] for item in api.list_dossiers(project)["dossiers"]),
        "records": sorted((item.id, item.revision) for item in snapshot.records.values()
                          if item.kind != "tombstone"),
        "tombstones": [
            {"id": item.target_ref.id, "revision": item.target_ref.revision,
             "kind": item.target_kind, "operation": item.operation}
            for item in snapshot.records.values() if item.kind == "tombstone"
        ],
        "audit_ok": api.audit(project)["ok"],
    }


def _dossier_journey(wait_for: Any, click: Any, output: Path, project: Path) -> None:
    seed = json.loads((project / "desktop-transition-receipt.json").read_bytes())["state"]
    before = json.loads((output / "dossier-before.json").read_bytes())
    title = before["history"]["title"]
    window_title = f"{seed['title']} — Lixity"
    withdraw = "Withdraw dossier"
    question = f"Withdraw “{title}” from the active list? Its saved revisions, citations, and links remain in the archive."
    if not (
        title == "Harbour notes" and before["history"]["availability"] == "active"
        and before["history"]["revision"] == seed["dossier_revision"]
        and before["active_ids"] == [seed["dossier_id"]] and not before["tombstones"]
        and before["evidence"]["link_id"] == seed["evidence_link_id"]
        and before["evidence"]["anchor_state"] == "resolved" and before["audit_ok"]
    ):
        raise AssertionError("The seed must contain one active dossier with resolved manuscript evidence")
    frame = wait_for("dossier-window", window_title, exact=True, role_name="frame")

    def click_current(node: Any) -> None:
        _require_foreground(window_title)
        click(node)

    def observe_state(name: str) -> dict[str, Any]:
        result = subprocess.run(  # noqa: S603 - checksum-verified bundled Python, synthetic fixture path
            [os.environ["LIXITY_QA_PYTHON"], "-I", "-B", str(Path(__file__).resolve()),
             "dossier-state", str(project)],
            stdout=subprocess.PIPE, timeout=15, check=True,
        )
        (output / f"dossier-{name}.json").write_bytes(result.stdout)
        return json.loads(result.stdout)

    def open_confirmation(name: str) -> Any:
        trigger = wait_for(f"dossier-{name}-trigger", withdraw, button=True, bring_into_view=True,
                           scope=frame, unique=True)
        _require_foreground(window_title)
        trigger.queryComponent().grabFocus()
        wait_for(f"dossier-{name}-trigger-focused", withdraw, button=True, focused=True, scope=frame)
        _require_foreground(window_title)
        _x11_input("key", "--clearmodifiers", "Return")
        return wait_for(f"dossier-{name}-prompt", question, exact=True, role_name="dialog", scope=frame)

    click_current(wait_for("dossier-research", "Research", exact=True, role_name="page tab", scope=frame))
    click_current(wait_for("dossier-tab", "Dossiers", exact=True, role_name="page tab", scope=frame))
    click_current(wait_for("dossier-entry", "View entry", button=True, bring_into_view=True,
                           scope=frame, unique=True))

    dialog = open_confirmation("first")
    cancel = wait_for("dossier-cancel-focused", "Cancel", button=True, focused=True, scope=dialog)
    if observe_state("held") != before:
        raise AssertionError("Opening the dossier confirmation changed the project")
    click_current(cancel)
    wait_for("dossier-cancel-return", withdraw, button=True, focused=True, scope=frame)
    if observe_state("cancelled") != before:
        raise AssertionError("Cancelling dossier withdrawal changed the project")

    dialog = open_confirmation("second")
    wait_for("dossier-confirm-default", "Cancel", button=True, focused=True, scope=dialog)
    if observe_state("held-again") != before:
        raise AssertionError("Reopening dossier confirmation changed the project")
    click_current(wait_for("dossier-explicit-confirm", withdraw, button=True, scope=dialog, unique=True))
    wait_for("dossier-active-list", "(0 sources, 0 dossiers, 1 claim, 0 decisions)", role_name="page", scope=frame)
    after = observe_state("confirmed")
    expected_tombstone = {"id": seed["dossier_id"], "revision": seed["dossier_revision"],
                          "kind": "dossier", "operation": "withdraw"}
    head = "research/HEAD.json"
    immutable = {path: digest for path, digest in before["archive"].items() if path != head}
    if not (
        after["snapshot"] != before["snapshot"] and after["tombstones"] == [expected_tombstone]
        and after["archive"][head] != before["archive"][head]
        and all(after["archive"].get(path) == digest for path, digest in immutable.items())
        and after["protected"] == before["protected"] and after["records"] == before["records"]
        and after["history"] == {**before["history"], "availability": "withdrawn"}
        and after["evidence"] == before["evidence"] and not after["active_ids"] and after["audit_ok"]
    ):
        raise AssertionError("Confirmed withdrawal did not preserve the exact dossier revision and linked evidence")
    print(json.dumps({"dossier_hold_and_cancel_preserved_bytes": True,
                      "only_target_withdrawn": seed["dossier_id"],
                      "retained_evidence_link": seed["evidence_link_id"]}), flush=True)


def _observe(stage: str, output: Path, sample: Path) -> None:
    import gi
    import pyatspi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk

    Gtk.init_check()
    window = Gdk.get_default_root_window()
    if window is None:
        raise RuntimeError("No X11 display is available")
    width, height = window.get_width(), window.get_height()

    def save_evidence(name: str, rows: list[tuple[int, str, str, Any]]) -> None:
        (output / f"{name}.json").write_text(
            json.dumps([row[:3] for row in rows], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        screenshot = Gdk.pixbuf_get_from_window(window, 0, 0, width, height)
        if screenshot is not None:
            screenshot.savev(str(output / f"{name}.png"), "png", [], [])

    def save_failure_details(name: str, rows: list[tuple[int, str, str, Any]], label: str) -> None:
        details = []
        for _, role, text, node in rows:
            try:
                state = node.getState()
                focused = state.contains(pyatspi.STATE_FOCUSED)
                if label not in text and not focused:
                    continue
                entry = {"role": role, "name": text, "focused": focused,
                         "showing": state.contains(pyatspi.STATE_SHOWING),
                         "sensitive": state.contains(pyatspi.STATE_SENSITIVE),
                         "editable": state.contains(pyatspi.STATE_EDITABLE)}
                details.append(entry)
                try:
                    bounds = node.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
                    entry["bounds"] = [bounds.x, bounds.y, bounds.width, bounds.height]
                except (LookupError, NotImplementedError, RuntimeError):
                    pass
                try:
                    action = node.queryAction()
                    entry["actions"] = [action.getName(i) for i in range(action.nActions)]
                except (LookupError, NotImplementedError, RuntimeError):
                    pass
            except (LookupError, NotImplementedError, RuntimeError):
                continue
        (output / f"{name}-diagnostics.json").write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")

    def wait_for_visible(
        name: str, label: str, *, button: bool = False, exact: bool = False, prefix: bool = False,
        focused: bool = False, editor: bool = False, highlight: bool = False, pressed: bool | None = None,
        role_name: str | None = None, bring_into_view: bool = False, scope: Any = None, unique: bool = False,
    ) -> Any:
        # Editor icons can paint fewer pixels than the visibility threshold requires.
        check_pixels = highlight or stage in ("lixity", "transition", "dossier")
        deadline = time.monotonic() + 25
        rows = []
        while time.monotonic() < deadline:
            root = pyatspi.Registry.getDesktop(0) if scope is None else scope
            rows = list(_descendants(root))
            matching_nodes = []
            for _, role, accessible_text, node in rows:
                text = accessible_text
                if highlight:
                    if role not in ("page", "paragraph", "suggestion", "text"):
                        continue
                    # The accessible paragraph can end with its embedded tools button.
                    text = accessible_text.replace("\ufffc", "").strip()
                if button and role not in ("push button", "toggle button"):
                    continue
                if role_name is not None and role != role_name:
                    continue
                if prefix:
                    matches = text.startswith(label)
                elif exact or button:
                    matches = label == text
                else:
                    matches = label in text
                if not matches and not editor:
                    continue
                try:
                    state = node.getState()
                    if button and not state.contains(pyatspi.STATE_SENSITIVE):
                        continue
                    if pressed is not None:
                        is_pressed = state.contains(pyatspi.STATE_CHECKED) or state.contains(pyatspi.STATE_PRESSED)
                        if is_pressed != pressed:
                            continue
                    if focused and not state.contains(pyatspi.STATE_FOCUSED):
                        continue
                    if editor and not state.contains(pyatspi.STATE_EDITABLE) and (
                        not matches or role not in ("entry", "text", "paragraph")
                    ):
                        continue
                    bounds = node.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
                    x, y = max(0, bounds.x), max(0, bounds.y)
                    w = min(bounds.x + bounds.width, width) - x
                    h = min(bounds.y + bounds.height, height) - y
                    if w <= 0 or h <= 0 or not state.contains(pyatspi.STATE_SHOWING):
                        if bring_into_view:
                            node.queryComponent().grabFocus()
                        continue
                    if check_pixels:
                        tile = Gdk.pixbuf_get_from_window(window, x, y, w, h)
                        if tile is None or not (_has_returned_highlight(tile) if highlight else _has_painted_detail(tile)):
                            continue
                    matching_nodes.append(node)
                    if not unique:
                        break
                except (LookupError, NotImplementedError, RuntimeError):
                    continue
            if len(matching_nodes) == 1:
                save_evidence(name, rows)
                print(json.dumps({"stage": name, "label": label, "paint_checked": check_pixels}), flush=True)
                return matching_nodes[0]
            time.sleep(0.25)
        save_evidence(name, rows)
        save_failure_details(name, rows, label)
        criterion = "visible painted" if check_pixels else "visible native"
        raise AssertionError(f"No {criterion} {label!r} at {name}")

    def verify_scene_witness(toggle: Any, navigator: Any, witness: str = SCENE_WITNESS,
                             evidence: str = "scene-witness") -> None:
        coordinates = pyatspi.DESKTOP_COORDS
        # The navigator occupies the bottom row of the reader toolbar.
        surface = toggle.parent
        while surface is not None and surface.getRoleName() != "scroll pane":
            surface = surface.parent
        if surface is None:
            raise AssertionError("Could not locate the native manuscript viewport")
        # Sample after the lazy reader and its scroll correction have settled.
        time.sleep(0.7)
        deadline = time.monotonic() + 8
        rows = []
        geometry: dict[str, Any] = {}
        while time.monotonic() < deadline:
            viewport = surface.queryComponent().getExtents(coordinates)
            control = navigator.queryComponent().getExtents(coordinates)
            if control.width <= 0 or control.height <= 0:
                raise AssertionError("The scene navigator has no native bounds")
            boundary = control.y + control.height
            geometry = {
                "control_bottom": boundary,
                "viewport": [viewport.x, viewport.y, viewport.width, viewport.height],
            }
            rows = list(_descendants(surface))
            for _, role, visible_text, node in rows:
                if role not in ("page", "paragraph", "text", "static", "suggestion"):
                    continue
                if visible_text.replace("\ufffc", "").strip() != witness:
                    continue
                try:
                    if not node.getState().contains(pyatspi.STATE_SHOWING):
                        continue
                    text = node.queryText()
                    start = text.getText(0, text.characterCount).find(witness)
                    if start < 0:
                        continue
                    x, y, w, h = text.getRangeExtents(start, start + len(witness), coordinates)
                except (LookupError, NotImplementedError, RuntimeError):
                    continue
                geometry["text_bounds"] = [x, y, w, h]
                if not (
                    w > 0 and h > 0 and max(0, viewport.x) <= x
                    and x + w <= min(width, viewport.x + viewport.width)
                    and max(0, viewport.y, boundary) <= y
                    and y + h <= min(height, viewport.y + viewport.height)
                ):
                    continue
                tile = Gdk.pixbuf_get_from_window(window, x, y, w, h)
                if tile is not None and _has_painted_detail(tile):
                    save_evidence(f"{evidence}-painted", rows)
                    print(json.dumps({**geometry, "scene_witness_painted": witness}), flush=True)
                    return
            time.sleep(0.2)
        save_evidence(f"{evidence}-missing", rows)
        save_failure_details(f"{evidence}-missing", rows, witness)
        raise AssertionError(f"No painted native text range for {witness!r} below the controls: {geometry}")

    if stage == "writing":
        _writing_journey(wait_for_visible, lambda node: _click(node, pyatspi.DESKTOP_COORDS), output)
        return
    if stage == "scene":
        _scene_journey(
            wait_for_visible,
            lambda node: _click(node, pyatspi.DESKTOP_COORDS),
            lambda node: _click_at_bounds(node, pyatspi.DESKTOP_COORDS),
            verify_scene_witness,
        )
        return
    if stage in ("literary-review", "literary-reopen"):
        _literary_journey(
            stage, wait_for_visible,
            lambda node: _click(node, pyatspi.DESKTOP_COORDS),
            lambda node: _click_at_bounds(node, pyatspi.DESKTOP_COORDS),
            verify_scene_witness, sample,
        )
        return
    if stage == "dossier":
        _dossier_journey(wait_for_visible, lambda node: _click(node, pyatspi.DESKTOP_COORDS), output, sample.parent)
        return
    if stage == "transition":
        expected = sample.read_bytes()
        passage = re.search(r"^## .+\n\n([^\n]+)", expected.decode(), re.MULTILINE)
        if passage is None:
            raise AssertionError("The prepared transition manuscript is missing its opening paragraph")
        retained = passage.group(1)
        wait_for_visible("transition-reader", retained, prefix=True)
        if sample.read_bytes() != expected:
            raise AssertionError("Opening the retained manuscript changed its bytes")
        print(json.dumps({"retained_passage_painted": retained, "sha256": hashlib.sha256(expected).hexdigest()}))
        return

    expected = sample.read_bytes()
    heading = re.search(r"^## (.+)$", expected.decode(), re.MULTILINE)
    if heading is None:
        raise ValueError("The offline sample must have a chapter heading")
    _click(wait_for_visible("welcome", EXAMPLE_BUTTON, button=True), pyatspi.DESKTOP_COORDS)
    # A chapter label can only appear after the reader loads. The project title also appears in recents.
    wait_for_visible("reader", heading.group(1))
    project = Path.home() / "Lixity" / "warehouse-4"
    if not (project / "research" / "HEAD.json").is_file():
        raise AssertionError("Expected an installed example with its research archive")
    manuscripts = list(project.glob("harbour-manuscript.md"))
    if len(manuscripts) != 1 or manuscripts[0].read_bytes() != expected:
        raise AssertionError("Expected one saved manuscript matching the bundled example byte for byte")
    print(json.dumps({"saved_bytes_match": True, "sha256": hashlib.sha256(expected).hexdigest()}))


if __name__ == "__main__":
    if sys.argv[1:] == ["fixture"]:
        _create_writing_fixture()
    elif sys.argv[1:] == ["scene-fixture"]:
        _create_scene_fixture()
    elif len(sys.argv) == 3 and sys.argv[1] == "dossier-state":
        print(json.dumps(_dossier_state(Path(sys.argv[2]))))
    else:
        _observe(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
