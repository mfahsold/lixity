"""Native audio uses selected-source snapshots, not browser-provided prose."""

import hashlib
import json
import sys
import time
from pathlib import Path
from subprocess import CompletedProcess
from urllib.parse import urlencode

import pytest

from lixity.server.pdf_context import project_settings_token
from lixity.speech import generate_silence_wav
from tests.support import LoopbackServer, make_handler, send


@pytest.fixture
def speech_server(tmp_path, monkeypatch):
    import lixity.speech_jobs as jobs

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "user-cache"))
    monkeypatch.setattr("lixity.speech_status.worker_health", lambda target, **kwargs: {
        "target": target, "state": "unavailable", "transport": "loopback" if target == "local" else "ssh",
        "model": None,
    })
    source = tmp_path / "manuscript.md"
    source.write_text(
        "## First\n\nA bird crosses the garden.\n\n## Second\n\nThe second scene begins.\n"
    )
    (tmp_path / "lixity.toml").write_text('language = "en"\n')
    observed = []

    def render(source, output, **kw):
        observed.append(Path(source).read_text())
        kw["progress"](1, 1)
        Path(output).write_bytes(generate_silence_wav(0.01))
        return Path(output)

    monkeypatch.setattr(jobs, "render_speech_audio", render)
    handler = make_handler(tmp_path, source_input=source, language="en")
    handler.refresh()
    with LoopbackServer(handler) as server:
        yield server.port, source, handler, observed


def context(source, handler):
    return {
        "project_token": project_settings_token(handler.workspace_root, str(source)),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }


def test_client_audio_diagnostic_accepts_only_bounded_same_origin_observations(speech_server, monkeypatch):
    port, _source, _handler, _observed = speech_server
    events = []
    monkeypatch.setattr("lixity.server.routes_speech.log_event",
                        lambda _logger, event, **fields: events.append((event, fields)))
    route = "/api/audio-client-diagnostic"
    payload = {"event": "generated_audio_playing", "diagnostic_id": "4a8c3c184bb125be"}
    response = send(port, route, payload=payload)
    assert response.status == 204
    assert response.body == b""
    assert send(port, route, payload={"event": "recording_capture_failed"}).status == 204
    for invalid in (
        {"event": ["SYNTHETIC_TRANSCRIPT"]},
        {"event": "SYNTHETIC_TRANSCRIPT"},
        {**payload, "diagnostic_id": "SYNTHETIC_TOKEN"},
        {**payload, "diagnostic_id": None},
        {**payload, "message": "SYNTHETIC_PRIVATE_ERROR"},
    ):
        assert send(port, route, payload=invalid).status == 400
    assert send(port, route, payload={**payload, "message": "x" * 512}).status == 413
    assert send(port, route, payload=payload, headers={"Origin": "https://invalid.example"}).status == 403
    assert events == [
        ("audio_client", {"id": payload["diagnostic_id"], "observation": "generated_audio_playing"}),
        ("audio_client", {"id": None, "observation": "recording_capture_failed"}),
    ]


def test_soundcraft_excerpt_is_bound_exact_and_ephemeral(speech_server, monkeypatch):
    import base64
    import io
    import wave

    from lixity import speech_trim

    port, source, handler, _observed = speech_server
    bound = context(source, handler)
    pcm = (b"\0\0" * 12000 + b"\xff\x7f" * 12000 + b"\0\x80" * 12000 + b"\0\0" * 12000) * 32
    start, end = 6000, 6000 + 60 * 24000
    expected = pcm[start * 2:end * 2]

    def wav_bytes(samples, rate=24000):
        stream = io.BytesIO()
        with wave.open(stream, "wb") as writer:
            writer.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            writer.writeframes(samples)
        return stream.getvalue()

    original_wav = wav_bytes(pcm)
    audio = base64.b64encode(original_wav).decode("ascii")
    payload = {**bound, "audio": audio, "start_frame": start, "end_frame": end}
    route = "/api/audio-take-trim"
    settings_route = "/api/speech?" + urlencode(bound)
    monkeypatch.delenv("LIXITY_SOUNDCRAFT_CLI", raising=False)
    monkeypatch.setattr("lixity.speech_record.get_microphone_status", lambda: {"devices": []})
    assert json.loads(send(port, settings_route).body)["can_trim_take"] is False
    assert send(port, route, payload=payload).status == 400

    calls = []
    state = "exact"

    def fake_soundcraft(argv, *, cwd, env, timeout, **kwargs):
        calls.append(argv[1])
        assert Path(argv[0]) == Path(sys.executable)
        assert env["HOME"] == env["TMPDIR"] == str(cwd)
        assert env["SOUNDCRAFT_NO_PREFS"] == "1"
        assert "EXAMPLE_UNRELATED_API_SECRET" not in env
        assert cwd.is_dir() and source.parent not in cwd.parents
        assert 0 < timeout <= 30
        temporary_folders.add(cwd)
        if argv[1] == "--version":
            return CompletedProcess(argv, 0, b"soundcraft-cli 0.20.1 (fixture)\n")
        if argv[1] == "run":
            assert (cwd / "take.wav").read_bytes() == original_wav
            commands = dict(argument.split("=", 1) for argument in argv[3::2])
            assert json.loads(commands["edit.select"]) == {"tracks": ["take"], "start": start, "end": end, "exact": True}
        elif argv[1] == "convert":
            assert argv[-3:] == ["--bit-depth", "16", "--no-dither"]
            result = expected if state != "corrupt" else expected[:-2] + b"\x00\x18"
            Path(argv[3]).write_bytes(wav_bytes(result))
            if state == "stale":
                source.write_text("## Revised\n\nA changed manuscript.\n", encoding="utf-8")
        return CompletedProcess(argv, 0)

    temporary_folders = set()
    monkeypatch.setenv("LIXITY_SOUNDCRAFT_CLI", sys.executable)
    monkeypatch.setenv("EXAMPLE_UNRELATED_API_SECRET", "secret-fixture")
    monkeypatch.setattr(speech_trim.subprocess, "run", fake_soundcraft)
    trim_capabilities = json.loads(send(port, settings_route).body)
    assert trim_capabilities["can_trim_take"] is True
    assert trim_capabilities["take_trim_limit_seconds"] == speech_trim.MAX_TRIM_INPUT_SECONDS
    assert trim_capabilities["reference_format"] == {
        "channels": 1, "sample_rate_hz": 24000, "sample_width_bits": 16,
        "min_seconds": 1, "max_seconds": 60, "max_bytes": 3 * 1024**2, "max_transcript_chars": 2000,
    }

    wrong_rate = base64.b64encode(wav_bytes(pcm, 16000)).decode("ascii")
    for invalid in ({"start_frame": True}, {"end_frame": end + 1}, {"audio": "invalid Base64"},
                    {"audio": wrong_rate}, {"path": "unused"}):
        assert send(port, route, payload={**payload, **invalid}).status == 400
    assert not calls

    before = set(source.parent.iterdir())
    result = send(port, route, payload=payload)
    assert result.status == 200, result.body
    with wave.open(io.BytesIO(base64.b64decode(json.loads(result.body)["audio"])), "rb") as excerpt:
        assert excerpt.getparams()[:4] == (1, 2, 24000, end - start)
        assert excerpt.readframes(excerpt.getnframes()) == expected
    assert calls == ["--version", "run", "convert"]
    assert set(source.parent.iterdir()) == before
    assert context(source, handler) == bound

    state = "corrupt"
    assert send(port, route, payload=payload).status == 400
    state = "stale"
    assert send(port, route, payload=payload).status == 409
    assert all(not folder.exists() for folder in temporary_folders)


@pytest.mark.parametrize("language", ["en", "de"])
def test_base_direction_conflict_explains_opt_in_without_silencing_direction(speech_server, language, capsys):
    from lixity.cli import main
    from lixity.speech_direction import direction_state, save_direction
    from lixity.speech_profiles import AudioProfile
    from lixity.speech_references import save_reference

    port, source, handler, _observed = speech_server
    handler.language = language
    reference = save_reference(source.parent, generate_silence_wav(1), "Synthetic reference.")
    view = direction_state(source.parent, source, language=language)
    entry = {"anchor": view["passages"][0]["anchor"], "instructions": "Read quietly."}
    save_direction(source.parent, source, entry, expected_source_sha256=view["source_sha256"],
                   expected_settings_sha256=view["settings_sha256"],
                   expected_direction_sha256=view["direction_sha256"], language=language)
    profile = AudioProfile(engine="qwen3-base", voice="reference", reference_id=reference.id, language=language)
    payload = {**context(source, handler), "mode": "chapter", "chapter": 1, "profile": profile.model_dump()}

    response = send(port, "/api/speech-plan", payload=payload)
    assert response.status == 200
    exported = json.loads(response.body)
    assert any(row["instructions"] == "Read quietly." for row in exported["timeline"]["segments"])
    response = send(port, "/api/speech-render", payload=payload)
    assert response.status == 400
    message = json.loads(response.body)["message"]
    assert "Qwen Base" in message and "validation error" not in message
    assert ("Passagenregie" if language == "de" else "passage direction") in message
    assert ("Stimmzuordnungen" if language == "de" else "voice assignments") in message
    assert ("Pausen" if language == "de" else "pauses") in message
    # A deliberate choice ignores all passage controls, while leaving saved direction intact.
    response = send(port, "/api/speech-plan", payload={**payload, "ignore_direction": True})
    assert response.status == 200
    assert len(direction_state(source.parent, source, language=language)["directions"]) == 1

    args = ["read-aloud", "--project", str(source.parent), "--chapter", "1", "--plan-only",
            "--engine", "qwen3-base", "--voice", "reference", "--reference-id", reference.id,
            "--instructions", "", "--language", language]
    assert main(args) == 0
    capsys.readouterr()
    assert main([value for value in args if value != "--plan-only"]) != 0
    cli_error = capsys.readouterr().err
    assert "--no-direction" in cli_error
    assert "voice assignments" in cli_error and "pauses" in cli_error
    assert "validation error" not in cli_error
    assert main([*args, "--no-direction"]) == 0


@pytest.mark.parametrize("saved", [False, True], ids=["draft", "saved"])
def test_first_paragraph_preview_keeps_all_directed_segments(speech_server, saved, capsys):
    from lixity.cli import main
    from lixity.speech_direction import direction_state, save_direction

    port, source, handler, _observed = speech_server
    view = direction_state(source.parent, source, language="en")
    entry = {"anchor": view["passages"][0]["anchor"], "start": 0, "end": 6, "instructions": "Calm."}
    if saved:
        save_direction(source.parent, source, entry, expected_source_sha256=view["source_sha256"],
                       expected_settings_sha256=view["settings_sha256"],
                       expected_direction_sha256=view["direction_sha256"], language="en")
    payload = {**context(source, handler), "mode": "preview", "chapter": 1}
    if not saved:
        payload["draft_direction"] = entry
    response = send(port, "/api/speech-plan", payload=payload)
    assert response.status == 200, response.body
    result = json.loads(response.body)
    segments = result["plan"]["segments"]
    assert [row["text"] for row in segments] == ["A bird", "crosses the garden."]
    assert [row["profile"]["instructions"] for row in segments] == ["Calm.", ""]
    assert result["context"]["excerpt"] == "A bird crosses the garden."
    assert result["context"]["truncated"] is False
    if saved:
        assert main(["read-aloud", "--project", str(source.parent), "--chapter", "1", "--preview", "--plan-only"]) == 0
        cli = json.loads(capsys.readouterr().out)
        assert cli["segments"] == segments


@pytest.mark.parametrize("explicit_selection", [False, True])
def test_preview_rejects_draft_for_different_or_changed_passage(speech_server, explicit_selection):
    from lixity.speech_direction import speech_passages

    port, source, handler, observed = speech_server
    first, second = [row["anchor"] for row in speech_passages(source.read_text(), "en")]
    payload = {**context(source, handler), "mode": "preview", "chapter": 1}
    if explicit_selection:
        payload["paragraph"] = first
    for draft_anchor in (second, {**first, "paragraph_sha256": "0" * 64}):
        for route in ("/api/speech-plan", "/api/speech-render"):
            response = send(port, route, payload={
                **payload, "draft_direction": {"anchor": draft_anchor, "instructions": "Calm."},
            })
            assert response.status == 400, response.body
            assert "different or changed preview passage" in json.loads(response.body)["message"]
    assert observed == []


def test_preview_rejects_source_changed_while_loading_direction(speech_server, monkeypatch):
    from lixity.server import routes_speech

    port, source, handler, observed = speech_server
    original = routes_speech.direction_state

    def revised_direction(*args, **kwargs):
        source.write_text("## Revised\n\nA different passage.\n", encoding="utf-8")
        return original(*args, **kwargs)

    monkeypatch.setattr(routes_speech, "direction_state", revised_direction)
    response = send(port, "/api/speech-plan",
                    payload={**context(source, handler), "mode": "preview", "chapter": 1})
    assert response.status == 409, response.body
    assert "changed while preparing speech" in json.loads(response.body)["message"]
    assert observed == []


def test_zonos_preview_validates_direction_only_for_its_selected_paragraph(speech_server, monkeypatch, capsys):
    from lixity.cli import main
    from lixity.speech_direction import direction_state, save_direction
    from lixity.speech_profiles import AudioProfile

    port, source, handler, observed = speech_server
    clean = "Eine Amsel kreuzt den Garten."
    directed = "Der Wind kommt vom Tal."
    source.write_text(f"## Anfang\n\n{clean}\n\n{directed}\n", encoding="utf-8")
    handler.language = "de"
    view = direction_state(source.parent, source, language="de")
    first, second = [row["anchor"] for row in view["passages"]]
    instruction = {"anchor": second, "instructions": "Leise lesen."}
    saved = save_direction(source.parent, source, instruction, expected_source_sha256=view["source_sha256"],
                           expected_settings_sha256=view["settings_sha256"],
                           expected_direction_sha256=view["direction_sha256"], language="de")
    profile = AudioProfile(engine="mlx-audio", voice="liesel", language="de")
    bound = context(source, handler)
    payload = {**bound, "chapter": 1, "profile": profile.model_dump()}

    for scope in ({"mode": "chapter"}, {"mode": "preview", "paragraph": second}):
        response = send(port, "/api/speech-render", payload={**payload, **scope})
        assert response.status == 400
        assert "Freie Regietexte" in json.loads(response.body)["message"]
    assert observed == []

    for selection in ({}, {"paragraph": first}):
        response = send(port, "/api/speech-render", payload={**payload, "mode": "preview", **selection})
        assert response.status == 202, response.body
        job = json.loads(response.body)["job"]
        assert job["context"]["title"] == "Anfang"
        assert job["context"]["excerpt"] == clean
        for key in first:
            if selection:
                assert job["context"][key] == first[key]
            else:
                assert key not in job["context"]
        query = urlencode({**bound, "id": job["id"]})
        for _ in range(100):
            status = json.loads(send(port, "/api/speech-job?" + query).body)["job"]["state"]
            if status not in ("pending", "running"):
                break
            time.sleep(0.01)
        assert status == "ready"
    assert observed == [clean, clean]

    cli_spoken = []

    def synthesize(text, *_args, **_kwargs):
        cli_spoken.append(text)
        return generate_silence_wav(0.01, sample_rate=24000)

    monkeypatch.setattr("lixity.speech._synthesize_segment", synthesize)
    output = source.parent / "preview.wav"
    args = ["read-aloud", "--project", str(source.parent), "--chapter", "1",
            "--engine", "mlx-audio", "--voice", "liesel", "--language", "de", "-o", str(output)]
    assert main([*args, "--preview"]) == 0
    assert main([*args, "--preview-line", str(first["start_line"])]) == 0
    assert cli_spoken == [clean, clean] and output.read_bytes().startswith(b"RIFF")
    capsys.readouterr()
    assert main([*args, "--preview-line", str(second["start_line"])]) != 0
    assert "ZONOS3 cannot render free-text" in capsys.readouterr().err
    assert cli_spoken == [clean, clean]
    assert direction_state(source.parent, source, language="de")["direction_sha256"] == saved["direction_sha256"]


def test_first_paragraph_preview_does_not_report_truncation_for_complete_split_paragraph(speech_server):
    port, source, handler, _observed = speech_server
    paragraph = "A quiet bird flies. " * 45
    source.write_text("## First\n\n" + paragraph.strip() + "\n", encoding="utf-8")
    payload = {**context(source, handler), "mode": "preview", "chapter": 1}
    response = send(port, "/api/speech-plan", payload=payload)
    assert response.status == 200, response.body
    result = json.loads(response.body)
    segments = result["plan"]["segments"]
    assert len(segments) > 1
    assert " ".join(row["text"] for row in segments) == paragraph.strip()
    assert result["context"]["truncated"] is False
    rendered = send(port, "/api/speech-render", payload=payload)
    assert rendered.status == 202, rendered.body
    assert json.loads(rendered.body)["job"]["context"]["preview_segments"] == [row["text"] for row in segments]
    assert len(result["context"]["excerpt"]) <= 601
    assert result["context"]["excerpt"].endswith("…")


def test_first_paragraph_preview_context_matches_selected_paragraph_after_quote(speech_server):
    port, source, handler, observed = speech_server
    long_word = "x" * 601
    source.write_text(f"## First\n\n> A quoted opening.\n\nA bird crosses the garden.\n\n{long_word}\n", encoding="utf-8")
    payload = {**context(source, handler), "mode": "preview", "chapter": 1}
    response = send(port, "/api/speech-plan", payload=payload)
    assert response.status == 200, response.body
    result = json.loads(response.body)
    assert [row["text"] for row in result["plan"]["segments"]] == ["A bird crosses the garden."]
    assert result["context"]["excerpt"] == "A bird crosses the garden."
    assert result["context"]["truncated"] is False
    chapter = send(port, "/api/speech-render", payload={**payload, "mode": "chapter"})
    assert chapter.status == 400, chapter.body
    assert "exceeds the speech segment limit" in json.loads(chapter.body)["message"]
    assert observed == []


def test_preview_without_anchored_paragraph_does_not_read_chapter_heading(speech_server, capsys):
    from lixity.cli import main

    port, source, handler, _observed = speech_server
    source.write_text("## First\n\n> A quoted opening.\n", encoding="utf-8")
    response = send(port, "/api/speech-plan", payload={**context(source, handler), "mode": "preview", "chapter": 1})
    assert response.status == 400
    assert "No anchored paragraph" in json.loads(response.body)["message"]
    assert main(["read-aloud", "--project", str(source.parent), "--chapter", "1", "--preview", "--plan-only"]) != 0
    assert "No anchored paragraph" in capsys.readouterr().err


@pytest.mark.parametrize("explicit_paragraph", [False, True])
def test_first_paragraph_preview_rejects_over_limit_for_both_entry_points(speech_server, explicit_paragraph, capsys):
    from lixity.cli import main
    from lixity.speech_direction import speech_passages

    port, source, handler, _observed = speech_server
    source.write_text("## First\n\n" + "A quiet bird flies. " * 350 + "\n", encoding="utf-8")
    payload = {**context(source, handler), "mode": "preview", "chapter": 1}
    if explicit_paragraph:
        payload["paragraph"] = speech_passages(source.read_text(), "en")[0]["anchor"]
    response = send(port, "/api/speech-plan", payload=payload)
    assert response.status == 200
    assert sum(len(row["text"]) for row in json.loads(response.body)["timeline"]["segments"]) > 6000
    response = send(port, "/api/speech-render", payload=payload)
    assert response.status == 400
    assert "exceeds 6000 characters" in json.loads(response.body)["message"]
    output = source.parent / "preview.wav"
    args = ["read-aloud", "--project", str(source.parent), "--chapter", "1", "-o", str(output)]
    args += ["--preview-line", str(payload["paragraph"]["start_line"])] if explicit_paragraph else ["--preview"]
    assert main(args) != 0
    assert "exceeds 6000 characters" in capsys.readouterr().err
    assert not output.exists()


def test_speech_fixture_does_not_probe_external_workers(speech_server, monkeypatch):
    port, source, handler, _observed = speech_server

    def forbidden(*_args, **_kwargs):
        raise AssertionError("Synthetic speech fixture contacted a worker")

    monkeypatch.setattr("lixity.speech_worker.urllib.request.build_opener", forbidden)
    monkeypatch.setattr("lixity.speech_pokka.pokka_status", lambda: {"state": "unavailable"})
    response = send(port, "/api/speech?" + urlencode(context(source, handler)))
    assert response.status == 200
    workers = json.loads(response.body)["workers"]
    assert [worker["state"] for worker in workers] == ["unavailable"] * 6
    assert workers[-1]["engines"] == ["pokka"]


def test_speech_view_exposes_actual_workers_without_sensitive_details(speech_server, monkeypatch):
    from lixity.speech_profiles import (
        QWEN_BASE_MODEL,
        QWEN_DEFAULT_VOICE,
        AudioProfile,
        AudioSettings,
    )

    port, source, handler, _observed = speech_server
    observed_targets = []

    def health(target, **kwargs):
        observed_targets.append(target)
        return {"target": target, "state": "ready" if target == "local" else "unavailable",
                "transport": "loopback" if target == "local" else "ssh",
                "model": QWEN_BASE_MODEL if target == "local" else None}

    monkeypatch.setattr("lixity.speech_status.worker_health", health)
    mlx = {"target": "local", "state": "ready", "model_matches": True}
    monkeypatch.setattr("lixity.speech_providers.external_provider_status", lambda profile, *, engine: mlx)
    pokka = {"target": "local", "state": "ready", "model_matches": True, "backend": "metal"}
    monkeypatch.setattr("lixity.speech_pokka.pokka_status", lambda: pokka)
    response = send(port, "/api/speech?" + urlencode(context(source, handler)))
    assert response.status == 200
    data = json.loads(response.body)
    assert data["profile_constraints"] == {
        "maximum": AudioSettings.model_json_schema()["properties"]["profiles"]["maxProperties"],
        "default_paragraph_pause": AudioProfile.model_fields["paragraph_pause"].default,
        "default_scene_pause": AudioProfile.model_fields["scene_pause"].default,
    }
    assert data["capabilities"]["qwen3"]["default_voice"] == QWEN_DEFAULT_VOICE
    assert {row["target"] for row in data["workers"]} == {"local", "jetson"}
    local, remote = data["workers"][:2]
    assert local["state"] == "ready" and local["model"] == QWEN_BASE_MODEL
    assert remote["state"] == "unavailable" and remote["model"] is None
    assert all(row["model_matches"] is None for row in data["workers"][:-2])
    assert data["workers"][-2:] == [{**mlx, "engines": ["mlx-audio"]}, {**pokka, "engines": ["pokka"]}]
    assert set(observed_targets) == {"local", "jetson"}
    assert "A bird crosses" not in json.dumps(data["workers"])


@pytest.mark.parametrize(("engine", "target", "transport"), [
    ("openai-compatible", "provider", "http"),
    ("mlx-audio", "local", "isolated-process"),
])
def test_speech_view_marks_external_worker_with_its_configured_engine(
    speech_server, monkeypatch, engine, target, transport,
):
    port, source, handler, _observed = speech_server
    config = source.parent / "lixity.toml"
    config.write_text(f'''language = "en"
[audio]
schema_version = "lixity-audio-settings/5"
selected = "narrator"
[audio.profiles.narrator]
engine = "{engine}"
base_url = "https://speech.example.invalid/v1"
model = "synthetic-model"
voice = "synthetic-voice"
''')
    worker = {"target": target, "transport": transport, "state": "unknown", "model": "synthetic-model"}

    def provider_status(profile):
        assert profile.engine == engine
        return worker

    monkeypatch.setattr("lixity.speech_providers.external_provider_status", provider_status)
    response = send(port, "/api/speech?" + urlencode(context(source, handler)))
    assert response.status == 200, response.body
    assert json.loads(response.body)["workers"] == [{**worker, "engines": [engine]}]


def test_speech_view_allows_probing_selected_engine_before_saving_profile(speech_server, monkeypatch):
    port, source, handler, _observed = speech_server
    worker = {"target": "local", "transport": "isolated-process", "state": "ready", "model": "mlx-community/ZONOS3-Mini"}
    monkeypatch.setattr(
        "lixity.speech_providers.external_provider_status",
        lambda profile, *, engine=None: {**worker, "configured": profile is not None, "probed_engine": engine},
    )
    query = urlencode({**context(source, handler), "engine": "mlx-audio"})
    response = send(port, "/api/speech?" + query)
    assert response.status == 200, response.body
    assert json.loads(response.body)["workers"] == [
        {**worker, "configured": False, "probed_engine": "mlx-audio", "engines": ["mlx-audio"]}
    ]
    bad_query = urlencode({**context(source, handler), "engine": "unknown-engine"})
    assert send(port, "/api/speech?" + bad_query).status == 400


@pytest.mark.parametrize(("audio_section", "settings_present", "expected_error"), [
    ("", False, "Unsupported Qwen language"),
    ('\n[audio]\nschema_version = "invalid"\n', True, "schema_version"),
])
def test_speech_view_distinguishes_missing_and_invalid_audio_settings(
    speech_server, audio_section, settings_present, expected_error,
):
    port, source, handler, _observed = speech_server
    handler.language = "nl"
    (source.parent / "lixity.toml").write_text('language = "nl"\n' + audio_section)

    response = send(port, "/api/speech?" + urlencode(context(source, handler)))
    assert response.status == 200, response.body
    data = json.loads(response.body)
    assert data["settings"] is None
    assert data["audio_settings_present"] is settings_present
    assert expected_error in data["configuration_error"]


def test_speech_view_rejects_stale_context_before_probing_workers(speech_server, monkeypatch):
    port, source, handler, _observed = speech_server
    calls = []
    monkeypatch.setattr("lixity.speech_status.worker_health", calls.append)
    bound = context(source, handler)
    bound["source_sha256"] = "stale"
    assert send(port, "/api/speech?" + urlencode(bound)).status == 409
    assert calls == []


def test_voice_reference_quality_inspection_is_bound_and_read_only(speech_server):
    from lixity.speech_references import load_reference, save_reference

    port, source, handler, _observed = speech_server
    reference = save_reference(source.parent, generate_silence_wav(1), "Synthetic quality reference.")
    payload = {**context(source, handler), "action": "inspect_reference", "reference_id": reference.id}
    response = send(port, "/api/audio-microphone", payload=payload)
    assert response.status == 200, response.body
    data = json.loads(response.body)
    assert data["reference_id"] == reference.id
    assert data["quality"]["notes"][0]["code"] == "silent"
    assert send(port, "/api/audio-microphone", payload={**payload, "source_sha256": "0" * 64}).status == 409
    assert send(port, "/api/audio-microphone", payload={**payload, "extra": True}).status == 400
    assert load_reference(source.parent, reference.id) == reference


def test_voice_reference_delete_is_bound_and_protects_every_saved_profile(speech_server):
    from lixity.speech_references import load_reference, save_reference

    port, source, handler, _observed = speech_server
    config = source.parent / "lixity.toml"
    unused = save_reference(source.parent, generate_silence_wav(1), "Synthetic unused recording.")
    assigned = save_reference(source.parent, generate_silence_wav(1), "Synthetic assigned recording.")
    config.write_text(f'''language = "en"
[audio]
schema_version = "lixity-audio-settings/5"
selected = "narrator"
[audio.profiles.narrator]
engine = "qwen3"
[audio.profiles.other]
engine = "qwen3-base"
voice = "reference"
reference_id = "{assigned.id}"
''')
    settings_before, text_before = config.read_bytes(), source.read_bytes()
    route = "/api/audio-microphone"
    payload = {**context(source, handler), "action": "delete_reference", "reference_id": unused.id}
    assert send(port, route, payload={"action": "delete_reference", "reference_id": unused.id}).status == 400
    assert send(port, route, payload={**payload, "source_sha256": "0" * 64}).status == 409
    assert send(port, route, payload={**payload, "project_token": "0" * 64}).status == 409
    assert send(port, route, payload={**payload, "reference_id": "../outside"}).status == 400
    blocked = send(port, route, payload={**payload, "reference_id": assigned.id})
    assert blocked.status == 409
    assert json.loads(blocked.body)["code"] == "reference-in-use"
    assert load_reference(source.parent, unused.id) == unused

    removed = send(port, route, payload=payload)
    assert removed.status == 200, removed.body
    assert json.loads(removed.body) == {"ok": True, "reference_id": unused.id}
    view = send(port, "/api/speech?" + urlencode(context(source, handler)))
    assert view.status == 200, view.body
    assert [item["id"] for item in json.loads(view.body)["references"]] == [assigned.id]
    assert load_reference(source.parent, assigned.id) == assigned
    assert config.read_bytes() == settings_before and source.read_bytes() == text_before


def test_voice_reference_delete_rechecks_context_before_unlinking(speech_server, monkeypatch):
    from lixity import speech_references

    port, source, handler, _observed = speech_server
    reference = speech_references.save_reference(source.parent, generate_silence_wav(1), "Synthetic recording.")
    config = source.parent / "lixity.toml"
    payload = {**context(source, handler), "action": "delete_reference", "reference_id": reference.id}
    read_record = speech_references._read_record

    def read_then_change(repository, reference_id):
        current = read_record(repository, reference_id)
        config.write_text('language = "de"\n')
        return current

    with monkeypatch.context() as scoped:
        scoped.setattr(speech_references, "_read_record", read_then_change)
        response = send(port, "/api/audio-microphone", payload=payload)
    assert response.status == 409
    assert speech_references.load_reference(source.parent, reference.id) == reference


@pytest.mark.parametrize("duration", [1, 60])
def test_recording_save_reports_incompatible_activation_without_switching_engine(speech_server, duration, monkeypatch):
    import base64

    from lixity.speech_references import load_reference

    port, source, _handler, _observed = speech_server
    settings_path = source.parent / "lixity.toml"
    before = settings_path.read_bytes() if settings_path.exists() else None
    recording = generate_silence_wav(duration)
    events = []
    monkeypatch.setattr("lixity.server.routes_speech.log_event",
                        lambda _logger, event, **fields: events.append((event, fields)))
    response = send(port, "/api/audio-microphone", payload={
        "action": "save_reference", "profile_id": "narrator", "transcript": "Synthetic reference.",
        "audio": base64.b64encode(recording).decode(),
    })
    assert response.status == 200
    data = json.loads(response.body)
    assert data["ok"] is True and data["reference"]["id"]
    assert load_reference(source.parent, data["reference"]["id"]).audio == recording
    assert data["activation"]["state"] == "failed"
    assert data["activation"]["message"]
    assert (settings_path.read_bytes() if settings_path.exists() else None) == before
    assert events == [("audio_reference_saved", {"activation": "failed", "dashboard_reload_required": False})]


@pytest.mark.parametrize("changed_file", ["manuscript.md", "lixity.toml"])
def test_bound_recording_save_rejects_changed_context_before_any_write(speech_server, changed_file):
    import base64

    from lixity.speech_references import list_references

    port, source, handler, _observed = speech_server
    payload = {**context(source, handler), "action": "save_reference", "profile_id": "narrator",
               "audio": base64.b64encode(generate_silence_wav(1)).decode(), "transcript": "Synthetic reference."}
    changed = source.parent / changed_file
    changed.write_text(changed.read_text() + "\n", encoding="utf-8")
    settings_path = source.parent / "lixity.toml"
    before = settings_path.read_bytes()
    response = send(port, "/api/audio-microphone", payload=payload)
    assert response.status == 409
    assert json.loads(response.body)["ok"] is False
    assert list_references(source.parent) == []
    assert settings_path.read_bytes() == before


@pytest.mark.parametrize("missing", ["project_token", "source_sha256"])
def test_bound_recording_save_rejects_partial_context_before_any_write(speech_server, missing):
    import base64

    from lixity.speech_references import list_references

    port, source, handler, _observed = speech_server
    payload = {**context(source, handler), "action": "save_reference", "profile_id": "narrator",
               "audio": base64.b64encode(generate_silence_wav(1)).decode(), "transcript": "Synthetic reference."}
    del payload[missing]
    settings_path = source.parent / "lixity.toml"
    before = settings_path.read_bytes()
    response = send(port, "/api/audio-microphone", payload=payload)
    assert response.status == 400
    assert list_references(source.parent) == []
    assert settings_path.read_bytes() == before


@pytest.mark.parametrize("engine", ["qwen3-base", "mlx-audio", "pokka"])
@pytest.mark.parametrize("refresh_error", [None, ValueError, RuntimeError])
def test_bound_recording_save_activates_only_the_validated_reference_profile(
    speech_server, monkeypatch, engine, refresh_error
):
    import base64

    from lixity.config import prepare_project_settings, read_explicit_project_config
    from lixity.speech_profiles import AudioProfile, AudioSettings, parse_audio_settings
    from lixity.speech_references import list_references, save_reference

    port, source, handler, _observed = speech_server
    original = save_reference(source.parent, generate_silence_wav(1), "Original synthetic reference.")
    if engine == "mlx-audio":
        profile = AudioProfile(engine="mlx-audio", language="de", voice="liesel")
        audio = AudioSettings(schema_version="lixity-audio-settings/5", selected="narrator", profiles={"narrator": profile})
    elif engine == "pokka":
        profile = AudioProfile(engine="pokka", language="de", voice="de")
        audio = AudioSettings(schema_version="lixity-audio-settings/6", selected="narrator", profiles={"narrator": profile})
    else:
        profile = AudioProfile(engine="qwen3-base", voice="reference", reference_id=original.id)
        audio = AudioSettings(selected="narrator", profiles={"narrator": profile})
    prepare_project_settings(source.parent, {"audio": audio.model_dump(by_alias=True)}).commit()
    handler.refresh()
    payload = {**context(source, handler), "action": "save_reference", "profile_id": "narrator",
               "audio": base64.b64encode(generate_silence_wav(1)).decode(), "transcript": "New synthetic reference."}
    if refresh_error:
        def fail_refresh():
            raise refresh_error("Synthetic dashboard rebuild failure")
        monkeypatch.setattr(handler, "refresh", staticmethod(fail_refresh))
    response = send(port, "/api/audio-microphone", payload=payload)
    assert response.status == 200
    result = json.loads(response.body)
    assert result["activation"]["state"] == "activated"
    saved = parse_audio_settings(read_explicit_project_config(source.parent)["audio"])
    assert saved.profiles["narrator"].reference_id == result["reference"]["id"] != original.id
    assert saved.profiles["narrator"].voice == "reference"
    assert saved.profiles["narrator"].engine == engine
    assert len(list_references(source.parent)) == 2
    assert result["reload_required"] is bool(refresh_error)
    assert bool(result["refresh_warning"]) is bool(refresh_error)


@pytest.mark.parametrize("changed_file", ["manuscript.md", "lixity.toml"])
def test_speech_view_rechecks_context_after_probing_workers(speech_server, monkeypatch, changed_file):
    port, source, handler, _observed = speech_server
    bound = context(source, handler)

    def health(target, **kwargs):
        if target == "local":
            changed = source.parent / changed_file
            changed.write_text(changed.read_text() + "\n", encoding="utf-8")
        return {"target": target, "state": "unavailable", "transport": "loopback", "model": None}

    monkeypatch.setattr("lixity.speech_status.worker_health", health)
    assert send(port, "/api/speech?" + urlencode(bound)).status == 409


def test_preview_and_download_are_bound_to_actual_source_without_writes(speech_server):
    port, source, handler, observed = speech_server
    before = source.read_bytes()
    bound = context(source, handler)
    response = send(port, "/api/speech?" + urlencode(bound))
    assert response.status == 200, response.body
    data = json.loads(response.body)
    assert data["settings"]["selected"] == "narrator" and len(data["chapters"]) == 2
    assert set(data["capabilities"]) == {"qwen3", "qwen3-design", "qwen3-base", "coqui", "coqui-reference", "f5-tts", "ims-toucan", "openai-compatible", "mlx-audio", "zonos3-official", "pokka"}
    assert data["requires_migration"] is False
    assert data["capabilities"]["qwen3"]["instructions"] is True
    assert data["settings"]["profiles"]["narrator"]["engine"] == "qwen3"
    request = {
        **bound,
        "mode": "preview",
        "chapter": 1,
        "profile": data["settings"]["profiles"]["narrator"],
    }
    response = send(port, "/api/speech-render", payload=request)
    assert response.status == 202, response.body
    identifier = json.loads(response.body)["job"]["id"]
    query = urlencode({**bound, "id": identifier})
    for _ in range(100):
        response = send(port, "/api/speech-job?" + query)
        if json.loads(response.body)["job"]["state"] == "ready":
            break
        time.sleep(0.01)
    audio = send(port, "/api/speech-audio?" + query)
    assert audio.status == 200 and audio.body.startswith(b"RIFF")
    assert audio.headers["content-type"] == "audio/wav"
    assert observed == ["A bird crosses the garden."]
    assert source.read_bytes() == before
    assert not (source.parent / ".lixity/audio/exports").exists()
    source.write_text(source.read_text() + "Changed source.\n")
    assert send(port, "/api/speech-audio?" + query).status == 409


def test_finished_chapter_survives_temporary_job_cleanup(speech_server):
    from lixity.speech_artifacts import list_project_audio, read_project_audio

    port, source, handler, _observed = speech_server
    bound = context(source, handler)
    response = send(port, "/api/speech-render", payload={**bound, "mode": "chapter", "chapter": 1})
    assert response.status == 202, response.body
    query = urlencode({**bound, "id": json.loads(response.body)["job"]["id"]})
    for _ in range(100):
        state = json.loads(send(port, "/api/speech-job?" + query).body)["job"]["state"]
        if state not in ("pending", "running"):
            break
        time.sleep(.01)
    assert state == "ready"
    entries = list_project_audio(source.parent, source_sha256=bound["source_sha256"], max_chapter=2)
    assert len(entries) == 1 and entries[0].chapter == 1
    cancelled = send(port, "/api/speech-cancel", payload={**bound, "id": json.loads(response.body)["job"]["id"]})
    assert cancelled.status == 200
    assert read_project_audio(source.parent, entries[0]) == generate_silence_wav(.01)


def test_terminal_poll_logs_one_correlated_status_without_render_error_text(speech_server, monkeypatch, caplog):
    def fail_render(*_args, **_kwargs):
        raise RuntimeError("SYNTHETIC_PRIVATE_WORKER_DETAIL")

    monkeypatch.setattr("lixity.speech_jobs.render_speech_audio", fail_render)
    port, source, handler, _observed = speech_server
    bound = context(source, handler)
    with caplog.at_level("INFO", logger="lixity.speech.jobs"):
        response = send(port, "/api/speech-render", payload={**bound, "mode": "preview", "chapter": 1})
        assert response.status == 202
        diagnostic_id = response.headers["x-lixity-diagnostic-id"]
        query = urlencode({**bound, "id": json.loads(response.body)["job"]["id"]})
        status_url = "/api/speech-job?" + query
        for _ in range(100):
            state = json.loads(send(port, status_url).body)["job"]["state"]
            if state == "error":
                break
            time.sleep(.01)
        assert state == "error"
        assert json.loads(send(port, status_url).body)["job"]["state"] == "error"

    events = [record.lixity_event for record in caplog.records
              if getattr(record, "lixity_event", {}).get("stage") == "status_read"]
    assert events == [{"event": "audio_job", "id": diagnostic_id, "stage": "status_read", "status": "error"}]
    assert "SYNTHETIC_PRIVATE_WORKER_DETAIL" not in caplog.text


def test_explicit_chapter_import_is_bound_and_does_not_create_voice_reference(speech_server):
    import base64

    port, source, handler, _observed = speech_server
    bound = context(source, handler)
    payload = {**bound, "chapter": 2, "audio": base64.b64encode(generate_silence_wav(.1)).decode()}
    imported = send(port, "/api/speech-audio-import", payload=payload)
    assert imported.status == 200, imported.body
    entry = json.loads(imported.body)["artifact"]
    assert entry["chapter"] == 2 and entry["origin"] == "imported"
    assert not (source.parent / ".lixity/audio-references").exists()
    listed = send(port, "/api/speech-audio-artifacts?" + urlencode(bound))
    assert listed.status == 200, listed.body
    assert json.loads(listed.body)["artifacts"] == [entry]
    assert send(port, "/api/speech-audio-import", payload={**payload, "chapter": 99}).status == 400
    assert send(port, "/api/speech-audio-import", payload={**payload, "source_sha256": "0" * 64}).status == 409
    assert send(port, "/api/speech-audio-import", payload={**payload, "audio": "invalid@@"}).status == 400
    assert send(port, "/api/speech-audio-import", payload={**payload, "path": "/private/audio.wav"}).status == 400


def test_global_lexicon_reaches_ui_draft_plan_and_survives_profile_save(speech_server):
    from lixity.config import read_explicit_project_config

    port, source, handler, _observed = speech_server
    config = source.parent / "lixity.toml"
    config.write_text('''language = "en"
[audio]
schema_version = "lixity-audio-settings/2"
selected = "narrator"
pronunciations = { BIRD = "berd" }
pronunciation_matching = { case_sensitive = false, whole_words = true }
[audio.profiles.narrator]
engine = "qwen3"
pronunciations = { garden = "gardn" }
''')
    bound = context(source, handler)
    response = send(port, "/api/speech?" + urlencode(bound))
    assert response.status == 200, response.body
    audio = json.loads(response.body)["settings"]
    assert audio["pronunciations"] == {"BIRD": "berd"}
    profile = audio["profiles"]["narrator"]
    response = send(port, "/api/speech-plan", payload={**bound, "mode": "preview", "chapter": 1,
                                                       "profile": profile})
    assert response.status == 200, response.body
    assert json.loads(response.body)["plan"]["segments"][0]["text"] == "A berd crosses the gardn."
    profile["voice"] = "Vivian"
    response = send(port, "/api/settings", payload={"project_token": bound["project_token"], "audio": audio})
    assert response.status == 200, response.body
    stored = read_explicit_project_config(source.parent)["audio"]
    assert stored["schema_version"] == "lixity-audio-settings/2"
    assert stored["pronunciations"] == {"BIRD": "berd"}
    assert stored["pronunciation_matching"] == {"case_sensitive": False, "whole_words": True}
    assert stored["profiles"]["narrator"]["pronunciations"] == {"garden": "gardn"}


@pytest.mark.parametrize(
    "change",
    [
        {"text": "Browser manuscript"},
        {"path": "../other.md"},
        {"mode": "whole-book"},
        {"chapter": 0},
        {"chapter": True},
    ],
)
def test_arbitrary_or_invalid_render_requests_fail(speech_server, change):
    port, source, handler, observed = speech_server
    response = send(
        port,
        "/api/speech-render",
        payload={**context(source, handler), "mode": "preview", "chapter": 1, **change},
    )
    assert response.status == 400, response.body
    assert observed == []


def test_cross_origin_and_old_context_cannot_access_audio(speech_server):
    port, source, handler, _observed = speech_server
    query = urlencode(context(source, handler))
    assert (
        send(port, "/api/speech?" + query, headers={"Origin": "https://example.invalid"}).status
        == 403
    )
    assert (
        send(port, "/api/speech?" + query.replace("source_sha256=", "source_sha256=wrong")).status
        == 409
    )


def test_observed_source_change_cancels_old_job_even_if_bytes_return(speech_server, monkeypatch):
    import threading

    import lixity.speech_jobs as jobs

    port, source, handler, _observed = speech_server
    original = source.read_bytes()
    release = threading.Event()
    entered = threading.Event()
    events = []
    monkeypatch.setattr(jobs, "log_event", lambda _logger, event, *args, **fields: events.append((event, fields)))

    def render(source, output, **kwargs):
        entered.set()
        release.wait(3)
        Path(output).write_bytes(generate_silence_wav(0.01))

    monkeypatch.setattr(jobs, "render_speech_audio", render)
    bound = context(source, handler)
    try:
        created = send(
            port, "/api/speech-render", payload={**bound, "mode": "preview", "chapter": 1}
        )
        identifier = json.loads(created.body)["job"]["id"]
        assert entered.wait(1)
        source.write_text(source.read_text() + "Changed.\n")
        cancelled = send(port, "/api/speech-cancel", payload={**bound, "id": identifier})
        assert cancelled.status == 409
        assert any(event == "audio_job" and fields.get("stage") == "stale_requested"
                   and fields.get("reason") == "source_changed" for event, fields in events)
        source.write_bytes(original)
        release.set()
        query = urlencode({**bound, "id": identifier})
        for _ in range(100):
            state = json.loads(send(port, "/api/speech-job?" + query).body)["job"]["state"]
            if state not in ("pending", "running"):
                break
            time.sleep(0.01)
        assert state == "cancelled"
        assert send(port, "/api/speech-audio?" + query).status == 400
    finally:
        release.set()


def test_reselecting_same_project_cannot_revive_an_earlier_job(speech_server):
    port, source, handler, _observed = speech_server
    bound = context(source, handler)
    created = send(port, "/api/speech-render", payload={**bound, "mode": "preview", "chapter": 1})
    identifier = json.loads(created.body)["job"]["id"]
    query = urlencode({**bound, "id": identifier})
    for _ in range(100):
        state = json.loads(send(port, "/api/speech-job?" + query).body)["job"]["state"]
        if state == "ready":
            break
        time.sleep(0.01)
    assert send(port, "/api/speech-audio?" + query).status == 200
    handler.publish_dashboard(handler.dashboard_html.body.decode(), handler.dashboard_info)
    handler.publish_dashboard(handler.dashboard_html.body.decode(), handler.dashboard_info)
    assert send(port, "/api/speech-audio?" + query).status == 400


@pytest.mark.parametrize("engine", ["qwen3", "qwen3-design"])
def test_qwen_chapters_reuse_completed_segments_but_previews_stay_fresh(speech_server, monkeypatch, engine):
    import lixity.speech_jobs as jobs
    from lixity.speech import render_speech_audio
    from lixity.speech_cache import project_audio_cache
    from lixity.speech_profiles import AudioProfile

    port, source, handler, _observed = speech_server
    before = source.read_bytes()
    calls = []
    monkeypatch.setattr(jobs, "render_speech_audio", render_speech_audio)
    monkeypatch.setattr("lixity.speech_qwen.synthesize_qwen",
                        lambda text, profile, **_kwargs: calls.append(text) or generate_silence_wav(.01, 24000))
    bound = context(source, handler)
    profile_data = {"engine": engine, "language": "en", "voice": "Ryan"}
    if engine == "qwen3-design":
        profile_data.update(voice="design", voice_description="A calm German narrator.")
    profile = AudioProfile.model_validate(profile_data).model_dump()

    def render(mode, fresh=False):
        response = send(port, "/api/speech-render", payload={**bound, "mode": mode, "chapter": 1, "profile": profile, "fresh_audio": fresh})
        assert response.status == 202, response.body
        identifier = json.loads(response.body)["job"]["id"]
        query = urlencode({**bound, "id": identifier})
        for _ in range(200):
            status = json.loads(send(port, "/api/speech-job?" + query).body)["job"]
            if status["state"] not in ("pending", "running"):
                break
            time.sleep(.01)
        assert status["state"] == "ready", status
        assert send(port, "/api/speech-audio?" + query).status == 200

    render("chapter")
    count = len(calls)
    assert count > 0 and project_audio_cache(source.parent).is_dir()
    render("chapter")
    assert len(calls) == count
    render("chapter", fresh=True)
    assert len(calls) == count * 2
    render("preview")
    render("preview")
    assert len(calls) == count * 2 + 2
    assert source.read_bytes() == before


@pytest.mark.parametrize("target", [None, "local", "jetson"])
@pytest.mark.parametrize("explicit_profile", [False, True])
def test_api_dispatches_target_without_mutating_saved_profiles(speech_server, monkeypatch, target, explicit_profile):
    import lixity.speech_jobs as jobs
    from lixity.speech_profiles import AudioProfile, parse_audio_settings

    port, source, handler, _observed = speech_server
    received = []
    original_config = (source.parent / "lixity.toml").read_bytes()
    original_source = source.read_bytes()
    profile = AudioProfile(engine="qwen3", voice="Ryan").model_dump()

    def render(source, output, **kwargs):
        received.append((kwargs["target"], kwargs["profile"].model_dump()))
        Path(output).write_bytes(generate_silence_wav(.01))

    monkeypatch.setattr(jobs, "render_speech_audio", render)
    bound = context(source, handler)
    payload = {**bound, "mode": "preview", "chapter": 1}
    if explicit_profile:
        payload["profile"] = profile
    if target is not None:
        payload["target"] = target
    response = send(port, "/api/speech-render", payload=payload)
    assert response.status == 202, response.body
    identifier = json.loads(response.body)["job"]["id"]
    query = urlencode({**bound, "id": identifier})
    for _ in range(100):
        status = json.loads(send(port, "/api/speech-job?" + query).body)["job"]
        if status["state"] not in ("pending", "running"):
            break
        time.sleep(.01)
    assert status["state"] == "ready", status
    assert send(port, "/api/speech-audio?" + query).status == 200
    expected = profile if explicit_profile else parse_audio_settings(None).profiles["narrator"].model_dump()
    assert received == [(target or "local", expected)]
    assert "target" not in received[0][1]
    assert (source.parent / "lixity.toml").read_bytes() == original_config
    assert source.read_bytes() == original_source


@pytest.mark.parametrize("change", [
    {"target": "remote"},
    {"target": "http://127.0.0.1:8770"},
    {"target": None},
    {"target": {"host": "jetson"}},
])
def test_api_rejects_untrusted_execution_targets(speech_server, change):
    port, source, handler, observed = speech_server
    before = source.read_bytes()
    config_before = (source.parent / "lixity.toml").read_bytes()
    response = send(port, "/api/speech-render", payload={
        **context(source, handler), "mode": "preview", "chapter": 1, **change,
    })
    assert response.status == 400, response.body
    assert observed == []
    assert source.read_bytes() == before
    assert (source.parent / "lixity.toml").read_bytes() == config_before


@pytest.mark.parametrize("target", ["local", "jetson"])
def test_explicit_piper_draft_is_rejected_without_fallback_or_state_changes(speech_server, target):
    port, source, handler, observed = speech_server
    config = source.parent / "lixity.toml"
    config_before, source_before = config.read_bytes(), source.read_bytes()
    response = send(port, "/api/speech-render", payload={
        **context(source, handler), "mode": "preview", "chapter": 1, "target": target,
        "profile": {"engine": "piper", "language": "en", "voice": "en_US-lessac-medium"},
    })
    assert response.status == 400, response.body
    error = json.loads(response.body)
    assert error["ok"] is False and "Piper" in error["message"] and "audio-migrate" in error["message"]
    assert "job" not in error and observed == []
    assert config.read_bytes() == config_before and source.read_bytes() == source_before
    # A valid request after rejection remains dispatchable in the same context.
    valid = send(port, "/api/speech-render", payload={
        **context(source, handler), "mode": "preview", "chapter": 1, "target": target,
    })
    assert valid.status == 202, valid.body


def test_saved_piper_configuration_is_reported_and_never_rendered_or_rewritten(speech_server):
    port, source, handler, observed = speech_server
    config = source.parent / "lixity.toml"
    config.write_text('''language = "en"
[audio]
schema_version = "lixity-audio-settings/1"
selected = "narrator"
[audio.profiles.narrator]
engine = "piper"
voice = "en_US-lessac-medium"
''')
    config_before, source_before = config.read_bytes(), source.read_bytes()
    bound = context(source, handler)
    response = send(port, "/api/speech?" + urlencode(bound))
    assert response.status == 200, response.body
    data = json.loads(response.body)
    assert data["settings"] is None and set(data["capabilities"]) == {"qwen3", "qwen3-design", "qwen3-base", "coqui", "coqui-reference", "f5-tts", "ims-toucan", "openai-compatible", "mlx-audio", "zonos3-official", "pokka"}
    assert data["audio_settings_present"] is True
    assert "Piper" in data["configuration_error"] and "audio-migrate" in data["configuration_error"]
    response = send(port, "/api/speech-render", payload={**bound, "mode": "preview", "chapter": 1})
    assert response.status == 400, response.body
    error = json.loads(response.body)
    assert "Piper" in error["message"] and "job" not in error
    assert observed == []
    assert config.read_bytes() == config_before and source.read_bytes() == source_before


def test_legacy_audio_cannot_be_replaced_through_normal_settings_save(speech_server):
    from lixity.config import read_explicit_project_config
    from lixity.speech_profiles import parse_audio_settings

    port, source, handler, _observed = speech_server
    config = source.parent / "lixity.toml"
    config.write_text('''language = "en"
[audio]
schema_version = "lixity-audio-settings/1"
selected = "retained_narrator"
[audio.profiles.retained_narrator]
name = "Retained synthetic name"
engine = "piper"
language = "en"
voice = "en_US-lessac-medium"
pronunciations = { "Synthetic" = "Example" }
[audio.profiles.retained_second]
name = "Second narrator"
engine = "piper"
language = "de"
voice = "de_DE-thorsten-medium"
''')
    before, source_before, title_before = config.read_bytes(), source.read_bytes(), handler.title
    legacy_audio = read_explicit_project_config(source.parent)["audio"]
    bound = context(source, handler)
    data = json.loads(send(port, "/api/speech?" + urlencode(bound)).body)
    response = send(port, "/api/settings", payload={
        "project_token": bound["project_token"], "title": "Must not be saved",
        "audio": parse_audio_settings(None).model_dump(by_alias=True),
    })
    assert response.status == 400, response.body
    assert "audio-migrate" in json.loads(response.body)["message"]
    assert data["requires_migration"] is True and data["settings"] is None
    assert config.read_bytes() == before and source.read_bytes() == source_before
    assert handler.title == title_before
    # Unrelated settings remain editable and keep every legacy profile intact.
    response = send(port, "/api/settings", payload={
        "project_token": bound["project_token"],
        "title": "Allowed synthetic title",
        "audio_recording": {"reference_seconds": 42},
    })
    assert response.status == 200, response.body
    assert read_explicit_project_config(source.parent)["audio"] == legacy_audio
    recording = json.loads(send(port, "/api/speech?" + urlencode(context(source, handler))).body)["reference_recording"]
    assert recording["duration_seconds"] == 42
    assert source.read_bytes() == source_before
    response = send(port, "/api/settings", payload={
        "project_token": context(source, handler)["project_token"],
        "title": "Another allowed title", "audio": legacy_audio,
    })
    assert response.status == 200, response.body
    assert read_explicit_project_config(source.parent)["audio"] == legacy_audio
    assert source.read_bytes() == source_before


def test_project_reference_recording_preference_round_trip(speech_server, monkeypatch):
    from lixity.config import read_explicit_project_config
    from lixity.speech_references import SpeechReference

    port, source, handler, _observed = speech_server
    project_root, durations = source.parent, []
    bound = context(source, handler)

    def status():
        response = send(port, "/api/speech?" + urlencode(context(source, handler)))
        assert response.status == 200, response.body
        return json.loads(response.body)["reference_recording"]

    def record(root, duration, transcript, **_options):
        assert root == project_root
        durations.append(duration)
        return SpeechReference("a" * 64, generate_silence_wav(1), transcript)

    assert status() == {"default_seconds": 60, "reference_seconds": None,
                        "duration_seconds": 60, "configuration_error": ""}
    preferred = {"project_token": bound["project_token"], "audio_recording": {"reference_seconds": 37}}
    assert send(port, "/api/settings", payload=preferred).status == 200
    assert send(port, "/api/settings", payload=preferred).status == 409
    assert read_explicit_project_config(project_root)["audio_recording"] == {"reference_seconds": 37}
    assert status()["duration_seconds"] == status()["reference_seconds"] == 37

    monkeypatch.setattr("lixity.speech_record.record_and_save_reference", record)
    capture = {"action": "record_reference", "transcript": "Synthetic author reference."}
    assert send(port, "/api/audio-microphone", payload=capture).status == 200
    assert send(port, "/api/audio-microphone", payload={**capture, "duration": 12}).status == 200
    assert durations == [37, 12]

    token = context(source, handler)["project_token"]
    for invalid in (True, 30.5, 0, 61):
        response = send(port, "/api/settings", payload={
            "project_token": token, "audio_recording": {"reference_seconds": invalid},
        })
        assert response.status == 400, response.body
    assert status()["reference_seconds"] == 37
    (project_root / "lixity.toml").write_text('[audio_recording]\nreference_seconds = 61\n')
    error = status()
    assert error["duration_seconds"] is None and error["configuration_error"]
    assert send(port, "/api/settings", payload={
        "project_token": context(source, handler)["project_token"], "audio_recording": {},
    }).status == 200
    assert read_explicit_project_config(project_root)["audio_recording"] == {}
    assert status()["duration_seconds"] == 60


def test_native_direction_save_plan_and_stale_snapshot(speech_server):
    port, source, handler, observed = speech_server
    bound = context(source, handler)
    data = json.loads(send(port, '/api/speech?' + urlencode(bound)).body)
    state = data['direction']
    entry = {'anchor': state['passages'][0]['anchor'], 'instructions': 'Restrained tension.'}
    payload = {**bound, 'expected_settings_sha256':state['settings_sha256'],
               'expected_direction_sha256':state['direction_sha256'], 'direction':entry}
    saved = send(port,'/api/speech-direction',payload=payload)
    assert saved.status == 200, saved.body
    assert send(port,'/api/speech-direction',payload=payload).status == 409
    planned = send(port,'/api/speech-plan',payload={**bound,'chapter':1,'mode':'chapter'})
    assert planned.status == 200, planned.body
    plan = json.loads(planned.body)['plan']
    assert any(row['profile']['instructions']=='Restrained tension.' for row in plan['segments'])
    assert observed == []
    assert source.read_text().startswith('## First')


def test_native_base_plan_binds_reference_and_rejects_changed_reference(speech_server):
    from lixity.speech_references import save_reference

    port, source, handler, _observed = speech_server
    bound = context(source, handler)
    reference = save_reference(source.parent, generate_silence_wav(1), "Exact transcript.")
    profile = {"name": "Reference", "engine": "qwen3-base", "language": "en",
               "voice": "reference", "reference_id": reference.id}
    payload = {**bound, "mode": "preview", "chapter": 1, "profile": profile}
    response = send(port, "/api/speech-plan", payload=payload)
    assert response.status == 200, response.body
    plan = json.loads(response.body)["plan"]
    assert plan["controls"]["instructions"] == "unsupported"
    assert b"Exact transcript" not in response.body
    path = source.parent / ".lixity" / "audio-references" / f"{reference.id}.json"
    path.write_text("changed")
    assert send(port, "/api/speech-render", payload=payload).status == 400


def test_native_base_download_expires_when_reference_changes(speech_server):
    from lixity.speech_references import save_reference

    port, source, handler, _observed = speech_server
    bound = context(source, handler)
    reference = save_reference(source.parent, generate_silence_wav(1), "Exact transcript.")
    profile = {"name": "Reference", "engine": "qwen3-base", "language": "en",
               "voice": "reference", "reference_id": reference.id}
    response = send(port, "/api/speech-render", payload={**bound, "mode": "preview", "chapter": 1, "profile": profile})
    assert response.status == 202, response.body
    query = urlencode({**bound, "id": json.loads(response.body)["job"]["id"]})
    for _ in range(100):
        status = json.loads(send(port, "/api/speech-job?" + query).body)["job"]
        if status["state"] == "ready":
            break
        time.sleep(.01)
    assert status["state"] == "ready"
    assert send(port, "/api/speech-audio?" + query).status == 200
    path = source.parent / ".lixity" / "audio-references" / f"{reference.id}.json"
    path.write_text("changed")
    assert send(port, "/api/speech-audio?" + query).status != 200


def test_saving_direction_invalidates_a_completed_download(speech_server):
    port, source, handler, _observed = speech_server
    bound=context(source,handler)
    response=send(port,'/api/speech-render',payload={**bound,'mode':'preview','chapter':1})
    identifier=json.loads(response.body)['job']['id']
    query=urlencode({**bound,'id':identifier})
    for _ in range(100):
        status=json.loads(send(port,'/api/speech-job?'+query).body)['job']
        if status['state']=='ready':
            break
        time.sleep(.01)
    assert send(port,'/api/speech-audio?'+query).status==200
    state=json.loads(send(port,'/api/speech?'+urlencode(bound)).body)['direction']
    saved=send(port,'/api/speech-direction',payload={**bound,
        'expected_settings_sha256':state['settings_sha256'],
        'expected_direction_sha256':state['direction_sha256'],
        'direction':{'anchor':state['passages'][0]['anchor'],'instructions':'Calm.'}})
    assert saved.status==200
    assert send(port,'/api/speech-audio?'+query).status!=200


def test_audio_microphone_api_endpoints(speech_server, monkeypatch):
    port, source, handler, _observed = speech_server
    import lixity.speech_record

    mixer_calls = []
    levels = {(None, "Mic"): 35, ("USB", "Capture"): 40}
    devices = [
        {"card": 1, "card_id": "DEFAULT", "label": "Synthetic internal", "alsa_id": "plughw:CARD=DEFAULT,DEV=0"},
        {"card": 2, "card_id": "USB", "label": "Synthetic external", "alsa_id": "plughw:CARD=USB,DEV=0"},
    ]

    def run_mixer(cmd, **kwargs):
        card = cmd[2] if cmd[1] == "-c" else None
        action, *options = cmd[3 if card is not None else 1:]
        if action == "scontents":
            mixer_calls.append((card, action))
            return CompletedProcess(cmd, 0, (
                "Simple mixer control 'Capture',0\n"
                "  Capabilities: cvolume\n"
                f"  Limits: Capture 0 - 120\n  Mono: Capture {levels[card, 'Capture']} [33%]\n"
            ))
        control, *values = options
        mixer_calls.append((card, action, control, *values))
        if action == "sset":
            if card == "USB":
                # This mixer rounds an odd request up to its next supported step.
                levels[card, control] = (int(values[1]) + 1) // 2 * 2
            return CompletedProcess(cmd, 0)
        level = levels[card, control]
        maximum = 120 if card == "USB" else 50
        return CompletedProcess(cmd, 0, f"Limits: Capture 0 - {maximum}\nMono: Capture {level} [25%]\n")

    monkeypatch.setattr(lixity.speech_record, "list_capture_devices", lambda: devices)
    monkeypatch.setattr(lixity.speech_record.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(lixity.speech_record, "_run_audio_tool", run_mixer)
    fake_calibration = {
        "schema_version": "lixity-audio-calibration/1",
        "verdict": "calibrated",
        "verdict_label": "CALIBRIERT FÜR AUFNAHMEN!",
        "peak_dbfs": -10.0,
        "clipping_samples": 0,
        "snr_db": 60.0,
    }
    monkeypatch.setattr(lixity.speech_record, "run_calibration", lambda **kw: fake_calibration)

    # 1. GET /api/audio-microphone
    res = send(port, "/api/audio-microphone")
    assert res.status == 200
    data = json.loads(res.body)
    assert data["schema_version"] == "lixity-microphone-status/1"
    assert data["current_gain"] == 35
    assert data["default_device"] == "default"
    assert data["gain_info"]["card"] is None
    assert data["gain_info"]["writable"] is True

    status = send(port, "/api/audio-microphone", payload={
        "action": "status", "device": "plughw:CARD=USB,DEV=0",
    })
    assert status.status == 200
    assert json.loads(status.body)["gain_info"]["card"] == "USB"
    assert json.loads(status.body)["gain_info"]["control"] == "Capture"
    assert json.loads(status.body)["gain_info"]["max"] == 120
    assert json.loads(status.body)["gain_info"]["writable"] is False
    unknown = send(port, "/api/audio-microphone", payload={"action": "status", "device": "unlisted"})
    assert unknown.status == 200
    assert json.loads(unknown.body)["current_gain"] is None

    # 2. POST /api/audio-microphone (set_gain)
    res_set = send(port, "/api/audio-microphone", payload={"action": "set_gain", "gain": 38})
    assert res_set.status == 200
    data_set = json.loads(res_set.body)
    assert data_set["ok"] is True
    assert data_set["current_gain"] == 35
    for bogus in ({}, {"gain": 35.5}, {"gain": True}):
        assert send(port, "/api/audio-microphone", payload={"action": "set_gain", **bogus}).status == 400

    selected = send(port, "/api/audio-microphone", payload={
        "action": "set_gain", "gain": 41, "card": "USB", "control": "Capture",
    })
    assert selected.status == 200
    readback = json.loads(selected.body)
    assert readback["schema_version"] == "lixity-microphone-status/1"
    assert readback["current_gain"] == 42
    assert readback["gain_info"]["card"] == "USB"
    assert readback["gain_info"]["control"] == "Capture"
    assert readback["gain_info"]["writable"] is False
    assert mixer_calls == [
        (None, "sget", "Mic"), ("USB", "scontents"),
        (None, "sset", "Mic", "capture", "38"), (None, "sget", "Mic"),
        ("USB", "sset", "Capture", "capture", "41"), ("USB", "sget", "Capture"),
    ]

    # 3. POST /api/audio-microphone (calibrate)
    res_cal = send(port, "/api/audio-microphone", payload={"action": "calibrate", "gain": 35})
    assert res_cal.status == 200
    data_cal = json.loads(res_cal.body)
    assert data_cal["ok"] is True
    assert data_cal["calibration"]["verdict"] == "calibrated"

    # 4. POST /api/audio-microphone (save_reference)
    import base64

    from lixity.speech import generate_silence_wav
    dummy_audio = generate_silence_wav(1)
    b64_audio = base64.b64encode(dummy_audio).decode("ascii")
    res_ref = send(port, "/api/audio-microphone", payload={
        "action": "save_reference",
        "audio": b64_audio,
        "transcript": "Testlesung der Autorenstimme.",
        "profile_id": "default",
    })
    assert res_ref.status == 200
    data_ref = json.loads(res_ref.body)
    assert data_ref["ok"] is True
    assert "reference" in data_ref
    ref_id = data_ref["reference"]["id"]
    assert len(ref_id) == 64

    # 5. GET /api/speech-audio with reference_id
    bound = context(source, handler)
    res_aud = send(port, f"/api/speech-audio?reference_id={ref_id}&" + urlencode(bound))
    assert res_aud.status == 200
    assert res_aud.headers["content-type"] == "audio/wav"
    assert len(res_aud.body) > 0


def test_edition_fill_uses_chapter_job_and_supports_seek(speech_server):
    port, source, handler, _ = speech_server
    bound = context(source, handler)
    response = send(port, '/api/audio-editions', payload={**bound, 'action': 'create', 'name': 'First reading',
                                                          'language': 'en', 'import_current': False})
    assert response.status == 200, response.body
    edition = json.loads(response.body)['created']
    for chapter in (1, 2):
        response = send(port, '/api/speech-render', payload={**bound, 'mode': 'chapter', 'chapter': chapter,
                                                            'profile_id': 'narrator', 'fill_edition': edition})
        assert response.status == 202, response.body
        query = urlencode({**bound, 'id': json.loads(response.body)['job']['id']})
        for _ in range(100):
            job = json.loads(send(port, '/api/speech-job?' + query).body)['job']
            if job['state'] not in ('running', 'pending'):
                break
            time.sleep(.01)
        assert job['state'] == 'ready', job
    state = json.loads(send(port, '/api/audio-editions?' + urlencode(bound)).body)
    assert len(state['choices']) == 2
    url = '/api/audio-edition-take?' + urlencode({**bound, 'id': state['choices'][0]['take']})
    fragment = send(port, url, headers={'Range': 'bytes=0-3'})
    assert fragment.status == 206 and fragment.body == b'RIFF'
    assert send(port, url, headers={'Range': 'bytes=999999999-'}).status == 416
