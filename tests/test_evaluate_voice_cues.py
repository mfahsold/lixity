"""Blind rating export and independent reference scoring for voice cues."""

import json
from hashlib import sha256

import pytest

from lixity.voice_review import compare_sheets
from scripts import evaluate_voice_cues as audit


def test_blind_sheet_exposes_only_the_stable_neutral_probes(capsys, monkeypatch):
    probes = [
        {key: row[key] for key in ("language", "cue", "text")}
        for name in audit.SETS
        for row in json.loads((audit.FIXTURES / f"{name}.json").read_bytes())
    ]
    monkeypatch.setattr(audit.SystemRandom, "shuffle", lambda self, rows: rows.reverse())
    audit.main(["--blind"])
    sheet = json.loads(capsys.readouterr().out)
    ids = [row.pop("id") for row in sheet]
    assert len(set(ids)) == len(probes)
    assert sheet == [{**probe, "rating": ""} for probe in reversed(probes)]
    assert ids == [
        sha256(json.dumps(probe, sort_keys=True).encode()).hexdigest()
        for probe in reversed(probes)
    ]


@pytest.fixture
def sheet(tmp_path, monkeypatch, capsys):
    cases = [
        {"language": "de", "cue": "fragment", "text": "Drei Tassen.", "expected": True, "review": False},
        {"language": "en", "cue": "fragment", "text": "They left.", "expected": None, "review": True},
    ]
    monkeypatch.setattr(audit, "FIXTURES", tmp_path)
    monkeypatch.setattr(audit, "SETS", ("sample",))
    (tmp_path / "sample.json").write_text(json.dumps(cases), encoding="utf-8")
    audit.main(["--blind"])
    rows = json.loads(capsys.readouterr().out)
    for row in rows:
        row["rating"] = None
    return sorted(rows, key=lambda row: row["language"], reverse=True)


def test_ratings_replace_both_readings_by_id_and_preserve_defaults(sheet, tmp_path, capsys):
    audit.main([])
    default = json.loads(capsys.readouterr().out)
    assert default == {"sample": audit.evaluate("sample")}
    assert default["sample"]["total"]["disputed"] == 1
    path = tmp_path / "sheet.json"
    for rating in (True, False, None):
        sheet[1]["rating"] = rating
        path.write_text(json.dumps(sheet), encoding="utf-8")
        audit.main(["--ratings", str(path)])
        scores = json.loads(capsys.readouterr().out)["sample"]["languages"]
        assert scores["en"]["outcomes"] == ["uncertain"]
        de = scores["de"]["fragment"]
        assert de["tp"] + de["fn"] == int(rating is True)
        assert de["fp"] + de["tn"] == int(rating is False)
        assert de["uncertain"] == int(rating is None)
    assert default["sample"] == audit.evaluate("sample")


@pytest.mark.parametrize("change", [
    lambda rows: rows.pop(),
    lambda rows: rows.append(rows[0]),
    lambda rows: rows[0].update(id=rows[1]["id"]),
    lambda rows: rows[0].update(text="Edited text"),
    lambda rows: rows[0].update(cue="correction"),
    lambda rows: rows[0].update(language="de"),
    lambda rows: rows[0].update(reviewer="extra field"),
    lambda rows: rows[0].pop("rating"),
    lambda rows: rows[0].update(rating=""),
    lambda rows: rows[0].update(rating="false"),
    lambda rows: rows[0].update(rating=1),
])
def test_invalid_ratings_rejected_before_scoring(sheet, change, tmp_path, capsys):
    change(sheet)
    path = tmp_path / "sheet.json"
    path.write_text(json.dumps(sheet), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        audit.main(["--ratings", str(path)])
    assert exc.value.code == 2
    assert not capsys.readouterr().out


def test_duplicate_json_keys_are_rejected(sheet, tmp_path):
    path = tmp_path / "sheet.json"
    data = json.dumps(sheet).replace('"rating": null', '"rating": true, "rating": null')
    path.write_text(data, encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON field"):
        audit._ratings(path)


def test_pilot_covers_separate_languages_and_passage_boundaries(capsys):
    historical = {row["text"] for row in audit._probes(audit.SETS)}
    pilot = json.loads((audit.FIXTURES / "pilot.json").read_bytes())
    assert len({row["text"] for row in pilot} - historical) == len(pilot) == 200
    audit.main(["--set", "pilot", "--blind"])
    sheet = json.loads(capsys.readouterr().out)
    assert sorted(sheet, key=lambda row: row["id"]) == sorted(
        [{**audit._probe(row), "rating": ""} for row in pilot], key=lambda row: row["id"]
    )
    audit.main(["--set", "all", "--blind"])
    assert len(json.loads(capsys.readouterr().out)) == 452
    report = audit.evaluate("pilot")
    assert report["reference"] == "fixture_ai"
    assert report["total"]["unmapped"] == report["total"]["disputed"] == 0
    assert report["total"]["uncertain"] == 8
    for language in ("de", "en"):
        cases = [row for row in pilot if row["language"] == language]
        assert len(cases) == 100
        assert all(row["reason"] and row["sentences"] in (1, 2, 3) for row in cases)
        group = report["languages"][language]
        assert group["method"].startswith("context/")
        scopes = group["by_passage"]
        assert set(scopes) == {"one_sentence", "multiple_sentences", "multiple_paragraphs"}
        for cue, count in (("fragment", 20), ("correction", 60), ("explanation", 20)):
            assert group[cue]["cases"] == count
            for key in ("cases", "tp", "tn", "fp", "fn", "uncertain", "unmapped"):
                assert sum(scope[cue][key] for scope in scopes.values()) == group[cue][key]
            for scope in scopes:
                votes = {row["expected"] for row in cases if row["cue"] == cue and audit._scope(row) == scope}
                assert {True, False} <= votes


def test_a_mapped_passage_counts_once_even_with_two_cues():
    case = {"text": "Unter dem Steg.\n\nDer letzte Zug.", "cue": "fragment", "sentences": 2, "expected": True}
    _, (row,) = audit._chapters([case], "de")
    assert row["cue_counts"]["fragment"] == 2
    assert audit._outcome(case, row) == "tp"
    assert audit._outcome({**case, "expected": False}, row) == "fp"
    assert audit._outcome({**case, "sentences": 1}, row) == "unmapped"
    assert audit._outcome(case, {**row, "mapped_sentences": 1}) == "unmapped"


def _write_sheet(path, rows, reviewer, votes):
    data = [
        {**row, "reviewer": reviewer, "rating": vote, "note": "Private review note"}
        for row, vote in zip(rows, votes, strict=True)
    ]
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_panel_reports_binary_overlap_and_disputes_without_revealing_notes(sheet, tmp_path, capsys):
    first = _write_sheet(tmp_path / "a.json", sheet, "Reader-1", [True, False])
    second = _write_sheet(tmp_path / "b.json", sheet[::-1], "Reader-2", [True, True])
    third = _write_sheet(tmp_path / "c.json", sheet, "Reader-3", ["ambiguous", "insufficient"])
    audit.main(["--ratings", first, second])
    raw = capsys.readouterr().out
    assert "Reader-" not in raw and "Private review note" not in raw
    report = json.loads(raw)
    assert report["agreement"] == compare_sheets([
        (tmp_path / name).read_text(encoding="utf-8") for name in ("a.json", "b.json")
    ])
    assert report["sample"]["reference"] == "submitted"
    assert report["sample"]["total"]["disputed"] == 1
    assert report["sample"]["total"]["uncertain"] == 0
    assert report["agreement"]["for_review"] == [sheet[1]["id"]]
    pair, = report["agreement"]["pairs"]
    assert pair["sheets"] == [1, 2]
    assert pair["total"] == {
        "cases": 2, "comparable": 2, "both_yes": 1, "both_no": 0, "disagreed": 1,
        "excluded": 0, "observed": 0.5, "kappa": 0,
    }
    assert pair["languages"]["en"]["fragment"]["kappa"] is None
    assert pair["languages"]["en"]["fragment"]["observed"] == 1
    assert pair["languages"]["de"]["correction"]["observed"] is None

    audit.main(["--ratings", first, "--ratings", second, third])
    report = json.loads(capsys.readouterr().out)
    assert report["sample"]["total"]["uncertain"] == 2
    assert report["sample"]["total"]["disputed"] == 0
    assert sorted(row["id"] for row in sheet) == report["agreement"]["for_review"]
    assert report["agreement"]["responses"][2] == {
        "yes": 0, "no": 0, "unknown": 0, "ambiguous": 1, "insufficient": 1,
    }
    pairs = report["agreement"]["pairs"]
    assert len(pairs) == 3
    assert pairs[1]["total"]["excluded"] == 2
    assert pairs[1]["total"]["observed"] is pairs[1]["total"]["kappa"] is None


@pytest.mark.parametrize("reviewer", ["alpha", "Alpha", None])
def test_panel_rejects_repeated_or_missing_reviewer_codes(sheet, tmp_path, capsys, reviewer):
    first = _write_sheet(tmp_path / "a.json", sheet, "alpha", [True, False])
    second = tmp_path / "b.json"
    if reviewer:
        _write_sheet(second, sheet, reviewer, [False, True])
    else:
        second.write_text(json.dumps(sheet), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        audit.main(["--ratings", first, str(second)])
    assert exc.value.code == 2
    assert not capsys.readouterr().out


@pytest.mark.parametrize("change", [
    {"start": 0}, {"end": 2}, {"start": 3, "end": 3}, {"start": -1, "end": 1},
    {"start": True, "end": 4}, {"start": 0, "end": 200}, {"note": "a" * 1001},
    {"note": 1}, {"reviewer": None}, {"reviewer": "a" * 49}, {"reviewer": "B"},
])
def test_invalid_annotations_do_not_reach_scoring(sheet, tmp_path, change):
    for row in sheet:
        row["reviewer"] = "A"
    sheet[0].update(change)
    path = tmp_path / "sheet.json"
    path.write_text(json.dumps(sheet), encoding="utf-8")
    with pytest.raises(ValueError):
        audit._ratings(path)


def test_optional_spans_use_unicode_code_points(tmp_path):
    probe = audit._probe({"language": "de", "cue": "fragment", "text": "🌊 U\u0308ber der Brücke."})
    row = {**probe, "rating": True, "note": "🌿" * 1000, "start": 2, "end": len(probe["text"])}
    path = tmp_path / "sheet.json"
    path.write_text(json.dumps([row]), encoding="utf-8")
    assert audit._ratings(path, [probe]).ratings[probe["id"]] is True
    row["end"] += 1
    path.write_text(json.dumps([row]), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid marked span"):
        audit._ratings(path, [probe])
