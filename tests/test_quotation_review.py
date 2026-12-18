"""One author choice per marked occurrence across project interfaces."""

import json

import pytest

from lixity.cli import main
from lixity.mcp import handle_message
from lixity.project_backup import backup, restore
from lixity.quotation_review import decision_path, review_quotes
from lixity.research.repository import ResearchConflictError
from lixity.server.pdf_context import manuscript_pdf_token
from tests.support import LoopbackServer, make_handler

SAMPLE = "## Eins\n\nIch las „I quit“. „I quit“, sagte sie.\n\nDas Lied „Imagine“ erklang.\n"


@pytest.fixture
def book(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / "lixity.toml").write_text('language="de"\nmanuscript="book.md"\n', encoding="utf-8")
    (root / "book.md").write_text(SAMPLE, encoding="utf-8")
    return root


def test_author_classification_survives_line_shifts_and_backup(book, tmp_path):
    source = book / "book.md"
    first = review_quotes(book)
    rows = first["passages"]
    assert [(r["quote"], r["suggestion"]) for r in rows] == [
        ("I quit", "book"),
        ("I quit", "speech"),
        ("Imagine", "music"),
    ]
    assert first["unclassified_words"] == first["marked_words"] == 5
    assert not (book / "quotation-reviews").exists()
    decision = {"ids": [rows[0]["id"]], "category": "book", "revision": first["revision"]}
    saved = review_quotes(book, **decision)
    assert source.read_text(encoding="utf-8") == SAMPLE
    assert saved["categorized_words"]["book"] == 2
    assert saved["categorized_words"]["speech"] == 0
    assert saved["unclassified_words"] == 3
    assert "I quit" not in (book / decision_path("book.md")).read_text()
    with pytest.raises(ResearchConflictError):
        review_quotes(book, **decision)
    source.write_text("\n\n" + SAMPLE, encoding="utf-8")
    moved = review_quotes(book)
    assert moved["completed"] == 1
    assert moved["passages"][0]["line"] == 5
    backup(book, tmp_path / "backup", manuscript="book.md", settings=["lixity.toml"])
    restore(tmp_path / "backup", tmp_path / "restore")
    assert review_quotes(tmp_path / "restore")["completed"] == 1
    source.write_text(SAMPLE.replace("las", "kaufte"), encoding="utf-8")
    stale = review_quotes(book)
    assert stale["completed"] == 0 and stale["unmatched"] == 1
    with pytest.raises(ResearchConflictError):
        review_quotes(book, ids=decision["ids"], category="speech", revision=moved["revision"])


def test_cli_and_opt_in_mcp_share_decisions(book, capsys):
    argv = ["analysis-review", "--project", str(book), "--quotes", "--json"]
    assert main(argv) == 0
    state = json.loads(capsys.readouterr().out)
    first, second = (row["id"] for row in state["passages"][:2])
    assert (
        main([*argv, "--quote-id", first, "--classify", "book", "--revision", state["revision"]])
        == 0
    )
    updated = json.loads(capsys.readouterr().out)
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "lixity_classify_quotes",
            "arguments": {
                "ids": [first, second],
                "category": "thought",
                "revision": updated["revision"],
            },
        },
    }
    assert handle_message(request)["result"]["isError"]
    assert handle_message(request, quote_project=str(book))["result"]["isError"]
    result = handle_message(request, quote_project=str(book), allow_quote_writes=True)["result"]
    batch = json.loads(result["content"][0]["text"])
    assert batch["categorized_words"]["thought"] == 4
    undone = review_quotes(book, ids=[first, second], revision=batch["revision"], category="undo")
    assert [r["category"] for r in undone["passages"]] == ["book", None, None]
    assert (
        review_quotes(book, ids=[first], revision=undone["revision"], category="reset")["completed"]
        == 0
    )


def test_guarded_quote_review_in_workspace(book):
    source = book / "book.md"
    handler = make_handler(book, source_input=source, language="de")
    handler.refresh()
    token = manuscript_pdf_token(
        str(source),
        project_root=book,
        language=handler.language,
        title=handler.title,
        thresholds=handler.thresholds,
    )
    with LoopbackServer(handler) as server:
        route = "/api/analysis-review"
        response = server.request(route, payload={"project_token": token, "quote_review": "list"})
        assert response.status == 200, response.body
        report = response.json
        payload = {
            "project_token": token,
            "quote_review": "save",
            "category": "music",
            "revision": report["revision"],
            "ids": [report["passages"][-1]["id"]],
        }
        assert server.request(route, payload=payload).status == 200
        assert server.request(route, payload=payload).status == 409
        assert review_quotes(book)["categorized_words"]["music"] == 1


def test_custom_cue_and_unicode_offsets(book):
    (book / "book.md").write_text('📕 Die Novelle „Rosen“ lag da.', encoding="utf-8")
    with (book / "lixity.toml").open("a") as out:
        out.write('[quotation_cues.de]\nbook=["Novelle"]\n')
    row, = review_quotes(book)["passages"]
    assert row["suggestion"] == "book" and row["quote"] == "Rosen"


def test_invalid_batch_is_atomic(book):
    report = review_quotes(book)
    with pytest.raises(ValueError, match="Unknown quotation"):
        review_quotes(book, ids=[report["passages"][0]["id"], "0" * 64],
                      category="book", revision=report["revision"])
    assert not (book / "quotation-reviews").exists()


def test_edition_isolation_and_stale_selection(book):
    (book / "second.md").write_text(SAMPLE, encoding="utf-8")
    with (book / "lixity.toml").open("a") as out:
        out.write('[manuscript_editions.second]\npath="second.md"\ntitle="Second"\nlanguage="de"\n')
    primary = review_quotes(book)
    other = review_quotes(book, manuscript="second.md")
    assert other["passages"][0]["id"] != primary["passages"][0]["id"]
    review_quotes(book, ids=[primary["passages"][0]["id"]], category="book", revision=primary["revision"])
    assert review_quotes(book, manuscript="second.md") == other


@pytest.mark.parametrize(("language", "example"), [
    ("de", "Roman „Rose“"), ("en", "Book “Rose”"), ("es", "Libro «Rose»"),
    ("fr", "Roman « Rose »"), ("it", "Libro «Rose»"), ("nl", "Boek “Rose”"),
    ("pt", "Livro “Rose”"),
])
def test_title_hint_is_never_an_assignment(book, language, example):
    (book / "book.md").write_text(example, encoding="utf-8")
    passage, = review_quotes(book, language=language)["passages"]
    assert passage["suggestion"] == "book"
    assert passage["category"] is None


def test_physical_lines_references_and_elision(book):
    (book / "book.md").write_text(
        "Vor dem Kapitel\n\n## Eins\n\n**Heute**\n„Ich brauche ’ne Pause.“  \n"
        "Dann „Nordlicht“[^1].\n\nAuch *Nordlicht* lief.\n\nLiedtext „Weit weg“.\n\n"
        "[^1]: Band A – „Nordlicht“ (Song)\n"
    )
    report = review_quotes(book)
    rows = report["passages"]
    assert [(r["line"], r["suggestion"]) for r in rows] == [
        (6, None), (7, "music"), (9, "music"), (11, "lyrics"),
    ]
    assert rows[0]["quote"] == "Ich brauche ’ne Pause."
    assert report["marked_words"] == 7
    assert report["italic_words"] == 1
    assert report["unclassified_words"] == 8
    assert report["words"] == 13


def test_confirmed_title_never_overrides_speech(book):
    (book / "book.md").write_text('## Eins\n\n„Mond“. Dann „Mond“. „Mond“, sagte er.')
    report = review_quotes(book)
    saved = review_quotes(book, ids=[report["passages"][0]["id"]], category="music",
                          revision=report["revision"])
    _, second, third = saved["passages"]
    assert second["confirmed_elsewhere"] and second["suggestion"] == "music"
    assert second["category"] is None and third["suggestion"] == "speech"
    reset = review_quotes(book, ids=[saved["passages"][0]["id"]], category="reset",
                          revision=saved["revision"])
    assert reset == review_quotes(book)
    assert reset["passages"][1]["suggestion"] is None


def test_artist_disambiguates_conflicting_sources(book):
    (book / "book.md").write_text(
        "## Eins\n\n„Westwind“ von Duo Blau.\n\nDann „Westwind“.\n\n"
        "## Musik\n\n- Duo Blau – Westwind\n\n## Quellen\n\n- Eva Rot – Westwind (Roman)\n"
    )
    first, second = review_quotes(book)["passages"]
    assert first["suggestion"] == "music" and "Duo Blau" in first["cue"]
    assert second["suggestion"] is None
