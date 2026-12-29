"""One read-only view over saved, separately versioned chapter records."""

import json
import re

import pytest

from lixity.chapter_brief import chapter_brief
from lixity.cli import main
from lixity.edition_review import review
from lixity.literary_traces import literary_traces, record_trace_choice
from lixity.manuscript_editing import ManuscriptStore
from lixity.research import api
from lixity.research.repository import Repository, ResearchConflictError, digest
from lixity.trace_reviews import ApprovalChoice, review_path
from tests.research_support import revise_record
from tests.support import LoopbackServer, make_handler

_FIRST = "The gate was locked."
_SECOND = "She took another route."


@pytest.fixture
def book(tmp_path):
    source = tmp_path / "book.md"
    source.write_bytes(f"## Tuesday\n\n{_FIRST}\n\n## Wednesday\n\n{_SECOND}\n".encode())
    return ManuscriptStore(tmp_path, source, language="en")


def _link(book, claim, line, text):
    snapshot = Repository(book.root).snapshot()
    api.link_manuscript_claim(
        book.root, book.source, claim, claim_revision=1,
        selection={"start_line": line, "end_line": line, "paragraph_sha256": digest(text.encode()),
                   "start": 0, "end": len(text), "quote": text},
        expected_project_id=snapshot.project.id, expected_snapshot=snapshot.digest,
        expected_source_sha256=digest(book.source.read_bytes()), allow_retention=True,
    )


def _approve(book):
    source = digest(book.source.read_bytes())
    reviews = literary_traces(book, source)["reviews"]
    record_trace_choice(book, source, ApprovalChoice(
        schema_version="lixity-author-approval/1", source=source,
        analysis=reviews["analysis"], paragraph=reviews["evidence"][0][0],
        revision=reviews["revision"], index=0, start=0, end=len(_FIRST), kind="wording",
        reason="Keep the uncertainty.", retain=True,
    ))


def test_brief_distinguishes_pins_shared_claims_and_explicit_connections(book):
    api.init(book.root, title="Synthetic archive")
    gate = api.create_claim(book.root, title="Gate", statement="Closed.")["claim_id"]
    detour = api.create_claim(book.root, title="Detour", statement="She walked.")["claim_id"]
    _link(book, gate, 3, _FIRST)
    _link(book, detour, 7, _SECOND)
    assert chapter_brief(book, 1)["research"]["relations"] == []
    api.create_claim_relation(book.root, gate, detour, relation="causes", rationale="The locked gate.")
    _link(book, gate, 7, _SECOND)
    revise_record(book.root, "claim", gate, {"statement": "Closed until noon."})
    _approve(book)
    first = chapter_brief(book, 1)
    assert first["neighbours"] == [{"chapter": 2, "title": "Wednesday"}]
    [row] = first["research"]["claims"]
    assert row["review_needed"] and row["other_chapters"] == [2]
    assert (row["pinned_statement"], row["statement"]) == ("Closed.", "Closed until noon.")
    [edge] = first["research"]["relations"]
    assert edge["review_needed"] and edge["to_claim"]["chapters"] == [2]
    assert edge["rationale"] == "The locked gate."
    [decision] = first["decisions"]["items"]
    assert decision["reason"] == "Keep the uncertainty."
    assert decision["line"] == 3 and decision["state"] == "current"
    assert _SECOND not in json.dumps(first)
    assert not chapter_brief(book, 2)["decisions"]["items"]
    book.source.write_text(f"## Tuesday\n\n{_SECOND}\n\n## Wednesday\n\n{_FIRST}\n")
    moved = chapter_brief(book, 2)
    assert moved["decisions"]["items"][0]["state"] == "moved"
    assert "chapter_changed" in moved["research"]["claims"][0]["flags"]


def test_brief_does_not_invent_anchors_or_treat_broken_records_as_empty(book):
    _approve(book)
    book.source.write_text("## Tuesday\n\nA stranger arrived.\n\n## Wednesday\n\nThe boat sailed.\n")
    data = chapter_brief(book, 1)["decisions"]
    assert data["unplaced"] == 1 and data["items"][0]["hit"] is None
    assert not chapter_brief(book, 2)["decisions"]["items"]
    (book.root / review_path("book.md")).write_text("broken")
    invalid = chapter_brief(book, 1)
    assert not invalid["decisions"]["available"]
    assert invalid["research"]["available"] and invalid["translations"]["available"]


def test_brief_reads_either_side_without_exposing_other_editions(book):
    target = book.root / "de.md"
    target.write_text("## Anfang\n\nEin Tor.\n\n## Ende\n\nEin Weg.\n")
    settings = {"manuscript_editions": {lang: {"path": path, "title": lang, "language": lang}
                                       for lang, path in (("en", "book.md"), ("de", "de.md"))}}
    (book.root / "lixity.toml").write_text("".join(
        f'[manuscript_editions.{key}]\npath="{v["path"]}"\ntitle="{key}"\nlanguage="{key}"\n'
        for key, v in settings["manuscript_editions"].items()))
    pair = {"source": "en", "target": "de", "source_chapter": 1, "target_chapter": 1}
    preview = review(book.root, str(target), settings, {**pair, "action": "compare"})
    review(book.root, str(target), settings, {**pair, "action": "confirm", "token": preview["token"]})
    target.write_text(target.read_text().replace("Ein Tor.", "Das Tor."))
    book.source.write_text(book.source.read_text().replace(_FIRST, "Another gate."))
    for store in (book, ManuscriptStore(book.root, target, language="de")):
        [summary] = chapter_brief(store, 1)["translations"]["pairs"]
        assert summary["links"][0]["state"] == "both_changed"
        assert "Das Tor." not in json.dumps(summary) and _FIRST not in json.dumps(summary)
        assert not chapter_brief(store, 2)["translations"]["pairs"][0]["links"]
    target.unlink()
    assert not chapter_brief(book, 1)["translations"]["pairs"][0]["available"]


def test_brief_cli_is_read_only_and_refuses_other_operations(book, capsys):
    args = ["analysis-review", "--project", str(book.root), "--manuscript", str(book.source), "--chapter", "1", "--json"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == chapter_brief(book, 1)
    assert list(book.root.iterdir()) == [book.source]
    with pytest.raises(SystemExit):
        main([*args, "--quotes"])
    with pytest.raises(ResearchConflictError):
        chapter_brief(book, 1, expected="0" * 64)
    with pytest.raises(ValueError):
        chapter_brief(book, 3)


def test_brief_is_bound_to_the_current_workspace_and_manuscript(book):
    handler = make_handler(book.root, source_input=book.source)
    handler.refresh()
    with LoopbackServer(handler) as server:
        token = re.search(rb'data-manuscript-project-token="([0-9a-f]{64})"', server.request("/").body)[1].decode()
        research = re.search(rb'data-research-token="([0-9a-f]{64})"', server.request("/").body)[1].decode()
        url = f"/api/chapter-brief?project_token={token}&research_token={research}&chapter=1"
        assert server.request(url.replace(research, "0" * 64)).status == 409
        assert server.request(url).json["title"] == "Tuesday"
        assert server.request(url + "&chapter=2").status == 400
        assert server.request(url, headers={"Origin": "https://example.org"}).status == 403
        assert server.request(url.replace(token, "0" * 64)).status == 409
        book.source.write_text("## Thursday\n\nThis draft is newer.")
        assert server.request(url).status == 409


def test_other_selected_archive_is_not_mixed_with_the_manuscript(book):
    api.init(book.root, title="Local archive")
    gate = api.create_claim(book.root, title="Gate", statement="Closed.")["claim_id"]
    _link(book, gate, 3, _FIRST)
    peer = book.root / "other"
    api.init(peer, title="Another archive")
    handler = make_handler(book.root, source_input=book.source, research_dir=peer)
    handler.refresh()
    with LoopbackServer(handler) as server:
        html = server.request("/").body
        project = re.search(rb'data-manuscript-project-token="([0-9a-f]{64})"', html)[1].decode()
        research = re.search(rb'data-research-token="([0-9a-f]{64})"', html)[1].decode()
        reply = server.request(f"/api/chapter-brief?project_token={project}&research_token={research}&chapter=1")
        assert reply.json["research"] == {"available": False, "reason": "different_research_project"}
        assert b"Closed." not in reply.body
