"""The experimental official ZONOS3 client preserves exact native boundaries."""

import io
import json
import logging
import wave
from email.message import Message

import pytest

from lixity.speech import generate_silence_wav
from lixity.speech_cache import SpeechSegmentCache
from lixity.speech_profiles import AudioProfile, AudioSettings
from lixity.speech_references import save_reference
from lixity.speech_zonos3_official import (
    ZonosOfficialError,
    _clear_capability_cache,
    official_provider_status,
    official_request,
    synthesize_zonos3_official,
)


def _tone():
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        writer.writeframes(b"\x01\x00" * 4800)
    return output.getvalue()


class Response:
    def __init__(self, body, *, content_type="application/json", headers=None):
        self.status = 200
        self.body = body
        self.headers = Message()
        self.headers["Content-Type"] = content_type
        self.headers["Content-Length"] = str(len(body))
        for key, value in (headers or {}).items():
            self.headers[key] = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, maximum):
        return self.body[:maximum]


class Opener:
    def __init__(self, *, speaker_modes=("reference", "embedding"), disabled_controls=(), speaker_cfg=False):
        self.requests = []
        self.speaker_cfg = speaker_cfg
        self.speaker_modes = speaker_modes
        self.disabled_controls = list(disabled_controls)
        self.controls = {
            "sets": {
                "delivery": {"space": "attnres_source", "modes": ["reference", "embedding"]},
                "mood": {"space": "attnres_source", "modes": ["reference", "embedding"]},
                "emphasis_nv_nodur": {"space": "attnres_source", "modes": ["reference", "embedding"]},
                "identity": {"space": "raw", "modes": ["embedding"]},
            },
            "directions": {
                "delivery.loud": {"set": "delivery", "space": "attnres_source"},
                "mood.arousal": {"set": "mood", "space": "attnres_source"},
                "emphasis_nv_nodur.emphasis": {"set": "emphasis_nv_nodur", "space": "attnres_source"},
                "identity.gender": {"set": "identity", "space": "raw"},
            },
        }

    def open(self, request, timeout):
        self.requests.append(request)
        path = request.full_url.split("127.0.0.1:1919", 1)[1]
        if path == "/v2/health":
            return Response(b'{"status":"ok"}')
        if path == "/v2/capabilities":
            return Response(json.dumps({"decoders": [{"id": "keep2_plain"}], "speaker_modes": ["reference", "embedding"],
                                        "text_norm_languages": ["en_us"], "speaker_cfg_supported": self.speaker_cfg,
                                        "text_tokenizer_spec": {"pauses": None}, "laci_languages": []}).encode())
        if path == "/v1/models":
            return Response(b'{"data":[{"root":"backbone-ptq.gguf"}]}')
        if path == "/v2/controls":
            return Response(json.dumps(self.controls).encode())
        if path == "/v2/speakers" and request.get_method() == "GET":
            return Response(json.dumps({"speakers": [{"id": "default_test", "speaker_modes": ["reference", "embedding"],
                                                       "disabled_controls": self.disabled_controls}]}).encode())
        if path == "/v2/speakers" and request.get_method() == "POST":
            return Response(json.dumps({"id": "session_test", "speaker_modes": list(self.speaker_modes),
                                        "disabled_controls": self.disabled_controls}).encode())
        if path == "/v2/generate":
            return Response(generate_silence_wav(0.2), content_type="audio/wav", headers={
                "X-Audio-Sample-Rate": "44100", "X-Audio-Channels": "1", "X-Audio-Format": "pcm16",
                "X-Seed": "0", "X-Decoder": "keep2_plain", "X-Control-Span-Follow": "rate",
            })
        raise AssertionError(path)


def _profile(**values):
    return AudioProfile(engine="zonos3-official", language="en", voice="default_test", **values)


def test_native_request_has_no_openai_or_ffmpeg_fields():
    profile = _profile(controls={"delivery.loud": 1.0},
                       span_controls={"emphasis_nv_nodur.emphasis": 2.0})
    request = official_request("Synthetic text.", profile, "default_test")
    assert request["text"] == "Synthetic text."
    assert request["stream"] is False and request["format"] == "wav"
    assert request["language"] == "en_us" and request["speaker_mode"] == "reference"
    assert request["controls"] == {"delivery.loud": 1.0}
    assert request["control_spans"] == [{"start": 0, "end": 15,
                                          "controls": {"emphasis_nv_nodur.emphasis": 2.0}}]
    assert not {"model", "input", "speed", "instructions", "lang_code", "reference_text"} & request.keys()
    assert request["controls_cfg_scale"] == request["speaker_cfg_scale"] == 1.0
    assert request["steer_hold"] == 1.0 and request["control_span_follow"] == "rate"


def test_generation_uses_native_routes_and_normalizes_audio(monkeypatch):
    from lixity.log import configure

    _clear_capability_cache()
    opener = Opener()
    monkeypatch.setattr("lixity.speech_zonos3_official._normalize_wav", lambda data: _tone())
    stream = io.StringIO()
    configure(level="DEBUG", stream=stream, force=True, json_format=False)
    try:
        data = synthesize_zonos3_official("Synthetic text.", _profile(), opener=opener)
    finally:
        configure(force=True)
    assert len(data) > 44
    paths = [request.full_url.split("127.0.0.1:1919", 1)[1] for request in opener.requests]
    assert paths == ["/v2/health", "/v2/capabilities", "/v1/models", "/v2/controls", "/v2/speakers", "/v2/generate"]
    payload = json.loads(opener.requests[-1].data)
    assert payload["speaker_embedding_id"] == "default_test"
    assert payload["seed"] == 0 and payload["temperature"] == 0.0
    logs = stream.getvalue()
    assert "event=zonos_official_generation" in logs
    assert "audio_duration_ms=200" in logs
    assert "invalid_field_count" not in logs


def test_raw_controls_and_request_level_emphasis_are_rejected():
    with pytest.raises(ValueError, match="Hidden steering"):
        AudioProfile(engine="qwen3", controls={"delivery.loud": 1.0})
    with pytest.raises(ValueError, match="span-only"):
        _profile(controls={"emphasis_nv_nodur.emphasis": 2.0})
    with pytest.raises(ValueError, match="Unknown Official ZONOS3 steering control"):
        _profile(controls={"identity.gender": 1.0})
    with pytest.raises(ValueError, match=r"must be between 0\.0 and 2\.0"):
        _profile(controls={"expressive.expressive": 9.9})
    _clear_capability_cache()
    opener = Opener(disabled_controls=("delivery.loud",))
    with pytest.raises(ZonosOfficialError, match="cannot apply"):
        synthesize_zonos3_official("Synthetic text.", _profile(controls={"delivery.loud": 1.0}), opener=opener)


def test_project_raw_reference_never_falls_back_to_embedding(tmp_path, monkeypatch):
    _clear_capability_cache()
    reference = save_reference(tmp_path, generate_silence_wav(1), "Exact synthetic transcript.")
    profile = AudioProfile(engine="zonos3-official", language="en", voice="reference",
                           reference_id=reference.id, speaker_mode="reference")
    opener = Opener(speaker_modes=("embedding",))
    with pytest.raises(ZonosOfficialError, match="no fallback"):
        synthesize_zonos3_official("Synthetic text.", profile, opener=opener, reference=reference)
    upload = next(request for request in opener.requests
                  if request.full_url.endswith("/v2/speakers") and request.get_method() == "POST")
    assert upload.get_method() == "POST"
    assert upload.get_header("X-tts-session-id")


@pytest.mark.parametrize("speaker_cfg", [False, True])
def test_status_reports_honest_missing_pause_and_reading_support(speaker_cfg):
    _clear_capability_cache()
    status = official_provider_status(_profile(), opener=Opener(speaker_cfg=speaker_cfg))
    assert status["state"] == "ready" and status["model_matches"] is True
    assert status["pause_tokens_available"] is False
    assert status["reading_follow_available"] is False
    assert status["speaker_cfg_available"] is speaker_cfg


def test_official_cache_identity_includes_controls_mode_and_seed(tmp_path):
    cache = SpeechSegmentCache(tmp_path / "cache")
    first = _profile(controls={"delivery.loud": 1.0}, seed=1)
    second = _profile(controls={"delivery.loud": 1.0}, seed=2)
    data = generate_silence_wav(0.1)
    cache.put("Synthetic text.", first, data)
    assert cache.get("Synthetic text.", first) == data
    assert cache.get("Synthetic text.", second) is None


def test_official_saved_profile_requires_schema_six():
    raw = _profile().model_dump()
    with pytest.raises(ValueError, match="schema lixity-audio-settings/6"):
        AudioSettings(schema_version="lixity-audio-settings/5", selected="narrator", profiles={"narrator": raw})
    settings = AudioSettings(schema_version="lixity-audio-settings/6", selected="narrator", profiles={"narrator": raw})
    assert settings.profiles["narrator"].engine == "zonos3-official"


def test_generation_logs_no_private_text_or_speaker_identity(monkeypatch, caplog):
    _clear_capability_cache()
    monkeypatch.setattr("lixity.speech_zonos3_official._normalize_wav", lambda data: _tone())
    sentinel = "PRIVATE-OFFICIAL-SYNTHETIC-TEXT"
    with caplog.at_level(logging.DEBUG, logger="lixity.speech.transport"):
        synthesize_zonos3_official(sentinel, _profile(), opener=Opener())
    assert sentinel not in caplog.text
    assert "default_test" not in caplog.text and "session_test" not in caplog.text
    assert "event=zonos_official_generation" in caplog.text
