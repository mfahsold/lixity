"""Cross-language contracts for defaults, resources and numerical presentation."""

import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

from lixity import api, language_data
from lixity.analyzer import CorpusAnalyzer
from lixity.cli import main
from lixity.format import num, pct
from lixity.language import LANGUAGE_PROFILES
from lixity.markdown_parser import parse_markdown_blocks
from lixity.models import CorpusConfig
from lixity.quotation_projection import quoted_prose
from lixity.style_profile import ParagraphProfiler
from lixity.ui.components import help_term, label
from lixity.ui.dashboard import render_dashboard
from lixity.workspace_labels import WORKSPACE_LABELS, analysis_labels_for
from tests.locales import LOCALES


def _template_fields(value: str) -> set[str]:
    return set(re.findall(r"\{([a-z_]+)\}", value))


class _DashboardBodyParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.labels = {}
        self.help_texts = set()
        self.elements = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "body":
            self.labels = json.loads(attributes["data-ui-labels"])
        if "data-help" in attributes:
            self.help_texts.add(attributes["data-help"])
        if "id" in attributes:
            self.elements[attributes["id"]] = attributes


class TestLocalization(unittest.TestCase):
    def test_locale_fixture_covers_the_actual_supported_registries(self):
        """A new or missing locale must not silently escape cross-language tests."""
        self.assertEqual(set(LOCALES), set(WORKSPACE_LABELS))
        self.assertEqual(set(LOCALES), set(LANGUAGE_PROFILES) - {"generic"})

    def test_cli_uses_the_manuscript_project_from_another_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manuscript = root / "sample.md"
            manuscript.write_text("## Eins\n\nIch gehe und ich sehe das Haus.\n", encoding="utf-8")
            (root / "lixity.toml").write_text('language = "de"\ntitle = "My project"\n', encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["analyze", str(manuscript), "--json"]), 0)
            self.assertEqual(json.loads(output.getvalue())["meta"]["language"], "de")
            for command in ("dashboard", "build"):
                dashboard = root / "dashboard.html"
                arguments = [command, str(manuscript)]
                if command == "dashboard":
                    arguments.extend(["-o", str(dashboard)])
                else:
                    dashboard = root / "exports" / "sample_dashboard.html"
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(arguments), 0)
                self.assertIn("<h1>My project</h1>", dashboard.read_text(encoding="utf-8"))

    def test_evidence_explains_active_rules_without_sharing_patterns(self):
        for language in LOCALES:
            with self.subTest(language=language):
                labels = WORKSPACE_LABELS[language]
                page = api.dashboard("## One\n\nMara.", language=language, project_config={
                    "cue_patterns_by_language": {language: {
                        "passive_regex": "private-pattern", "sensory_regex": "",
                        "filter_verbs_regex": LANGUAGE_PROFILES[language].filter_verbs_regex,
                    }},
                })
                parser = _DashboardBodyParser()
                parser.feed(page)
                self.assertNotIn("private-pattern", page)
                self.assertEqual(parser.labels["evidence_reason_passive"], labels["evidence_reason_custom"])
                self.assertEqual(parser.labels["evidence_reason_filter"], labels["evidence_reason_custom"])
                self.assertEqual(parser.labels["evidence_reason_sensory"], labels["evidence_reason_disabled"])
                self.assertEqual(parser.labels["evidence_reason_nominal"], labels["evidence_reason_nominal"])
                self.assertIn(f'data-hint="{labels["evidence_hint_custom"]}"', page)
                self.assertIn(f'data-hint="{labels["evidence_hint_disabled"]}"', page)
                self.assertEqual(LANGUAGE_PROFILES[language].labels["evidence_reason_passive"],
                                 labels["evidence_reason_passive"])

    def test_english_defaults_and_explicit_detection(self):
        text = "## Chapter\n\nIch gehe und ich sehe das Haus. Die Tür ist offen.\n"
        self.assertEqual(CorpusConfig().language, "en")
        self.assertEqual(CorpusAnalyzer().lang.key, "en")
        self.assertEqual(api.analyze(text)["meta"]["language"], "en")
        self.assertEqual(api.analyze(text, language="auto")["meta"]["language"], "de")

    def test_direct_analyzer_resolves_automatic_language_per_input(self):
        german = "## Kapitel\n\nIch halte die Wache und ich sehe das Haus. Die Tür ist offen."
        english = "## Chapter\n\n'I will see you there,' she says. It is the way we always go."
        analyzer = CorpusAnalyzer(CorpusConfig(language=" AUTO "))
        expected_de = CorpusAnalyzer(CorpusConfig(language="de")).analyze_text(german)
        expected_en = CorpusAnalyzer().analyze_text(english)
        generic = CorpusConfig(language="generic")

        self.assertEqual(analyzer.analyze_text(german), expected_de)
        self.assertEqual(analyzer.analyze_text(english), expected_en)
        self.assertEqual(analyzer.analyze_text(""), CorpusAnalyzer(generic).analyze_text(""))
        self.assertEqual(analyzer.lang.key, "generic")
        self.assertEqual(
            analyzer.measure_unit(german.split("\n\n", 1)[1]).dominance,
            expected_de.chapters[0].dominance,
        )

        # Generic quote rules do not recognize the English single quotation.
        projection = quoted_prose(english, generic)
        self.assertFalse(projection.analysis.quote_ranges)
        self.assertGreater(expected_en.dialog_words, 0)
        self.assertEqual(analyzer.analyze_text(english, projection=projection), expected_en)

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "sample.md"
            source.write_text(german, encoding="utf-8")
            self.assertEqual(analyzer.analyze_file(str(source)), expected_de)

        fixed = CorpusAnalyzer(CorpusConfig(language="auto"), sample_text=german)
        self.assertEqual(fixed.lang.key, "de")
        self.assertEqual(fixed.analyze_text(english), CorpusAnalyzer(CorpusConfig(language="de")).analyze_text(english))

    def test_unbound_auto_analyzer_checks_the_tense_model_after_detection(self):
        analyzer = CorpusAnalyzer(CorpusConfig(language="auto", tense_model="en_core_web_sm"))
        with self.assertRaisesRegex(ValueError, "tense model does not match"):
            analyzer.analyze_text("## Kapitel\n\nIch sehe das Haus und die Tür ist offen.")

    def test_all_supported_profiles_have_complete_resource_keys(self):
        for table in (WORKSPACE_LABELS, {key: analysis_labels_for(key) for key in LOCALES}):
            for language in LOCALES:
                with self.subTest(language=language):
                    self.assertEqual(set(table["en"]), set(table[language]))
                    self.assertTrue(all(value.strip() for value in table[language].values()))

    def test_workspace_and_research_controls_follow_all_seven_locales(self):
        for language in LOCALES:
            with self.subTest(language=language):
                labels = LANGUAGE_PROFILES[language].labels
                rendered = render_dashboard([], [], controls=True, labels=labels, language_key=language,
                                            enabled_actions=("speech-render",))
                parser = _DashboardBodyParser()
                parser.feed(rendered)
                self.assertEqual(
                    {key: parser.labels[key] for key in WORKSPACE_LABELS[language]},
                    WORKSPACE_LABELS[language],
                )
                self.assertEqual(parser.labels["ctx_provenance_note"], labels["ctx_provenance_note"])
                for key in ("research_tab_claims", "wizard_import_tab", "wizard_open_note",
                    "welcome_example",
                            "wizard_choose_action", "welcome_dismiss", "welcome_show"):
                    self.assertTrue(escape(labels[key]) in rendered, key)
                self.assertIn(f'<p class="ctl-note">{escape(labels["wizard_choose_location"])}</p>', rendered)
                for key in ("help_open_existing", "help_import_manuscript", "help_language",
                            "help_research_init", "help_research_ingest", "help_research_search",
                            "help_research_dossier", "help_research_claim", "help_research_confidence",
                            "help_research_evidence", "help_research_passage", "help_research_relation",
                            "help_research_decision", "help_research_deviation"):
                    self.assertIn(labels[key], parser.help_texts, key)
                comparison_help = labels["help_research_comparison"]
                self.assertIn(comparison_help, parser.help_texts)
                self.assertIn(escape(labels["research_source_compare_limit"]), rendered)
                self.assertEqual(parser.elements["r-ground-btn"]["aria-describedby"],
                                 "research-comparison-help")
                self.assertEqual(parser.elements["r-claim-confidence"]["aria-label"],
                                 labels["research_confidence_field"])
                self.assertEqual(parser.elements["r-link-relation"]["aria-label"],
                                 labels["research_relation_field"])
                self.assertIn('id="modal-research-revision"', rendered)
                self.assertIn('id="research-revision-title">' + escape(labels["research_revision_title"]), rendered)
                for key in ("research_revision_correction_desc", "research_revision_supersession_desc",
                            "research_revision_reason", "research_revision_save"):
                    self.assertIn(escape(labels[key]), rendered)
                self.assertIn('value="supports"', rendered)
                self.assertNotIn("lixity.json", rendered)

    def test_workspace_labels_are_escaped_in_html_and_json_attribute(self):
        labels = dict(LANGUAGE_PROFILES["en"].labels)
        labels["research_hint"] = '"<img src=x onerror=alert(1)>'
        rendered = render_dashboard([], [], controls=True, labels=labels)
        parser = _DashboardBodyParser()
        parser.feed(rendered)
        self.assertEqual(parser.labels["research_hint"], labels["research_hint"])
        self.assertNotIn('<img src=x onerror=alert(1)>', rendered)

    def test_template_placeholders_match_across_locales(self):
        english = LANGUAGE_PROFILES["en"].labels
        expected = {key: _template_fields(value) for key, value in english.items()}
        for language in LOCALES:
            if language == "en":
                continue
            with self.subTest(language=language):
                actual = {key: _template_fields(value)
                          for key, value in LANGUAGE_PROFILES[language].labels.items()}
                differences = {key: (fields, actual.get(key)) for key, fields in expected.items()
                               if fields != actual.get(key)}
                self.assertFalse(differences, f"Locale placeholders (expected, actual): {differences}")

    def test_hd_d_help_describes_the_42_token_estimator_in_all_locales(self):
        for language in LOCALES:
            with self.subTest(language=language):
                labels = LANGUAGE_PROFILES[language].labels
                help_text = labels["help_hd_d"]
                self.assertIn("42", help_text)
                self.assertIn(escape(help_text, quote=True), help_term(labels, "hd_d", "HD-D"))

    def test_units_use_singular_forms_and_the_footer_keeps_a_separator(self):
        paragraphs, chapters = ParagraphProfiler(CorpusConfig(language="de")).profile_blocks(
            parse_markdown_blocks("## Kapitel\n\nEin einzelner Satz steht hier.\n")
        )
        html = render_dashboard(chapters, paragraphs, controls=False,
                                labels=LANGUAGE_PROFILES["de"].labels, language_key="de",
                                title="Synthetic title")
        self.assertIn("1 Absatz", html)
        self.assertNotIn("1 Abs\u00e4tze", html)
        self.assertIn("0 Zeitformhinweise", html)
        self.assertIn("</span> \u00b7 <span>", html)

    def test_workspace_actions_remain_available_without_guidance_or_legacy_actions(self):
        paragraphs, chapters = ParagraphProfiler(CorpusConfig()).profile_blocks(
            parse_markdown_blocks("## Chapter\n\nThe door opened. The room was quiet.")
        )
        html = render_dashboard(chapters, paragraphs, controls=True,
                                enabled_actions=("analyze", "rebuild"))
        self.assertLess(html.index('class="workspace-bar"'), html.index('id="welcome-hero"'))
        self.assertLess(html.index('class="workspace-bar"'), html.index('id="controls"'))
        self.assertEqual(html.count('id="btn-modal-open-project"'), 1)
        self.assertIn('id="welcome-show" aria-controls="welcome-hero" aria-expanded="false"', html)
        self.assertIn('id="welcome-hero" hidden', html)
        for hidden_action in ('data-action="load"', 'data-action="export"',
                              'data-action="sync"', 'id="nda-manager"'):
            self.assertNotIn(hidden_action, html.split("<script>", 1)[0])
        for visible_action in ('data-action="analyze"', 'data-action="rebuild"',
                               'id="research-manager"'):
            self.assertIn(visible_action, html)

        legacy = render_dashboard([], [], controls=True)
        self.assertIn('data-action="load"', legacy)
        self.assertNotIn('data-action="export"', legacy)
        self.assertNotIn('id="nda-draft-form"', legacy)

        adapter_actions = ("export", "sync", "audit", "prune", "gdrive")
        adapter = render_dashboard(chapters, paragraphs, controls=True,
                                   enabled_actions=adapter_actions)
        self.assertIn('data-action="export" data-payload="format"', adapter)
        self.assertIn('id="fmt"', adapter)
        for action in adapter_actions:
            with self.subTest(action=action):
                self.assertIn(f'data-action="{action}"', adapter)
                self.assertNotIn(f'data-action="{action}"', legacy)

    def test_readability_dispatch_uses_language_specific_coefficients(self):
        expected = {"en": 27.485, "de": 53.0, "fr": 49.65, "es": 72.135,
                    "it": 84.0, "pt": 69.485, "nl": 43.54}
        for language, score in expected.items():
            with self.subTest(language=language):
                analyzer = CorpusAnalyzer(CorpusConfig(language=language))
                actual, variant = analyzer.readability(10.0, 2.0)
                self.assertAlmostEqual(actual, score)
                self.assertEqual(variant, language_data.READABILITY[language]["name"])
                self.assertTrue(LANGUAGE_PROFILES[language].function_words)
                self.assertTrue(LANGUAGE_PROFILES[language].praesens_regex)
                self.assertTrue(LANGUAGE_PROFILES[language].praeteritum_regex)

    def test_percentage_units_and_number_separators(self):
        self.assertEqual(pct(12.5, "en"), "12.5%")
        self.assertEqual(pct(12.5, "generic"), "12.5%")
        for language in ("de", "fr", "es", "it", "pt", "nl"):
            with self.subTest(language=language):
                self.assertEqual(pct(12.5, language), "12,5 %")
        self.assertEqual(num(1234.5, "en"), "1,234.5")
        self.assertEqual(num(1234.5, "fr"), "1\u202f234,5")

    def test_project_identity_is_escaped_versioned_and_localized(self):
        from lixity import __version__
        from lixity.site import FUNDING_DETAILS_URL
        from lixity.ui.components import project_header, support_lixity_link

        for language in LOCALES:
            with self.subTest(language=language):
                labels = LANGUAGE_PROFILES[language].labels
                rendered = project_header('<img src=x onerror="alert(1)">', labels)
                self.assertIn(__version__, rendered)
                self.assertIn(labels["license_notice"], rendered)
                self.assertIn(labels["license_sales_notice"], rendered)
                self.assertIn(labels["license_terms"], rendered)
                self.assertIn(labels["license_text"], rendered)
                self.assertIn(labels["license_funding"], rendered)
                self.assertIn(labels["license_contact"], rendered)
                self.assertIn('href="https://github.com/mfahsold/lixity/blob/main/LICENSE"', rendered)
                self.assertIn(f'href="{FUNDING_DETAILS_URL}" hreflang="en"', rendered)
                self.assertIn(
                    'href="https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md'
                    '#when-to-talk-to-the-maintainer"', rendered,
                )
                self.assertIn("&lt;img", rendered)
                self.assertNotIn("<img", rendered)
                support = support_lixity_link(labels)
                self.assertIn(labels["support_lixity"], support)
                self.assertIn(f'href="{FUNDING_DETAILS_URL}" hreflang="en"', support)

    def test_cli_language_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            manuscript = Path(directory) / "sample.md"
            manuscript.write_text("## Chapter\n\nThe door is open.\n", encoding="utf-8")
            for settings, flags, expected in (({}, [], "en"), ({"language": "fr"}, [], "fr"),
                                               ({"language": "fr"}, ["--language", "en"], "en")):
                with self.subTest(settings=settings, flags=flags):
                    output = io.StringIO()
                    with patch("lixity.cli.load_project_config", return_value=settings), redirect_stdout(output):
                        self.assertEqual(main(["analyze", str(manuscript), "--json", *flags]), 0)
                    self.assertEqual(json.loads(output.getvalue())["meta"]["language"], expected)


def test_documented_claim_time_examples_parse_in_every_locale():
    """Every example in the claim-time hint must be accepted by the chronology."""
    from lixity.research.timeline import parse_period

    token = re.compile(r"\b\d{4}(?:-\d{2}-\d{2}|[–-]\d{4}|-\d{2})?\b")
    for language in LOCALES:
        hint = WORKSPACE_LABELS[language]["research_claim_time_hint"]
        examples = token.findall(hint)
        assert examples, language
        for example in examples:
            period, reason = parse_period(example)
            assert period is not None, (language, example, reason)


def test_cli_report_text_packs_share_keys_and_placeholders():
    """The terminal text packs stay parallel; placeholders must match keys."""
    from lixity.cli import CLI_TEXTS

    assert set(CLI_TEXTS["en"]) == set(CLI_TEXTS["de"])
    for key, english in CLI_TEXTS["en"].items():
        assert _template_fields(CLI_TEXTS["de"][key]) == _template_fields(english), key


def test_manuscript_review_codes_have_workspace_labels():
    """Every review state and displayed flag resolves to a workspace label."""
    from lixity.status import ManuscriptFlag, ManuscriptState

    def state_key(state: ManuscriptState) -> str:
        if state is ManuscriptState.UNAVAILABLE:
            return "manuscript_link_unavailable_anchor"
        return f"manuscript_link_{state.value}"

    displayed_flags = (
        ManuscriptFlag.SOURCE_CHANGED,
        ManuscriptFlag.CLAIM_CHANGED,
        ManuscriptFlag.CLAIM_WITHDRAWN,
    )
    for language in LOCALES:
        labels = WORKSPACE_LABELS[language]
        for state in ManuscriptState:
            key = state_key(state)
            assert labels.get(key, "").strip(), (language, state, key)
        for flag in displayed_flags:
            key = f"manuscript_link_{flag.value}"
            assert labels.get(key, "").strip(), (language, flag, key)


def test_count_labels_carry_singular_forms():
    """Every `{count}` template has a `_one` row across all seven locales."""
    for key, english in WORKSPACE_LABELS["en"].items():
        if "{count}" not in english or key.endswith("_one"):
            continue
        for language in LOCALES:
            assert f"{key}_one" in WORKSPACE_LABELS[language], (key, language)


def test_default_labels_cover_the_scene_pack():
    for key, value in analysis_labels_for("en").items():
        if key.startswith("scene_"):
            assert label(None, key) == value


def test_style_layer_groups_are_localized_across_all_locales():
    paragraphs, chapters = ParagraphProfiler(CorpusConfig(language="en")).profile_blocks(
        parse_markdown_blocks("## Chapter 1\n\nThis is a test paragraph with several words.\n")
    )
    for language in LOCALES:
        labels = LANGUAGE_PROFILES[language].labels
        rhythm = analysis_labels_for(language)["layer_group_rhythm"]
        voice = analysis_labels_for(language)["layer_group_voice"]
        grammar = analysis_labels_for(language)["layer_group_grammar"]
        assert rhythm.strip()
        assert voice.strip()
        assert grammar.strip()
        rendered = render_dashboard(chapters, paragraphs, controls=True, labels=labels, language_key=language)
        assert f'<optgroup label="{escape(rhythm)}">' in rendered, f"Missing {rhythm} in {language}"
        assert f'<optgroup label="{escape(voice)}">' in rendered, f"Missing {voice} in {language}"
        assert f'<optgroup label="{escape(grammar)}">' in rendered, f"Missing {grammar} in {language}"


# Dynamic key families populated from runtime/document data (e.g. GFM/Obsidian callouts).
_DYNAMIC_RUNTIME_KEY_PREFIXES = ("alert_title_",)

# Retained legacy keys kept for compatibility/test coverage; do not add new entries here.
_RETAINED_LEGACY_LABEL_KEYS = frozenset({
    "editor_bullet_list",
    "editor_numbered_list",
    "editor_task_list",
    "evidence_interaction",
    "evidence_pattern",
    "evidence_pattern_one",
    "evidence_show",
    "evidence_word",
    "evidence_word_one",
    "passage_research_decisions",
    "project_nav_nda",
    "project_nav_nda_help",
    "project_nav_publication",
    "project_nav_publication_help",
    "project_nav_structure",
    "project_nav_structure_help",
    "reading_passage_values",
    "reading_text_analysis",
    "research_claim_list",
    "research_claim_views",
    "research_comparison_limit",
    "research_draft_tag_manuscript",
    "research_evidence_current",
    "research_evidence_ids",
    "research_filter_claims_help",
    "research_filter_decisions_help",
    "research_filter_review_help",
    "research_ingest_heading",
    "review_intro",
    "review_passage_action",
    "review_passage_flagged",
    "selection_identifier",
    "speech_banner_desc",
    "speech_coqui_clear_instructions",
    "speech_coqui_runtime_hint",
    "speech_engine_reset",
    "speech_microphone_calib_done",
    "speech_microphone_calib_running",
    "speech_microphone_calib_snr",
    "speech_pronunciation_find",
    "speech_record_cta",
    "speech_record_ready",
    "speech_record_saved_success",
    "status_analysis_counts",
    "status_none_loaded",
    "welcome_fdr",
    "welcome_fdr_desc",
})


def test_no_orphaned_workspace_label_keys():
    """Every workspace label key must be referenced in src/lixity/ (including scoped/plural keys)."""
    src_root = Path(__file__).resolve().parent.parent / "src" / "lixity"
    corpus = "\n".join(
        path.read_text(encoding="utf-8", errors="ignore")
        for ext in ("*.py", "*.js")
        for path in sorted(src_root.rglob(ext))
        if "locales" not in path.parts and "vendor" not in path.parts
    )

    prefixes: set[str] = set()
    for pattern in (
        r'["\']([a-z][a-z0-9_]*_)["\']\s*\+',
        r'f["\']([a-z][a-z0-9_]*_)\{',
        r'`([a-z][a-z0-9_]*_)\$\{',
        r'scopedLabel\(\s*["\']([a-z][a-z0-9_]*_)["\']',
    ):
        prefixes.update(re.findall(pattern, corpus))

    suffixes: set[str] = set()
    for pattern in (
        r'\+\s*["\'](_[a-z][a-z0-9_]*)["\']',
        r'\}(_[a-z][a-z0-9_]*)["\']',
    ):
        suffixes.update(re.findall(pattern, corpus))

    def is_referenced(key: str) -> bool:
        if key in corpus or (key.endswith("_one") and key[:-4] in corpus):
            return True
        if key.startswith(_DYNAMIC_RUNTIME_KEY_PREFIXES):
            return True
        candidates = {key}
        for _ in range(2):
            candidates |= {
                candidate[len(prefix):]
                for candidate in candidates
                for prefix in prefixes
                if candidate.startswith(prefix) and len(candidate) > len(prefix)
            }
        expanded = set(candidates)
        for candidate in candidates:
            if candidate.endswith("_one"):
                expanded.add(candidate[:-4])
            for suffix in suffixes:
                if candidate.endswith(suffix) and len(candidate) > len(suffix):
                    expanded.add(candidate[: -len(suffix)])
        return any(candidate in corpus for candidate in expanded)

    all_keys = set(WORKSPACE_LABELS["en"])
    stale_allowlist = _RETAINED_LEGACY_LABEL_KEYS - all_keys
    assert not stale_allowlist, f"Remove deleted keys from _RETAINED_LEGACY_LABEL_KEYS: {sorted(stale_allowlist)}"

    orphaned = sorted(
        key for key in all_keys
        if key not in _RETAINED_LEGACY_LABEL_KEYS and not is_referenced(key)
    )
    assert not orphaned, f"Orphaned workspace label keys not referenced in src/lixity/: {orphaned}"
