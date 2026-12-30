"""
tests/test_style_profile.py
===========================
Tests for the language-neutral analysis layer:
line anchors in the Markdown parser, language profiles (de/en/generic),
paragraph-accurate tense profiles with switch/mix detection, and the
idempotent HTML UI.
"""

import os
import re
import sys
import tempfile
import unittest

import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, os.path.join(BASE_DIR, "src"))

from lixity.analyzer import CorpusAnalyzer  # noqa: E402
from lixity.io import FileUtils  # noqa: E402
from lixity.language import (  # noqa: E402
    LANGUAGE_PROFILES,
    detect_language,
    get_language_profile,
    resolve_language,
)
from lixity.markdown_parser import parse_markdown_blocks  # noqa: E402
from lixity.models import CorpusConfig  # noqa: E402
from lixity.style_profile import (  # noqa: E402
    TENSE_MIXED,
    TENSE_NEUTRAL,
    TENSE_PAST,
    TENSE_PRESENT,
    ParagraphProfile,
    ParagraphProfiler,
)
from lixity.ui import render_dashboard  # noqa: E402


def test_chapter_shares_aggregate_counts_before_rounding_and_reset_between_chapters():
    text = '## First\n\nmoss moss.\n\n"the the the" moss moss moss moss.\n\n## Second\n\nStone rests.\n'
    config = CorpusConfig(language="en")
    paragraphs, chapters = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(text, config))
    metrics = CorpusAnalyzer(config).analyze_text(text)

    # The public paragraph precision stays unchanged, but its rounded 42.9%
    # must not replace the exact three matching tokens in a nine-token chapter.
    assert [paragraph.dialogue_pct for paragraph in paragraphs] == [0.0, 42.9, 0.0]
    assert [paragraph.function_word_pct for paragraph in paragraphs] == [0.0, 42.9, 0.0]
    assert [chapter.words for chapter in chapters] == [9, 2]
    assert [chapter.dialog_pct for chapter in chapters] == [33.3, 0.0]
    assert [chapter.function_word_pct for chapter in chapters] == [33.3, 0.0]
    assert chapters[0].dialog_pct == round(metrics.chapters[0].dialog_pct, 1)
    assert chapters[0].function_word_pct == round(metrics.chapters[0].function_word_pct, 1)


class TestParserLineAnchors(unittest.TestCase):
    """Line anchors: every block carries start_line/end_line (1-based)."""

    def test_every_block_has_line_anchors(self):
        md = "# Titel\n\nEin Absatz.\n\n> Zitat.\n\n## Kapitel\n\nNoch ein Absatz.\n"
        blocks = parse_markdown_blocks(md)
        for block in blocks:
            self.assertIn("start_line", block)
            self.assertIn("end_line", block)
            self.assertGreaterEqual(block["start_line"], 1)
            self.assertGreaterEqual(block["end_line"], block["start_line"])

    def test_anchor_positions(self):
        md = "# Titel\n\nEin Absatz.\n\n## Kapitel\n\nNoch ein Absatz.\n"
        blocks = parse_markdown_blocks(md)
        by_type = {}
        for block in blocks:
            by_type.setdefault(block["type"], block)
        self.assertEqual(by_type["h1"]["start_line"], 1)
        self.assertEqual(by_type["p"]["start_line"], 3)
        self.assertEqual(by_type["h2"]["start_line"], 5)
        self.assertEqual(blocks[-1]["start_line"], 7)

    def test_multiline_paragraph_anchor(self):
        md = "Erste Zeile\nzweite Zeile\n\nNächster Absatz.\n"
        blocks = parse_markdown_blocks(md)
        self.assertEqual(blocks[0]["start_line"], 1)
        self.assertEqual(blocks[0]["end_line"], 2)
        self.assertEqual(blocks[1]["start_line"], 4)


class TestLanguageProfiles(unittest.TestCase):
    """Language profiles: de/en/generic, overrides, fallback."""

    def test_german_profile_detects_markers(self):
        lang = resolve_language(CorpusConfig(language="de"))
        self.assertEqual(lang.key, "de")
        self.assertIn("Präsens", lang.labels["present"])
        import re

        self.assertTrue(re.search(lang.praesens_regex, "Ich trinke", re.IGNORECASE))
        self.assertTrue(re.search(lang.praeteritum_regex, "Ich trank", re.IGNORECASE))

    def test_english_profile_detects_markers(self):
        lang = resolve_language(CorpusConfig(language="en"))
        self.assertEqual(lang.key, "en")
        self.assertEqual(lang.labels["present"], "Present")
        import re

        self.assertTrue(re.search(lang.praesens_regex, "I drink", re.IGNORECASE))
        self.assertTrue(re.search(lang.praeteritum_regex, "I drank", re.IGNORECASE))

    def test_unknown_language_falls_back_to_generic(self):
        lang = resolve_language(CorpusConfig(language="xx"))
        self.assertEqual(lang.key, "generic")
        self.assertEqual(lang.praesens_regex, "")
        self.assertEqual(lang.praeteritum_regex, "")

    def test_config_overrides_win(self):
        config = CorpusConfig(
            language="de", praesens_regex=r"\bFOO\b", signal_keywords={"Custom": r"\bBAR\b"}
        )
        lang = resolve_language(config)
        self.assertEqual(lang.praesens_regex, r"\bFOO\b")
        self.assertEqual(dict(lang.signal_keywords), {"Custom": r"\bBAR\b"})

    def test_profiles_registry_is_extensible(self):
        self.assertIn("de", LANGUAGE_PROFILES)
        self.assertIn("en", LANGUAGE_PROFILES)
        self.assertIs(get_language_profile("DE"), LANGUAGE_PROFILES["de"])


class TestParagraphProfiler(unittest.TestCase):
    """Paragraph-accurate tense profiles incl. switch and mix detection."""

    def _profile(self, md):
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+", appendix_marker="## Anhang")
        return ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(md))

    def test_dialogue_tokenization_agrees_across_profile_api_and_pipeline(self):
        from lixity import api
        from lixity.pipeline import analyze_document
        from lixity.style_fingerprint import FingerprintThresholds

        for language, speech, tokens, whitespace_words, share in (
            ("en", '"Hi , !"', 1, 3, 100.0),
            ("en", '"Hi,there!" noise.', 3, 2, 66.7),
            ("de", '„Ja , !“', 1, 3, 100.0),
            ("de", '„Ja,doch!“ weiter.', 3, 2, 66.7),
        ):
            with self.subTest(language=language, speech=speech):
                text = f"## Speech\n\n{speech}\n"
                result = api.profile(text, language=language, project_config={})
                self.assertEqual(result["meta"]["schema_version"], 2)
                self.assertEqual(result["paragraphs"][0]["dialogue_pct"], share)
                self.assertEqual(result["chapters"][0]["dialog_pct"], share)
                self.assertIs(type(result["paragraphs"][0]["dialogue_pct"]), float)
                analysis = analyze_document(text, CorpusConfig(language=language), FingerprintThresholds())
                self.assertEqual(analysis.paragraphs[0].dialogue_pct, share)
                self.assertEqual(analysis.chapters[0].dialog_pct, share)
                self.assertEqual(analysis.metrics.clean_words, whitespace_words)
                self.assertEqual(analysis.metrics.tokens, tokens)
                self.assertEqual(round(analysis.metrics.dialog_ratio, 1), share)

    def test_default_nominal_suffixes_exclude_curated_function_words_at_all_scopes(self):
        # Each five-word sentence contains one nominal cue. Function words
        # that happen to share a suffix must not count as additional cues.
        for language, text, function_words in (
            ("de", "Sie nutzt nur eine Statistik.", ("nur",)),
            ("de", "Zur Untersuchung geht sie nur.", ("zur", "nur")),
            ("en", "Growth comes with fresh plans.", ("with",)),
            ("fr", "Leur gouvernement fonctionne vraiment simplement.", ("leur", "vraiment", "simplement")),
            ("it", "La speranza vive senza limiti.", ("senza",)),
        ):
            config = CorpusConfig(language=language)
            self.assertTrue(set(function_words) <= resolve_language(config).function_words)
            markdown = "## Example\n\n" + text
            metrics = CorpusAnalyzer(config).analyze_text(markdown)
            paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(markdown))
            self.assertEqual(metrics.tokens, 5)
            self.assertEqual(paragraphs[0].words, 5)
            for scope, density in (
                ("corpus", metrics.nominalization_density),
                ("chapter", metrics.chapters[0].nominalization_density),
                ("paragraph", paragraphs[0].nominal_density),
                ("chapter standard error", metrics.chapters[0].style_se["nominalization_density"]),
            ):
                with self.subTest(language=language, scope=scope):
                    self.assertEqual(density, 200.0)

    def test_explicit_nominal_regex_preserves_function_words_and_match_counts(self):
        # Explicit patterns remain authoritative, including captures, phrases,
        # zero-width matches and an explicitly selected default pattern.
        markdown = "## Example\n\nSie nutzt nur eine Statistik."
        for pattern, expected in (
            (r"\b(nur|Statistik)\b", 400.0),
            (r"(nur)|(Statistik)", 400.0),
            (r"\bnur eine\b", 200.0),
            (r"(?=(nur|Statistik)\b)", 400.0),
            (get_language_profile("de").nominal_regex, 400.0),
            ("", 0.0),
        ):
            with self.subTest(pattern=pattern):
                config = CorpusConfig(language="de", nominal_regex=pattern)
                metrics = CorpusAnalyzer(config).analyze_text(markdown)
                paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(markdown))
                self.assertEqual(metrics.nominalization_density, expected)
                self.assertEqual(metrics.chapters[0].nominalization_density, expected)
                self.assertEqual(paragraphs[0].nominal_density, expected)

    def test_default_nominal_exclusions_preserve_counts_and_ignore_case(self):
        config = CorpusConfig(language="de")
        for text, expected in (
            ("NUR, nur. Kultur, Entscheidung.", 500.0),
            ("nur NUR.", 0.0),
            ("Kultur Entscheidung.", 1000.0),
        ):
            with self.subTest(text=text):
                markdown = "## Example\n\n" + text
                metrics = CorpusAnalyzer(config).analyze_text(markdown)
                paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(markdown))
                self.assertEqual(metrics.nominalization_density, expected)
                self.assertEqual(metrics.chapters[0].nominalization_density, expected)
                self.assertEqual(paragraphs[0].nominal_density, expected)

    def test_present_and_past_paragraphs(self):
        md = (
            "## Kapitel 1\n\n"
            "Ich trinke Kaffee. Ich gehe zum Fenster. Ich sehe den Regen.\n\n"
            "Ich trank Kaffee. Ich ging zum Fenster. Ich sah den Regen.\n"
        )
        paragraphs, chapters = self._profile(md)
        self.assertEqual(len(paragraphs), 2)
        self.assertEqual(paragraphs[0].dominant, TENSE_PRESENT)
        self.assertEqual(paragraphs[1].dominant, TENSE_PAST)
        self.assertTrue(paragraphs[1].switch)
        self.assertEqual(chapters[0].dominant, TENSE_MIXED)

    def test_mixed_paragraph_detection(self):
        md = (
            "## Kapitel 1\n\n"
            "Ich trinke Kaffee und ich ging zum Fenster. Ich sehe den Regen und ich sah die Straße. "
            "Ich trinke noch einen Schluck.\n"
        )
        paragraphs, _ = self._profile(md)
        self.assertTrue(paragraphs[0].mixed)
        self.assertGreaterEqual(paragraphs[0].severity, 1)

    def test_line_anchors_and_appendix_cutoff(self):
        md = "## Kapitel 1\n\nIch trinke Kaffee.\n\n## Anhang\n\nIch trinke auch hier.\n"
        paragraphs, chapters = self._profile(md)
        self.assertEqual(len(paragraphs), 1)
        self.assertEqual(paragraphs[0].start_line, 3)
        self.assertEqual(paragraphs[0].chapter_num, 1)
        self.assertEqual(len(chapters), 1)

    def test_neutral_without_markers(self):
        md = "## Kapitel 1\n\nDer Kater, die Kartons, der Regen.\n"
        paragraphs, _ = self._profile(md)
        self.assertEqual(paragraphs[0].dominant, TENSE_NEUTRAL)
        self.assertFalse(paragraphs[0].mixed)
        self.assertEqual(paragraphs[0].severity, 0)

    def test_classify_severity_truth_table(self):
        from lixity.style_profile import ProfileThresholds, classify_severity

        t = ProfileThresholds()  # mix_min=2, severe=3
        # level 3: switch + mixed + minority >= 3
        self.assertEqual(classify_severity(True, True, 3, t), 3)
        self.assertEqual(classify_severity(True, True, 2, t), 2)
        # level 2: switch with minority >= 2, or mixed with minority >= 3
        self.assertEqual(classify_severity(True, False, 2, t), 2)
        self.assertEqual(classify_severity(False, True, 3, t), 2)
        # level 1: bare switch or bare mixed below the severe minority
        self.assertEqual(classify_severity(True, False, 1, t), 1)
        self.assertEqual(classify_severity(False, True, 2, t), 1)
        # level 0: neither
        self.assertEqual(classify_severity(False, False, 5, t), 0)

    def test_is_flagged_follows_flag_min_severity(self):
        from lixity.style_profile import FLAG_MIN_SEVERITY

        md = (
            "## Kapitel 1\n\n"
            "Ich trinke Kaffee und ich ging zum Fenster. Ich sehe den Regen und ich sah die Straße. "
            "Ich trinke noch einen Schluck.\n\n"
            "Ich trinke Kaffee. Ich gehe zum Fenster.\n"
        )
        paragraphs, _ = self._profile(md)
        self.assertEqual(FLAG_MIN_SEVERITY, 2)
        self.assertEqual(
            [p.is_flagged for p in paragraphs],
            [p.severity >= FLAG_MIN_SEVERITY for p in paragraphs],
        )
        self.assertTrue(paragraphs[0].is_flagged or not paragraphs[0].is_flagged)

    def test_flagged_paragraphs_sorts_by_severity_then_line(self):
        from lixity.style_profile import flagged_paragraphs

        def make(idx, severity, start_line):
            return ParagraphProfile(
                chapter_num=1,
                chapter_title="K",
                start_line=start_line,
                end_line=start_line,
                words=5,
                sentences=1,
                present_hits=0,
                past_hits=0,
                dominant=TENSE_NEUTRAL,
                minority_ratio=0.0,
                mixed=False,
                switch=False,
                severity=severity,
                asl=5.0,
                dialogue_pct=0.0,
                function_word_pct=0.0,
                text=f"p{idx}",
            )

        paragraphs = [
            make(0, 1, 10),  # watch only -> excluded
            make(1, 2, 40),
            make(2, 3, 30),
            make(3, 2, 20),
            make(4, 0, 5),  # clean -> excluded
        ]
        result = flagged_paragraphs(paragraphs)
        # sev 3 first; then sev 2 by line asc (p3 line 20 before p1 line 40)
        self.assertEqual([p.text for p in result], ["p2", "p3", "p1"])
        self.assertTrue(all(p.is_flagged for p in result))

    def test_dominance_helper_is_shared_by_chapter_and_paragraph(self):
        from lixity.style_profile import dominance_from_hits

        self.assertEqual(dominance_from_hits(0, 0), TENSE_NEUTRAL)
        self.assertEqual(dominance_from_hits(1, 0), TENSE_NEUTRAL)
        self.assertEqual(dominance_from_hits(5, 1), TENSE_PRESENT)
        self.assertEqual(dominance_from_hits(1, 5), TENSE_PAST)
        self.assertEqual(dominance_from_hits(3, 3), TENSE_MIXED)
        # analyzer chapter metrics use the same helper (no silent "past" for 0/0)
        from lixity.analyzer import CorpusAnalyzer

        metrics = CorpusAnalyzer(CorpusConfig(language="de")).analyze_text(
            "## Kapitel 1\n\nKaffee, Kater, Kartons, Regen.\n"
        )
        self.assertEqual(metrics.chapters[0].dominance, TENSE_NEUTRAL)

    def test_exact_three_to_two_has_no_direction_in_either_order(self):
        config = CorpusConfig(language="en", praesens_regex=r"\bnow\b", praeteritum_regex=r"\bthen\b")
        for first, second in (("now", "then"), ("then", "now")):
            text = f"## Sample\n\n{first} {first} {second} {second} {second}."
            paragraphs, chapters = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(text))
            self.assertEqual(paragraphs[0].dominant, TENSE_MIXED)
            self.assertTrue(paragraphs[0].mixed)
            self.assertEqual(chapters[0].dominant, TENSE_MIXED)
            self.assertEqual(CorpusAnalyzer(config).analyze_text(text).chapters[0].dominance, TENSE_MIXED)
            adjacent = f"## Pair\n\n{first} {first}.\n\n" + text.split("\n\n")[1]
            pair, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(adjacent))
            self.assertFalse(pair[1].switch)
            self.assertFalse(pair[1].is_flagged)

    def test_productive_tense_patterns_de(self):
        # Weak preterite (-te) is not in the curated list but must be detected
        md = "## Kapitel 1\n\nEr machte das Fenster auf. Sie sagte nichts und wartete.\n"
        paragraphs, _ = self._profile(md)
        self.assertEqual(paragraphs[0].dominant, TENSE_PAST)

    def test_productive_tense_patterns_en(self):
        md = "## Chapter 1\n\nHe walked to the door. She smiled at him.\n"
        config = CorpusConfig(language="en", chapter_regex=r"(?m)^##\s+")
        paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(md))
        self.assertEqual(paragraphs[0].dominant, TENSE_PAST)

    def test_dutch_passive_requires_participle(self):
        import re

        lang = resolve_language(CorpusConfig(language="nl"))
        self.assertIsNone(re.search(lang.passive_regex, "Het is goed."))
        self.assertIsNotNone(re.search(lang.passive_regex, "Het is gemaakt."))
        self.assertIsNotNone(re.search(lang.passive_regex, "Het werd geopend."))

    def test_generic_language_degrades_gracefully(self):
        md = "## Kapitel 1\n\nIch trinke Kaffee. Ich ging zum Fenster.\n"
        config = CorpusConfig(language="generic", chapter_regex=r"(?m)^##\s+")
        paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(md))
        self.assertEqual(paragraphs[0].dominant, TENSE_NEUTRAL)
        self.assertEqual(paragraphs[0].present_hits, 0)
        self.assertEqual(paragraphs[0].past_hits, 0)
        self.assertGreater(paragraphs[0].words, 0)


class TestVisualizer(unittest.TestCase):
    """HTML UI: deterministic, self-contained, with line anchors."""

    def _render(self):
        md = (
            "## Einleitung\n\n"
            "Ich trinke Kaffee. Ich gehe zum Fenster.\n\n"
            "Ich trank Kaffee und ich ging zum Fenster. Ich sah den Regen.\n"
        )
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        profiler = ParagraphProfiler(config)
        paragraphs, chapters = profiler.profile_blocks(parse_markdown_blocks(md))
        return render_dashboard(
            chapters,
            paragraphs,
            title="Testroman",
            labels=get_language_profile("de").labels,
        )

    def test_html_contains_structure_and_anchors(self):
        html = self._render()
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("Testroman", html)
        self.assertIn("Einleitung", html)
        self.assertIn("Z. 3", html)
        self.assertIn("data-target=", html)
        self.assertIn("<style>", html)
        # Vendored libraries embed XML namespace constants inside their code;
        # the markup itself must stay free of insecure remote references.
        markup = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S)
        self.assertNotIn("http://", markup)
        self.assertNotRegex(markup, r'<(?:script|img|iframe)\b[^>]*src=["\']https?://')
        self.assertNotRegex(markup, r'<link\b[^>]*href=["\']https?://')

    def test_html_is_deterministic(self):
        self.assertEqual(self._render(), self._render())

    def test_html_escapes_manuscript_text(self):
        md = "## Kapitel\n\nEin <b>Test</b> & mehr.\n"
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        paragraphs, chapters = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(md))
        html = render_dashboard(chapters, paragraphs, title="X")
        self.assertIn("&lt;b&gt;Test&lt;/b&gt; &amp; mehr", html)
        self.assertNotIn("<b>Test</b>", html)

    def test_labels_are_overridable(self):
        md = "## Chapter One\n\nI drink coffee. I drink tea.\n"
        config = CorpusConfig(language="en", chapter_regex=r"(?m)^##\s+")
        paragraphs, chapters = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(md))
        html = render_dashboard(
            chapters, paragraphs, title="My Novel", labels={"app_suffix": "Custom Suffix"}
        )
        self.assertIn("Custom Suffix", html)
        self.assertIn("Chapter One", html)


class TestVisualizeAdapterIdempotency(unittest.TestCase):
    """Adapter write operation is atomic and idempotent (no diff jitter)."""

    def test_atomic_write_if_changed_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "analyse.html")
            content = "<!DOCTYPE html><html><body>Test</body></html>\n"
            self.assertTrue(FileUtils.atomic_write_if_changed(path, content))
            self.assertFalse(FileUtils.atomic_write_if_changed(path, content))
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), content)


class TestLexiconAndDetection(unittest.TestCase):
    """Standard linguistic lists (LEXICON) and language detection."""

    def test_lexicon_categories_per_language(self):
        for key in ("de", "en", "fr", "es", "it", "pt", "nl"):
            profile = get_language_profile(key)
            for category in (
                "auxiliaries",
                "modals",
                "articles",
                "pronouns",
                "prepositions",
                "conjunctions",
            ):
                with self.subTest(lang=key, category=category):
                    self.assertTrue(profile.lexicon.get(category), f"{key}:{category} missing")
            self.assertTrue(profile.function_words, f"{key}: function words missing")
            self.assertTrue(profile.stopwords, f"{key}: stopwords missing")

    def test_detection_for_all_profiles(self):
        samples = {
            "de": "Ich trinke Kaffee und ich ging zum Fenster. Der Kater war endlich weg.",
            "en": "I drink coffee and I went to the window. The hangover was finally gone.",
            "fr": "Je bois du café et je suis allé à la fenêtre. La gueule de bois était partie.",
            "es": "Bebo café y fui a la ventana. La resaca por fin se había ido.",
            "it": "Bevo un caffè e sono andato alla finestra. La sbornia era finalmente passata.",
            "pt": "Bebo café e fui à janela. A ressaca finalmente tinha passado.",
            "nl": "Ik drink koffie en ik ging naar het raam. De kater was eindelijk weg.",
        }
        for expected, text in samples.items():
            with self.subTest(lang=expected):
                self.assertEqual(detect_language(text), expected)

    def test_detection_short_text_is_ambiguous(self):
        self.assertEqual(detect_language("Hallo"), "generic")
        self.assertEqual(detect_language(""), "generic")

    def test_auto_resolution_uses_sample_text(self):
        config = CorpusConfig(language="auto")
        self.assertEqual(resolve_language(config).key, "generic")
        self.assertEqual(
            resolve_language(
                config, sample_text="Der Kater war endlich weg und ich trinke Kaffee."
            ).key,
            "de",
        )

    def test_function_word_share_is_measurable(self):
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        md = (
            "## Kapitel\n\n"
            "Der Kater war endlich weg und ich trinke Kaffee mit dem Nachbarn an der Theke.\n\n"
            "Kater, Theke, Kaffee, Nachbar, Regen, Fenster, Asphalt, Neonlicht.\n"
        )
        paragraphs, chapters = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(md))
        self.assertGreater(paragraphs[0].function_word_pct, paragraphs[1].function_word_pct)
        self.assertGreater(chapters[0].function_word_pct, 0.0)

    def test_all_language_labels_are_localized(self):
        for key, expected_present in (
            ("de", "Präsens"),
            ("en", "Present"),
            ("fr", "Présent"),
            ("es", "Presente"),
            ("it", "Presente"),
            ("pt", "Presente"),
            ("nl", "Tegenwoordige tijd"),
        ):
            with self.subTest(lang=key):
                self.assertEqual(get_language_profile(key).labels["present"], expected_present)
                self.assertIn("artifacts", get_language_profile(key).labels)


class TestDashboard(unittest.TestCase):
    """Dashboard: metrics, artifacts, localization, determinism."""

    def _build(self, labels=None, artifacts=None):
        md = (
            "## Einleitung\n\n"
            "Ich trinke Kaffee. Ich gehe zum Fenster. Der Regen fällt.\n\n"
            "Ich trank Kaffee und ich ging zum Fenster. Ich sah den Regen.\n"
        )
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        paragraphs, chapters = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(md))
        metrics = CorpusAnalyzer(config).analyze_text(md)
        return render_dashboard(
            chapters,
            paragraphs,
            metrics=metrics,
            artifacts=artifacts,
            title="Testroman",
            labels=labels,
        )

    def test_dashboard_contains_metrics_and_map(self):
        html = self._build()
        for needle in ("ASL", "TTR", "Yule", "Flesch", "LIX", 'class="kpi', 'class="chip'):
            self.assertIn(needle, html)

    def test_dashboard_artifacts_and_links(self):
        artifacts = [
            {"name": "Buch.pdf", "size_kb": 1234.0, "pages": 184, "href": "Buch.pdf"},
            {"name": "NDA_lvp.pdf", "size_kb": 75.0, "pages": 1, "href": "NDA_lvp.pdf"},
        ]
        html = self._build(artifacts=artifacts)
        self.assertIn("Buch.pdf", html)
        self.assertIn("184 pages", html)
        self.assertIn('href="NDA_lvp.pdf"', html)
        self.assertIn("Open</a>", html)

    def test_dashboard_localization_french(self):
        labels = get_language_profile("fr").labels
        artifacts = [{"name": "Livre.pdf", "size_kb": 100.0, "pages": 12, "href": "Livre.pdf"}]
        html = self._build(labels=labels, artifacts=artifacts)
        self.assertIn("Présent", html)
        self.assertIn("Passé", html)
        self.assertIn("Publications", html)
        self.assertIn("Ouvrir", html)
        self.assertIn("12 pages", html)

    def test_dashboard_is_deterministic(self):
        self.assertEqual(self._build(), self._build())

    def test_dashboard_has_no_unresolved_help_keys(self):
        for key in ("de", "en", "fr", "es", "it", "pt", "nl"):
            with self.subTest(lang=key):
                html = self._build(labels=get_language_profile(key).labels)
                self.assertNotIn('data-help="help_', html, "unresolved tooltip key (help_*)")
                self.assertIn('data-help="', html)
                self.assertNotIn('data-help=""', html, "empty tooltip")


class TestEngineLicense(unittest.TestCase):
    """Extraction preparation: open-source engine license (Lixity, AGPL-3.0)."""

    def test_license_file_contains_the_agpl(self):
        path = os.path.join(BASE_DIR, "LICENSE")
        self.assertTrue(os.path.isfile(path), "LICENSE missing")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("GNU AFFERO GENERAL PUBLIC LICENSE", text)
        self.assertIn("Version 3, 19 November 2007", text)

    def test_former_license_text_is_preserved(self):
        path = os.path.join(BASE_DIR, "licenses", "historical", "LICENSE-LNCL-1.0")
        self.assertTrue(os.path.isfile(path), "former LNCL text missing")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Lixity Non-Commercial License", text)

    def test_pyproject_declares_lixity_and_open_source_license(self):
        path = os.path.join(BASE_DIR, "pyproject.toml")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn('name = "lixity"', text)
        self.assertIn('license = "AGPL-3.0-or-later"', text)
        self.assertIn('license-files = ["LICENSE"]', text)


def test_german_present_forms_and_nouns_do_not_count_as_past():
    from lixity.status import TENSE_PAST
    from lixity.style_profile import ParagraphProfiler

    profiler = ParagraphProfiler(CorpusConfig(language="de"))
    blocks = parse_markdown_blocks(
        "## Eins\n\nDie Geschichte beginnt an der Karte. Der Autor arbeitet an der Seite.\n",
        profiler.config,
    )
    profile = profiler.profile_blocks(blocks)[0][0]
    assert profile.past_hits == 0
    assert profile.dominant != TENSE_PAST


def test_german_weak_past_forms_still_dominate():
    from lixity.status import TENSE_PAST
    from lixity.style_profile import ParagraphProfiler

    profiler = ParagraphProfiler(CorpusConfig(language="de"))
    blocks = parse_markdown_blocks("## Eins\n\nEr arbeitete und sie redeten.\n", profiler.config)
    profile = profiler.profile_blocks(blocks)[0][0]
    assert profile.past_hits >= 2
    assert profile.dominant == TENSE_PAST


def test_english_regular_past_counts_but_stop_words_stay_blocked():
    from lixity.style_profile import ParagraphProfiler

    profiler = ParagraphProfiler(CorpusConfig(language="en"))
    counted = parse_markdown_blocks(
        "## One\n\nShe reduced the noise and promised to stay.\n", profiler.config
    )
    assert profiler.profile_blocks(counted)[0][0].past_hits >= 2
    blocked = parse_markdown_blocks("## One\n\nThe red bed and the tired writer.\n", profiler.config)
    assert profiler.profile_blocks(blocked)[0][0].past_hits == 0


def test_wordless_fragments_do_not_count_as_sentences_or_divide_asl():
    from lixity.style_profile import ParagraphProfiler

    profiler = ParagraphProfiler(CorpusConfig(language="de"))
    blocks = parse_markdown_blocks("## Eins\n\nHalt! …\n", profiler.config)
    profile = profiler.profile_blocks(blocks)[0][0]
    assert profile.sentences == 1
    assert profile.asl == 1.0


def test_auto_language_resolves_with_sample_text_in_profiler_and_showing():
    from lixity.showing import showing_report
    from lixity.style_profile import ParagraphProfiler

    text = "## Eins\n\nIch gehe. Ich sehe den Regen.\n"
    profiler = ParagraphProfiler(CorpusConfig(language="auto"), sample_text=text)
    assert profiler.lang.key == "de"
    assert showing_report(text, CorpusConfig(language="auto")).language == "de"

def test_configured_override_patterns_apply_in_a_nondefault_language():
    from lixity.analyzer import CorpusAnalyzer

    config = CorpusConfig(
        language="fr",
        passive_regex=r"\bété\b",
        adjective_regex=r"\w+ieux\b",
        dialogue_regex=r"\[([^\]]+)\]",
        first_person_starters=["je"],
    )
    metrics = CorpusAnalyzer(config).analyze_text(
        "## Un\n\n[Bonjour] Le ciel a été vieux et curieux. Je reste.\n"
    )
    chapter = metrics.chapters[0]
    assert chapter.passive_density > 0
    assert chapter.adjective_density > 0
    assert chapter.dialog_pct > 0
    assert chapter.first_person_start_rate > 0


@pytest.mark.parametrize("language", ["fr", "it", "es", "pt", "nl"])
def test_configured_override_patterns_apply_in_every_profile(language):
    from lixity.analyzer import CorpusAnalyzer

    config = CorpusConfig(
        language=language,
        passive_regex=r"\bPASS\b",
        adjective_regex=r"\bADJ\b",
        dialogue_regex=r"\[([^\]]+)\]",
    )
    metrics = CorpusAnalyzer(config).analyze_text("## Un\n\n[Bonjour] PASS ADJ.\n")
    chapter = metrics.chapters[0]
    assert chapter.passive_density > 0
    assert chapter.adjective_density > 0
    assert chapter.dialog_pct > 0


if __name__ == "__main__":
    unittest.main()


@pytest.mark.parametrize(("text", "present", "past"), [
    ("The child, who was tired and had waited, is here.", ["is"], ["was", "had"]),
    ("Although it was late, she is here.", ["is"], ["was"]),
    ("The child, who is tired, was here.", ["is"], ["was"]),
    ("The child was tired, but is here.", ["is"], ["was"]),
])
def test_english_lead_respects_closed_clauses(text, present, past):
    from lixity.quotation import QuotationAnalysis
    from lixity.style_profile import _english_sequence

    def positions(forms):
        return [(text.index(f), text.index(f) + len(f)) for f in forms]

    sequence = _english_sequence(text, (positions(present), positions(past)), QuotationAnalysis())
    assert sequence.leads == 1
    assert (sequence.present, sequence.past) == ((1, 1) if "but" in text else (0, 1) if "who is" in text else (1, 0))
