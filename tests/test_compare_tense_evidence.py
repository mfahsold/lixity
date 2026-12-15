"""Small checks of the local snapshot comparator. The book benchmark runs separately."""

from copy import deepcopy

from scripts.compare_tense_evidence import PARTIAL, _compare, _latency, _observe, _review


def test_ordered_cues_and_review_decisions_are_not_hidden_by_equal_totals(tmp_path):
    project = tmp_path / "synthetic"
    before = _review(project, True)
    after = _review(project, False)
    assert before == after
    data, _ = _observe(PARTIAL, "en", praesens_regex=r"\u0315abc")
    row = data["paragraphs"][0]
    assert row["present_hits"] == len(row["ranges"][0]) == 3
    assert row["mapped"]["present"]["mapped_count"] == 2
    assert row["mapped"]["present"]["reason"] == "unicode_mapping_unavailable"

    snapshot = {"documents": {"partial": data}, "controls": {}, "samples": {}, "reviews": before}
    candidate = deepcopy(snapshot)
    candidate["measurements"] = {"bytes": 1}
    assert not _compare(snapshot, candidate)
    candidate["documents"]["partial"]["paragraphs"][0]["mapped"]["present"]["spans"].reverse()
    candidate["reviews"][0]["observations"][0]["status"] = "stale"
    assert _compare(snapshot, candidate) == ["documents/partial", "reviews"]


def test_batches_and_timing_units():
    source = "## A\n\n" + "\n\n".join(["I wait."] * 65) + "\n\n## B\n\nI wait."
    observations, metrics = _observe(source, "en", runs=2)
    assert len(observations["paragraphs"]) == 66
    assert [row["paragraphs"] for row in metrics["batches"]] == [64, 1, 1]
    assert metrics["cold"]["n"] == metrics["reopen_hit"]["n"] == 6
    assert metrics["reopen_miss"] == {"n": 0}
    assert 0 < metrics["gzip_bytes"] < metrics["bytes"]
    times = [n * 1_000_000 for n in range(20, 0, -1)]
    assert _latency(times) == {"n": 20, "p50_ms": 10.5, "p95_ms": 19}
