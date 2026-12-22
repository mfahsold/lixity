"""Tests for speech synthesis module and read-aloud CLI command."""

from __future__ import annotations

import io
import shutil
import struct
import wave
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pytest

from lixity.cli import main
from lixity.speech import (
    concatenate_wavs,
    extract_audio_cues,
    generate_silence_wav,
)

SAMPLE_MANUSCRIPT = """# Buch

## Kapitel 1: Der Anfang

Mara ging durch den herbstlichen Wald. Der Wind blies kalt durch die Zweige.

„Wir müssen weitergehen“, flüsterte Mara leise.

---

[TODO: Weitere Details zur Burg einfügen]
Am Horizont tauchten die finsteren Türme der alten Bergfeste auf.

## Kapitel 2: Die Ankunft

Die Zugbrücke war heruntergelassen. Mara zögerte keinen Moment.
"""


def test_extract_audio_cues_structure():
    cues = extract_audio_cues(
        SAMPLE_MANUSCRIPT,
        language="de",
        skip_editorial_markers=True,
    )

    kinds = [c.kind for c in cues]
    assert "heading" in kinds
    assert "narrative" in kinds
    assert "dialogue" in kinds
    assert "scene_break" in kinds

    # Verify editorial marker [TODO: ...] was stripped
    texts = [c.text for c in cues]
    assert not any("TODO" in t for t in texts)

    # Dialogue cue checks
    dlg = next(c for c in cues if c.kind == "dialogue")
    assert "Wir müssen weitergehen" in dlg.text

    # Heading cue checks
    heading = next(c for c in cues if c.kind == "heading")
    assert "Kapitel 1" in heading.text
    assert heading.pause_after >= 1.0


def test_extract_audio_cues_chapter_filter():
    cues_ch1 = extract_audio_cues(SAMPLE_MANUSCRIPT, language="de", chapter_filter=1)
    for c in cues_ch1:
        assert c.chapter_num == 1
    assert any("Kapitel 1" in c.text for c in cues_ch1)
    assert not any("Kapitel 2" in c.text for c in cues_ch1)

    cues_ch2 = extract_audio_cues(SAMPLE_MANUSCRIPT, language="de", chapter_filter=2)
    for c in cues_ch2:
        assert c.chapter_num == 2
    assert any("Kapitel 2" in c.text for c in cues_ch2)
    assert not any("Kapitel 1" in c.text for c in cues_ch2)


def test_extract_audio_cues_keep_markers():
    cues = extract_audio_cues(
        SAMPLE_MANUSCRIPT,
        language="de",
        skip_editorial_markers=False,
    )
    texts = " ".join(c.text for c in cues)
    assert "TODO" in texts


def test_generate_silence_and_concatenate():
    silence = generate_silence_wav(0.1, sample_rate=16000, channels=1, sample_width=2)
    with wave.open(io.BytesIO(silence), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 16000
        assert wf.getnframes() == 1600

    combined = concatenate_wavs([silence, silence])
    with wave.open(io.BytesIO(combined), "rb") as wf:
        assert wf.getnframes() == 3200


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="Default tempo requires FFmpeg")
def test_default_render_uses_qwen_without_voice_files(tmp_path, monkeypatch):
    from lixity.speech import render_speech_audio

    source = tmp_path / "synthetic.md"
    source.write_text("One synthetic listening sentence.")
    calls = []

    def synthesize(text, profile, **kwargs):
        calls.append((text, profile.engine, profile.voice, profile.language, kwargs["target"]))
        return generate_silence_wav(.5, 24000)

    monkeypatch.setattr("lixity.speech_qwen.synthesize_qwen", synthesize)
    output = render_speech_audio(source, tmp_path / "out.wav", language="en", target="jetson")
    assert calls == [("One synthetic listening sentence.", "qwen3", "Ryan", "en", "jetson")]
    with wave.open(str(output)) as audio:
        assert (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) == (1, 2, 24000)
    assert source.read_text() == "One synthetic listening sentence."


def test_pokka_cli_uses_local_preset_and_refuses_a_remote_target(tmp_path, monkeypatch, capsys):
    source = tmp_path / "synthetic.md"
    source.write_text(SAMPLE_MANUSCRIPT, encoding="utf-8")
    (tmp_path / "lixity.toml").write_text('language = "de"\nmanuscript = "synthetic.md"\n', encoding="utf-8")
    output = tmp_path / "pokka.wav"
    calls = []

    def synthesize(text, *, language, voice, reference_audio=None):
        calls.append((text, language, voice, reference_audio))
        return generate_silence_wav(.5, 24000)

    monkeypatch.setattr("lixity.speech_pokka.synthesize_pokka", synthesize)
    args = ["read-aloud", "--project", str(tmp_path), "--engine", "pokka", "--preview", "-o", str(output)]
    assert main(args) == 0
    assert calls == [("Mara ging durch den herbstlichen Wald. Der Wind blies kalt durch die Zweige.", "de", "de", None)]
    existing = output.read_bytes()
    assert main([*args, "--speech-target", "jetson"]) == 1
    assert "Pokka requires the local Apple Silicon execution target" in capsys.readouterr().err
    assert len(calls) == 1
    assert output.read_bytes() == existing


@pytest.mark.parametrize("changes", [
    {"language": "zh"}, {"voice": "en-us-f"}, {"base_url": "https://example.org"},
    {"model": "pokka-mini"}, {"instructions": "Speak softly"}, {"voice": "reference"},
])
def test_pokka_profile_rejects_controls_outside_the_local_model_contract(changes):
    from lixity.speech_profiles import AudioProfile

    with pytest.raises(ValueError):
        AudioProfile.model_validate({"engine": "pokka", "language": "de", **changes})


def test_cli_read_aloud_help():
    buf = io.StringIO()
    with redirect_stdout(buf):
        try:
            main(["read-aloud", "--help"])
        except SystemExit as exc:
            assert exc.code == 0
    help_text = buf.getvalue()
    assert "--output" in help_text
    assert "--chapter" in help_text
    assert "--voice" in help_text
    assert "--speech-target" in help_text
    assert "--keep-markers" in help_text


def test_read_aloud_script_forwards_to_the_shared_cli(monkeypatch):
    import runpy
    import sys

    calls = []
    monkeypatch.setattr("lixity.cli.main", lambda args: calls.append(args) or 7)
    monkeypatch.setattr(sys, "argv", ["read_aloud.py", "synthetic.md", "--speech-target", "jetson"])
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "read_aloud.py"))
    assert module["main"]() == 7
    assert calls == [["read-aloud", "synthetic.md", "--speech-target", "jetson"]]


def test_cli_read_aloud_dispatch(tmp_path: Path):
    doc = tmp_path / "manuscript.md"
    doc.write_text(SAMPLE_MANUSCRIPT, encoding="utf-8")
    out_wav = tmp_path / "output.wav"

    with patch("lixity.speech.render_speech_audio", return_value=out_wav) as mock_render:
        buf = io.StringIO()
        with redirect_stdout(buf):
            ret = main([
                "read-aloud",
                str(doc),
                "-o", str(out_wav),
                "--chapter", "1",
                "--language", "de",
            ])
        assert ret == 0
        mock_render.assert_called_once()
        call_kwargs = mock_render.call_args.kwargs
        assert call_kwargs["chapter"] == 1
        assert call_kwargs["profile"].engine == "qwen3"
        assert call_kwargs["language"] == "de"
        assert "output.wav" in buf.getvalue()


# These cases exercise audible policy rather than infer intention from prose.


def test_unknown_chapter_never_falls_back_to_the_whole_manuscript():
    import pytest

    for value in (0, -1, 99, "missing chapter"):
        with pytest.raises(ValueError, match=r"chapter|Chapter"):
            extract_audio_cues(SAMPLE_MANUSCRIPT, language="de", chapter_filter=value)




def test_concatenation_rejects_missing_truncated_and_mismatched_audio():
    import pytest

    valid = generate_silence_wav(.1, sample_rate=16000)
    for segments in ([], [b""], [b"not wav"], [valid[:-2]],
                     [valid, generate_silence_wav(.1, sample_rate=22050)],
                     [valid, generate_silence_wav(.1, sample_rate=16000, channels=2)]):
        with pytest.raises(ValueError, match=r"audio|WAV|format|PCM"):
            concatenate_wavs(segments)




def _fake_renderer(tmp_path, monkeypatch):
    import lixity.speech as speech

    calls = []

    def synthesize(text, profile, **_kwargs):
        calls.append((text, profile))
        return generate_silence_wav(.005, 24000)

    monkeypatch.setattr("lixity.speech_qwen.synthesize_qwen", synthesize)
    monkeypatch.setattr(speech, "_find_ffmpeg", lambda: None)
    source = tmp_path / "source.md"
    source.write_text("# Synthetic\n\n## First\n\nA short passage.\n\nAnother passage.")
    return speech, source, calls


def test_render_uses_one_selected_qwen_profile_and_sample_rate(tmp_path, monkeypatch):
    from lixity.speech_profiles import AudioProfile

    speech, source, calls = _fake_renderer(tmp_path, monkeypatch)
    profile = AudioProfile(voice="Ryan", language="en", instructions="Read calmly.")
    output = speech.render_speech_audio(source, tmp_path / "result.wav", profile=profile)
    assert calls and all(selected == profile for _text, selected in calls)
    with wave.open(str(output), "rb") as audio:
        assert audio.getframerate() == 24000
        assert audio.getnframes() > 0


@pytest.mark.parametrize("pause", [0.0, 0.25])
def test_render_smooths_joins_and_keeps_pause_frames_and_cached_audio(tmp_path, monkeypatch, pause):
    from lixity.speech_direction import SpeechSegment
    from lixity.speech_profiles import AudioProfile

    speech, source, _calls = _fake_renderer(tmp_path, monkeypatch)
    profile = AudioProfile(speed=1.0)
    rate, segment_frames = 24000, 480
    calls = []

    def synthesize(text, *_args, **_kwargs):
        calls.append(text)
        value = 10000 if text == "First." else -10000
        output = io.BytesIO()
        with wave.open(output, "wb") as audio:
            audio.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            audio.writeframes(struct.pack("<h", value) * segment_frames)
        return output.getvalue()

    monkeypatch.setattr(speech, "_synthesize_segment", synthesize)
    first = SpeechSegment("First.", profile)
    plan = [first, SpeechSegment("Second.", profile, pause_before=pause),
            SpeechSegment("", profile, pause_after=0.1)]
    cache = tmp_path / "cache"
    output = speech.render_speech_audio(source, tmp_path / "chapter.wav", profile=profile, plan=plan, cache_dir=cache)
    pause_frames = int(rate * pause)
    second_start = segment_frames + pause_frames
    second_end = second_start + segment_frames
    with wave.open(str(output), "rb") as audio:
        assert audio.getnframes() == second_end + 2400
        samples = tuple(value for value, in struct.iter_unpack("<h", audio.readframes(audio.getnframes())))
    assert samples[:segment_frames - 120] == (10000,) * (segment_frames - 120)
    assert 0 < samples[segment_frames - 60] < 10000
    assert samples[segment_frames - 1:second_start + 1] == (0,) * (pause_frames + 2)
    assert -10000 < samples[second_start + 60] < 0
    assert samples[second_start + 120:second_end - 120] == (-10000,) * (segment_frames - 240)
    assert samples[second_end - 1:] == (0,) * 2401

    pickup = speech.render_speech_audio(source, tmp_path / "pickup.wav", profile=profile,
                                        plan=[first], cache_dir=cache)
    with wave.open(str(pickup), "rb") as audio:
        assert audio.readframes(audio.getnframes()) == struct.pack("<h", 10000) * segment_frames
    assert calls == ["First.", "Second."]


@pytest.mark.parametrize("data", [b"", b"not a WAV", generate_silence_wav(.01, 24000)[:-2],
                                  generate_silence_wav(.01, 16000)])
def test_invalid_synthesis_preserves_existing_output(tmp_path, monkeypatch, data):
    from lixity.speech_profiles import AudioProfile
    speech, source, _calls = _fake_renderer(tmp_path, monkeypatch)
    output = tmp_path / "result.wav"
    output.write_bytes(b"previous output")
    monkeypatch.setattr("lixity.speech_qwen.synthesize_qwen", lambda *_args, **_kwargs: data)
    with pytest.raises(ValueError, match=r"audio|WAV|PCM"):
        speech.render_speech_audio(source, output, profile=AudioProfile(speed=1.0))
    assert output.read_bytes() == b"previous output"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["result.wav", "source.md"]


def test_mp3_requires_ffmpeg_and_failed_conversion_is_atomic(tmp_path, monkeypatch):
    import subprocess

    import pytest

    speech, source, calls = _fake_renderer(tmp_path, monkeypatch)
    output = tmp_path / "result.mp3"
    output.write_bytes(b"previous output")
    with pytest.raises((ValueError, RuntimeError, FileNotFoundError), match=r"FFmpeg|ffmpeg"):
        speech.render_speech_audio(source, output)
    assert not calls and output.read_bytes() == b"previous output"
    monkeypatch.setattr(speech, "_find_ffmpeg", lambda: "/synthetic/ffmpeg")
    monkeypatch.setattr(speech.subprocess, "run", lambda *_args, **_kw: subprocess.CompletedProcess([], 1, b"", b"conversion failed"))
    with pytest.raises(RuntimeError, match=r"FFmpeg|ffmpeg"):
        speech.render_speech_audio(source, output)
    assert output.read_bytes() == b"previous output"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["result.mp3", "source.md"]


def test_ffmpeg_timeout_terminates_child_and_preserves_output(tmp_path, monkeypatch):
    import sys

    speech, source, _calls = _fake_renderer(tmp_path, monkeypatch)
    executable = tmp_path / "synthetic-audio.py"
    finished = tmp_path / "finished"
    segment_path = tmp_path / "segment-path"
    executable.write_text(
        "import sys, time\n"
        "from pathlib import Path\n"
        "target = Path(sys.argv[-1])\n"
        f"Path({str(segment_path)!r}).write_text(str(target))\n"
        "target.write_bytes(b'partial synthetic audio')\n"
        "time.sleep(2)\n"
        f"Path({str(finished)!r}).write_text('child was not terminated')\n"
    )
    # Use the Python interpreter explicitly on every platform, including Windows.
    real_run, real_popen = speech.subprocess.run, speech.subprocess.Popen
    children = []

    def start_child(*args, **kwargs):
        child = real_popen(*args, **kwargs)
        children.append(child)
        return child

    def run_python_child(command, **kwargs):
        return real_run([sys.executable, str(executable), *command[1:]], **kwargs)

    monkeypatch.setattr(speech.subprocess, "Popen", start_child)
    monkeypatch.setattr(speech.subprocess, "run", run_python_child)
    monkeypatch.setattr(speech, "SUBPROCESS_TIMEOUT_SECONDS", .5)
    output = tmp_path / "result.mp3"
    output.write_bytes(b"previous complete audio")
    monkeypatch.setattr(speech, "_find_ffmpeg", lambda: str(executable))
    with pytest.raises(RuntimeError, match="FFmpeg timed out"):
        speech.render_speech_audio(source, output)
    assert output.read_bytes() == b"previous complete audio"
    assert not finished.exists(), "the timed-out child must not continue running"
    assert len(children) == 1 and children[0].poll() is not None
    assert children[0].returncode != 0, "the timed-out child is terminated and reaped"
    assert not Path(segment_path.read_text()).parent.exists(), "temporary partial audio is removed"
    assert not list(tmp_path.glob(".lixity-speech-*"))


def test_quoted_and_list_prose_are_read_without_markdown_destinations():
    text = '''## First

> A **quoted** passage with [a label](https://example.invalid/private-path).
>
> Another quoted paragraph.

- A list entry.
'''
    spoken = " ".join(cue.text for cue in extract_audio_cues(text, language="en"))
    assert "A quoted passage with a label." in spoken
    assert "Another quoted paragraph." in spoken
    assert "A list entry." in spoken
    assert "**" not in spoken and "https://" not in spoken


def test_long_paragraphs_remain_complete_with_only_one_paragraph_pause():
    body = " ".join(f"Sentence {i} keeps its own words." for i in range(80))
    cues = [cue for cue in extract_audio_cues("## First\n\n" + body, language="en")
            if cue.kind == "narrative"]
    assert len(cues) > 1
    assert " ".join(cue.text for cue in cues) == body
    assert all(len(cue.text) <= 600 for cue in cues)
    assert sum(cue.pause_after > 0 for cue in cues) == 1


def test_unbounded_word_is_rejected_without_changing_its_spelling():
    import pytest

    with pytest.raises(ValueError, match="word"):
        extract_audio_cues("## First\n\n" + "x" * 601, language="en")


@pytest.mark.parametrize("pronunciations", [{}, {"river": "quiet river"}])
def test_profile_render_preserves_complete_sentence_boundaries(tmp_path, monkeypatch, pronunciations):
    import lixity.speech as speech
    from lixity.speech_profiles import AudioProfile

    body = ("A calm synthetic sentence about the river and the bridge. " * 30).strip()
    source = tmp_path / "source.md"
    source.write_text(body)
    spoken = []

    def synthesize(text, _profile, **_kwargs):
        spoken.append(text)
        return speech.generate_silence_wav(.01, 24000)

    monkeypatch.setattr("lixity.speech_qwen.synthesize_qwen", synthesize)
    profile = AudioProfile(engine="qwen3", voice="Ryan", language="en", pronunciations=pronunciations)
    output = speech.render_speech_audio(source, tmp_path / "result.wav", profile=profile)
    expected = body.replace("river", "quiet river") if pronunciations else body
    assert len(spoken) > 1
    assert all(text.endswith(".") and len(text) <= 600 for text in spoken)
    assert " ".join(spoken) == expected
    assert source.read_text() == body
    with wave.open(str(output)) as audio:
        # Only the completed paragraph receives the default .45-second pause.
        assert audio.getnframes() == len(spoken) * 240 + 10800


def test_profile_render_splits_long_single_sentence_at_words(tmp_path, monkeypatch):
    import lixity.speech as speech
    from lixity.speech_profiles import AudioProfile

    body = " ".join(f"word{index}" for index in range(200)) + "."
    source = tmp_path / "source.md"
    source.write_text(body)
    spoken = []

    def synthesize(text, _profile, **_kwargs):
        spoken.append(text)
        return speech.generate_silence_wav(.01, 24000)

    monkeypatch.setattr("lixity.speech_qwen.synthesize_qwen", synthesize)
    profile = AudioProfile(engine="qwen3", voice="Ryan", language="en")
    speech.render_speech_audio(source, tmp_path / "result.wav", profile=profile)
    assert len(spoken) > 1
    assert all(len(text) <= 600 for text in spoken)
    assert " ".join(spoken) == body


def test_qwen_profile_owns_language_voice_and_pronunciations(tmp_path, monkeypatch):
    from lixity.speech_profiles import AudioProfile

    speech, source, calls = _fake_renderer(tmp_path, monkeypatch)
    profile = AudioProfile(voice="Aiden", language="en", pronunciations={"passage": "reading"})
    speech.render_speech_audio(source, tmp_path / "result.wav", language="de", profile=profile)
    assert calls and all(selected == profile for _text, selected in calls)
    assert "reading" in " ".join(text for text, _profile in calls)
    assert "passage" in source.read_text()


def test_cli_uses_saved_profile_without_replacing_its_language_with_project_default(tmp_path):
    from lixity.config import prepare_project_settings
    project = tmp_path / 'project'
    project.mkdir()
    source = project / 'manuscript.md'
    source.write_text('## One\n\nA small passage.')
    (project / 'lixity.toml').write_text('language = "en"\nmanuscript = "manuscript.md"\n')
    prepare_project_settings(project, {'audio': {'selected':'reader','profiles':{'reader':{
        'name':'Reader','engine':'qwen3','language':'de','voice':'Ryan','instructions':'Ruhig vorlesen.'
    }}}}).commit()
    with patch('lixity.speech.render_speech_audio', return_value=tmp_path/'result.wav') as render:
        assert main(['read-aloud','--project',str(project),'--profile','reader','-o',str(tmp_path/'result.wav')]) == 0
        assert render.call_args.kwargs['profile'].language == 'de'
        assert render.call_args.kwargs['profile'].instructions == 'Ruhig vorlesen.'


def test_cli_speed_override_reaches_audio_renderer(tmp_path):
    source = tmp_path / "synthetic.md"
    source.write_text("A synthetic listening passage.")
    with patch("lixity.speech.render_speech_audio") as render:
        assert main(["read-aloud", str(source), "--speed", "1.2"]) == 0
        assert render.call_args.kwargs["profile"].speed == 1.2
        assert all(row.profile.speed == 1.2 for row in render.call_args.kwargs["plan"])
    assert source.read_text() == "A synthetic listening passage."


def test_audio_byte_limit_counts_structural_silence_and_preserves_output(tmp_path, monkeypatch):
    import pytest

    from lixity.speech_profiles import AudioProfile

    speech, source, calls = _fake_renderer(tmp_path, monkeypatch)
    output = tmp_path / "limited.wav"
    output.write_bytes(b"previous audio")
    # The first PCM chunk (240 bytes) fits; its one-second heading pause does not.
    with pytest.raises(ValueError, match="byte limit"):
        speech.render_speech_audio(source, output, max_audio_bytes=500, profile=AudioProfile(speed=1.0))
    assert len(calls) == 1
    assert output.read_bytes() == b"previous audio"
    assert sorted(item.name for item in tmp_path.iterdir()) == ["limited.wav", "source.md"]


def test_audio_byte_limit_rejects_invalid_bounds_before_loading(tmp_path):
    import pytest

    from lixity.speech import render_speech_audio

    for limit in (0, 43, -1, True, 100.5):
        with pytest.raises(ValueError, match="byte limit"):
            render_speech_audio(tmp_path / "missing.md", tmp_path / "out.wav", max_audio_bytes=limit)


def test_local_zonos_keeps_a_long_paragraph_together_in_preview_and_render(tmp_path, monkeypatch):
    from lixity.speech import generate_silence_wav, render_speech_audio
    from lixity.speech_direction import build_speech_plan
    from lixity.speech_profiles import AudioProfile, mlx_audio_profile_defaults

    paragraph = ("Mara wartet am Fenster. Draußen klirrt eine Tasse. " * 18).strip()
    following = "Sie schließt das Fenster."
    manuscript = tmp_path / "source.md"
    manuscript.write_text(f"{paragraph}\n\n{following}\n", encoding="utf-8")
    profile = AudioProfile(engine="mlx-audio", language="de", **mlx_audio_profile_defaults("de"))
    calls = []

    def synthesize(text, _profile, _reference):
        calls.append(text)
        return generate_silence_wav(.01, 24000)

    monkeypatch.setattr("lixity.speech_providers._synthesize_zonos_direct", synthesize)
    preview = build_speech_plan(manuscript.read_text(), profile, preview_at="first")
    assert [row.text for row in preview] == [paragraph]
    output = render_speech_audio(manuscript, tmp_path / "result.wav", profile=profile)
    assert calls == [f"{paragraph} {following}"]
    with wave.open(str(output)) as audio:
        assert audio.getnframes() == 240 + round(profile.paragraph_pause * 24000)

    custom_pause = profile.model_copy(update={"paragraph_pause": 0.8})
    assert [row.text for row in build_speech_plan(manuscript.read_text(), custom_pause)] == [paragraph, following]
    text = f"{paragraph}\n\n{following}\n\n* * *\n\n{following}\n\n{paragraph}"
    plan = build_speech_plan(text, profile)
    assert [row.text for row in plan] == [f"{paragraph} {following}", "", f"{following} {paragraph}"]
    assert plan[1].pause_after == profile.scene_pause
    assert [row.text for row in build_speech_plan(f"{paragraph}\n\n{paragraph}", profile)] == [paragraph, paragraph]


def test_find_ffmpeg_uses_standard_macos_package_paths_after_path(monkeypatch):
    from lixity import speech

    monkeypatch.setattr(speech.sys, "platform", "darwin")
    lookups = []

    def which(name, *, path=None):
        lookups.append(path)
        assert name == "ffmpeg"
        return "/opt/homebrew/bin/ffmpeg" if path else None

    monkeypatch.setattr(speech.shutil, "which", which)
    assert speech._find_ffmpeg() == "/opt/homebrew/bin/ffmpeg"
    assert lookups == [None, "/opt/homebrew/bin:/usr/local/bin:/opt/local/bin"]
