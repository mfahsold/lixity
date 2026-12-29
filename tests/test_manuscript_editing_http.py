"""Native-only editor routes use selected project identity and origin guards."""
from tests.support import LoopbackServer, make_handler


def test_edit_roundtrip_conflict_and_origin(tmp_path):
    source = tmp_path / "book.md"
    source.write_text("# Synthetic\n\nA quiet morning.\n")
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        opened = server.request("/api/manuscript-edit").json
        assert opened["ok"]
        payload = {key: opened[key] for key in ("document", "revision")}
        payload.update(operation="a" * 32, text="Changed")
        assert server.request("/api/manuscript-edit", payload=payload, headers={"Origin": "https://evil.invalid"}).status == 403
        assert server.request("/api/manuscript-edit", payload=payload).status == 200
        assert source.read_text() == "Changed"
        payload.update(operation="b" * 32, text="Other tab")
        assert server.request("/api/manuscript-edit", payload=payload).status == 409
        assert source.read_text() == "Changed"
        assert server.request("/api/manuscript-edit", headers={"Origin": "https://evil.invalid"}).status == 403


def test_editor_not_exposed_without_selected_manuscript(tmp_path):
    with LoopbackServer(make_handler(tmp_path)) as server:
        assert server.request("/api/manuscript-edit").status == 400


def test_read_view_is_bound_to_acknowledged_source(tmp_path):
    source = tmp_path / "book.md"
    source.write_text("# Synthetic\n\nA quiet morning.\n")
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        opened = server.request("/api/manuscript-edit").json
        url = f'/api/manuscript-view?document={opened["document"]}&revision={opened["revision"]}'
        response = server.request(url)
        assert response.status == 200
        assert f'data-editor-revision="{opened["revision"]}"' in response.body.decode()
        assert 'editor-bootstrap.js' not in response.body.decode()
        assert "frame-ancestors 'self'" in response.headers['content-security-policy']
        assert server.request(url, headers={"Origin": "https://evil.invalid"}).status == 403
        source.write_text("# Changed elsewhere\n")
        assert server.request(url).status == 409
        assert server.request(url.replace(opened['document'], '0' * 64)).status == 409


def test_read_view_rejects_source_changed_during_analysis(tmp_path, monkeypatch):
    source = tmp_path / "book.md"
    source.write_text("# Synthetic\n\nA quiet morning.\n")
    handler = make_handler(tmp_path, source_input=source)
    refresh = handler.dashboard_for_read

    def racing_refresh(cls):
        outcome = refresh()
        source.write_text("# External change during rendering\n")
        return outcome

    monkeypatch.setattr(handler, "dashboard_for_read", classmethod(racing_refresh))
    with LoopbackServer(handler) as server:
        opened = server.request("/api/manuscript-edit").json
        url = f'/api/manuscript-view?document={opened["document"]}&revision={opened["revision"]}'
        assert server.request(url).status == 409


def test_editor_recovery_query_rejects_unknown_and_duplicate_fields(tmp_path):
    source = tmp_path / "book.md"
    source.write_text("Synthetic", encoding="utf-8")
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        assert server.request("/api/manuscript-edit?unknown=1").status == 400
        assert server.request("/api/manuscript-edit?recovery=a&recovery=b").status == 400
        assert server.request("/api/manuscript-edit?recovery=").status == 400


def test_shared_chapter_maps_only_the_exact_body_of_the_current_editor_snapshot(tmp_path):
    source = tmp_path / "book.md"
    text = "## Arrival\n\nThe boat docks.\n\n## Return\n\nThe boat docks.\n\nShe waves.\n"
    source.write_bytes(text.replace("\n", "\r\n").encode())
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        route = "/api/manuscript-edit?shared_chapter="
        assert server.request(route + "0").status == 400
        assert server.request(route + "3").status == 400
        assert server.request(route + "2&recovery=example").status == 400
        assert server.request(route + "2", headers={"Origin": "https://evil.invalid"}).status == 403
        opened = server.request(route + "2").json
        assert opened["text"] == text
        assert opened["shared_chapter"] == {"number": 2, "title": "Return", "start": 7, "end": 9}
        source.write_text(text.replace("She waves.", "<!-- private -->\n\nShe waves."))
        changed = server.request(route + "2").json
        assert changed["revision"] != opened["revision"]
        assert changed["shared_chapter"] is None
        assert "shared_chapter" not in server.request("/api/manuscript-edit").json


def test_shared_chapter_declines_a_changed_project_during_mapping(tmp_path, monkeypatch):
    from lixity.server import routes_editing

    source = tmp_path / "book.md"
    source.write_text("## Return\n\nThe boat docks.\n")
    map_chapter = routes_editing._shared_chapter_span

    def change_settings(store, text, number):
        mapped = map_chapter(store, text, number)
        (tmp_path / "lixity.toml").write_text('language = "de"\n')
        return mapped

    monkeypatch.setattr(routes_editing, "_shared_chapter_span", change_settings)
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        response = server.request("/api/manuscript-edit?shared_chapter=1")
        assert response.status == 409
        assert "text" not in response.json


def test_manuscript_compare_endpoint_applies_project_settings_and_origin_guard(tmp_path):
    (tmp_path / "lixity.toml").write_text('short_sentence_max = 2\n', encoding="utf-8")
    source = tmp_path / "book.md"
    text = "## One\n\nDr. Vale waits. She turns.\n"
    source.write_text(text, encoding="utf-8")
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        opened = server.request("/api/manuscript-edit").json
        payload = {
            "document": opened["document"],
            "revision": opened["revision"],
            "base_text": text,
            "draft_text": text + "More words appear now.\n",
        }
        assert server.request("/api/manuscript-compare", payload=payload, headers={"Origin": "https://evil.invalid"}).status == 403
        res = server.request("/api/manuscript-compare", payload=payload)
        assert res.status == 200
        data = res.json
        assert data["ok"] is True
        assert data["settings_sha256"]
        measurements = data["measurements"]
        assert measurements["base"]["asl"] == 2.5
        assert measurements["current"]["asl"] == 2.5
        assert measurements["draft"]["asl"] > 2.5
        assert source.read_text() == text
        assert not (tmp_path / ".lixity" / "editing").exists()
        assert server.request("/api/manuscript-compare", payload={**payload, "current_text": "Different text"}).status == 400
        assert server.request("/api/manuscript-compare", payload={**payload, "document": "0" * 64}).status == 409
        bound_payload = {**payload, "settings_sha256": data["settings_sha256"]}
        assert server.request("/api/manuscript-compare", payload=bound_payload).status == 200
        (tmp_path / "lixity.toml").write_text('short_sentence_max = 3\n', encoding="utf-8")
        assert server.request("/api/manuscript-compare", payload=bound_payload).status == 409
        source.write_text("An external edit.", encoding="utf-8")
        assert server.request("/api/manuscript-compare", payload=payload).status == 409


def test_full_recovery_rejects_before_writing_and_allows_explicit_cleanup(tmp_path):
    from lixity.manuscript_editing import RECOVERY_DRAFT_LIMIT

    source = tmp_path / "book.md"
    source.write_text("Original")
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        route = "/api/manuscript-edit"
        initial = server.request(route).json
        source.write_text("External")
        payload = {key: initial[key] for key in ("document", "revision")}
        for number in range(RECOVERY_DRAFT_LIMIT):
            payload.update(operation=f"{number:032x}", text=f"Retained {number}")
            assert server.request(route, payload=payload).status == 409
        before = server.request(route).json
        payload.update(operation="e" * 32, revision=before["revision"], text="Not yet saved")
        rejected = server.request(route, payload=payload)
        assert rejected.status == 400
        assert rejected.json["code"] == "recovery-full"
        assert server.request(route).json["recovery"] == before["recovery"]
        assert source.read_text() == "External"
        cleanup = {"document": before["document"], "id": "0" * 32}
        assert server.request(route + "-discard", payload=cleanup).status == 200
        payload.update(operation="f" * 32, text="Further edits")
        assert server.request(route, payload=payload).status == 200
        assert source.read_text() == "Further edits"
        remaining = server.request(route).json["recovery"]
        assert {row["id"] for row in remaining if row["kind"] == "draft"} == {
            f"{number:032x}" for number in range(1, RECOVERY_DRAFT_LIMIT)
        }


def test_editor_guarded_discard_keeps_a_replacement_with_the_same_identifier(tmp_path):
    source = tmp_path / "book.md"
    source.write_bytes(b"Original")
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        route = "/api/manuscript-edit"
        initial = server.request(route).json
        source.write_bytes(b"External")
        save = {key: initial[key] for key in ("document", "revision")}
        identifier, other = "a" * 32, "b" * 32
        for operation, text in ((identifier, "Original draft"), (other, "Other draft")):
            assert server.request(route, payload={**save, "operation": operation, "text": text}).status == 409
        before = {row["id"]: row for row in server.request(route).json["recovery"]}
        discard = {"document": initial["document"], "id": identifier}
        for invalid in (None, "", "A" * 64):
            assert server.request(route + "-discard", payload={**discard, "expected_token": invalid}).status == 400
        assert {row["id"]: row for row in server.request(route).json["recovery"]} == before
        assert server.request(route + "-discard", payload=discard).status == 200
        assert server.request(
            route, payload={**save, "operation": identifier, "text": "Replacement draft"},
        ).status == 409

        stale = server.request(route + "-discard", payload={**discard, "expected_token": before[identifier]["token"]})
        assert stale.status == 409
        assert stale.json["conflict"] is True
        assert server.request(f"{route}?recovery={identifier}").json["text"] == "Replacement draft"
        refreshed = {row["id"]: row for row in server.request(route).json["recovery"]}
        assert refreshed[identifier]["token"] != before[identifier]["token"]
        assert refreshed[other] == before[other]
        assert server.request(
            route + "-discard", payload={**discard, "expected_token": refreshed[identifier]["token"]},
        ).status == 200
        assert server.request(
            route + "-discard", payload={**discard, "expected_token": refreshed[identifier]["token"]},
        ).status == 409
        assert server.request(route).json["recovery"] == [before[other]]
        assert source.read_bytes() == b"External"
