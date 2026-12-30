"""Contract of the blind comparison shared by the reader and the evaluator."""

import json

import pytest

from lixity.voice_review import compare_sheets, probe, read_sheet


def _rows(code, votes):
    return [
        {
            **probe({"language": "de", "cue": "correction", "text": f"🌊 Prüftext {i}.\n\nNein, fünf."}),
            "reviewer": code, "rating": rating, "start": 2, "end": 10, "note": "Private comment",
        }
        for i, rating in enumerate(votes)
    ]


def test_comparison_returns_only_aggregate_results_and_neutral_ids():
    first = _rows("private-code-a", [True, True, False, False, None, "ambiguous"])
    second = _rows("private-code-b", [True, True, True, False, True, "insufficient"])
    report = compare_sheets([json.dumps(first, ensure_ascii=False), json.dumps(second[::-1])])
    assert set(report) == {"schema_version", "consensus", "responses", "pairs", "for_review"}
    assert report["schema_version"] == "voice-review/1"
    assert report["consensus"] == {"yes": 2, "no": 1, "disputed": 1, "uncertain": 2}
    assert report["responses"][0] == {"yes": 2, "no": 2, "unknown": 1, "ambiguous": 1, "insufficient": 0}
    assert report["responses"][1] == {"yes": 4, "no": 1, "unknown": 0, "ambiguous": 0, "insufficient": 1}
    pair, = report["pairs"]
    assert pair["sheets"] == [1, 2]
    assert pair["total"] == pair["languages"]["de"]["correction"] == {
        "cases": 6, "comparable": 4, "both_yes": 2, "both_no": 1, "disagreed": 1,
        "excluded": 2, "observed": 0.75, "kappa": 0.5,
    }
    assert pair["languages"]["en"]["fragment"]["kappa"] is None
    assert report["for_review"] == sorted(first[i]["id"] for i in (2, 4, 5))
    raw = json.dumps(report, ensure_ascii=False, allow_nan=False)
    assert all(secret not in raw for secret in ("Private comment", "Prüftext", "private-code"))


def test_six_reviewers_and_no_majority_override():
    raw = [json.dumps(_rows(f"code-{i}", [i > 0, i == 0])) for i in range(6)]
    report = compare_sheets(raw)
    assert len(report["pairs"]) == 15
    assert report["pairs"][0]["total"]["kappa"] == -1
    assert report["pairs"][-1]["total"]["kappa"] == 1
    assert report["consensus"]["disputed"] == 2


@pytest.mark.parametrize("sheets", [None, {}, "[]", [], ["[]"], ["[]"] * 7, ["[]", []], [1, 2]])
def test_invalid_sheet_container(sheets):
    with pytest.raises(ValueError, match="two to six"):
        compare_sheets(sheets)


@pytest.mark.parametrize("change", [
    lambda rows: rows.pop(),
    lambda rows: rows.append(rows[0]),
    lambda rows: rows[0].update(rating=""),
    lambda rows: rows[0].update(rating=1),
    lambda rows: rows[0].update(text="Private edited text"),
    lambda rows: rows[0].update(id="a" * 64),
    lambda rows: rows[0].update(language="en"),
    lambda rows: rows[0].update(cue="fragment"),
    lambda rows: rows[0].update(expected=True),
    lambda rows: rows[0].update(end=500),
    lambda rows: rows[0].update(note="\ud800"),
    lambda rows: rows[0].update(reviewer="other-person"),
])
def test_first_sheet_must_be_complete_and_genuine(change):
    rows = _rows("private-code-a", [True, False])
    change(rows)
    with pytest.raises(ValueError) as exc:
        compare_sheets([json.dumps(rows), json.dumps(_rows("B", [True, True]))])
    assert all(secret not in str(exc.value) for secret in ("Private", "Prüftext", "private-code"))


@pytest.mark.parametrize("fields", [
    {"language": "es"}, {"cue": "invented"}, {"text": "   "},
    {"text": "🌊" * 8193}, {"text": "invalid\ud800"},
])
def test_hash_alone_cannot_validate_unknown_prompt(fields):
    rows = _rows("a", [True])
    rows[0].update(probe({**rows[0], **fields}))
    with pytest.raises(ValueError):
        read_sheet(json.dumps(rows))


def test_mixed_batches_are_invalid_even_when_sheet_sizes_match():
    a, b = _rows("a", [True]), _rows("b", [True])
    b[0].update(probe({**b[0], "text": "Different passage."}))
    with pytest.raises(ValueError, match="same probes"):
        compare_sheets([json.dumps(a), json.dumps(b)])


def test_empty_malformed_oversized_and_deep_json_inputs():
    for raw in ("[]", "{}", "[private text", "[" * 5000 + "]" * 5000, json.dumps([None] * 4001)):
        with pytest.raises(ValueError) as exc:
            read_sheet(raw)
        assert "private text" not in str(exc.value)
    assert len(read_sheet(json.dumps(_rows("a", [True] * 4000))).ratings) == 4000
