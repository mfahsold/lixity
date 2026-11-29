"""Source-bound pauses, emphasis and hidden steering remain explicit and honest."""

import wave

import pytest

from lixity.speech import generate_silence_wav, render_speech_audio
from lixity.speech_direction import (
    BreathSpan,
    Direction,
    EmphasisSpan,
    PauseSpan,
    UnsupportedDirection,
    build_speech_plan,
    direction_state,
    plan_json,
    save_direction,
    speech_passages,
)
from lixity.speech_export import ssml_export, timeline_json
from lixity.speech_profiles import AudioProfile

TEXT = "Alpha beta gamma delta."


def _direction(**values):
    return Direction(anchor=speech_passages(TEXT, "en")[0]["anchor"], **values)


def test_internal_pause_compiles_to_exact_silence_without_model_call(tmp_path, monkeypatch):
    at = TEXT.index("gamma")
    direction = _direction(spans=[PauseSpan(kind="pause", at=at, seconds=0.5)])
    plan = build_speech_plan(TEXT, AudioProfile(), directions=[direction])
    spoken = [row for row in plan if row.anchor]
    assert [row.text for row in spoken] == ["Alpha beta", "", "gamma delta."]
    assert spoken[1].pause_after == 0.5
    calls = []
    monkeypatch.setattr("lixity.speech_qwen.synthesize_qwen",
                        lambda text, _profile, **_kwargs: calls.append(text) or generate_silence_wav(0.01))
    source = tmp_path / "synthetic.md"
    source.write_text(TEXT)
    output = render_speech_audio(source, tmp_path / "reading.wav", profile=AudioProfile(), plan=plan)
    assert calls == ["Alpha beta", "gamma delta."]
    with wave.open(str(output)) as audio:
        assert audio.getnframes() == int(24000 * (0.01 + 0.5 + 0.01 + 0.45))


def test_qwen_emphasis_is_model_interpreted_only_on_selected_range():
    direction = _direction(spans=[EmphasisSpan(kind="emphasis", start=6, end=10, level="strong")])
    plan = [row for row in build_speech_plan(TEXT, AudioProfile(), directions=[direction]) if row.anchor]
    assert [row.text for row in plan] == ["Alpha", "beta", "gamma delta."]
    assert plan[0].profile.instructions == ""
    assert "strong stress" in plan[1].profile.instructions
    assert plan[2].profile.instructions == ""
    exported = plan_json(build_speech_plan(TEXT, AudioProfile(), directions=[direction], for_export=True))
    assert exported["schema_version"] == "lixity-speech-plan/3"
    assert exported["controls"]["emphasis"] is True
    assert exported["segments"][1]["direction"]["spans"][0]["kind"] == "emphasis"


def test_official_emphasis_and_direction_controls_compile_to_separate_fields():
    profile = AudioProfile(engine="zonos3-official", language="en", voice="default_test",
                           controls={"delivery.loud": 1.0})
    direction = _direction(spans=[EmphasisSpan(kind="emphasis", start=6, end=10, level="strong")],
                           controls={"mood.arousal": 1.0})
    plan = [row for row in build_speech_plan(TEXT, profile, directions=[direction]) if row.anchor]
    assert all(row.profile.controls == {"delivery.loud": 1.0, "mood.arousal": 1.0} for row in plan)
    assert plan[0].profile.span_controls == {}
    assert plan[1].profile.span_controls == {"emphasis_nv_nodur.emphasis": 4.0}
    assert plan[2].profile.span_controls == {}


def test_unsupported_breath_is_not_silently_replaced_by_pause():
    direction = _direction(spans=[BreathSpan(kind="breath", at=10)])
    with pytest.raises(UnsupportedDirection, match="can synthesize an authored breath"):
        build_speech_plan(TEXT, AudioProfile(), directions=[direction])
    exported = build_speech_plan(TEXT, AudioProfile(), directions=[direction], for_export=True)
    timeline = timeline_json(exported)
    assert timeline["schema_version"] == "lixity-audio-timeline/3"
    assert any(item["code"] == "unsupported_breath" for item in timeline["warnings"])
    assert any(row.text == "" and row.export_info and row.export_info.start == 10
               and row.export_info.end == 10 and row.pause_after == 0 for row in exported)


def test_unsupported_emphasis_fails_render_but_remains_exportable():
    direction = _direction(spans=[EmphasisSpan(kind="emphasis", start=6, end=10)])
    with pytest.raises(UnsupportedDirection, match="cannot execute word-emphasis"):
        build_speech_plan(TEXT, AudioProfile(engine="ims-toucan", language="en", voice="reference",
                                             reference_id="a" * 64), directions=[direction])
    unsupported = AudioProfile(engine="ims-toucan", language="en", voice="reference", reference_id="a" * 64)
    timeline = timeline_json(build_speech_plan(TEXT, unsupported, directions=[direction], for_export=True))
    assert any(item["code"] == "unsupported_emphasis" for item in timeline["warnings"])


def test_ssml_projects_pause_and_emphasis_with_explicit_advisory_warning():
    direction = _direction(spans=[PauseSpan(kind="pause", at=10, seconds=0.4),
                                  EmphasisSpan(kind="emphasis", start=11, end=16)])
    exported = build_speech_plan(TEXT, AudioProfile(), directions=[direction], for_export=True)
    result = ssml_export(exported)
    assert '<break time="400ms" />' in result["ssml"]
    assert '<emphasis level="moderate">' in result["ssml"]
    assert any(item["code"] == "emphasis_is_advisory" for item in result["warnings"])


def test_direction_ledger_upgrades_to_schema_three_without_downgrade(tmp_path):
    source = tmp_path / "draft.md"
    source.write_text(TEXT)
    (tmp_path / "lixity.toml").write_text('language = "en"\n')
    state = direction_state(tmp_path, source)
    entry = _direction(spans=[PauseSpan(kind="pause", at=10, seconds=0.3)]).model_dump()
    updated = save_direction(tmp_path, source, entry, expected_source_sha256=state["source_sha256"],
                             expected_settings_sha256=state["settings_sha256"],
                             expected_direction_sha256=state["direction_sha256"])
    assert updated["schema_version"] == "lixity-audio-direction-view/3"
    assert updated["directions"][0]["spans"][0]["seconds"] == 0.3
    plain = {key: value for key, value in entry.items() if key != "spans"}
    plain["instructions"] = "Calm."
    updated = save_direction(tmp_path, source, plain, expected_source_sha256=updated["source_sha256"],
                             expected_settings_sha256=updated["settings_sha256"],
                             expected_direction_sha256=updated["direction_sha256"],
                             replace_id=updated["directions"][0]["id"])
    assert updated["schema_version"] == "lixity-audio-direction-view/3"


@pytest.mark.parametrize("span", [
    PauseSpan(kind="pause", at=0, seconds=0.2),
    PauseSpan(kind="pause", at=10, seconds=0),
    EmphasisSpan(kind="emphasis", start=5, end=5),
])
def test_invalid_span_bounds_fail_before_synthesis(span):
    with pytest.raises(ValueError):
        build_speech_plan(TEXT, AudioProfile(), directions=[_direction(spans=[span])])


def test_ssml_export_cli_formats_dict_warnings_cleanly(tmp_path, capsys):
    from lixity.cli import main
    from lixity.speech_direction import direction_state

    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text(f"{TEXT}\n", encoding="utf-8")
    (tmp_path / "lixity.toml").write_text('language = "en"\nmanuscript = "manuscript.md"\n', encoding="utf-8")
    state = direction_state(tmp_path, manuscript)
    save_direction(
        tmp_path,
        manuscript,
        _direction(spans=[{"kind": "breath", "at": 13}]),
        expected_source_sha256=state["source_sha256"],
        expected_settings_sha256=state["settings_sha256"],
        expected_direction_sha256=state["direction_sha256"],
    )
    rc = main(["audio-export-plan", "--project", str(tmp_path), "--ssml"])
    assert rc == 0
    captured = capsys.readouterr()
    assert "<speak" in captured.out
    assert "[export] " in captured.err
    assert "{'code':" not in captured.err
