"""Audio observability is detailed but cannot serialize author content."""

import io
import logging
from types import SimpleNamespace

from lixity.log import configure, diagnostic_scope
from lixity.speech_observability import SCHEMA, audio_event, profile_fields, reference_fields


def test_unknown_objects_and_private_strings_never_enter_text_or_json(capsys):
    sentinel = "PRIVATE-MANUSCRIPT-TRANSCRIPT-PATH-AND-KEY"
    stream = io.StringIO()
    configure(level="DEBUG", stream=stream, force=True, json_format=True)
    try:
        with diagnostic_scope("0123456789abcdef"):
            audio_event(logging.getLogger("lixity.speech.test"), "audio_cache", component="cache",
                        feature="segment_reuse", cache_phase="lookup", cache_outcome="miss",
                        text=sentinel, path=sentinel, reference_id=sentinel, profile={"name": sentinel},
                        engine="private-custom-engine", reason="private_reason_" + sentinel,
                        duration_ms=12, span_id="fedcba9876543210")
        line = stream.getvalue().strip()
        assert sentinel not in line
        assert "schema_version" in line and SCHEMA in line
        assert "invalid_field_count=6" in line
        assert "duration_ms=12" in line and "seq=1" in line
    finally:
        configure(force=True)
    assert capsys.readouterr().out == ""


def test_profile_and_reference_projection_omit_identity_and_content():
    class Prosody:
        def model_dump(self):
            return {"energy_variance_scale": 1.2}

    profile = SimpleNamespace(
        engine="qwen3", instructions="PRIVATE-INSTRUCTION", voice_description="PRIVATE-DESCRIPTION",
        reference_id="a" * 64, prosody=Prosody(), controls={"delivery.loud": 1.0}, span_controls={},
        pronunciations={"private": "PRIVATE-RESPELLING"}, phonemes={"private": "PRIVATE-IPA"}, speed=1.1,
    )
    fields = profile_fields(profile)
    assert fields["has_instruction"] is True and fields["has_reference"] is True
    assert fields["pronunciation_rule_count"] == fields["phoneme_rule_count"] == 1
    assert "PRIVATE" not in repr(fields) and "a" * 64 not in repr(fields)
    assert reference_fields(None) == {"reference_mode": "none", "part_count": 0}


def test_boolean_is_not_accepted_as_number_and_ids_are_validated():
    stream = io.StringIO()
    configure(level="DEBUG", stream=stream, force=True, json_format=False)
    try:
        audio_event(logging.getLogger("lixity.speech.test"), "PRIVATE-EVENT-NAME", component="cache",
                    feature="segment_reuse", duration_ms=True, span_id="not-a-random-id")
    finally:
        configure(force=True)
    assert "duration_ms" not in stream.getvalue()
    assert "span_id" not in stream.getvalue()
    assert "PRIVATE-EVENT-NAME" not in stream.getvalue()
    assert "event=audio_invalid_event" in stream.getvalue()
    assert "invalid_field_count=2" in stream.getvalue()


def test_optional_none_fields_are_omitted_without_invalid_field_count():
    stream = io.StringIO()
    configure(level="DEBUG", stream=stream, force=True, json_format=False)
    try:
        audio_event(logging.getLogger("lixity.speech.test"), "audio_assembly", component="assembly",
                    feature="level", stage="finish", outcome="ok",
                    level_active_rms_dbfs=None, level_gain_db=None, audio_duration_ms=250)
    finally:
        configure(force=True)
    output = stream.getvalue()
    assert "audio_duration_ms=250" in output
    assert "level_active_rms_dbfs" not in output
    assert "invalid_field_count" not in output
