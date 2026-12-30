"""Deterministic tests for sticky sentences, dialogue tags, scene hooks, POV gaps, and genre corridors."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lixity import api, cli, mcp
from lixity.characters import pov_chapters_map, presence_report
from lixity.config import resolve_thresholds
from lixity.corridors import (
    CORRIDOR_CITATIONS,
    GENRE_CORRIDOR_KEYS,
    GENRE_CORRIDORS,
    derive_empirical_corridor,
    evaluate_custom_corridor,
    evaluate_genre_corridor,
    gamma_staccato_tail_pct,
    list_corridor_citations,
    list_genre_corridors,
    resolve_genre_corridor,
)
from lixity.dialogue import dialogue_report
from lixity.models import CorpusConfig
from lixity.pacing import pacing_report
from lixity.pipeline import analyze_document, supplementary_reports
from lixity.scenes import scene_report

MANUSCRIPT = """\
## Chapter One

"Where did you hide the key?" she asked.

He sprinted down the stairs and slammed the door. It is what it is in the end for all of them to be there with us.

Did he ever look back?

---

She wondered if the letter would arrive in time.

"Go," he said, "now."

He kicked the crate open and grabbed the map.

## Chapter Two

"Wait for me!" Matteo shouted.

Clara felt a sudden chill in the corridor. She had been in the room with the man who was going to be at the gate for them.

## Chapter Three

Elena checked her watch. The train pulled away from the platform.
"""


def test_sticky_sentences_detection_and_generic_guard() -> None:
    report = pacing_report(MANUSCRIPT, CorpusConfig(language="en"))
    assert report.sticky_available is True
    assert report.sticky_sentences >= 2
    assert report.sticky_sentence_pct > 0.0
    assert report.mean_glue_pct > 0.0
    assert len(report.sticky_items) == report.sticky_sentences
    assert all(item["glue_pct"] >= 45.0 and item["words"] >= 8 for item in report.sticky_items)
    # Sorted descending by glue_pct
    glue_values = [item["glue_pct"] for item in report.sticky_items]
    assert glue_values == sorted(glue_values, reverse=True)

    generic_report = pacing_report(MANUSCRIPT, CorpusConfig(language="generic"))
    assert generic_report.sticky_available is False
    assert generic_report.sticky_sentences == 0
    assert generic_report.sticky_items == []


def test_dialogue_tag_density_en_de_and_generic() -> None:
    report = dialogue_report(MANUSCRIPT, CorpusConfig(language="en"))
    assert report.dialogue_tag_available is True
    # "asked", "said" (split turn not double-counted), "shouted" -> 3 tags
    assert report.dialogue_tags == 3
    assert report.dialogue_tag_pct > 0.0
    assert report.dialogue_tags_per_1000 > 0.0

    de_text = "## Eins\n\n»Kommst du mit?«, fragte Clara.\n\n»Ja«, sagte Matteo.\n"
    de_report = dialogue_report(de_text, CorpusConfig(language="de"))
    assert de_report.dialogue_tag_available is True
    assert de_report.dialogue_tags == 2

    generic_report = dialogue_report(MANUSCRIPT, CorpusConfig(language="generic"))
    assert generic_report.dialogue_tag_available is False
    assert generic_report.dialogue_tags == 0


def test_scene_entry_and_exit_hook_classification() -> None:
    pacing = pacing_report(MANUSCRIPT, CorpusConfig(language="en"))
    ch1_scenes = pacing.chapter_list[0].scene_list
    assert len(ch1_scenes) == 2
    assert ch1_scenes[0].entry_hook_type == "dialogue"
    assert ch1_scenes[0].exit_hook_type == "question"
    assert ch1_scenes[1].entry_hook_type == "reflection"
    assert ch1_scenes[1].exit_hook_type == "action"

    scenes = scene_report(MANUSCRIPT, CorpusConfig(language="en"))
    assert len(scenes["items"]) == 4
    assert scenes["items"][0]["entry_hook_type"] == "dialogue"
    assert scenes["items"][0]["exit_hook_type"] == "question"
    assert scenes["items"][1]["entry_hook_type"] == "reflection"
    assert scenes["items"][1]["exit_hook_type"] == "action"
    assert scenes["hook_distribution"]["entry"]["dialogue"] >= 1
    assert scenes["hook_distribution"]["exit"]["question"] >= 1


def test_pov_chapter_absence_gaps_and_scene_pov_mapping() -> None:
    text = (
        "## One\n\nClara walked.\n\n"
        "## Two\n\nMatteo waited.\n\n"
        "## Three\n\nElena read.\n\n"
        "## Four\n\nClara returned.\n"
    )
    declared = {"Clara": [1, 4], "Matteo": [2]}
    report = presence_report(
        text, ["Clara", "Matteo", "Elena"], CorpusConfig(language="en"), declared_pov=declared
    )
    by_name = {fig["name"]: fig for fig in report["figures"]}
    assert by_name["Clara"]["pov_gaps"] == [
        {"from_chapter": 1, "to_chapter": 4, "gap_chapters": 2, "missing_chapters": [2, 3]}
    ]
    assert by_name["Clara"]["pov_longest_gap"] == 2
    assert by_name["Clara"]["pov_leading_gap"] == 0
    assert by_name["Clara"]["pov_trailing_gap"] == 0
    assert by_name["Clara"]["pov_share"] == 0.5

    assert by_name["Matteo"]["pov_gaps"] == []
    assert by_name["Matteo"]["pov_longest_gap"] == 0
    assert by_name["Matteo"]["pov_leading_gap"] == 1
    assert by_name["Matteo"]["pov_trailing_gap"] == 2
    assert "pov_gaps" not in by_name["Elena"]

    assert report["pov_summary"] == {
        "declared_figures": 2,
        "pov_coverage_chapters": [1, 2, 4],
        "chapters_without_declared_pov": [3],
    }

    pov_map = pov_chapters_map(declared)
    scenes = scene_report(text, CorpusConfig(language="en"), pov_by_chapter=pov_map)
    assert scenes["items"][0]["pov_characters"] == ["Clara"]
    assert scenes["items"][2]["pov_characters"] == []


def test_genre_reference_corridors_non_prescriptive() -> None:
    assert set(GENRE_CORRIDOR_KEYS) == {"crime_thriller", "literary", "romance", "speculative"}
    corridors = list_genre_corridors()
    assert len(corridors) == 4
    assert all(c["non_prescriptive"] is True for c in corridors)

    resolved = resolve_genre_corridor("Crime-Thriller")
    assert resolved.key == "crime_thriller"

    evaluated = evaluate_genre_corridor(
        "crime_thriller",
        {"asl": 12.0, "dialogue_pct": 10.0, "staccato_pct": 40.0, "avg_scene_words": None},
    )
    assert evaluated["non_prescriptive"] is True
    assert "score" not in evaluated
    assert evaluated["metrics"]["asl"]["position"] == "within"
    assert evaluated["metrics"]["dialogue_pct"]["position"] == "below"
    assert evaluated["metrics"]["staccato_pct"]["position"] == "above"
    assert evaluated["metrics"]["avg_scene_words"]["position"] == "unavailable"

    with pytest.raises(ValueError):
        resolve_genre_corridor("nonexistent_genre")


@pytest.mark.parametrize("divider", ["", "## Second\n\n", "***\n\n"])
def test_genre_metrics_pool_sentences_independently_of_chapter_structure(divider):
    text = "## One\n\n“Wait.”\n\n" + divider + "Together " + "we " * 17 + "ran."
    stats = api.pacing(text, language="en", genre="literary")["genre_corridor"]["metrics"]
    assert stats["asl"]["observed"] == 10
    assert stats["staccato_pct"]["observed"] == 50
    assert stats["dialogue_pct"]["observed"] == 5


def test_genre_keeps_its_six_word_reference_when_project_uses_three():
    result = api.pacing("## One\n\nThe wind pushes me forward.", language="en",
                        genre="literary", short_sentence_max=3)
    assert result["pacing"]["chapter_list"][0]["staccato_pct"] == 0
    assert result["genre_corridor"]["metrics"]["staccato_pct"]["observed"] == 100


def test_pipeline_api_cli_and_mcp_integration(tmp_path, capsys) -> None:
    cfg = CorpusConfig(language="en", genre_corridor="literary")
    analysis = analyze_document(MANUSCRIPT, cfg, resolve_thresholds())
    supp = supplementary_reports(MANUSCRIPT, cfg, analysis)
    assert supp["genre_corridor"]["genre"] == "literary"
    assert supp["pacing"]["sticky_available"] is True
    assert supp["dialogue"]["dialogue_tag_available"] is True
    assert "hook_distribution" in supp["scenes"]

    api_pacing = api.pacing(MANUSCRIPT, language="en", genre="crime_thriller")
    assert api_pacing["genre_corridor"]["genre"] == "crime_thriller"
    assert api_pacing["pacing"]["sticky_sentences"] >= 2

    api_corridors = api.corridors(MANUSCRIPT, genre="romance", language="en")
    assert len(api_corridors["corridors"]) == 4
    assert api_corridors["genre_corridor"]["genre"] == "romance"

    # CLI pacing --genre --json
    ms_file = tmp_path / "sample.md"
    ms_file.write_text(MANUSCRIPT, encoding="utf-8")
    exit_code = cli.main(["pacing", str(ms_file), "--genre", "speculative", "--json"])
    assert exit_code == 0
    cli_payload = json.loads(capsys.readouterr().out)
    assert cli_payload["genre_corridor"]["genre"] == "speculative"
    assert "sticky_sentences" in cli_payload["pacing"]

    # Read-only MCP tools
    mcp_pacing = mcp.handle_message({
        "jsonrpc": "2.0",
        "id": 10,
        "method": "tools/call",
        "params": {"name": "lixity_pacing", "arguments": {"text": MANUSCRIPT, "genre": "crime_thriller"}},
    })
    assert mcp_pacing is not None
    mcp_pacing_data = json.loads(mcp_pacing["result"]["content"][0]["text"])
    assert mcp_pacing_data["genre_corridor"]["genre"] == "crime_thriller"

    mcp_scenes = mcp.handle_message({
        "jsonrpc": "2.0",
        "id": 11,
        "method": "tools/call",
        "params": {"name": "lixity_scenes", "arguments": {"text": MANUSCRIPT}},
    })
    assert mcp_scenes is not None
    mcp_scenes_data = json.loads(mcp_scenes["result"]["content"][0]["text"])
    assert "hook_distribution" in mcp_scenes_data["scenes"]

    mcp_corridors = mcp.handle_message({
        "jsonrpc": "2.0",
        "id": 12,
        "method": "tools/call",
        "params": {"name": "lixity_corridors", "arguments": {"text": MANUSCRIPT, "genre": "literary"}},
    })
    assert mcp_corridors is not None
    mcp_corridors_data = json.loads(mcp_corridors["result"]["content"][0]["text"])
    assert mcp_corridors_data["genre_corridor"]["genre"] == "literary"
    assert mcp_corridors_data["genre_corridor"]["provenance"]["basis"] == "literature_grounded_heuristic"


def test_corridor_scientific_provenance_and_citations() -> None:
    citations = list_corridor_citations()
    assert len(citations) >= 8
    citation_keys = {c["key"] for c in citations}
    assert {"biber1988", "biber_conrad2009", "sigurd2004", "brunner2013", "piper2018", "underwood2019", "zehe2021"} <= citation_keys
    for citation in citations:
        assert citation["authors"]
        assert citation["year"] >= 1980
        assert citation["title"]
        assert citation["venue"]
        assert citation["identifier"]
        assert citation["relevance"]

    corridors = list_genre_corridors()
    for item in corridors:
        prov = item["provenance"]
        assert prov["basis"] == "literature_grounded_heuristic"
        assert prov["corpus_scope"]
        assert "en" in prov["language_scope"]
        assert "de" in prov["language_scope"]
        assert prov["period_scope"] == "modern_20c_21c_fiction"
        assert prov["methodology"]
        assert len(prov["citations"]) >= 5
        assert len(prov["caveats"]) >= 4

        mp = item["metric_provenance"]
        assert mp["asl"]["basis"] == "literature_synthesis"
        assert mp["dialogue_pct"]["basis"] == "literature_synthesis"
        assert mp["staccato_pct"]["basis"] == "distributional_corollary"
        assert mp["avg_scene_words"]["basis"] == "structural_heuristic"
        for m_prov in mp.values():
            assert m_prov["derivation"]
            assert m_prov["caveats"]
            assert all(k in CORRIDOR_CITATIONS for k in m_prov["citations"])

    evaluated = evaluate_genre_corridor(
        "literary",
        {"asl": 18.0, "dialogue_pct": 30.0, "staccato_pct": 15.0, "avg_scene_words": 2000.0},
    )
    assert evaluated["provenance"]["basis"] == "literature_grounded_heuristic"
    assert evaluated["metrics"]["asl"]["basis"] == "literature_synthesis"
    assert evaluated["metrics"]["staccato_pct"]["basis"] == "distributional_corollary"
    assert evaluated["metrics"]["avg_scene_words"]["basis"] == "structural_heuristic"


def test_gamma_staccato_tail_monotonic_and_consistent_with_presets() -> None:
    # Shorter mean ASL yields a strictly larger lower-tail P(L <= 6) share.
    t10 = gamma_staccato_tail_pct(10.0, cv=0.70)
    t16 = gamma_staccato_tail_pct(16.0, cv=0.70)
    t24 = gamma_staccato_tail_pct(24.0, cv=0.70)
    assert t10 > t16 > t24 > 0.0

    # Every built-in preset's staccato_pct band brackets its Gamma lower-tail
    # predictions across typical fiction dispersion (CV = 0.65..0.75).
    for corridor in GENRE_CORRIDORS.values():
        asl_lo, asl_hi = corridor.asl
        stac_lo, stac_hi = corridor.staccato_pct
        tail_at_hi_asl = gamma_staccato_tail_pct(asl_hi, cv=0.65)
        tail_at_lo_asl = gamma_staccato_tail_pct(asl_lo, cv=0.70)
        assert stac_lo <= tail_at_hi_asl + 2.0
        assert stac_hi >= tail_at_lo_asl - 4.0

    with pytest.raises(ValueError):
        gamma_staccato_tail_pct(0.0)
    with pytest.raises(ValueError):
        gamma_staccato_tail_pct(12.0, cv=0.0)


@pytest.mark.parametrize(("slug", "language"), (("pride-and-prejudice", "en"), ("effi-briest", "de")))
def test_gamma_staccato_model_tracks_public_domain_novels(slug: str, language: str) -> None:
    from lixity.analyzer import CorpusAnalyzer

    text = (Path(__file__).resolve().parents[1] / "samples" / f"{slug}.md").read_text(encoding="utf-8")
    metrics = CorpusAnalyzer(CorpusConfig(language=language), sample_text=text).analyze_text(text)
    predicted = gamma_staccato_tail_pct(metrics.asl, metrics.sentence_cv)
    # The Gamma lower tail is an analytic approximation of the discrete
    # short-sentence share; complete 19th-century novels stay within five
    # percentage points of it.
    assert metrics.staccato_pct == pytest.approx(predicted, abs=5.0)


def test_derive_and_evaluate_empirical_corridor() -> None:
    observations: list[dict[str, float | None]] = [
        {"asl": 12.0, "dialogue_pct": 30.0, "staccato_pct": 20.0, "avg_scene_words": 1000.0},
        {"asl": 14.0, "dialogue_pct": 36.0, "staccato_pct": 24.0, "avg_scene_words": 1400.0},
        {"asl": 16.0, "dialogue_pct": 42.0, "staccato_pct": 28.0, "avg_scene_words": None},
        {"asl": 18.0, "dialogue_pct": 48.0, "staccato_pct": 32.0, "avg_scene_words": None},
        {"asl": 20.0, "dialogue_pct": 54.0, "staccato_pct": 36.0, "avg_scene_words": None},
    ]
    spec = derive_empirical_corridor(
        observations,
        key="house_thrillers",
        label="House thriller corpus",
        corpus_scope="5 reference manuscripts",
        language_scope=("de",),
        period_scope="2020-2026",
    )
    assert spec["non_prescriptive"] is True
    assert spec["provenance"]["basis"] == "empirical_corpus_quantile"
    assert spec["bounds"]["asl"] == [14.0, 18.0]
    assert spec["metric_stats"]["asl"]["median"] == 16.0
    assert spec["metric_stats"]["asl"]["n"] == 5
    # Only 2 non-null avg_scene_words (< min_samples=3): must stay unavailable, never invented.
    assert spec["bounds"]["avg_scene_words"] is None
    assert spec["metric_stats"]["avg_scene_words"]["status"] == "insufficient_samples"

    evaluated = evaluate_custom_corridor(
        spec,
        {"asl": 15.0, "dialogue_pct": 20.0, "staccato_pct": 40.0, "avg_scene_words": 1200.0},
    )
    assert evaluated["genre"] == "house_thrillers"
    assert evaluated["non_prescriptive"] is True
    assert evaluated["metrics"]["asl"]["position"] == "within"
    assert evaluated["metrics"]["asl"]["basis"] == "empirical_corpus_quantile"
    assert evaluated["metrics"]["dialogue_pct"]["position"] == "below"
    assert evaluated["metrics"]["staccato_pct"]["position"] == "above"
    assert evaluated["metrics"]["avg_scene_words"]["position"] == "unavailable"

    with pytest.raises(ValueError):
        derive_empirical_corridor(observations, lower_quantile=0.8, upper_quantile=0.2)
    with pytest.raises(ValueError):
        derive_empirical_corridor(observations, min_samples=1)


def test_genre_corridor_ui_wiring_units_and_provenance(tmp_path: Path) -> None:
    from lixity.language import get_language_profile
    from lixity.site_export import prepare_site
    from lixity.ui.dashboard import render_analysis
    from lixity.ui.render_contracts import DashboardContent

    cfg = CorpusConfig(language="en", genre_corridor="crime_thriller")
    analysis = analyze_document(MANUSCRIPT, cfg, resolve_thresholds())
    reports = supplementary_reports(MANUSCRIPT, cfg, analysis)
    pacing_before = dict(reports["pacing"])
    assert "genre_corridor" not in pacing_before
    assert reports["genre_corridor"]["genre"] == "crime_thriller"

    html_en = render_analysis(
        analysis,
        get_language_profile("en"),
        title="Corridor Test",
        flag_min_severity=1,
        content=DashboardContent(
            pacing=reports["pacing"],
            genre_corridor=reports["genre_corridor"],
        ),
    )
    assert reports["pacing"] == pacing_before
    assert '<details class="genre-corridor" open>' in html_en
    assert '<th scope="col">Metric</th>' in html_en
    assert '<th scope="col">Genre reference corridor</th>' not in html_en
    assert " words</td>" in html_en
    assert "%</td>" in html_en
    assert "modern_20c_21c_fiction" in html_en

    html_de = render_analysis(
        analysis,
        get_language_profile("de"),
        title="Korridor-Test",
        flag_min_severity=1,
        content=DashboardContent(
            pacing=reports["pacing"],
            genre_corridor=reports["genre_corridor"],
        ),
    )
    assert '<th scope="col">Kennzahl</th>' in html_de
    assert " Wörter</td>" in html_de

    # Verify static site export wires reports["genre_corridor"] end-to-end.
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text(MANUSCRIPT, encoding="utf-8")
    (tmp_path / "lixity.toml").write_text(
        'language = "en"\nmanuscript = "manuscript.md"\ngenre_corridor = "crime_thriller"\n',
        encoding="utf-8",
    )
    bundle = prepare_site(tmp_path, manuscript=manuscript, language="en")
    exported_html = (bundle.files.get("report.html") or bundle.files["index.html"]).decode("utf-8")
    assert '<details class="genre-corridor" open>' in exported_html
    assert '<th scope="col">Metric</th>' in exported_html


def test_opening_connectors_additive_chains_and_arc_quarters(tmp_path: Path, capsys) -> None:
    manuscript = (
        "## One\n\n"
        '"Did you open the gate?" Mara cried.\n\n'
        "---\n\n"
        "Because the lock jammed, she stepped back.\n\n"
        "## Two\n\n"
        + ("Then the lantern swung in the fog. " * 2)
        + ("He stood motionless by the wall. " * 22)
        + "\n\n---\n\n"
        + ("Later, the rain settled across the quay. " * 2)
        + ("She waited beside the empty crate. " * 22)
        + "\n\n---\n\n"
        + ("The next morning, boats crowded the pier. " * 2)
        + ("I felt the rope snap against my glove and saw the fog lifting and believed nothing remained. " * 12)
        + "\n\n## Three\n\n"
        "However, the ferry bell rang!\n"
    )
    en_report = scene_report(manuscript, CorpusConfig(language="en"))
    cues = [item["transition_cue"] for item in en_report["items"]]
    assert cues == [
        "direct",
        "causal_adversative",
        "additive_temporal",
        "additive_temporal",
        "additive_temporal",
        "causal_adversative",
    ]
    tsum = en_report["transition_summary"]
    assert tsum["available"] is True
    assert tsum["causal_adversative"] == 2
    assert tsum["additive_temporal"] == 3
    assert tsum["direct"] == 1
    assert tsum["additive_runs"] == [{"start_id": "2:1", "end_id": "2:3", "scene_count": 3}]
    assert len(en_report["arc_quarters"]) == 4
    kinds = {q["kind"] for q in en_report["arc_questions"]}
    assert {"additive_chain", "filter_heavy_scene"} <= kinds

    de_text = (
        "## Eins\n\nWeil das Tor klemmte, blieb sie stehen.\n\n---\n\n"
        "Dann kehrte Ruhe ein.\n\n---\n\n»Kommst du?«, rief er.\n\n---\n\nDoch niemand antwortete."
    )
    de_report = scene_report(de_text, CorpusConfig(language="de"))
    assert [it["transition_cue"] for it in de_report["items"]] == [
        "causal_adversative",
        "additive_temporal",
        "direct",
        "causal_adversative",
    ]

    gen_report = scene_report(en_text := manuscript, CorpusConfig(language="generic"))
    assert all(it["transition_cue"] == "unavailable" for it in gen_report["items"])
    assert gen_report["transition_summary"]["available"] is False

    ms_path = tmp_path / "arc.md"
    ms_path.write_text(en_text, encoding="utf-8")
    assert cli.main(["scenes", str(ms_path), "--language", "en", "--arc"]) == 0
    arc_out = capsys.readouterr().out
    assert "Q1 · Opening" in arc_out
    assert "Editorial review prompts" in arc_out
    out_file = tmp_path / "arc.txt"
    assert cli.main(["scenes", str(ms_path), "--language", "en", "--arc", "-o", str(out_file)]) == 0
    assert out_file.read_text(encoding="utf-8") == arc_out

