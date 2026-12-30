"""Blind rating export and independent reference scoring for voice cues."""

import json
from hashlib import sha256

import pytest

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
