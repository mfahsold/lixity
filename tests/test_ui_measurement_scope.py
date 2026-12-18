"""Global overview counts use the same prose scope as corpus measurements."""

import re

import pytest

from lixity.api import dashboard


@pytest.mark.parametrize("text", [
    "# Titel\n\nVor dem Kapitel.\n\n## Kapitel\n\nSie geht heim.",
    "## Kapitel\n\n> Vor dem Absatz.\n\nSie geht heim.",
])
def test_global_words_and_sentence_tiles_share_the_corpus_scope(text):
    document = dashboard(text, language="de", project_config={})
    measurements = document.split('id="analysis-measurements"', 1)[1]
    values = re.findall(r'class="kpi\b[^>]*><b>([^<]*)</b>', measurements)
    assert values[:4] == ["6", "1", "1", "2"]
    assert 'data-help="' in measurements


@pytest.mark.parametrize("text", [
    "## Chapter\n\nThe.\n\n" + "river " * 99 + ".",
    "## Chapter\n\n> The.\n\n" + "river " * 99 + ".",
    "# Title\n\nThe.\n\n## Chapter\n\n" + "river " * 99 + ".",
])
def test_function_word_tile_uses_global_token_counts_including_quotes_and_preamble(text):
    document = dashboard(text, language="en", project_config={})
    tile = re.search(r'<div[^>]*data-jump="#matrix"[^>]*><b>([^<]*)</b><span><span class="help"[^>]*>function words</span>', document)
    assert tile is not None
    assert tile.group(1) == "1.0%"


def test_older_metric_payload_without_global_function_share_displays_unknown():
    from lixity.analyzer import CorpusAnalyzer
    from lixity.models import CorpusMetrics
    from lixity.ui import render_dashboard

    raw = CorpusAnalyzer().analyze_text("## Chapter\n\nThe river flows.").model_dump()
    raw.pop("function_word_pct", None)
    old_metrics = CorpusMetrics.model_validate(raw)
    assert old_metrics.function_word_pct is None
    document = render_dashboard([], [], metrics=old_metrics)
    tile = re.search(
        r'<div class="kpi"><b>([^<]*)</b><span><span class="help"[^>]*>function words</span>',
        document,
    )
    assert tile is not None
    assert tile.group(1) == "–"


def test_reader_trends_use_counts_before_rounding_and_reset_adjacent_words_at_chapters():
    from lixity.models import CorpusConfig
    from lixity.pipeline import analyze_document
    from lixity.style_fingerprint import FingerprintThresholds

    config = CorpusConfig(language="de", short_sentence_max=3, medium_sentence_max=6,
                          frequent_word_exclusions={"de": ["regen"]})
    text = ("## Eins\n\nIch sehe Regen.\n\nRegen trifft das Fenster.\n\n"
            "„Ich sehe das Fenster und den roten Wagen.“\n\n## Zwei\n\nDer Wagen steht.")
    full = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    lazy = analyze_document(text, config, FingerprintThresholds(), _defer_reader_evidence=True)
    assert lazy.reader_trends == full.reader_trends
    rows = full.reader_trends
    assert [row["adjacent"] for row in rows] == [0, 0, 1, 0]
    assert [row["starts"] for row in rows] == [1, 0, 1, 0]
    assert [row["short"] for row in rows] == [1, 0, 0, 1]
    assert [row["long"] for row in rows] == [0, 0, 1, 0]
    assert sum(row["dialogue"] for row in rows) == 8
    assert sum(row["words"] for row in rows) == 18
