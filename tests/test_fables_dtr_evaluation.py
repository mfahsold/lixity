"""Synthetic archives only. No Fables-DTR files are required by the test suite."""

import hashlib
import json
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from scripts import evaluate_fables_dtr as probe


def _zip(members):
    data = BytesIO()
    with ZipFile(data, "w", compression=ZIP_DEFLATED) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return data.getvalue()


def _xmi(*events):
    # The emoji uses two UTF-16 units. The combining acute remains separate.
    spans = "".join(
        f'<custom:Span label="events" sofa="1" begin="{a}" end="{b}"'
        + (f' tense="{label}"' if label else "") + "/>"
        for a, b, label in events
    )
    return (
        '<xmi:XMI xmlns:xmi="http://www.omg.org/XMI" xmlns:cas="http:///uima/cas.ecore" '
        'xmlns:custom="http:///custom.ecore"><cas:Sofa xmi:id="1" sofaString="🦉 e\u0301 é foi foi."/>'
        '<custom:Span label="situations" sofa="1" begin="6" end="15" tense="present"/>'
        + spans + "</xmi:XMI>"
    ).encode()


def _fixture(tmp_path, monkeypatch, xmi, count=15, *, pin=True):
    document = _zip({"CURATION_USER.xmi": xmi, "TypeSystem.xml": b"unused"})
    curated = _zip({
        **{f"curation/pt-{i}.txt/inception-document{i}.zip": document for i in range(count)},
        "curation/pt-0.txt/CURATION_USER.ser": b"never read",
    })
    path = tmp_path / "source.zip"
    path.write_bytes(_zip({probe.CURATED_PATH: curated, "data/text-docs_en.zip": b"never read"}))
    if pin:
        monkeypatch.setattr(probe, "CURATED_SHA256", hashlib.sha256(curated).hexdigest())
    return path


def test_utf16_offsets_are_converted_on_the_unchanged_full_text():
    text, spans = probe._parse_xmi(_xmi((3, 5, None), (6, 7, "present"), (8, 11, "past")))
    assert [text[a:b] for a, b, _ in spans] == ["e\u0301", "é", "foi"]
    assert spans[0][2] == "missing"


def test_full_text_overlap_counts_each_event_once_and_emits_only_aggregates(tmp_path, monkeypatch):
    xmi = _xmi(
        (8, 9, "past"),   # A single character overlaps the full-text verb cue.
        (8, 15, "past"),  # Two past cues, one event.
        (6, 7, "past"),   # Opposite bucket.
        (6, 15, "past"),  # Both buckets, separately reported.
        (7, 8, "past"),   # Touches two cues at their endpoints only.
        (3, 5, "future"), (8, 11, None),
    )
    path = _fixture(tmp_path, monkeypatch, xmi)
    report = probe.evaluate(path)
    assert report["source_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert report["curated_sha256"] == probe.CURATED_SHA256
    assert (report["language"], report["documents"], report["events"]) == ("pt", 15, 105)
    rows = report["by_event_tense"]
    assert rows["past"] == {
        "events": 75, "past_only": 30, "present_only": 15, "both": 15, "none": 15,
        "same_only_coverage": 2 / 5,
    }
    assert rows["present"]["events"] == 0
    assert rows["missing"]["past_only"] == rows["future"]["none"] == 15
    assert all(rows[key]["same_only_coverage"] is None for key in ("present", "missing", "future"))
    output = json.dumps(report, ensure_ascii=False)
    assert all(value not in output for value in ("🦉", "foi", "pt-0.txt", "CURATION_USER", "precision"))
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(("begin", "end"), [(1, 2), (0, 1), (6, 6), (7, 6), (-1, 2), (3, 17)])
def test_invalid_or_split_surrogate_offsets_are_rejected(begin, end):
    with pytest.raises(ValueError, match=r"offset|range"):
        probe._parse_xmi(_xmi((begin, end, "past")))


def test_dtd_wrong_view_and_unrecognized_labels_are_rejected():
    raw = _xmi((8, 11, "past"))
    with pytest.raises(ValueError, match="DTD"):
        probe._parse_xmi(b'<!DOCTYPE xmi:XMI [<!ENTITY x "x">]>' + raw)
    with pytest.raises(ValueError, match="wrong Sofa"):
        probe._parse_xmi(raw.replace(b'sofa="1"', b'sofa="9"'))
    with pytest.raises(ValueError, match="tense label"):
        probe._parse_xmi(_xmi((8, 11, "unknown")))
    with pytest.raises(ValueError, match="No event"):
        probe._parse_xmi(_xmi())


def test_unpinned_or_incomplete_corpus_is_rejected(tmp_path, monkeypatch):
    path = _fixture(tmp_path, monkeypatch, b"not XMI", pin=False)
    with pytest.raises(ValueError, match="SHA-256"):
        probe.evaluate(path)
    path = _fixture(tmp_path, monkeypatch, b"not XMI", count=14)
    with pytest.raises(ValueError, match="15 distinct"):
        probe.evaluate(path)


def test_missing_or_oversized_members_are_rejected(tmp_path, monkeypatch):
    path = tmp_path / "source.zip"
    path.write_bytes(_zip({"data/text-docs_pt.zip": b"not the annotation archive"}))
    with pytest.raises(ValueError, match="Missing"):
        probe.evaluate(path)
    path = _fixture(tmp_path, monkeypatch, b"x" * (probe._MAX_DOCUMENT + 1))
    with pytest.raises(ValueError, match="size limit"):
        probe.evaluate(path)
