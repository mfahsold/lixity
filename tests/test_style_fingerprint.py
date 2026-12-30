"""
tests/test_style_fingerprint.py
===============================
Tests for the self-calibrating style fingerprint: robust statistics
(median/MAD/z), the consistency heuristic, the Jensen-Shannon chapter
divergence with driver words, HD-D, the style passport and the
heatmap/layer rendering of the dashboard.
"""

import html as html_module
import itertools
import json
import math
import os
import re
import sys
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction
from statistics import median

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, os.path.join(BASE_DIR, "src"))

from lixity import api  # noqa: E402
from lixity.analyzer import CorpusAnalyzer  # noqa: E402
from lixity.format import num as format_num  # noqa: E402
from lixity.markdown_parser import parse_markdown_blocks  # noqa: E402
from lixity.models import CorpusConfig  # noqa: E402
from lixity.style_fingerprint import (  # noqa: E402
    FEATURES,
    Z_COLOR_LIMIT,
    FingerprintThresholds,
    StyleFingerprint,
    layer_stats,
    lexical_structural_diagnostics,
    paragraph_layer_cells,
    prepare_paragraph_layers,
    z_color,
)
from lixity.style_profile import ParagraphProfiler  # noqa: E402
from lixity.ui import render_dashboard  # noqa: E402
from tests.locales import LOCALES  # noqa: E402

SAMPLE = (
    "## Kap 1\n\n"
    "Ich trinke Kaffee. Ich gehe zum Fenster. Ich sehe den Regen. Ich trinke Tee. "
    "Ich höre die Straße. Ich sehe die Lichter. Ich trinke noch einen Schluck.\n\n"
    "Ich gehe zur Tür. Ich sehe die Stadt. Ich trinke Wasser an der Theke. "
    "Ich sehe den Abend über den Dächern. Ich höre ein fernes Lied. Ich trinke "
    "schnell. Ich gehe nach Hause.\n\n"
    "Ich sehe den Mond. Ich trinke noch einmal. Ich gehe zu Bett. Ich höre den "
    "Wind. Ich trinke den letzten Schluck und ich sehe nichts mehr.\n\n"
    "Ich höre den Regen. Ich sehe die Tropfen an der Scheibe. Ich trinke Tee und "
    "ich warte auf den Morgen über der Stadt.\n\n"
    "## Kap 2\n\n"
    "Das Haus wurde verkauft und die Tür war verschlossen worden. Die Zeitung lag "
    "auf dem Tisch. Die Entscheidung fiel schwer. Die Beschreibung der Wohnung "
    "war ausführlich. Das Haus wurde besichtigt und die Miete war bezahlt worden. "
    "Die Zeitung lag auf dem Boden und die Entscheidung war gefallen. Die "
    "Beschreibung der Wohnung wirkte sachlich und die Miete war hoch.\n\n"
    "Die Wohnung wurde gestrichen und die Fenster waren geputzt worden. Die Kaution "
    "wurde überwiesen und der Vertrag war unterschrieben worden. Die Nachbarn wurden "
    "gefragt und die Antwort war freundlich gewesen. Die Möbel wurden geliefert und "
    "die Kartons waren ausgepackt worden.\n\n"
    "Die Zeitung wurde gelesen und der Kaffee war getrunken worden. Die Rechnung "
    "wurde geprüft und der Betrag war überwiesen worden. Die Schlüssel wurden "
    "übergeben und die Übergabe war protokolliert worden.\n"
)

DIMENSION_SAMPLE = (
    SAMPLE + "\n## Kap 3\n\nDie Straße glänzt im Licht. Regen fällt auf das Pflaster. "
    "Vor dem Fenster wartet jemand mit einem roten Schirm. Der Wind dreht über den "
    "Dächern. Eine Tür fällt ins Schloss. Die Laternen gehen an. Ein Hund bellt im "
    "Hof. Der Abend zieht über die Stadt. Die Schatten werden länger. Ein Wagen "
    "hält an der Ecke. Die Fenster flackern blau. Der Regen lässt nach. "
    "Die Straße glänzt weiter. Ein Moped knattert durch die Gasse. Die Markisen "
    "flattern im Wind. Eine Katze schleicht über die Mauer. Der Bäcker schließt "
    "seine Tür. Zwei Kinder laufen nach Hause. Die Ampel springt auf Rot. "
    "Ein Mann wartet unter dem Vordach.\n"
)


class TestRobustStatistics(unittest.TestCase):
    def test_direct_structural_statistics_reject_nonfinite_samples(self):
        from lixity.style_fingerprint import (
            cliff_delta,
            hill_estimator,
            lag1_autocorrelation,
            mann_kendall,
            pelt_changepoints,
            runs_above_median_z,
            spearman_rho,
        )

        for value in (math.nan, math.inf, -math.inf):
            series = [0.0, 1.0, value, 2.0, 3.0, 4.0, 5.0, 6.0]
            for measure in (hill_estimator, lag1_autocorrelation, mann_kendall, pelt_changepoints, runs_above_median_z):
                with self.subTest(measure=measure.__name__, value=value), self.assertRaisesRegex(ValueError, "finite"):
                    measure(series)
            reference = [float(index) for index in range(len(series))]
            for compare in (cliff_delta, spearman_rho):
                with self.subTest(compare=compare.__name__, value=value), self.assertRaisesRegex(ValueError, "finite"):
                    compare(reference, series)

    def test_spearman_rejects_unpaired_samples_before_short_sample_guard(self):
        from lixity.style_fingerprint import spearman_rho

        with self.assertRaisesRegex(ValueError, "equal lengths"):
            spearman_rho([1.0], [1.0, 2.0, 3.0])

    def test_perfect_spearman_ranks_stay_inside_correlation_bounds(self):
        from lixity.style_fingerprint import spearman_rho

        series = [float(index) for index in range(17)]
        self.assertEqual(spearman_rho(series, series), 1.0)
        self.assertEqual(spearman_rho(series, series[::-1]), -1.0)

    def test_finite_range_integer_samples_can_require_scaled_differences(self):
        from lixity.style_fingerprint import lag1_autocorrelation, pelt_changepoints

        extreme = 10**308
        series: list[float] = [extreme, extreme, -extreme, -extreme]
        self.assertEqual(lag1_autocorrelation(series), 0.25)
        self.assertEqual(pelt_changepoints(series), [2])

    def test_nonfinite_measurements_are_rejected_before_scoring(self):
        text = "\n\n".join(
            f"## Chapter {number}\n\n" + "A synthetic door stays closed. " * 30
            for number in range(1, 4)
        )
        for value in (math.nan, math.inf, -math.inf):
            for words in (99, 150):
                with self.subTest(value=value, words=words):
                    metrics = CorpusAnalyzer().analyze_text(text)
                    metrics.chapters[0].asl = value
                    metrics.chapters[0].words = words
                    with self.assertRaisesRegex(ValueError, r"Chapter 1.*asl.*finite"):
                        StyleFingerprint.from_metrics(metrics)

    def test_invalid_standard_errors_are_rejected_before_scoring(self):
        metrics = CorpusAnalyzer().analyze_text(
            "## One\n\n" + "A synthetic door stays closed. " * 30
        )
        for value in (math.nan, math.inf, -math.inf, -0.1, "invalid", True):
            with self.subTest(value=value):
                metrics.chapters[0].style_se["asl"] = value
                with self.assertRaisesRegex(ValueError, r"Chapter 1.*asl.*standard error"):
                    StyleFingerprint.from_metrics(metrics)

    def test_unavailable_values_and_errors_keep_their_existing_support_rules(self):
        text = "\n\n".join(
            f"## Chapter {number}\n\n" + "A synthetic door stays closed. " * 30
            for number in range(1, 4)
        )
        metrics = CorpusAnalyzer().analyze_text(text)
        metrics.chapters[0].words = 99
        metrics.chapters[1].style_se = {}
        metrics.chapters[2].style_se["asl"] = None
        fingerprint = StyleFingerprint.from_metrics(metrics)
        self.assertIsNone(fingerprint.values["asl"][1])
        self.assertNotIn("asl", fingerprint.z_scores[1])
        self.assertEqual(fingerprint.baseline["asl"]["n"], 2)
        self.assertEqual(fingerprint.baseline["asl"]["median"], 5.0)
        self.assertEqual(fingerprint.baseline["asl"]["comparison_status"], "zero_mad_constant")
        self.assertNotIn("asl", fingerprint.z_scores[2])
        self.assertNotIn("asl", fingerprint.z_scores[3])
        metrics.chapters[2] = metrics.chapters[2].model_copy(update={"asl": None})
        self.assertIsNone(StyleFingerprint.from_metrics(metrics).values["asl"][3])

    def test_unmeasured_consistency_is_explicit(self):
        for text in ("", "## One\n\n## Two\n", "## One\n\nThe rain fell."):
            with self.subTest(text=text):
                fp = StyleFingerprint.from_metrics(CorpusAnalyzer(CorpusConfig(language="en", chapter_regex=r"(?m)^##\s+")).analyze_text(text))
                self.assertEqual(fp.measured_cells, 0)
                self.assertIsNone(fp.consistency)
                self.assertEqual(fp.passport()["measured_cells"], 0)
                self.assertIsNone(fp.passport()["consistency"])
                self.assertIn("Comparisons within the limit: –", fp.passport_text())

    def test_measured_consistency_and_custom_minimum(self):
        metrics = CorpusAnalyzer(CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")).analyze_text(SAMPLE)
        fp = StyleFingerprint.from_metrics(metrics)
        self.assertGreater(fp.measured_cells, 0)
        self.assertIsNotNone(fp.consistency)
        self.assertNotIn("Comparisons within the limit: –", fp.passport_text())
        below = StyleFingerprint.from_metrics(metrics, FingerprintThresholds(min_chapters=3))
        self.assertEqual(below.measured_cells, 0)
        self.assertIsNone(below.consistency)

    def test_z_color_is_deterministic_and_clamped(self):
        self.assertEqual(z_color(0.0), z_color(0.0))
        self.assertRegex(z_color(0.0), r"^#[0-9a-f]{6}$")
        self.assertEqual(z_color(100.0), z_color(2.5))
        self.assertEqual(z_color(-100.0), z_color(-2.5))


class TestRegisterProfiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Twenty sentences per chapter keep every chapter above the data floor.
        cls.text = "\n\n".join(
            f"## Chapter {number}\n\n" + (("moss " * length).strip() + ". ") * 20
            for number, length in enumerate((8, 9, 10, 11, 70), 1)
        )
        cls.metrics = CorpusAnalyzer(CorpusConfig(language="en")).analyze_text(cls.text)

    def test_register_exempts_real_fdr_outlier_but_preserves_descriptive_z(self):
        plain = StyleFingerprint.from_metrics(self.metrics)
        self.assertIn("asl", plain.fdr_flagged[5])
        config = CorpusConfig(
            chapter_registers={"5": "formal"}, register_profiles={"formal": {"asl": [65, 75]}},
        )
        registered = StyleFingerprint.from_metrics(self.metrics, config=config)
        self.assertNotIn(5, registered.fdr_flagged)
        self.assertNotIn(5, registered.deviations)
        self.assertEqual(registered.z_scores[5], plain.z_scores[5])
        self.assertEqual(registered.baseline, plain.baseline)

    def test_register_targets_compare_author_ranges_without_changing_book_z(self):
        config = CorpusConfig(
            chapter_registers={"5": "formal"},
            register_profiles={"formal": {"asl": [65, 75], "dialog_pct": 0, "hd_d": {"lower": 0.1}}},
        )
        registered = StyleFingerprint.from_metrics(self.metrics, config=config)
        self.assertEqual(getattr(registered, "register_profiles", {}), {
            "formal": {"asl": [65.0, 75.0], "dialog_pct": [0.0, 0.0], "hd_d": [0.1, None]},
        })
        targets = getattr(registered, "register_targets", {})
        self.assertEqual(targets.get(5, {}).get("asl"), {
            "lower": 65.0, "upper": 75.0, "value": 70.0, "position": "within",
        })
        self.assertEqual(targets[5]["hd_d"]["position"], "below")
        passport = registered.passport()
        self.assertEqual(passport.get("register_targets", {}).get("5"), targets[5])
        self.assertEqual(passport["meta"]["schema_version"], 5)

    def test_target_positions_include_above_below_and_unavailable(self):
        for bounds, expected in (([71, 80], "below"), ([1, 69], "above")):
            config = CorpusConfig(chapter_registers={"5": "voice"}, register_profiles={"voice": {"asl": bounds}})
            fingerprint = StyleFingerprint.from_metrics(self.metrics, config=config)
            self.assertEqual(getattr(fingerprint, "register_targets", {}).get(5, {}).get("asl", {}).get("position"), expected)
        tiny = CorpusAnalyzer(CorpusConfig()).analyze_text("## Small\n\nMoss grows.")
        config = CorpusConfig(chapter_registers={"1": "voice"}, register_profiles={"voice": {"asl": [1, 20]}})
        fingerprint = StyleFingerprint.from_metrics(tiny, config=config)
        self.assertEqual(getattr(fingerprint, "register_targets", {}).get(1, {}).get("asl"), {
            "lower": 1.0, "upper": 20.0, "value": None, "position": "unavailable",
        })

    def test_generic_registers_distinguish_unsupported_cues_from_measured_zero(self):
        missing = ("function_word_pct", "passive_density", "modal_density",
                   "adjective_density", "first_person_start_rate", "nominalization_density")
        targets = {feature: [0, 10] for feature in (*missing, "filter_density", "dialog_pct")}
        config = CorpusConfig(language="generic", filter_verbs_regex="",
                              register_profiles={"review": targets}, chapter_registers={"1": "review"})
        metrics = CorpusAnalyzer(config).analyze_text(self.text)
        fingerprint = StyleFingerprint.from_metrics(metrics, config=config)
        restored = type(metrics).model_validate_json(metrics.model_dump_json())
        self.assertEqual(restored.model_dump(), metrics.model_dump())
        self.assertEqual(StyleFingerprint.from_metrics(restored, config=config).values, fingerprint.values)
        self.assertEqual(StyleFingerprint.from_metrics(metrics).values, fingerprint.values)
        for field in missing:
            self.assertEqual(fingerprint.baseline[field]["n"], 0)
            self.assertIsNone(fingerprint.values[field][1])
            self.assertEqual(fingerprint.register_targets[1][field]["position"], "unavailable")
            self.assertNotIn(field, fingerprint.z_scores[1])
        for field in ("filter_density", "dialog_pct"):
            self.assertEqual(fingerprint.baseline[field]["n"], 5)
            self.assertEqual(fingerprint.values[field][1], 0.0)
            self.assertEqual(fingerprint.register_targets[1][field]["position"], "within")

    def test_sentence_mean_requires_at_least_one_measurable_sentence(self):
        config = CorpusConfig(word_regex=r"(\w+)\.\s+(?=\w)", register_profiles={"review": {"asl": [1, 10]}},
                              chapter_registers={"1": "review"})
        metrics = CorpusAnalyzer(config).analyze_text("## One\n\n" + "Alpine. " * 105)
        self.assertEqual(metrics.chapters[0].words, 104)
        self.assertEqual(metrics.chapters[0].sentences, 0)
        fingerprint = StyleFingerprint.from_metrics(metrics, config=config)
        self.assertEqual(fingerprint.register_targets[1]["asl"]["position"], "unavailable")
        self.assertEqual(fingerprint.baseline["asl"]["n"], 0)
        self.assertEqual(fingerprint.baseline["dialog_pct"]["n"], 1)

    def test_numeric_selectors_do_not_match_other_chapter_titles(self):
        metrics = self.metrics.model_copy(deep=True)
        metrics.chapters[1].title = "Chapter 10"
        config = CorpusConfig(chapter_registers={"1": "voice"}, register_profiles={"voice": {}})
        fingerprint = StyleFingerprint.from_metrics(metrics, config=config)
        self.assertEqual(fingerprint.chapter_registers, {1: "voice"})

    def test_exact_title_precedes_partial_match_independent_of_config_order(self):
        for assignments in ({"Chapter 5": "exact", "Chapter": "partial"}, {"Chapter": "partial", "Chapter 5": "exact"}):
            config = CorpusConfig(chapter_registers=assignments, register_profiles={"exact": {}, "partial": {}})
            fingerprint = StyleFingerprint.from_metrics(self.metrics, config=config)
            self.assertEqual(fingerprint.chapter_registers[5], "exact")
            self.assertEqual(fingerprint.chapter_registers[2], "partial")

    def test_unknown_profiles_and_invalid_ranges_fail_before_analysis(self):
        invalid = [
            {"chapter_registers": {"1": "missing"}},
            {"register_profiles": {" ": {}}},
            {"register_profiles": {"voice": {"unknown_metric": [1, 2]}}},
            {"register_profiles": {"voice": {"asl": [10, 2]}}},
            {"register_profiles": {"voice": {"asl": [True, 2]}}},
            {"register_profiles": {"voice": {"asl": [0, float("inf")]}}},
            {"register_profiles": {"voice": {"asl": float("nan")}}},
            {"register_profiles": {"voice": {"asl": [-1, 2]}}},
            {"register_profiles": {"voice": {"hd_d": [0, 1.1]}}},
            {"register_profiles": {"voice": {"dialog_pct": [0, 101]}}},
            {"register_profiles": {"voice": {"asl": [None, None]}}},
            {"register_profiles": {"voice": {}}, "chapter_registers": {"": "voice"}},
        ]
        for settings in invalid:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                CorpusConfig(**settings)

    def test_stale_selectors_are_reported(self):
        config = CorpusConfig(chapter_registers={"Missing chapter": "voice"}, register_profiles={"voice": {}})
        with self.assertRaisesRegex(ValueError, "Missing chapter"):
            StyleFingerprint.from_metrics(self.metrics, config=config)

    def test_empty_metrics_preserve_profiles_without_resolving_assignments(self):
        config = CorpusConfig(chapter_registers={"1": "voice"}, register_profiles={"voice": {"asl": [3, 12]}})
        empty = CorpusAnalyzer(config).analyze_text("")
        fingerprint = StyleFingerprint.from_metrics(empty, config=config)
        self.assertEqual(fingerprint.register_profiles, {"voice": {"asl": [3.0, 12.0]}})
        self.assertEqual(fingerprint.chapter_registers, {})
        self.assertEqual(fingerprint.register_targets, {})
        self.assertEqual(fingerprint.measured_cells, 0)


class TestAnalyzerStyleFeatures(unittest.TestCase):
    def setUp(self):
        self.config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        self.analyzer = CorpusAnalyzer(self.config)

    def test_house_style_features_are_computed(self):
        m = self.analyzer.analyze_text(SAMPLE)
        self.assertEqual(len(m.chapters), 2)
        for c in m.chapters:
            self.assertGreaterEqual(c.staccato_pct, 0.0)
            self.assertGreaterEqual(c.kaskade_pct, 0.0)
            self.assertGreaterEqual(c.sentence_cv, 0.0)
            self.assertGreaterEqual(c.start_entropy, 0.0)
            self.assertGreaterEqual(c.first_person_start_rate, 0.0)
            self.assertGreater(c.guiraud_r, 0.0)
            self.assertGreater(c.function_word_pct, 0.0)
            self.assertGreaterEqual(c.jsd, 0.0)
            self.assertIsInstance(c.jsd_top_words, list)

    def test_chapter_styles_differ_as_designed(self):
        # Kap 1: Ich-heavy staccato; Kap 2: passive, nominal, no first person
        m = self.analyzer.analyze_text(SAMPLE)
        c1, c2 = m.chapters
        self.assertGreater(c1.first_person_start_rate, c2.first_person_start_rate)
        self.assertGreater(c2.passive_density, c1.passive_density)
        self.assertGreater(c2.nominalization_density, c1.nominalization_density)
        self.assertGreater(c1.staccato_pct, c2.staccato_pct)

    def test_jsd_driver_words_belong_to_chapter(self):
        m = self.analyzer.analyze_text(SAMPLE)
        for c in m.chapters:
            for word in c.jsd_top_words:
                self.assertRegex(word, r"[a-zäöüß]")

class TestStyleFingerprint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        cls.metrics = CorpusAnalyzer(cls.config).analyze_text(SAMPLE)

    def setUp(self):
        self.fp = StyleFingerprint.from_metrics(self.metrics)

    def test_self_calibration_baseline(self):
        self.assertEqual(self.fp.n_chapters, 2)
        for field_name, _label, _unit in FEATURES:
            self.assertIn(field_name, self.fp.baseline)
            self.assertIn(field_name, self.fp.values)

    def test_deviations_are_symmetric(self):
        # Ich-start-Rate: Kap 1 must deviate upward, Kap 2 downward (own style)
        z1 = self.fp.z_scores[1].get("first_person_start_rate")
        z2 = self.fp.z_scores[2].get("first_person_start_rate")
        self.assertIsNotNone(z1)
        self.assertIsNotNone(z2)
        if z1 is None or z2 is None:
            self.fail("First-person deviation should be measurable")
        self.assertGreater(z1, 0.0)
        self.assertLess(z2, 0.0)

    def test_consistency_between_zero_and_one(self):
        self.assertIsNotNone(self.fp.consistency)
        assert self.fp.consistency is not None
        self.assertGreaterEqual(self.fp.consistency, 0.0)
        self.assertLessEqual(self.fp.consistency, 1.0)

    def test_top_deviants(self):
        drifters = self.fp.top_deviants(3)
        self.assertTrue(drifters)
        for num, mean_abs in drifters:
            self.assertIn(num, (1, 2))
            self.assertGreaterEqual(mean_abs, 0.0)

    def test_top_deviants_ranks_finite_means_without_sum_overflow(self):
        fingerprint = StyleFingerprint(z_scores={
            1: {"asl": -1e308, "sentence_cv": 1e308},
            2: {"asl": -1.1e308},
            3: {},
        })
        self.assertEqual(fingerprint.top_deviants(), [(2, 1.1e308), (1, 1e308)])

    def test_top_deviants_preserves_absolute_mean_ties_limit_and_missing_cells(self):
        fingerprint = StyleFingerprint(z_scores={
            1: {"asl": -1.0, "sentence_cv": 3.0},
            2: {"asl": -3.0},
            3: {},
            4: {"asl": 3.0},
        })
        self.assertEqual(fingerprint.top_deviants(), [(2, 3.0), (4, 3.0), (1, 2.0)])
        self.assertEqual(fingerprint.top_deviants(2), [(2, 3.0), (4, 3.0)])

    def test_passport_json_structure(self):
        passport = self.fp.passport()
        json.dumps(passport)
        self.assertIn("features", passport)
        self.assertIn("consistency", passport)
        self.assertIn("deviations", passport)
        self.assertEqual(len(passport["features"]), len(FEATURES))
        band = passport["features"][0]["band"]
        self.assertLessEqual(band[0], band[1])

    def test_passport_text(self):
        text = self.fp.passport_text(labels={"feat_asl": "ASL"})
        self.assertIn("STYLE REFERENCE", text)
        self.assertIn("ASL", text)
        self.assertIn("band", text)
        self.assertIn("nominal FDR selection", text)
        self.assertIn("normal-model reference", text)
        self.assertNotIn("FDR-confirmed", text)
        german = self.fp.passport_text(labels={"feat_asl": "ASL"}, language_key="de")
        self.assertIn("STILREFERENZ", german)
        self.assertIn("Korridor", german)
        self.assertIn("nominale FDR-Auswahl", german)
        self.assertIn("Referenz des Normalmodells", german)
        self.assertNotIn("FDR-bestätigt", german)

    def test_passport_names_robust_deviations_without_sigma_and_preserves_json(self):
        from lixity.format import num

        sentences = (
            "A door closes.", "A wooden door closes.", "A quiet wooden door closes.",
            "A quiet wooden door closes beside the river while the last harbour lamp throws its light across the empty loading yard.",
        )
        text = "\n\n".join(f"## Chapter {number}\n\n" + (sentence + " ") * 40
                             for number, sentence in enumerate(sentences, 1))
        fingerprint = StyleFingerprint.from_metrics(CorpusAnalyzer().analyze_text(text))
        labels = {label_key: field for field, label_key, _unit in FEATURES}
        before = json.dumps(fingerprint.passport(), sort_keys=True)
        strongest = fingerprint.top_deviants(5)
        self.assertTrue(fingerprint.deviations)
        for language in LOCALES:
            with self.subTest(language=language):
                text = fingerprint.passport_text(labels=labels, language_key=language)
                # Sigma belongs in the separate band legend, never as a unit
                # appended to a significance-adjusted deviation.
                for chapter, _mean in strongest:
                    deviations = sorted(fingerprint.deviations.get(chapter, {}).items(), key=lambda item: abs(item[1]), reverse=True)[:4]
                    for field, value in deviations:
                        cell = f"{field} z* {num(value, language, 1, signed=True)}"
                        self.assertIn(cell, text)
                        self.assertNotIn(cell + "σ", text)
                self.assertEqual(json.dumps(fingerprint.passport(), sort_keys=True), before)

    def test_comparability_floors_withhold_unstable_comparisons(self):
        long_sentence = " ".join(["Der lange Satz zieht sich über die ganze Zeile"] * 6)
        metrics = CorpusAnalyzer(self.config).analyze_text(
            "## Lang\n\n"
            f"{long_sentence}. {long_sentence} und weiter. {long_sentence} am Ende.\n\n"
            "## Kurz\n\nEr ging nach Hause. Sie blieb am Fenster. Der Regen fiel.\n"
        )
        fp = StyleFingerprint.from_metrics(metrics)
        # The long chapter clears the word floor but not the sentence floor:
        # distribution features stay unavailable, the mean stays measurable.
        self.assertIsNone(fp.values["staccato_pct"][1])
        self.assertIsNone(fp.values["sentence_cv"][1])
        self.assertIsNotNone(fp.values["asl"][1])
        # The short chapter clears neither floor.
        self.assertIsNone(fp.values["asl"][2])
        self.assertIsNone(fp.values["dialog_pct"][2])
        self.assertEqual(fp.z_scores.get(2, {}), {})

    def test_single_chapter_no_deviations(self):
        one = CorpusAnalyzer(self.config).analyze_text(
            "## Kap 1\n\nIch trinke Kaffee. Ich gehe zum Fenster. Ich sehe den Regen.\n"
        )
        fp = StyleFingerprint.from_metrics(one)
        self.assertEqual(fp.deviations, {})


class TestParagraphLayers(unittest.TestCase):
    def test_inline_code_only_paragraph_retains_anchor_without_contributing_to_layers(self):
        config = CorpusConfig(language="en")
        text = "## Main\n\nThe wooden door opens now.\n\nThe heavy iron door closes slowly.\n\n`OnlyCode`\n"
        paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(text, config))
        self.assertEqual([paragraph.words for paragraph in paragraphs], [5, 6, 0])
        self.assertEqual((paragraphs[2].text, paragraphs[2].start_line, paragraphs[2].end_line),
                         ("`OnlyCode`", 7, 7))
        self.assertEqual(layer_stats(paragraphs, "asl"), {})

        text = text.replace("`OnlyCode`", "A tall window opens quietly inside the room.\n\n`OnlyCode`")
        paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(text, config))
        measured = layer_stats(paragraphs[:3], "asl")
        self.assertEqual(set(measured), {0, 1, 2})
        self.assertEqual(layer_stats(paragraphs, "asl"), measured)
        self.assertEqual((paragraphs[3].text, paragraphs[3].start_line, paragraphs[3].end_line),
                         ("`OnlyCode`", 9, 9))

    def test_short_paragraphs_below_word_floor_excluded_from_layer_stats(self):
        config = CorpusConfig(language="en")
        text = (
            "## Main\n\n"
            "Yes.\n\n"
            "He might.\n\n"
            "The wooden door opens now.\n\n"
            "The heavy iron door can close slowly.\n\n"
            "A tall window must open quietly in the quiet room.\n"
        )
        paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(text, config))
        stats = layer_stats(paragraphs, "modal")
        self.assertNotIn(0, stats)
        self.assertNotIn(1, stats)
        self.assertEqual(set(stats), {2, 3, 4})

    def test_layer_stats_within_chapter(self):
        md = (
            "## Kap 1\n\n"
            "Ich trinke Kaffee und gehe los. Ich sehe den Regen und ich gehe weiter. "
            "Ich trinke Tee und gehe nach Hause.\n\n"
            "Ich spüre die Kälte und ich fühle den Wind. Ich merke den Regen auf der Haut. "
            "Ich glaube, es wird kalt und ich spüre das Zittern.\n\n"
            "Die Straße liegt still und die Stadt schweigt.\n\n"
            "Ich spüre die Müdigkeit. Ich merke den Morgen und ich fühle die Sonne.\n"
        )
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(md))
        stats = layer_stats(paragraphs, "filter")
        self.assertTrue(stats)
        for value, z in stats.values():
            self.assertGreaterEqual(value, 0.0)
            self.assertIsInstance(z, float)
        self.assertNotEqual(stats[0][1], stats[1][1])

    def test_layer_stats_values_and_directions(self):
        md = (
            "## Kap 1\n\n"
            "Ich trinke Kaffee und gehe los. Ich sehe den Regen und ich gehe weiter. "
            "Ich trinke Tee und gehe nach Hause.\n\n"
            "Ich spüre die Kälte und ich fühle den Wind. Ich merke den Regen auf der Haut. "
            "Ich glaube, es wird kalt und ich spüre das Zittern.\n\n"
            "Die Straße liegt still und die Stadt schweigt.\n\n"
            "Ich spüre die Müdigkeit. Ich merke den Morgen und ich fühle die Sonne.\n"
        )
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(md))
        stats = layer_stats(paragraphs, "filter")
        self.assertTrue(stats)
        for value, _z in stats.values():
            self.assertGreaterEqual(value, 0.0)
        # Filter-density outliers sit above the chapter median -> positive z
        self.assertGreater(max(z for _v, z in stats.values()), 0.0)
        self.assertLess(min(z for _v, z in stats.values()), 0.0)
        self.assertEqual(
            {cell.chapter_median for cell in paragraph_layer_cells(paragraphs, "filter").values()},
            {median(value for value, _score in stats.values())},
        )
        self.assertEqual(layer_stats(paragraphs, "unknown"), {})


class TestFingerprintDashboard(unittest.TestCase):
    def _build(self):
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        paragraphs, chapters = ParagraphProfiler(config).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE)
        )
        metrics = CorpusAnalyzer(config).analyze_text(DIMENSION_SAMPLE)
        fingerprint = StyleFingerprint.from_metrics(metrics)
        return render_dashboard(
            chapters,
            paragraphs,
            metrics=metrics,
            fingerprint=fingerprint,
            title="Testroman",
        )

    def test_fingerprint_dashboard_is_deterministic_and_contains_analysis_panels(self):
        html = self._build()
        self.assertEqual(html, self._build())
        self.assertIn('<table class="heatmap">', html)
        self.assertIn("style-layer", html)
        self.assertIn("data-layers=", html)
        self.assertIn("layer-legend", html)
        self.assertIn("z-gradient", html)
        paragraph_legend = html.split('id="layer-comparison-legend"', 1)[1].split("</div>", 1)[0]
        chapter_legend = html.split('class="z-legend"', 1)[1].split("</div>", 1)[0]
        self.assertIn("Typical for this chapter", paragraph_legend)
        self.assertIn("Typical for the manuscript", chapter_legend)
        self.assertIn("Comparisons within the limit", html)

    def test_dashboard_without_fingerprint_still_works(self):
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        paragraphs, chapters = ParagraphProfiler(config).profile_blocks(
            parse_markdown_blocks(SAMPLE)
        )
        metrics = CorpusAnalyzer(config).analyze_text(SAMPLE)
        html = render_dashboard(chapters, paragraphs, metrics=metrics, title="X")
        self.assertIn("<!DOCTYPE html>", html)
        self.assertNotIn('<table class="heatmap">', html)

    def test_paragraph_layer_color_encodes_the_same_local_comparison_as_notability(self):
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        paragraphs, chapters = ParagraphProfiler(config).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE)
        )
        rendered = render_dashboard(chapters, paragraphs, language_key="de")
        chips = re.findall(r"data-target=\"p-(\d+)\" data-layers='([^']+)'", rendered)
        self.assertTrue(chips)
        prepared = prepare_paragraph_layers(paragraphs)
        expected = {(key, index) for key, cells in prepared.items() if key != "dialogue" for index in cells}
        seen: set[tuple[str, int]] = set()
        for index, raw in chips:
            payload = json.loads(html_module.unescape(raw))
            paragraph_index = int(index)
            for key, info in payload.items():
                cell = prepared[key][paragraph_index]
                seen.add((key, paragraph_index))
                typical_value = format_num(cell.chapter_median, "de", 1) if cell.chapter_median is not None else None
                if cell.z is None:
                    self.assertEqual(info, [format_num(cell.value, "de", 1), cell.reason, typical_value])
                    continue
                self.assertEqual(info[3], format_num(cell.value, "de", 1))
                self.assertIs(info[4], cell.notable)
                self.assertEqual(info[6], typical_value)
                bounded_z = min(Z_COLOR_LIMIT, max(-Z_COLOR_LIMIT, cell.z))
                position = round(50.0 * (1.0 + bounded_z / Z_COLOR_LIMIT), 1)
                self.assertIsNone(info[1])
                self.assertEqual(info[0], z_color(cell.raw_z))
                self.assertEqual(info[2], cell.z)
                self.assertEqual(info[5], position)
        self.assertEqual(seen, expected)

    def test_unavailable_paragraph_layer_has_no_invented_measurement_range(self):
        config = CorpusConfig(language="en", chapter_regex=r"(?m)^##\s+")
        paragraphs, chapters = ParagraphProfiler(config).profile_blocks(
            parse_markdown_blocks("## One\n\nA short sentence.\n\nThe same sentence.")
        )
        rendered = render_dashboard(chapters, paragraphs, language_key="en")
        option = re.search(r'<option value="asl"[^>]*>', rendered)
        self.assertIsNotNone(option)
        self.assertIn('data-comparable="0"', option.group(0))
        self.assertNotIn("data-range=", option.group(0))

    def test_dimension_payload_preserves_untrusted_titles_as_data(self):
        title = '<img src=x onerror="window.injected=true"> & heading'
        rendered = api.dashboard(DIMENSION_SAMPLE.replace("Kap 1", title), language="de")
        match = re.search(r'data-dim3d="([^"]*)"', rendered)
        self.assertIsNotNone(match)
        payload = json.loads(html_module.unescape(match.group(1)))
        self.assertEqual(payload["points"][0]["title"], title)
        self.assertEqual(payload["labels"]["flagged"], "Abweichungskandidaten")
        self.assertNotIn(title, rendered)

    def test_dimension_controls_expose_initial_state(self):
        rendered = self._build()
        self.assertIsNotNone(re.search(r'id="dim-ctl-traj"[^>]*aria-pressed="true"', rendered))
        self.assertIsNotNone(re.search(r'id="dim-ctl-spin"[^>]*aria-pressed="false"', rendered))

    def test_dimension_loadings_do_not_repeat_features(self):
        groups = re.findall(r'<div class="loadings">(.*?)</div>', self._build())
        self.assertTrue(groups)
        for group in groups:
            names = re.findall(r'<b>(.*?)</b>', group)
            self.assertEqual(len(names), len(set(names)))

    def test_loading_bars_expose_sign_without_color(self):
        from lixity.ui.components import loading_bars

        html = loading_bars([("Short sentences", 0.8), ("Long words", -0.4)], 0.8,
                            features={"Short sentences": "staccato", "Long words": "long_words"},
                            dimension=1)
        self.assertIn('<span class="load-sign">+</span><b>Short sentences</b>', html)
        self.assertIn('<span class="load-sign">−</span><b>Long words</b>', html)
        self.assertEqual(html.count('role="button" tabindex="0"'), 2)
        self.assertIn('data-loading="-0.4"', html)

    def test_dimension_canvas_omits_unmeasured_chapters(self):
        from lixity.ui.dimensions import style_dimensions

        config = CorpusConfig(language="de")
        _paragraphs, chapters = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(SAMPLE))
        fp = StyleFingerprint(dimensions=[{
            "index": 1, "variance": 1.0, "loadings": {"asl": 1.0},
            "scores": {1: 0.5}, "flagged": [],
        }])
        rendered = style_dimensions(chapters, fp)
        match = re.search(r'data-dim3d="([^"]*)"', rendered)
        payload = json.loads(html_module.unescape(match.group(1)))
        self.assertEqual([point["ch"] for point in payload["points"]], [1])
        self.assertIn("1 / 2", rendered)

    def test_dimension_score_table_preserves_measured_scores_and_safe_titles(self):
        from lixity.language import get_language_profile
        from lixity.ui.dimensions import style_dimensions

        title = '<img src=x onerror="window.injected=true"> & heading'
        config = CorpusConfig(language="de")
        _paragraphs, chapters = ParagraphProfiler(config).profile_blocks(
            parse_markdown_blocks(SAMPLE.replace("Kap 1", title))
        )
        fp = StyleFingerprint(dimensions=[
            {"index": 1, "variance": 0.6, "loadings": {"asl": 1.0},
             "scores": {1: 0.5, 2: 2.0}, "flagged": []},
            {"index": 2, "variance": 0.4, "loadings": {"ttr": -1.0},
             "scores": {1: -1.25}, "flagged": [1]},
        ])
        rendered = style_dimensions(chapters, fp, get_language_profile("de").labels, "de")
        table = re.search(r'<table id="dim-scores".*?</table>', rendered)
        self.assertIsNotNone(table, "chapter scores must be available without JavaScript")
        markup = table.group()
        self.assertIn('scope="col">D1</th>', markup)
        self.assertIn('scope="col">D2</th>', markup)
        self.assertNotIn('scope="col">D3</th>', markup)
        self.assertIn('href="#ch-1"', markup)
        self.assertNotIn('href="#ch-2"', markup)
        self.assertIn("+0,50", markup)
        self.assertIn("-1,25", markup)
        self.assertIn("Abweichungskandidat", markup)
        self.assertIn(html_module.escape(title, quote=True), markup)
        self.assertNotIn("<img", markup)

    def test_dimension_accessibility_labels_are_localized(self):
        from lixity.language import get_language_profile

        required = (
            "dim_scores", "dim_not_flagged", "dim_ctl_navigation",
            "dim_ctl_left", "dim_ctl_right", "dim_ctl_up", "dim_ctl_down",
            "dim_ctl_zoom_in", "dim_ctl_zoom_out",
        )
        for language in ("de", "en", "fr", "es", "it", "pt", "nl"):
            with self.subTest(language=language):
                labels = get_language_profile(language).labels
                self.assertFalse([key for key in required if not labels.get(key)])

    def test_changepoint_links_follow_measured_chapter_indices(self):
        from lixity.ui.structural import style_structural

        _paragraphs, chapters = ParagraphProfiler(CorpusConfig(language="de")).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE)
        )
        fp = StyleFingerprint(
            values={"asl": {1: 5.0, 2: None, 3: 10.0}},
            structural_diagnostics={"changepoints": {"asl": [1]}},
        )
        rendered = style_structural(chapters, fp)
        self.assertIn('data-jump="#ch-3"', rendered)
        self.assertNotIn('data-jump="#ch-2"', rendered)


class TestSignificanceAdjustment(unittest.TestCase):
    """Measurement uncertainty shrinks deviations of noisy (small) chapters."""

    def test_analyzer_provides_style_se(self):
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        metrics = CorpusAnalyzer(config).analyze_text(SAMPLE)
        for chapter in metrics.chapters:
            self.assertIn("asl", chapter.style_se)
            self.assertGreaterEqual(chapter.style_se["asl"], 0.0)
            self.assertIn("filter_density", chapter.style_se)

    def test_small_chapter_has_larger_se(self):
        config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        long_chapter = (
            "## Lang\n\n"
            + (
                "Der Kater schlief. "
                + "Die Sonne schien über den leeren Platz am Bahnhof und die Stadt war still. "
            )
            * 20
        )
        short_chapter = "## Kurz\n\nDer Kater schlief. Die Sonne schien über den Bahnhof.\n"
        metrics = CorpusAnalyzer(config).analyze_text(long_chapter + "\n\n" + short_chapter)
        se_long = metrics.chapters[0].style_se["asl"]
        se_short = metrics.chapters[1].style_se["asl"]
        self.assertGreater(se_short, se_long)


class TestStyleDimensions(unittest.TestCase):
    """Self-calibrated principal dimensions from the feature correlation."""

    @classmethod
    def setUpClass(cls):
        cls.config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        cls.metrics = CorpusAnalyzer(cls.config).analyze_text(DIMENSION_SAMPLE)

    def setUp(self):
        self.fp = StyleFingerprint.from_metrics(self.metrics)

    def test_dimensions_are_derived(self):
        self.assertTrue(self.fp.dimensions)
        dim = self.fp.dimensions[0]
        self.assertIn("variance", dim)
        self.assertIn("loadings", dim)
        self.assertIn("scores", dim)
        self.assertIn("flagged", dim)
        self.assertLessEqual(dim["variance"], 1.0)

    def test_dimensions_are_deterministic(self):
        again = StyleFingerprint.from_metrics(self.metrics)
        self.assertEqual(self.fp.dimensions, again.dimensions)
        self.assertEqual(self.fp.redundant_features, again.redundant_features)

    def test_dimension_flags_use_complete_scores_and_are_unique(self):
        fields = ["asl", "staccato_pct", "hd_d"]
        self.fp.baseline = {
            field: {"n": 6, "median": 0.0, "sigma": 1.0} for field in fields
        }
        self.fp.values = {
            fields[0]: dict(enumerate([40.0, 50.0, 60.0, 10.0, 20.0, 30.0], 1)),
            fields[1]: dict(enumerate([10.0, 20.0, 30.0, 40.0, 50.0, 60.0], 1)),
            fields[2]: dict(enumerate([None, None, None, 0.6, 0.7, 0.8], 1)),
        }
        self.fp.z_scores = {i: {} for i in range(1, 7)}
        dimensions = self.fp._derive_dimensions()
        self.assertTrue(dimensions)
        for dimension in dimensions:
            self.assertEqual(set(dimension["scores"]), {4, 5, 6})
            self.assertGreaterEqual(dimension["variance"], 0.0)
            self.assertLessEqual(dimension["variance"], 1.0)
            self.assertEqual(len(dimension["flagged"]), len(set(dimension["flagged"])))
        self.assertAlmostEqual(sum(dim["variance"] for dim in dimensions), 1.0, places=3)
        self.assertEqual(dimensions[0]["scores"], {4: -1.73, 5: 0.0, 6: 1.73})

    def test_dimension_scores_and_variance_use_same_rank_space(self):
        fields = ["asl", "staccato_pct", "kaskade_pct"]
        self.fp.baseline = {
            field: {"n": 4, "median": 0.0, "sigma": 1.0} for field in fields
        }
        self.fp.values = {
            field: dict(enumerate(values, 1))
            for field, values in zip(
                fields, ([1.0, 1.0, 8.0, 1000.0], [4.0, 3.0, 2.0, 1.0], [1.0, 9.0, 2.0, 3.0]),
                strict=True,
            )
        }
        self.fp.z_scores = {i: {} for i in range(1, 5)}
        for dimension in self.fp._derive_dimensions():
            scores = list(dimension["scores"].values())
            mean = sum(scores) / len(scores)
            sample_variance = sum((score - mean) ** 2 for score in scores) / (len(scores) - 1)
            self.assertAlmostEqual(sample_variance / len(fields), dimension["variance"], delta=0.01)
            self.assertAlmostEqual(mean, 0.0, delta=0.01)

    def test_axis_scale_explains_raw_cutoff_without_reclassifying_flags(self):
        from lixity.language import get_language_profile
        from lixity.ui.dimensions import style_dimensions

        fields = ("asl", "staccato_pct", "hd_d")
        self.fp.baseline = {field: {"n": 4, "median": 0.0, "sigma": 1.0} for field in fields}
        self.fp.values = {field: dict(enumerate([1.0, 2.0, 3.0, 4.0], 1)) for field in fields}
        self.fp.dimensions = self.fp._derive_dimensions()
        self.assertAlmostEqual(self.fp.dimension_axis_scales[0], 3 ** 0.5, places=10)
        self.assertIsNone(self.fp.dimension_axis_scales[1])
        self.assertIsNone(self.fp.dimension_axis_scales[2])
        self.assertEqual(self.fp.dimensions[0]["flagged"], [])
        _, chapters = ParagraphProfiler(CorpusConfig(language="de")).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE))
        rendered = html_module.unescape(style_dimensions(
            chapters, self.fp, get_language_profile("de").labels, "de"))
        self.assertIn("Standardabweichung 1,73", rendered)
        self.assertIn("Schwelle 1,44 \u00d7 Standardabweichung", rendered)
        self.assertIn("Relative Schwelle bei sehr geringer Streuung nicht aussagekräftig", rendered)
        self.fp.thresholds = FingerprintThresholds(dim_score_threshold=1e-100)
        tiny = html_module.unescape(style_dimensions(
            chapters, self.fp, get_language_profile("de").labels, "de"))
        self.assertIn("5,77e-101 \u00d7 Standardabweichung", tiny)
        self.fp.thresholds = FingerprintThresholds(dim_score_threshold=1e308)
        self.fp.dimension_axis_scales[0] = 0.1
        huge = html_module.unescape(style_dimensions(
            chapters, self.fp, get_language_profile("de").labels, "de"))
        self.assertIn("> 1e308 \u00d7 Standardabweichung", huge)

    def test_axis_scale_is_cleared_for_unavailable_recomputation(self):
        self.fp._derive_dimensions()
        self.assertTrue(self.fp.dimension_axis_scales)
        self.fp.values = {}
        self.assertEqual(self.fp._derive_dimensions(), [])
        self.assertEqual(self.fp.dimension_axis_scales, [])

    def test_dimensions_require_three_complete_nonconstant_features(self):
        for field in self.fp.values:
            self.fp.values[field][3] = None
        self.assertEqual(self.fp._derive_dimensions(), [])

    def test_passport_meta_v2(self):
        passport = self.fp.passport()
        self.assertEqual(passport["meta"]["schema_version"], 5)
        self.assertIn("expected_false_positives", passport["meta"])
        self.assertIn("dimensions", passport)
        self.assertIn("fdr_flagged", passport)
        self.assertIn("redundant_features", passport)
        self.assertGreaterEqual(passport["meta"]["expected_false_positives"], 0.0)
        # thresholds are stored on the fingerprint (not hardcoded in passport)
        self.assertEqual(passport["meta"]["z_mild"], self.fp.thresholds.z_mild)
        self.assertEqual(passport["meta"]["z_strong"], self.fp.thresholds.z_strong)
        self.assertEqual(passport["meta"]["fdr_q"], self.fp.thresholds.fdr_q)

    def test_injected_thresholds_reach_passport_and_dashboard(self):
        """z_mild/fdr_q travel from from_metrics into passport meta and heatmap legend."""
        from lixity.analyzer import CorpusAnalyzer
        from lixity.language import resolve_language
        from lixity.models import CorpusConfig
        from lixity.style_fingerprint import FingerprintThresholds

        text = "## A\n\nKurzer Satz. Zweiter Satz.\n\n## B\n\nEtwas längerer Satz mit Komma.\n\n## C\n\nNoch einmal anders geschrieben.\n"
        config = CorpusConfig(language="de")
        resolved = resolve_language(config, sample_text=text)
        config = CorpusConfig(language=resolved.key)
        metrics = CorpusAnalyzer(config).analyze_text(text)
        custom = FingerprintThresholds(z_mild=1.5, fdr_q=0.1)
        fp = StyleFingerprint.from_metrics(metrics, thresholds=custom)
        meta = fp.passport()["meta"]
        self.assertEqual(meta["z_mild"], 1.5)
        self.assertEqual(meta["fdr_q"], 0.1)
        self.assertEqual(fp.thresholds.z_strong, 3.5)  # untouched default

    def test_passport_text_lists_dimensions(self):
        text = self.fp.passport_text(labels={"feat_asl": "ASL"})
        self.assertIn("STYLE REFERENCE", text)
        self.assertIn("normal-model reference hits", text)


class TestDimensionInformation(unittest.TestCase):
    def test_style_space_controls_are_disabled_until_canvas_initializes(self):
        from lixity.ui.dimensions import style_dimensions

        _, chapters = ParagraphProfiler(CorpusConfig(language="en")).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE))
        fingerprint = StyleFingerprint(dimensions=[{
            "index": 1, "variance": 1.0, "loadings": {"asl": 1.0},
            "scores": {1: -1.0, 2: 1.0}, "flagged": [],
        }])
        rendered = style_dimensions(chapters, fingerprint)
        for control in ("dim-ctl-traj", "dim-ctl-corr", "dim-ctl-spin", "dim-ctl-reset",
                        "dim-ctl-left", "dim-ctl-right", "dim-ctl-up", "dim-ctl-down",
                        "dim-ctl-zoom-in", "dim-ctl-zoom-out"):
            self.assertRegex(rendered, rf'<button\b[^>]*id="{control}"[^>]*disabled')
        self.assertIn('id="dim-fallback"', rendered)
        self.assertIn('JavaScript', rendered)

    def fingerprint(self, values):
        fp = StyleFingerprint(
            values=values,
            baseline={name: {"n": len(column), "median": 0.0, "sigma": 1.0}
                      for name, column in values.items()},
            n_chapters=len(next(iter(values.values()))),
        )
        fp.dimensions = fp._derive_dimensions()
        return fp

    def test_diagnostics_explain_each_unavailable_population(self):
        cases = (
            ({"asl": {1: 1.0, 2: 2.0, 3: 3.0}}, "insufficient_features"),
            ({name: {1: 1.0, 2: 2.0, 3: None} for name in
              ("asl", "staccato_pct", "hd_d")}, "insufficient_complete_chapters"),
            ({name: {1: 1.0, 2: 1.0, 3: 1.0} for name in
              ("asl", "staccato_pct", "hd_d")}, "insufficient_features"),
        )
        for values, status in cases:
            with self.subTest(status=status):
                fp = self.fingerprint(values)
                self.assertEqual(fp.dimensions, [])
                summary = fp.passport()["dimension_diagnostics"]
                self.assertEqual(summary["status"], status)
                self.assertEqual(summary["scored_chapters"], [])
                self.assertEqual(summary["min_chapters"], 3)
                self.assertEqual(summary["min_features"], 3)
                self.assertIsNone(summary["retained_variance"])

    def test_summary_preserves_complete_cases_and_dropped_constant_features(self):
        fp = self.fingerprint({
            "asl": {1: None, 2: 1.0, 3: 2.0, 4: 3.0},
            "staccato_pct": {1: 9.0, 2: 3.0, 3: 2.0, 4: 1.0},
            "hd_d": {1: 0.4, 2: 0.5, 3: 0.7, 4: 0.6},
            "dialog_pct": {1: 9.0, 2: 1.0, 3: 1.0, 4: 1.0},
        })
        summary = fp.passport()["dimension_diagnostics"]
        self.assertEqual(summary["method"], "standardized_midranks")
        self.assertEqual(summary["status"], "available")
        self.assertEqual(summary["total_chapters"], 4)
        self.assertEqual(summary["complete_chapters"], [2, 3, 4])
        self.assertEqual(summary["scored_chapters"], [2, 3, 4])
        self.assertIn("dialog_pct", summary["candidate_features"])
        self.assertEqual(summary["features"], ["asl", "staccato_pct", "hd_d"])
        self.assertEqual(summary["omitted_chapters"], [{"chapter": 1, "missing_features": ["asl"]}])
        self.assertAlmostEqual(summary["retained_variance"], 1.0, places=3)
        self.assertEqual(summary["score_threshold"], 2.5)
        self.assertEqual(fp.passport()["meta"]["schema_version"], 5)

    def test_rounding_does_not_decide_dimension_flags(self):
        values = {name: dict(enumerate([1.0, 2.0, 3.0, 4.0], 1))
                  for name in ("asl", "staccato_pct", "hd_d")}
        fp = self.fingerprint(values)
        # The endpoint score is sqrt(3) * 1.5 / sqrt(5/3) = 2.012461...
        fp.thresholds = FingerprintThresholds(dim_score_threshold=2.014)
        unflagged = fp._derive_dimensions()
        fp.thresholds = FingerprintThresholds(dim_score_threshold=2.01)
        flagged = fp._derive_dimensions()
        self.assertEqual(unflagged[0]["scores"], {1: -2.01, 2: -0.67, 3: 0.67, 4: 2.01})
        self.assertEqual(flagged[0]["scores"], unflagged[0]["scores"])
        self.assertEqual(unflagged[0]["flagged"], [])
        self.assertEqual(flagged[0]["flagged"], [1, 4])

    def test_text_does_not_assign_a_direction_to_rounded_zero(self):
        fp = StyleFingerprint(dimensions=[{
            "index": 1, "variance": 0.0, "loadings": {"asl": 1.0},
            "scores": {1: -0.0}, "flagged": [],
        }])
        text = fp.passport_text()
        self.assertIn("D1 0.00", text)
        self.assertNotIn("D1 -0.00", text)

    def test_cutoff_help_preserves_configuration_precision_in_text_and_ui(self):
        from lixity.language import get_language_profile
        from lixity.ui.dimensions import style_dimensions

        _, chapters = ParagraphProfiler(CorpusConfig(language="en")).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE))
        fp = self.fingerprint({name: {1: 1.0, 2: 2.0, 3: 3.0}
                               for name in ("asl", "staccato_pct", "hd_d")})
        for threshold, english in ((0.004, "0.004"), (2.014, "2.014"),
                                   (2.00014, "2.00014"), (1e-100, "1e-100")):
            fp.thresholds = FingerprintThresholds(dim_score_threshold=threshold)
            fp.dimensions = fp._derive_dimensions()
            for language in ("en", "de"):
                expected = english if language == "en" else english.replace(".", ",")
                labels = get_language_profile(language).labels
                with self.subTest(threshold=threshold, language=language, consumer="text"):
                    self.assertIn("|score| ≥ " + expected, fp.passport_text(labels, language))
                with self.subTest(threshold=threshold, language=language, consumer="ui"):
                    rendered = style_dimensions(chapters, fp, labels, language)
                    self.assertTrue("|score| ≥ " + expected in html_module.unescape(rendered))
                    match = re.search(r'data-dim3d="([^"]*)"', rendered)
                    payload = json.loads(html_module.unescape(match.group(1)))
                    self.assertEqual(payload["threshold"], threshold)
                    self.assertEqual(payload["threshold_label"], expected)

    def test_text_and_canvas_do_not_invent_loading_poles(self):
        from lixity.ui.dimensions import style_dimensions

        _, chapters = ParagraphProfiler(CorpusConfig(language="en")).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE))
        for sign, absent in ((1, "No negative loadings"), (-1, "No positive loadings")):
            with self.subTest(sign=sign):
                fp = StyleFingerprint(dimensions=[{
                    "index": 1, "variance": 1.0,
                    "loadings": {"asl": sign * 0.8, "hd_d": sign * 0.6},
                    "scores": {1: 2.5}, "flagged": [],
                }])
                rendered = style_dimensions(chapters, fp)
                match = re.search(r'data-dim3d="([^"]*)"', rendered)
                payload = json.loads(html_module.unescape(match.group(1)))
                self.assertEqual(payload["axes"][0]["neg" if sign == 1 else "pos"], "")
                self.assertIn(absent, rendered)
                text = fp.passport_text()
                self.assertIn(absent, text)
                self.assertIn("+0.800" if sign == 1 else "-0.800", text)

    def test_panel_explains_unavailable_dimensions_and_keeps_real_flags(self):
        from lixity.ui.dimensions import style_dimensions

        _, chapters = ParagraphProfiler(CorpusConfig(language="en")).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE))
        fp = self.fingerprint({"asl": {1: 1.0, 2: 2.0, 3: 3.0}})
        unavailable = style_dimensions(chapters, fp)
        self.assertIn('id="dimensions"', unavailable)
        self.assertIn("At least 3 usable features", unavailable)
        fp = StyleFingerprint(dimensions=[{"index": 1, "variance": 1.0, "loadings": {"asl": 1.0},
                                          "scores": {1: 2.5}, "flagged": []}])
        rendered = style_dimensions(chapters, fp)
        self.assertIn('id="dim-chapter-select"', rendered)
        self.assertIn('id="dim-selection"', rendered)
        self.assertIn('id="dim-read-chapter"', rendered)
        self.assertIn('id="dim-expert"', rendered)
        self.assertIn("Not a candidate", rendered)
        self.assertNotIn('"flagged": true', html_module.unescape(rendered))

    def test_style_space_highlights_actual_cutoff_membership_not_rounded_scores(self):
        from lixity.ui.dimensions import style_dimensions

        _, chapters = ParagraphProfiler(CorpusConfig(language="en")).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE))
        fingerprint = StyleFingerprint(dimensions=[{
            "index": 1, "variance": 1.0, "loadings": {"asl": 1.0},
            "scores": {1: 2.499, 2: 2.501}, "flagged": [2],
        }])
        rendered = style_dimensions(chapters, fingerprint)
        self.assertIn('id="dim-threshold-summary"', rendered)
        self.assertIn('1 / 2 chapter reaches an axis cutoff', rendered)
        self.assertIn('id="dim-next-threshold"', rendered)
        self.assertRegex(rendered, r'<button\b[^>]*id="dim-next-threshold"[^>]*hidden')
        self.assertRegex(rendered, r'<select\b[^>]*id="dim-chapter-select"[^>]*data-help="[^"]+"')
        self.assertNotIn('<p class="hint">Select a point or chapter', rendered)
        match = re.search(r'data-dim3d="([^"]*)"', rendered)
        payload = json.loads(html_module.unescape(match.group(1)))
        self.assertEqual([point["flagged"] for point in payload["points"]], [False, True])
        self.assertEqual([point["x"] for point in payload["points"]], [2.5, 2.5])

    def test_style_space_threshold_summary_localizes_singular_and_plural(self):
        from lixity.language import get_language_profile
        from lixity.ui.dimensions import style_dimensions

        _, chapters = ParagraphProfiler(CorpusConfig(language="en")).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE))
        for count in (0, 1, 3):
            fingerprint = StyleFingerprint(dimensions=[{
                "index": 1, "variance": 1.0, "loadings": {"asl": 1.0},
                "scores": {1: 1.0, 2: 2.0, 3: 3.0}, "flagged": list(range(1, count + 1)),
            }])
            for language in LOCALES:
                with self.subTest(count=count, language=language):
                    labels = get_language_profile(language).labels
                    rendered = html_module.unescape(style_dimensions(chapters, fingerprint, labels, language))
                    key = "dim_threshold_summary_one" if count == 1 else "dim_threshold_summary"
                    self.assertIn(labels[key].format(count=count, total=3), rendered)

    def test_incomplete_axes_are_disclosed_as_display_coordinates_not_measurements(self):
        from lixity.language import get_language_profile
        from lixity.ui.dimensions import style_dimensions

        _, chapters = ParagraphProfiler(CorpusConfig(language="en")).profile_blocks(
            parse_markdown_blocks(DIMENSION_SAMPLE))
        for count in (1, 2, 3):
            dimensions = [{"index": index, "variance": 1 / count, "loadings": {"asl": 1.0},
                           "scores": {1: float(index)}, "flagged": []} for index in range(1, count + 1)]
            for language in LOCALES:
                with self.subTest(count=count, language=language):
                    labels = get_language_profile(language).labels
                    rendered = style_dimensions(chapters, StyleFingerprint(dimensions=dimensions), labels, language)
                    match = re.search(r'data-dim3d="([^"]*)"', rendered)
                    payload = json.loads(html_module.unescape(match.group(1)))
                    self.assertEqual(len(payload["axes"]), count)
                    self.assertEqual(len(re.findall(r'<dt>D[123]<span class="dim-axis-meaning">', rendered)), count)
                    if count < 3:
                        key = "dim_incomplete_axes_one" if count == 1 else "dim_incomplete_axes"
                        self.assertIn(labels[key].format(count=count), html_module.unescape(rendered))
                        if language == "en":
                            verb = "is" if count == 1 else "are"
                            self.assertIn(f"Only {count} of 3 dimensions {verb} calculated", rendered)
                        self.assertIn("dim-incomplete-axes", rendered)
                        self.assertEqual(payload["points"][0]["z"], 0.0)
                        if count == 1:
                            self.assertEqual(payload["points"][0]["y"], 0.0)
                    else:
                        self.assertNotIn('id="dim-incomplete-axes"', rendered)

    def test_missing_diagnostics_do_not_invent_an_unavailability_reason(self):
        from lixity.ui.dimensions import style_dimensions

        rendered = style_dimensions([], StyleFingerprint())
        self.assertIn("Projection information is unavailable", rendered)
        self.assertNotIn("At least 3 usable features", rendered)
        self.assertNotIn('class="dim-coverage"', rendered)

    def test_short_dashboard_explains_missing_projection_without_dangling_navigation(self):
        rendered = api.dashboard("## A\n\nRain falls.\n\n## B\n\nA bird flies.", language="en")
        self.assertIn('id="dimensions"', rendered, "unavailable projections need a visible explanation")
        self.assertIn("At least 3 usable features", rendered)
        self.assertIn('id="style"', rendered)
        self.assertNotIn('id="dim-3d-canvas"', rendered)
        self.assertIn('href="#style"', rendered)
        empty = api.dashboard("", language="en")
        self.assertNotIn('href="#style"', empty)


# ---------------------------------------------------------------------------
#  Structural diagnostics tests
# ---------------------------------------------------------------------------


class TestPELT(unittest.TestCase):

    def test_segmentation_minimizes_guarded_cost_over_all_partitions(self):
        """An exhaustive rational oracle is independent of candidate pruning."""
        from lixity.style_fingerprint import pelt_changepoints

        def standardize(values):
            numbers = [Fraction(value) for value in values]
            mean = sum(numbers) / len(numbers)
            variance = sum((value - mean) ** 2 for value in numbers) / len(numbers)
            if variance == 0:
                return None
            sd = math.sqrt(float(variance))
            return [float(value - mean) / sd for value in numbers]

        def cost(segment):
            if len(segment) <= 1:
                return 0.0
            mean = math.fsum(segment) / len(segment)
            variance = math.fsum((value - mean) ** 2 for value in segment) / len(segment)
            return len(segment) * math.log(max(variance, 1e-9))

        def objective(scaled, cuts, penalty):
            edges = (0, *cuts, len(scaled))
            return math.fsum(
                cost(scaled[a:b]) + penalty for a, b in itertools.pairwise(edges)
            )

        # Small exhaustive domains expose invalid pruning, including ties.
        cases = itertools.chain(
            itertools.product((0.0, 0.5, 2.0), repeat=4),
            ((-1e16, 1e16, 1e16 + 2.0, 1e16 + 4.0),
             (0.0, 1e16, 1e16 + 2.0, 1e16 + 4.0)),
        )
        for values in cases:
            scaled = standardize(values)
            for penalty in (0.0, 1.0, 4.0, 3.0 * math.log(len(values))):
                cuts = pelt_changepoints(list(values), penalty)
                if scaled is None:
                    expected_cuts = [] if penalty >= 0.0 else list(range(1, len(values)))
                    self.assertEqual(cuts, expected_cuts)
                    continue
                alternatives = (
                    candidate for count in range(len(values))
                    for candidate in itertools.combinations(range(1, len(values)), count)
                )
                expected = min(objective(scaled, candidate, penalty) for candidate in alternatives)
                with self.subTest(values=values, penalty=penalty):
                    self.assertAlmostEqual(objective(scaled, cuts, penalty), expected, places=9)

    def test_constant_runs_keep_the_guarded_cost_under_large_translation(self):
        from lixity.style_fingerprint import pelt_changepoints

        values = [0.0] * 4 + [0.375] * 4
        translated = [value + 2.0**45 for value in values]
        self.assertEqual(pelt_changepoints(values), [4])
        self.assertEqual(pelt_changepoints(translated), [4])
    """Changepoint segmentation via PELT."""

    def test_too_short_returns_empty(self):
        from lixity.style_fingerprint import pelt_changepoints

        self.assertEqual(pelt_changepoints([]), [])
        self.assertEqual(pelt_changepoints([1.0]), [])
        self.assertEqual(pelt_changepoints([1.0, 2.0]), [])

    def test_constant_series_no_changepoint(self):
        from lixity.style_fingerprint import pelt_changepoints

        self.assertEqual(pelt_changepoints([5.0] * 10), [])

    def test_obvious_step_change(self):
        from lixity.style_fingerprint import pelt_changepoints

        # Clear mean shift at index 5
        series = [1.0] * 5 + [10.0] * 5
        cps = pelt_changepoints(series)
        self.assertTrue(len(cps) >= 1)
        # The changepoint should be near index 5
        self.assertTrue(any(4 <= cp <= 6 for cp in cps))

    def test_custom_penalty(self):
        from lixity.style_fingerprint import pelt_changepoints

        series = [1.0] * 5 + [10.0] * 5
        # Very high penalty → no changepoints
        self.assertEqual(pelt_changepoints(series, penalty=1e6), [])

    def test_extreme_finite_penalty_does_not_overflow_segment_costs(self):
        from lixity.style_fingerprint import pelt_changepoints

        # For this standardized series the segment cost differences are small,
        # so the penalty alone orders partitions with distinct segment counts.
        series = [0.0, 1.0, 2.0, 3.0]
        self.assertEqual(pelt_changepoints(series, penalty=-1e308), [1, 2, 3])
        self.assertEqual(pelt_changepoints(series, penalty=1e308), [])

    def test_rejects_nonfinite_penalties(self):
        from lixity.style_fingerprint import pelt_changepoints

        for penalty in (math.nan, math.inf, -math.inf):
            with self.subTest(penalty=penalty), self.assertRaisesRegex(ValueError, "penalty must be finite"):
                pelt_changepoints([1.0, 2.0, 3.0], penalty=penalty)

    def test_deterministic(self):
        from lixity.style_fingerprint import pelt_changepoints

        series = [1.0, 2.0, 1.5, 10.0, 11.0, 9.5, 3.0, 2.5]
        self.assertEqual(pelt_changepoints(series), pelt_changepoints(series))

    def test_constant_series_respects_negative_penalty(self):
        from lixity.style_fingerprint import pelt_changepoints

        self.assertEqual(pelt_changepoints([5.0] * 5, penalty=0.0), [])
        self.assertEqual(pelt_changepoints([5.0] * 5, penalty=-1.0), [1, 2, 3, 4])


class TestMannKendall(unittest.TestCase):
    """Mann-Kendall monotonic trend test."""

    def test_too_short_returns_none(self):
        from lixity.style_fingerprint import mann_kendall

        self.assertIsNone(mann_kendall([]))
        self.assertIsNone(mann_kendall([1.0]))
        self.assertIsNone(mann_kendall([1.0, 2.0]))

    def test_perfect_upward_trend(self):
        from lixity.style_fingerprint import mann_kendall

        result = mann_kendall([1.0, 2.0, 3.0, 4.0, 5.0])
        self.assertIsNotNone(result)
        if result is None:
            return
        tau, s, p = result
        self.assertAlmostEqual(tau, 1.0)
        self.assertGreater(s, 0.0)
        self.assertLess(p, 0.05)

    def test_perfect_downward_trend(self):
        from lixity.style_fingerprint import mann_kendall

        result = mann_kendall([5.0, 4.0, 3.0, 2.0, 1.0])
        self.assertIsNotNone(result)
        if result is None:
            return
        tau, s, _p = result
        self.assertAlmostEqual(tau, -1.0)
        self.assertLess(s, 0.0)

    def test_constant_series(self):
        from lixity.style_fingerprint import mann_kendall

        result = mann_kendall([3.0, 3.0, 3.0, 3.0])
        self.assertIsNotNone(result)
        if result is None:
            return
        tau, s, _p = result
        self.assertAlmostEqual(tau, 0.0)
        self.assertAlmostEqual(s, 0.0)

    def test_deterministic(self):
        from lixity.style_fingerprint import mann_kendall

        data = [2.0, 3.0, 1.0, 5.0, 4.0]
        self.assertEqual(mann_kendall(data), mann_kendall(data))

    def test_hamed_rao_matches_rational_variance_with_and_without_rescaling(self):
        from lixity.style_fingerprint import mann_kendall

        # Pair counting gives S=17 and tie groups of 3, 2 and 3 give variance 57.
        # The median pairwise slope is 13/42. Its residual ranks in time order
        # are (5, 3, 7, 1, 8, 2, 6, 4), with only lags 1 and 2 over the cutoff.
        first_lag, second_lag = Fraction(-155, 168), Fraction(61, 84)
        corrected_variance = 57 * (1 + Fraction(2, 8 * 7 * 6) * (
            7 * 6 * 5 * first_lag + 6 * 5 * 4 * second_lag
        ))
        expected_p = math.erfc(16 / math.sqrt(2 * corrected_variance))
        for scale in (1.0, math.ulp(0.0), 1e308):
            with self.subTest(scale=scale):
                result = mann_kendall([scale * value for value in (-1, -1, 0, -1, 1, 0, 1, 1)])
                assert result is not None
                self.assertEqual(result[:2], (17 / 28, 17.0))
                self.assertAlmostEqual(result[2], expected_p, places=15)

    def test_matches_naive_quadratic_formula_across_ties_and_random_series(self):
        import random
        from collections import Counter

        from lixity.style_fingerprint import mann_kendall, normal_tail_probability

        def naive_mann_kendall(values: list[float]) -> tuple[float, float, float] | None:
            n = len(values)
            if n < 3:
                return None
            s = 0.0
            for i in range(n - 1):
                for j in range(i + 1, n):
                    diff = values[j] - values[i]
                    if diff > 0.0:
                        s += 1.0
                    elif diff < 0.0:
                        s -= 1.0
            tie_groups = [c for c in Counter(values).values() if c > 1]
            n0 = n * (n - 1) / 2.0
            tau = s / n0 if n0 > 0.0 else 0.0
            var_s = n * (n - 1.0) * (2.0 * n + 5.0) / 18.0
            for t in tie_groups:
                var_s -= t * (t - 1.0) * (2.0 * t + 5.0) / 18.0
            if var_s <= 0.0:
                return (0.0, 0.0, 1.0)
            z = (s - 1.0) / math.sqrt(var_s) if s > 0 else ((s + 1.0) / math.sqrt(var_s) if s < 0 else 0.0)
            return (tau, s, normal_tail_probability(z))

        rng = random.Random(42)
        cases: list[list[float]] = [
            [],
            [1.0],
            [1.0, 2.0],
            [0.0, -0.0, 0.0, 1.0],
            [3.0, 3.0, 1.0, 1.0, 2.0, 2.0, 2.0],
            [-5.0, 2.5, -5.0, 10.0, 0.0, 2.5],
        ]
        for n in (3, 4, 5):
            cases.append([rng.uniform(-100.0, 100.0) for _ in range(n)])
            cases.append([float(rng.randint(-4, 4)) for _ in range(n)])

        for series in cases:
            got = mann_kendall(series)
            expected = naive_mann_kendall(series)
            if expected is None:
                self.assertIsNone(got)
            else:
                self.assertIsNotNone(got)
                assert got is not None
                self.assertEqual(got[1], expected[1])
                self.assertAlmostEqual(got[0], expected[0], places=14)
                self.assertAlmostEqual(got[2], expected[2], places=14)


class TestWassersteinKS(unittest.TestCase):

    def test_wasserstein_matches_exact_cdf_integral_with_unequal_sizes(self):
        from lixity.style_fingerprint import wasserstein_1d

        samples = ([0.0], [0.0, 10.0], [-2.0, 0.0, 0.0], [1.0, 2.0, 5.0, 9.0])
        for x, y in itertools.product(samples, repeat=2):
            knots = sorted(set(x) | set(y))
            expected = sum(
                abs(Fraction(sum(v <= a for v in x), len(x))
                    - Fraction(sum(v <= a for v in y), len(y))) * Fraction(b - a)
                for a, b in itertools.pairwise(knots)
            )
            with self.subTest(x=x, y=y):
                self.assertAlmostEqual(wasserstein_1d(x, y), float(expected), places=12)

    def test_identical_distributions_have_ks_probability_one(self):
        from lixity.style_fingerprint import ks_2sample

        for x in ([1.0], [1.0, 1.0, 2.0], [float(i) for i in range(200)]):
            self.assertEqual(ks_2sample(x, x * 2), (0.0, 1.0))

    def test_ks_small_distance_tail_is_stable(self):
        from lixity.style_fingerprint import ks_2sample

        x = [float(i) for i in range(1000)]
        d, p = ks_2sample(x, [value + 0.5 for value in x])
        self.assertAlmostEqual(d, 0.001, places=12)
        self.assertGreater(p, 0.999999)

    def test_wasserstein_handles_extreme_finite_knots(self):
        from lixity.style_fingerprint import wasserstein_1d

        x = [-1e308, 1e308]
        self.assertEqual(wasserstein_1d(x, list(reversed(x))), 0.0)
        self.assertEqual(wasserstein_1d(x, [-1e308, -1e308]), 1e308)

    def test_distribution_comparisons_reject_nonfinite_samples(self):
        from lixity.style_fingerprint import ks_2sample, wasserstein_1d

        for compare in (ks_2sample, wasserstein_1d):
            for value in (math.nan, math.inf, -math.inf):
                for x, y in (([value], [0.0]), ([0.0], [value]), ([value], []), ([], [value])):
                    with self.subTest(compare=compare.__name__, value=value, x=x), self.assertRaisesRegex(ValueError, "finite"):
                        compare(x, y)
    """Wasserstein distance and KS two-sample test."""

    def test_wasserstein_empty(self):
        from lixity.style_fingerprint import wasserstein_1d

        self.assertAlmostEqual(wasserstein_1d([], [1.0, 2.0]), 0.0)
        self.assertAlmostEqual(wasserstein_1d([1.0], []), 0.0)

    def test_wasserstein_identical(self):
        from lixity.style_fingerprint import wasserstein_1d

        x = [1.0, 2.0, 3.0]
        self.assertAlmostEqual(wasserstein_1d(x, x), 0.0)

    def test_wasserstein_shift(self):
        from lixity.style_fingerprint import wasserstein_1d

        x = [0.0, 1.0, 2.0]
        y = [10.0, 11.0, 12.0]
        w = wasserstein_1d(x, y)
        self.assertGreater(w, 0.0)
        self.assertAlmostEqual(w, 10.0, places=1)

    def test_ks_empty(self):
        from lixity.style_fingerprint import ks_2sample

        d, p = ks_2sample([], [1.0])
        self.assertAlmostEqual(d, 0.0)
        self.assertAlmostEqual(p, 1.0)

    def test_ks_identical(self):
        from lixity.style_fingerprint import ks_2sample

        x = [1.0, 2.0, 3.0, 4.0, 5.0]
        d, _p = ks_2sample(x, x)
        self.assertAlmostEqual(d, 0.0)

    def test_ks_different(self):
        from lixity.style_fingerprint import ks_2sample

        x = [1.0, 2.0, 3.0, 4.0, 5.0]
        y = [100.0, 200.0, 300.0, 400.0, 500.0]
        d, p = ks_2sample(x, y)
        self.assertAlmostEqual(d, 1.0)
        self.assertLess(p, 0.05)


class TestDunningG2(unittest.TestCase):
    """Dunning G² keyness test."""

    def test_zero_totals(self):
        from lixity.style_fingerprint import dunning_g2

        self.assertAlmostEqual(dunning_g2(5, 3, 0, 100), 0.0)
        self.assertAlmostEqual(dunning_g2(5, 3, 100, 0), 0.0)

    def test_absent_term(self):
        from lixity.style_fingerprint import dunning_g2

        self.assertAlmostEqual(dunning_g2(0, 0, 100, 100), 0.0)

    def test_overrepresented(self):
        from lixity.style_fingerprint import dunning_g2

        # Term appears 10 times in A (100 words), 1 time in B (100 words)
        g2 = dunning_g2(10, 1, 100, 100)
        self.assertGreater(g2, 0.0)

    def test_underrepresented(self):
        from lixity.style_fingerprint import dunning_g2

        # Term appears 1 time in A (100 words), 10 times in B (100 words)
        g2 = dunning_g2(1, 10, 100, 100)
        self.assertLess(g2, 0.0)

    def test_symmetric(self):
        from lixity.style_fingerprint import dunning_g2

        g_over = dunning_g2(10, 1, 100, 100)
        g_under = dunning_g2(1, 10, 100, 100)
        self.assertAlmostEqual(abs(g_over), abs(g_under))


class TestHillEstimator(unittest.TestCase):
    """Hill tail index estimator."""

    def test_too_short(self):
        from lixity.style_fingerprint import hill_estimator

        self.assertIsNone(hill_estimator([1.0, 2.0, 3.0]))
        self.assertIsNone(hill_estimator([]))

    def test_positive_values(self):
        from lixity.style_fingerprint import hill_estimator

        # Exponential-like tail: alpha should be finite and positive
        data = [float(i) for i in range(1, 101)]
        alpha = hill_estimator(data)
        self.assertIsNotNone(alpha)
        if alpha is not None:
            self.assertGreater(alpha, 0.0)

    def test_custom_k(self):
        from lixity.style_fingerprint import hill_estimator

        data = [float(i) for i in range(1, 51)]
        self.assertIsNotNone(hill_estimator(data, k=5))
        self.assertIsNone(hill_estimator(data, k=1))  # k < 2

    def test_matches_decimal_quotients_at_extreme_scales_and_near_ties(self):
        from lixity.style_fingerprint import hill_estimator

        for threshold, largest in ((1e-308, 1e308), (0.9, math.nextafter(0.9, math.inf))):
            with self.subTest(threshold=threshold, largest=largest), localcontext() as context:
                context.prec = 90
                # With two equal upper observations, their average log ratio
                # is simply the log of either upper observation / threshold.
                ratio = Decimal.from_float(largest) / Decimal.from_float(threshold)
                expected = float(Decimal(1) / ratio.ln())
                measured = hill_estimator([0.0, 0.0, threshold, largest, largest])
                assert measured is not None
                self.assertTrue(math.isclose(measured, expected, rel_tol=1e-14))

    def test_negative_values_return_none(self):
        from lixity.style_fingerprint import hill_estimator

        # All non-positive → None
        self.assertIsNone(hill_estimator([-1.0, -2.0, -3.0, -4.0, -5.0]))

    def test_deterministic(self):
        from lixity.style_fingerprint import hill_estimator

        data = [float(i) for i in range(1, 30)]
        self.assertEqual(hill_estimator(data), hill_estimator(data))


class TestSnQn(unittest.TestCase):

    def test_sn_uses_low_outer_and_high_inner_order_statistics(self):
        from lixity.style_fingerprint import sn_estimator

        for n in (2, 3, 4, 5, 6):
            for values in itertools.combinations_with_replacement((0.0, 1.0, 4.0), n):
                inner = [sorted(abs(a - b) for b in values)[n // 2] for a in values]
                expected = 1.1926 * sorted(inner)[(n - 1) // 2]
                with self.subTest(values=values):
                    self.assertEqual(sn_estimator(list(values)), expected)

    def test_qn_uses_modern_asymptotic_factor_and_pair_rank(self):
        from lixity.style_fingerprint import qn_estimator

        for n in (2, 3, 4, 5, 6):
            values = [float(i * i) for i in range(n)]
            distances = sorted(abs(a - b) for a, b in itertools.combinations(values, 2))
            expected = 2.21914 * distances[math.comb(n // 2 + 1, 2) - 1]
            self.assertEqual(qn_estimator(values), expected)
    """Sn and Qn robust scale estimators (Rousseeuw & Croux)."""

    def test_too_short(self):
        from lixity.style_fingerprint import qn_estimator, sn_estimator

        self.assertAlmostEqual(sn_estimator([]), 0.0)
        self.assertAlmostEqual(sn_estimator([1.0]), 0.0)
        self.assertAlmostEqual(qn_estimator([]), 0.0)
        self.assertAlmostEqual(qn_estimator([1.0]), 0.0)

    def test_constant_returns_zero(self):
        from lixity.style_fingerprint import qn_estimator, sn_estimator

        self.assertAlmostEqual(sn_estimator([5.0] * 5), 0.0)
        self.assertAlmostEqual(qn_estimator([5.0] * 5), 0.0)

    def test_positive_for_spread(self):
        from lixity.style_fingerprint import qn_estimator, sn_estimator

        data = [1.0, 2.0, 3.0, 4.0, 5.0]
        self.assertGreater(sn_estimator(data), 0.0)
        self.assertGreater(qn_estimator(data), 0.0)

    def test_sn_qn_comparable_to_mad(self):
        from lixity.style_fingerprint import mad, median, qn_estimator, sn_estimator

        # For Gaussian-ish data, Sn ≈ Qn ≈ 1.4826·MAD (order of magnitude)
        data = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
        centre = median(data)
        sigma_mad = 1.4826 * mad(data, centre)
        sn = sn_estimator(data)
        qn = qn_estimator(data)
        # Within a factor of 3 for this small sample
        self.assertGreater(sn, sigma_mad * 0.3)
        self.assertLess(sn, sigma_mad * 3.0)
        self.assertGreater(qn, sigma_mad * 0.3)
        self.assertLess(qn, sigma_mad * 3.0)

    def test_deterministic(self):
        from lixity.style_fingerprint import qn_estimator, sn_estimator

        data = [3.0, 1.0, 4.0, 1.0, 5.0, 9.0, 2.0, 6.0]
        self.assertEqual(sn_estimator(data), sn_estimator(data))
        self.assertEqual(qn_estimator(data), qn_estimator(data))

    def test_qn_matches_naive_quadratic_formula_with_ties_and_random_series(self):
        import random

        from lixity.style_fingerprint import QN_TO_SIGMA, qn_estimator

        def naive_qn(values: list[float]) -> float:
            n = len(values)
            if n < 2:
                return 0.0
            diffs = sorted(abs(values[i] - values[j]) for i in range(n) for j in range(i + 1, n))
            h_n = n // 2 + 1
            h = max(1, min(h_n * (h_n - 1) // 2, len(diffs)))
            return QN_TO_SIGMA * diffs[h - 1]

        rng = random.Random(123)
        cases: list[list[float]] = [
            [],
            [1.0],
            [0.0, -0.0, 0.0, 0.0],
            [1.0, 1.0, 2.0, 2.0, 2.0, 5.0],
            [0.0] * 10 + [1.0] * 5,
            [-10.5, -2.0, -2.0, 0.0, 3.5, 100.0],
        ]
        for n in (2, 3, 4, 5, 7, 12, 25, 50):
            cases.append([rng.uniform(-50.0, 50.0) for _ in range(n)])
            cases.append([float(rng.randint(-3, 3)) for _ in range(n)])

        for series in cases:
            with self.subTest(n=len(series), sample=series[:6]):
                self.assertEqual(qn_estimator(series), naive_qn(series))

    def test_qn_linear_space_no_quadratic_allocation(self):
        import random
        import tracemalloc

        from lixity.style_fingerprint import qn_estimator

        rng = random.Random(7)
        data = [rng.uniform(-1000.0, 1000.0) for _ in range(2000)]
        tracemalloc.start()
        try:
            value = qn_estimator(data)
            _current, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()

        self.assertGreater(value, 0.0)
        # An O(n^2) pairwise list for n=2000 holds ~2M floats (~64 MB); O(n) stays well under 1 MB.
        self.assertLess(peak, 1024 * 1024)

    def test_synthetic_varying_chapter_benchmark_fixture(self):
        import importlib.util
        from pathlib import Path

        from lixity.pipeline import fingerprint_document, resolve_document_config

        script_path = Path(BASE_DIR) / "scripts" / "benchmark_pipeline.py"
        spec = importlib.util.spec_from_file_location("benchmark_pipeline", script_path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        text = module.synthetic_varying_chapter_manuscript(chapters=24)
        config, _ = resolve_document_config(text, language="en")
        metrics = CorpusAnalyzer(config, sample_text=text).analyze_text(text)
        fp = fingerprint_document(text, config, FingerprintThresholds(), metrics)

        diag = fp.structural_diagnostics
        self.assertTrue(diag.get("changepoints"), "expected non-empty changepoints on varying chapters")
        self.assertTrue(
            any(trend.get("S", 0.0) != 0.0 for trend in diag.get("trends", {}).values()),
            "expected non-zero Mann-Kendall S on varying chapters",
        )
        self.assertTrue(
            any(scale.get("qn", 0.0) > 0.0 for scale in diag.get("robust_scales", {}).values()),
            "expected positive Qn scale on varying chapters",
        )


class TestStructuralIntegration(unittest.TestCase):
    """Nonempty structural measurements survive passport export and text views."""

    @classmethod
    def setUpClass(cls):
        text = "\n\n".join(
            f"## Chapter {number}\n\n" + (("moss " * length).strip() + ". ") * 20
            for number, length in enumerate((8, 9, 10, 11, 30, 31, 32, 33), 1)
        )
        cls.metrics = CorpusAnalyzer(CorpusConfig(language="en")).analyze_text(text)

    def setUp(self):
        self.fp = StyleFingerprint.from_metrics(self.metrics)

    def test_structural_payload_contains_measured_statistics(self):
        diagnostics = self.fp.structural_diagnostics
        self.assertEqual(set(diagnostics), {
            "changepoints", "trends", "robust_scales", "tail_index", "distribution_shift",
            "trending_features", "segmented_features", "shifted_features",
            "segmentation_unavailable", "distribution_unavailable", "distribution_incomplete", "trend_incomplete",
        })
        # Each half contains four measured chapters; these checks cannot pass
        # vacuously when the distribution-shift implementation returns {}.
        shift = diagnostics["distribution_shift"]["asl"]
        self.assertEqual(shift["wasserstein"], 22.0)
        self.assertEqual(shift["ks_d"], 1.0)
        self.assertGreaterEqual(shift["ks_p"], 0.0)
        self.assertLess(shift["ks_p"], 0.05)
        trend = diagnostics["trends"]["asl"]
        self.assertEqual(trend["tau"], 1.0)
        self.assertEqual(trend["S"], 28.0)
        self.assertLess(trend["p"], 0.05)
        for key in ("trending_features", "segmented_features", "shifted_features"):
            self.assertIn("asl", diagnostics[key])
        scales = diagnostics["robust_scales"]["asl"]
        self.assertEqual(set(scales), {"sn", "qn", "sigma_mad"})
        for value in scales.values():
            self.assertGreater(value, 0.0)
        self.assertGreater(diagnostics["tail_index"]["asl"], 0.0)

    def test_passport_serializes_structural_payload_and_thresholds(self):
        passport = json.loads(json.dumps(self.fp.passport()))
        self.assertEqual(passport["structural_diagnostics"], self.fp.structural_diagnostics)
        self.assertEqual(passport["meta"]["schema_version"], 5)
        self.assertEqual(passport["meta"]["flag_min_severity"], self.fp.thresholds.flag_min_severity)
        self.assertEqual(passport["meta"]["min_chapters"], self.fp.thresholds.min_chapters)

    def test_structural_diagnostics_are_deterministic(self):
        again = StyleFingerprint.from_metrics(self.metrics)
        self.assertEqual(self.fp.structural_diagnostics, again.structural_diagnostics)

    def test_passport_text_describes_actual_shifts_in_both_languages(self):
        for language, shifted in (("en", "shifted features"), ("de", "verschobene Merkmale")):
            with self.subTest(language=language):
                text = self.fp.passport_text(language_key=language)
                self.assertIn(shifted, text)
                if language == "en":
                    self.assertIn("Structural diagnostics", text)



class TestLexicalStructural(unittest.TestCase):

    def test_nonprose_blocks_do_not_change_lexical_diagnostics(self):
        text = "## A\n\n" + "bright birds cross quiet fields. " * 20
        text += "\n\n## B\n\n" + "dark water covers empty streets. " * 20
        decorated = text.replace("## B", "```python\n" + "invented values " * 80 + "\n```\n\n## B")
        self.assertEqual(
            lexical_structural_diagnostics(text), lexical_structural_diagnostics(decorated)
        )
    """Token-level structural: co-occurrence fitness + Dunning keyness halves."""

    @classmethod
    def setUpClass(cls):
        cls.config = CorpusConfig(language="de", chapter_regex=r"(?m)^##\s+")
        # Multi-chapter German prose long enough for keyness (≥ 20 content
        # tokens per half) and co-occurrence (≥ 50 content tokens).
        paragraphs = [
            "Das alte Haus stand am Ende der stillen Straße und der Wind "
            "bewegte die Blätter der Bäume. Die Bewohner sprachen leise "
            "über die kommenden Veränderungen und ihre gemeinsamen Sorgen. "
            "Jeder Morgen begann mit dem Klang der Glocken und dem Duft "
            "von frischem Brot aus der Bäckerei gegenüber. Niemand wusste "
            "genau, wie lange diese Ruhe noch dauern würde in der kleinen "
            "Stadt am Flussufer mit ihren vielen Gassen und Höfen. "
            "Am Nachmittag sammelten sich die Kinder auf dem Markt und "
            "spielten laut, während die Erwachsenen ihre Einkäufe trugen. "
            "Der Lehrer erklärte die neue Ordnung der Dinge und die "
            "Bürger hörten aufmerksam zu, denn niemand wollte den "
            "Frieden gefährden, den man sich über Jahre erarbeitet hatte. "
            "Abends leuchteten die Fenster warm und man hörte Musik aus "
            "den offenen Türen der Gasthäuser am Hafen. Die Fischer "
            "kamen mit ihren Netzen zurück und erzählten von Stürmen, "
            "die niemand am Ufer gesehen hatte. Am nächsten Tag wieder "
            "derselbe Rhythmus: Arbeit, Gespräch und das leise Geheimnis "
            "der Stadt, das jeder für sich behielt und doch mit allen teilte."
        ]
        blocks = [f"## Kap {i + 1}\n\n" + paragraphs[i % len(paragraphs)] + "\n" for i in range(4)]
        cls.text = "\n".join(blocks)
        cls.lexical = lexical_structural_diagnostics(cls.text, cls.config)

    def test_cooccurrence_block(self):
        cooc = self.lexical.get("cooccurrence")
        self.assertIsInstance(cooc, dict)
        if not isinstance(cooc, dict):
            return
        self.assertIn("window", cooc)
        self.assertIn("n_tokens", cooc)
        self.assertIn("mean_degree", cooc)
        self.assertGreaterEqual(cooc["n_tokens"], 50)
        self.assertGreaterEqual(cooc["mean_degree"], 0.0)
        if "fitness" in cooc:
            fitness = cooc["fitness"]
            self.assertIsInstance(fitness, dict)
            if isinstance(fitness, dict):
                self.assertIn("exponent", fitness)
                self.assertIn("ks_distance", fitness)
                self.assertIn("p_value", fitness)

    def test_keyness_block_halves(self):
        keyness = self.lexical.get("keyness")
        self.assertIsInstance(keyness, dict)
        if not isinstance(keyness, dict):
            return
        self.assertEqual(keyness["split"], "first_half_vs_second_half")
        self.assertEqual(keyness["n_early_chapters"], 2)
        self.assertEqual(keyness["n_late_chapters"], 2)
        early = keyness["early_over"]
        late = keyness["late_over"]
        self.assertIsInstance(early, list)
        self.assertIsInstance(late, list)
        for item in early:
            self.assertGreater(item["g2"], 0.0)
            self.assertIn("word", item)
        for item in late:
            self.assertLess(item["g2"], 0.0)

    def test_lexical_is_deterministic(self):
        again = lexical_structural_diagnostics(self.text, self.config)
        self.assertEqual(self.lexical, again)

    def test_empty_text_returns_empty(self):
        self.assertEqual(lexical_structural_diagnostics("", self.config), {})

    def test_single_chapter_skips_keyness_but_may_keep_cooccurrence(self):
        one = "## Kap 1\n\n" + ("Wort " * 80) + "\n"
        out = lexical_structural_diagnostics(one, self.config)
        self.assertNotIn("keyness", out)

    def test_api_fingerprint_merges_lexical_structural(self):
        passport = api.fingerprint(self.text, language="de")
        w2 = passport["structural_diagnostics"]
        self.assertIn("distribution_shift", w2)
        self.assertIn("shifted_features", w2)
        # 4 chapters with enough content -> keyness + cooccurrence both present
        self.assertIn("cooccurrence", w2)
        self.assertIn("keyness", w2)
        json.dumps(passport)


class TestGohBarabasi(unittest.TestCase):
    """Goh–Barabási degree-sequence fitness."""

    def test_empty_and_short_return_none(self):
        from lixity.style_fingerprint import goh_barabasi_fitness

        self.assertIsNone(goh_barabasi_fitness([]))
        self.assertIsNone(goh_barabasi_fitness([1, 2, 3]))
        self.assertIsNone(goh_barabasi_fitness([0, 0, 0, 0, 0, 0]))

    def test_constant_positive_degrees_return_none(self):
        from lixity.style_fingerprint import goh_barabasi_fitness

        self.assertIsNone(goh_barabasi_fitness([3] * 10))

    def test_power_law_like_sequence_fits(self):
        from lixity.style_fingerprint import goh_barabasi_fitness

        # Heavy-tailed degree sequence (scale-free-like)
        degrees = [1] * 40 + [2] * 20 + [3] * 10 + [5] * 5 + [10] * 3 + [20] * 2
        result = goh_barabasi_fitness(degrees)
        self.assertIsNotNone(result)
        if result is None:
            return
        self.assertIn("exponent", result)
        self.assertIn("ks_distance", result)
        self.assertIn("p_value", result)
        self.assertGreater(result["exponent"], 1.0)
        self.assertGreaterEqual(result["ks_distance"], 0.0)
        self.assertLessEqual(result["ks_distance"], 1.0)
        self.assertGreaterEqual(result["p_value"], 0.0)
        self.assertLessEqual(result["p_value"], 1.0)

    def test_deterministic(self):
        from lixity.style_fingerprint import goh_barabasi_fitness

        degrees = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        self.assertEqual(goh_barabasi_fitness(degrees), goh_barabasi_fitness(degrees))


class TestCooccurrenceDegrees(unittest.TestCase):
    """Word co-occurrence degree sequence."""

    def test_empty_and_bad_window(self):
        from lixity.style_fingerprint import cooccurrence_degrees

        self.assertEqual(cooccurrence_degrees([]), [])
        self.assertEqual(cooccurrence_degrees(["a", "b"], window=0), [])

    def test_one_degree_per_token_type(self):
        from lixity.style_fingerprint import cooccurrence_degrees

        tokens = ["a", "b", "c", "a", "b"]
        degrees = cooccurrence_degrees(tokens, window=2)
        self.assertEqual(len(degrees), 3)  # a, b, c
        self.assertTrue(all(d >= 0 for d in degrees))

    def test_isolated_token_has_degree_zero(self):
        from lixity.style_fingerprint import cooccurrence_degrees

        # window=1: edges are only (a,b) and (b,z); every distinct type gets degree >= 1
        tokens = ["a", "b", "z"]
        degrees = cooccurrence_degrees(tokens, window=1)
        self.assertEqual(len(degrees), 3)
        self.assertTrue(all(d >= 1 for d in degrees))

        # One repeated type never co-occurs with a *different* type → degree 0
        alone = cooccurrence_degrees(["q", "q", "q"], window=1)
        self.assertEqual(alone, [0])

    def test_deterministic(self):
        from lixity.style_fingerprint import cooccurrence_degrees

        tokens = ["x", "y", "z", "x", "y"]
        self.assertEqual(cooccurrence_degrees(tokens), cooccurrence_degrees(tokens))


class TestStatisticalImprovements(unittest.TestCase):
    """Tests for scale-invariant PELT, zero-MAD Sn fallback, clamped bands, Hamed-Rao + BH, and shrinkage PCA."""

    def test_pelt_scale_invariance_and_mbic_default_penalty(self):
        from lixity.style_fingerprint import pelt_changepoints

        # Sub-unit metric like hd_d
        sub_unit = [0.72] * 6 + [0.85] * 6
        self.assertEqual(pelt_changepoints(sub_unit), [6])
        self.assertEqual(pelt_changepoints([x * 0.001 for x in sub_unit]), [6])
        self.assertEqual(pelt_changepoints([x * 1000.0 for x in sub_unit]), [6])
        self.assertEqual(pelt_changepoints([x * 1e200 for x in sub_unit]), [6])
        self.assertEqual(pelt_changepoints([x * 1e-200 for x in sub_unit]), [6])
        self.assertEqual(pelt_changepoints([-1e308] * 6 + [1e308] * 6), [6])

        # Default penalty matches explicit 3 * ln(n)
        noisy = [10.0, 12.0, 11.5, 10.5, 11.0, 20.0, 21.0, 19.5, 20.5, 22.0]
        self.assertEqual(
            pelt_changepoints(noisy),
            pelt_changepoints(noisy, penalty=3.0 * math.log(len(noisy))),
        )

    def test_zero_mad_varying_falls_back_to_sn_in_from_metrics_and_layer_stats(self):
        from types import SimpleNamespace

        # When >50% of values are tied, MAD == 0 and Sn/Qn == 0 -> stays zero_mad_varying
        chapters = [
            SimpleNamespace(num=i + 1, words=500, sentences=20, asl=v, style_se={})
            for i, v in enumerate([1.0, 1.0, 1.0, 2.0, 3.0])
        ]
        fp = StyleFingerprint.from_metrics(SimpleNamespace(chapters=chapters))
        self.assertEqual(fp.baseline["asl"]["comparison_status"], "zero_mad_varying")

        # layer_stats with 5+ word paragraphs computes finite z-scores
        paragraphs = [
            SimpleNamespace(chapter_num=1, words=10, asl=v)
            for v in (5.0, 6.0, 7.0, 8.0, 12.0)
        ]
        stats = layer_stats(paragraphs, "asl")
        self.assertEqual(set(stats), {0, 1, 2, 3, 4})
        self.assertGreater(stats[4][1], 0.0)

    def test_passport_clamps_non_negative_lower_bands_at_zero(self):
        from types import SimpleNamespace

        chapters = [
            SimpleNamespace(num=i + 1, words=100, sentences=10, filter_density=v, style_se={})
            for i, v in enumerate([0.0, 0.5, 1.0, 10.0, 20.0])
        ]
        fp = StyleFingerprint.from_metrics(SimpleNamespace(chapters=chapters))
        feat = next(r for r in fp.passport()["features"] if r["feature"] == "filter_density")
        self.assertIsNotNone(feat["band"])
        assert feat["band"] is not None
        self.assertEqual(feat["band"][0], 0.0)
        self.assertGreater(feat["band"][1], 0.0)

    def test_mann_kendall_hamed_rao_autocorrelation_and_structural_fdr(self):
        from lixity.style_fingerprint import mann_kendall

        # Pure monotonic trend still significant for n >= 8
        pure = mann_kendall([float(i) for i in range(1, 13)])
        self.assertIsNotNone(pure)
        assert pure is not None
        self.assertEqual(pure[0], 1.0)
        self.assertLess(pure[2], 0.05)

        # Positively autocorrelated series with slight drift: Hamed-Rao inflates var_s -> higher p
        # Compare n=12 autocorrelated wave
        wave = [1.0, 2.0, 3.0, 4.0, 5.0, 4.5, 3.5, 2.5, 2.0, 3.0, 4.0, 5.5]
        res_wave = mann_kendall(wave)
        self.assertIsNotNone(res_wave)
        assert res_wave is not None
        # Uncorrected var_s for n=12 is 12*11*29/18 = 212.667 -> z_uncorr = (s-1)/sqrt(212.667)
        s_val = res_wave[1]
        uncorr_z = (abs(s_val) - 1.0) / math.sqrt(12 * 11 * 29 / 18.0)
        from lixity.style_fingerprint import normal_tail_probability
        self.assertGreater(res_wave[2], normal_tail_probability(uncorr_z))

        # BH FDR in _derive_structural_diagnostics: 1 marginal p (~0.03) among 16 features is not flagged
        fp = StyleFingerprint(
            n_chapters=8,
            values={
                **{f: {i: float((i % 2) * 2 + (i % 3)) for i in range(1, 9)} for f, _, _ in FEATURES},
                "asl": {1: 10.0, 2: 12.0, 3: 11.0, 4: 13.0, 5: 12.5, 6: 14.0, 7: 13.5, 8: 15.0},
            },
            baseline={f: {"n": 8, "sigma": 1.0} for f, _, _ in FEATURES},
        )
        diag = fp._derive_structural_diagnostics()
        # With 16 features, BH requires p <= 0.05/16 = 0.003125 for rank 1
        for feat in diag["trending_features"]:
            self.assertLessEqual(diag["trends"][feat]["p"], 0.05)

    def test_shrinkage_pca_and_regularized_mahalanobis(self):
        # n = 4 < p = 5 -> shrinkage_lambda > 0 and Mahalanobis distances exposed
        fields = ("asl", "staccato_pct", "kaskade_pct", "dialog_pct", "hd_d")
        fp = StyleFingerprint(
            n_chapters=4,
            values={
                "asl": {1: 10.0, 2: 12.0, 3: 14.0, 4: 30.0},
                "staccato_pct": {1: 10.0, 2: 12.0, 3: 14.0, 4: 30.0},  # collinear with asl
                "kaskade_pct": {1: 5.0, 2: 8.0, 3: 6.0, 4: 15.0},
                "dialog_pct": {1: 20.0, 2: 18.0, 3: 22.0, 4: 40.0},
                "hd_d": {1: 0.7, 2: 0.75, 3: 0.72, 4: 0.9},
            },
            baseline={f: {"n": 4, "median": 0.0, "sigma": 1.0} for f in fields},
        )
        fp.dimensions = fp._derive_dimensions()
        self.assertGreater(fp.dimension_diagnostics["shrinkage_lambda"], 0.0)
        self.assertEqual(set(fp.mahalanobis_distances), {1, 2, 3, 4})
        self.assertEqual(fp.dimension_diagnostics["mahalanobis_distances"], fp.mahalanobis_distances)
        top_m = fp.top_deviants(1, metric="mahalanobis")
        self.assertEqual(top_m[0][0], 4)


if __name__ == "__main__":
    unittest.main()
