"""Contract checks across the full, reconstructed and deferred evidence paths."""

from hashlib import sha256

import pytest

from lixity import _json
from lixity.language import resolve_language
from lixity.markdown_parser import parse_markdown_blocks
from lixity.models import CorpusConfig
from lixity.paragraph_evidence import paragraph_evidence
from lixity.pipeline import profile_document
from lixity.server.reader_evidence import ReaderEvidenceBatches
from lixity.style_fingerprint import FingerprintThresholds
from lixity.style_profile import ParagraphProfiler, ProfileThresholds
from scripts.evaluate_narrative_context import CONTROLS, cases, measure


def evidence(body, **settings):
    source = "## A\n\n" + body
    config = CorpusConfig(**settings)
    thresholds = FingerprintThresholds()
    eager, sources, summaries = {}, {}, {}
    paragraphs, _ = profile_document(source, config, thresholds, evidence=eager, include_reader_details=True)
    rebuilt = paragraph_evidence(source, config, paragraphs)
    metadata = {}
    deferred, _ = profile_document(source, config, thresholds, evidence=summaries, include_reader_details=True,
                                   _reader_sources=sources, _reader_metadata=metadata)
    batches = ReaderEvidenceBatches(deferred, sources, config, resolve_language(config))
    results = []
    for key in batches:
        rows = _json.loads(batches.get(key))["paragraphs"]
        for name, row in rows.items():
            n = int(name[2:])
            assert "tense" not in summaries[n]
            assert "default_mix_criterion" not in paragraphs[n].public_fields()
            assert eager[n]["tense"] == rebuilt[n]["tense"] == row["tense"]
            if paragraphs[n].is_flagged:
                assert metadata[n]["review_context"] == {
                    key: row["tense"]["context"][key] for key in ("outside_mix", "adjacency")
                }
            else:
                assert "review_context" not in metadata[n]
            results.append(row["tense"])
    assert len(results) == len(paragraphs)
    return results


@pytest.mark.parametrize("language", CONTROLS)
def test_all_matched_controls_agree_with_the_audit(language):
    for name, body in cases(CONTROLS[language]).items():
        rows = evidence(body, language=language)
        for tense, reference in zip(rows, measure("## A\n\n" + body, language), strict=True):
            context = tense["context"]
            assert context["schema_version"] == "tense-context/1"
            assert (context["status"], context["basis"], context["scope"]) == ("available", "lexical", "all")
            assert context["outside_mix"] == reference["outside_mix"]
            for i, key in enumerate(("present", "past")):
                assert context[key] == {pos: reference[pos][i] for pos in ("inside", "outside", "uncertain")}
                assert sum(context[key].values()) == tense[key]["count"] == reference["counts"][i]
                assert [s["ordinal"] for s in tense[key]["spans"]] == list(range(tense[key]["count"]))
            if name == "compound_at_cut":
                assert context["sensitive"] == (None if language == "pt" else "past")
                if language == "pt":
                    assert "construction" not in tense["present"]["spans"][-1]
                else:
                    label = "present_perfect" if language == "en" else "perfect"
                    assert tense["past"]["spans"][-1]["construction"] == label


@pytest.mark.parametrize(("divider", "adjacency"), [
    ("", "same_region"), ("* * *", "scene"), ("> A remark.", "quote_block"),
    ("### Detail", "other"), ("```\nx\n```", "other"), ("## Two", "chapter"),
    ("* * *\n\n> A remark.", "scene"), ("## Two\n\n* * *", "chapter"),
])
def test_raw_switch_survives_region_breaks_but_link_does_not(divider, adjacency):
    first = "She is here. " * 2 + "She is here."
    before, after = evidence(first + "\n\n" + divider + "\n\n" + "She was here. " * 3)
    assert before["context"]["adjacency"] == "first"
    assert after["trigger"] == ("none" if adjacency == "chapter" else "switch")
    context = after["context"]
    assert context["adjacency"] == adjacency
    if adjacency == "same_region":
        assert context["previous"] == {"start_line": 3, "end_line": 3,
                                       "paragraph_sha256": sha256(first.encode()).hexdigest()}
    else:
        assert "previous" not in context


def test_true_opener_survives_clipping_and_uses_display_offsets():
    first = "🌒 cafe\u0301 “She was here."
    a, b, c = evidence(first + "\n\nShe is here.\n\n* * *\n\nShe is here.”")
    for row in (a, b):
        assert row["context"]["opener"] == {
            "start_line": 3, "end_line": 3, "paragraph_sha256": sha256(first.encode()).hexdigest(),
            "start": first.index("“"), "end": first.index("“") + 1,
        }
    assert b["context"]["present"]["uncertain"] == 1
    assert "opener" not in c["context"]
    assert c["context"]["present"]["outside"] == 1


def test_complete_inner_quote_wins_and_unresolved_openers_are_not_guessed():
    row, = evidence("“I wait. \u2018I waited.’ I wait.")
    assert row["context"]["past"] == {"inside": 1, "outside": 0, "uncertain": 0}
    assert [s["context_reason"] for s in row["present"]["spans"]] == ["unclear_boundary"] * 2
    for body in ("“I wait. \u2018I waited.", "She was here.”", "She was `here` “She was."):
        row, = evidence(body)
        assert "opener" not in row["context"]


def test_crossing_is_not_explained_by_an_unrelated_unclosed_quote():
    row, = evidence("Alpha “beta” and “gamma.", praesens_regex="Alpha “beta", praeteritum_regex="Alpha “beta")
    assert row["context"]["basis"] == "custom"
    assert "opener" not in row["context"]
    for bucket in ("present", "past"):
        assert row["context"][bucket]["uncertain"] == 1
        span, = row[bucket]["spans"]
        assert (span["quotation_context"], span["context_reason"]) == ("overlaps_quotation", "crossing")


def test_partial_mapping_keeps_original_ordinal_and_zero_width_is_not_a_position():
    row, = evidence("😀 e\u0301 was here.", praesens_regex="(?=é)|é", praeteritum_regex="é")
    assert (row["present"]["count"], row["present"]["mapped_count"]) == (2, 1)
    span, = row["present"]["spans"]
    assert (span["ordinal"], span["start"], span["end"]) == (1, 2, 4)
    context = row["context"]
    assert context["status"] == "unavailable" and context["reason"] == "zero_width_matches"
    assert context["outside_mix"] is None and "present" not in context
    assert context["past"]["outside"] == 1
    row, = evidence("I was `was` here.")
    assert row["past"]["reason"] == "inline_mapping_unavailable"
    assert row["context"]["past"]["outside"] == 1 and not row["past"]["spans"]


def test_explicit_zero_and_unsupported_rules_are_distinct():
    empty, = evidence("She was here.", praesens_regex="", praeteritum_regex="", dialogue_regex="")
    assert empty["context"]["status"] == "available"
    assert not sum(empty["context"]["past"].values())
    missing, = evidence("She was here.", language="generic")
    assert missing["context"]["reason"] == "language_unavailable"
    assert missing["context"]["outside_mix"] is None


@pytest.mark.parametrize("threshold", [3, 1])
def test_nondefault_mixture_cannot_inherit_the_default_proof(threshold):
    source = "## Test\n\nI am. I am. I was. I was."
    config = CorpusConfig(language="en")
    profiler = ParagraphProfiler(config, thresholds=ProfileThresholds(mix_min_hits=threshold))
    full = {}
    paragraphs, _ = profiler.profile_blocks(parse_markdown_blocks(source, config), evidence=full)
    rebuilt = paragraph_evidence(source, config, paragraphs)
    context = full[0]["tense"]["context"]
    assert context == rebuilt[0]["tense"]["context"]
    assert context["status"] == "unavailable" and context["reason"] == "unsupported_criterion"
    assert context["criterion"] is context["sensitive"] is context["outside_mix"] is None
    assert context["past"]["outside"] == context["present"]["outside"] == 2


def test_long_open_tail_maps_the_opener_once_per_projection(monkeypatch):
    from lixity import tense_context

    original = tense_context.counting_view
    calls = []

    def counted(text):
        calls.append(len(text))
        return original(text)

    monkeypatch.setattr(tense_context, "counting_view", counted)
    first = "“" + "cafe\u0301 " * 1500 + "I was."
    rows = evidence(first + "\n\nI was." * 200)
    assert calls == [len(first)] * 3  # Full, rebuilt, deferred.
    assert len(rows) == 201
    assert all(row["context"]["opener"]["start_line"] == 3 for row in rows)
