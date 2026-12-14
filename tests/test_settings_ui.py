"""Settings and scientific UI contracts independent of browser presentation."""

import html
import re
import unittest

from lixity.language import LANGUAGE_CHOICES, get_language_profile
from lixity.pipeline import analyze_document, resolve_document_config
from lixity.project_identity import manuscript_identity_check
from lixity.style_fingerprint import FingerprintThresholds
from lixity.ui import render_dashboard
from lixity.ui.components import analysis_language_options
from lixity.ui.settings import settings_form
from lixity.workspace_labels import WORKSPACE_LABELS
from tests.locales import LOCALES
from tests.support import HtmlControls, labels_for


def settings_markup(locale="en", **options):
    return settings_form(labels_for(locale), "Synthetic project", locale,
                         [(code, code) for code in LANGUAGE_CHOICES],
                         FingerprintThresholds(), **options)


class TestSettingsUi(unittest.TestCase):
    def test_audio_guidance_separates_reference_phonetics_and_delivery_capabilities(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                labels = WORKSPACE_LABELS[locale]
                self.assertIn("VoiceDesign", labels["speech_design_hint"])
                for key in ("speech_reference_hint", "speech_direction_hint", "speech_instructions"):
                    self.assertTrue(labels[key])
                    self.assertNotIn("Qwen Base", labels[key])
                    self.assertNotIn("CustomVoice", labels[key])
                self.assertTrue(labels["speech_instructions_export_only"])
                self.assertTrue(labels["speech_prosody_inherit"])
                self.assertIn("Vogel=", labels["speech_phonemes_help"])
                self.assertTrue(labels["speech_model_preset_hint"])
                self.assertTrue(labels["speech_worker_match"])
        self.assertIn("not guaranteed", WORKSPACE_LABELS["en"]["speech_direction_hint"])
        self.assertIn("nicht garantiert", WORKSPACE_LABELS["de"]["speech_direction_hint"])
        self.assertIn("Deutsch sprechen", WORKSPACE_LABELS["de"]["speech_model_preset_hint"])
        self.assertIn("Muttersprache", WORKSPACE_LABELS["de"]["speech_model_preset_hint"])
        self.assertIn("beschäftigt", WORKSPACE_LABELS["de"]["speech_worker_match"])

    def test_analysis_language_control_names_its_manuscript_scope(self):
        rendered = settings_markup()
        control_label = rendered.split('<label for="set-language">', 1)[1].split('</label>', 1)[0]
        self.assertIn("Manuscript language", control_label)
        self.assertIn("interface language", rendered.split('id="set-language-help">', 1)[1].split('</p>', 1)[0])

    def test_analysis_language_options_share_the_engine_codes_and_localize_special_choices(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                labels = labels_for(locale)
                options = dict(analysis_language_options(labels))
                self.assertEqual(tuple(options), LANGUAGE_CHOICES)
                self.assertEqual(options["auto"], labels["settings_language_auto"])
                self.assertEqual(options["generic"], labels["settings_language_generic"])
                self.assertEqual(options[locale], get_language_profile(locale).name)

    def test_german_threshold_default_uses_a_localized_note_and_a_machine_value(self):
        rendered = settings_markup("de")
        self.assertIn('id="set-fdr-q" value="0.05"', rendered)
        self.assertIn('id="set-fdr-q-help">Standard: 0,05</p>', rendered)

    def test_genre_profile_control_offers_the_engine_corridors(self):
        from lixity.corridors import GENRE_CORRIDOR_KEYS
        from lixity.models import CorpusConfig

        rendered = settings_markup(
            author_setting_enabled=True, project_token="a" * 64,
            corpus_config=CorpusConfig(genre_corridor="literary"),
        )
        self.assertIn('id="settings-genre"', rendered)
        self.assertIn('id="set-genre-corridor"', rendered)
        self.assertIn('data-initial="literary"', rendered)
        self.assertIn('<option value="literary" selected>', rendered)
        for key in GENRE_CORRIDOR_KEYS:
            self.assertIn(f'<option value="{key}"', rendered)

    def test_project_details_and_analysis_controls_have_separate_accessible_groups(self):
        rendered = settings_markup(author_setting_enabled=True, project_token="a" * 64)
        controls = HtmlControls(rendered)
        for identifier in ("settings-project-details", "settings-analysis"):
            self.assertEqual(controls.elements[identifier]["tag"], "fieldset")
        project = rendered.split('id="settings-project-details"', 1)[1].split('</fieldset>', 1)[0]
        analysis = rendered.split('id="settings-analysis"', 1)[1].split('</fieldset>', 1)[0]
        self.assertIn('id="set-title"', project)
        self.assertIn('id="set-author-name"', project)
        self.assertNotIn('id="set-language"', project)
        self.assertIn('id="set-language"', analysis)
        self.assertIn('id="settings-thresholds"', analysis)
        self.assertIn('id="set-save-analysis-defaults"', analysis)
        self.assertIn('id="save-analysis-defaults-help"', analysis)

    def test_missing_manuscript_values_are_explicit_beside_project_values(self):
        checks = manuscript_identity_check("## One\n\nA bird crosses the garden.\n",
                                           "Synthetic project", "Synthetic Writer")
        for locale, missing in (("en", "Not automatically found in manuscript"),
                                ("de", "Nicht automatisch im Manuskript gefunden")):
            with self.subTest(locale=locale):
                rendered = settings_markup(locale, project_author="Synthetic Writer", identity_check=checks)
                identity = rendered.split('id="project-identity-check"', 1)[1].split('</section>', 1)[0]
                self.assertEqual(identity.count(html.escape(missing)), 2)
                self.assertIn('Project setting: Synthetic project' if locale == "en"
                              else 'Projektangabe: Synthetic project', identity)
                self.assertIn('Project setting: Synthetic Writer' if locale == "en"
                              else 'Projektangabe: Synthetic Writer', identity)
                self.assertEqual(identity.count(html.escape(labels_for(locale)["project_identity_manuscript"]) + ": "), 2)

    def test_unavailable_comparisons_explain_the_missing_side_without_claiming_absence(self):
        missing_project = manuscript_identity_check("# Synthetic project\nby Synthetic Writer\n", "Synthetic project", "")
        rendered = settings_markup(project_author="", identity_check=missing_project)
        identity = rendered.split('id="project-identity-check"', 1)[1].split('</section>', 1)[0]
        self.assertIn("Enter an author name above to compare it with the manuscript.", identity)
        self.assertIn("Manuscript value: Synthetic Writer", identity)
        unloaded = manuscript_identity_check(None, "Synthetic project", "Synthetic Writer")
        rendered = settings_markup(project_author="Synthetic Writer", identity_check=unloaded)
        identity = rendered.split('id="project-identity-check"', 1)[1].split('</section>', 1)[0]
        self.assertEqual(identity.count("Manuscript text is unavailable; comparison cannot run yet."), 2)
        self.assertNotIn("Not automatically found", identity)

    def test_unsupported_and_unknown_identity_values_do_not_look_missing(self):
        for status, diagnosis in (("unsupported", "Not available for comparison"),
                                  ("future-status", "Not available for comparison")):
            with self.subTest(status=status):
                checks = {"title": {"status": status, "value": None}}
                rendered = settings_markup(identity_check=checks)
                title = re.split(r'<dt\b[^>]*>Title</dt><dd>', rendered, maxsplit=1)[1].split('</dd>', 1)[0]
                self.assertIn("Manuscript value: " + diagnosis, title)
                self.assertNotIn("Not automatically found", title)

    def test_malformed_project_author_does_not_blame_the_manuscript_or_claim_no_setting(self):
        checks = manuscript_identity_check("## One\n\nA bird crosses the garden.\n",
                                           "Synthetic project", ["Synthetic Writer"])
        rendered = settings_markup(project_author="", identity_check=checks)
        author = re.split(r'<dt\b[^>]*>Author name</dt><dd>', rendered, maxsplit=1)[1].split('</dd>', 1)[0]
        self.assertIn("Project setting: Not available for comparison", author)
        self.assertIn("Manuscript value: Not available for comparison", author)
        self.assertNotIn("Not entered", author)
        self.assertNotIn("Not automatically found", author)

    def test_analysis_controls_describe_their_scope_in_each_locale(self):
        for language in LOCALES:
            with self.subTest(language=language):
                rendered = settings_markup(language)
                controls = HtmlControls(rendered)
                self.assertIn("settings-scope-help", controls.elements)
                self.assertIn("set-language-help", controls.elements)
                for identifier in ("set-language", "set-z-mild", "set-z-strong", "set-fdr-q",
                                   "set-fdr-method", "set-dim-threshold", "set-flag-min-sev"):
                    described = controls.elements[identifier]["aria-describedby"].split()
                    self.assertIn("settings-scope-help", described)
                    self.assertTrue(all(reference in controls.elements for reference in described))
                self.assertIn("set-language-help", controls.elements["set-language"]["aria-describedby"].split())
                self.assertIn(html.escape(labels_for(language)["settings_language_hint"]), rendered)

    def test_project_persistence_help_requires_the_save_capability(self):
        for language in LOCALES:
            for enabled in (False, True):
                with self.subTest(language=language, enabled=enabled):
                    rendered = settings_markup(language, author_setting_enabled=enabled)
                    controls = HtmlControls(rendered)
                    self.assertEqual("settings-project-save-help" in controls.elements, enabled)
                    if enabled:
                        self.assertIn(html.escape(labels_for(language)["settings_project_save_hint"]), rendered)

    def test_saving_analysis_defaults_is_unchecked_and_requires_a_bound_project(self):
        for language in LOCALES:
            for enabled, token in ((False, ""), (True, ""), (False, "a" * 64), (True, "a" * 64)):
                with self.subTest(language=language, enabled=enabled, token=bool(token)):
                    controls = HtmlControls(settings_markup(
                        language, author_setting_enabled=enabled, project_token=token,
                    ))
                    field = controls.inputs.get("set-save-analysis-defaults")
                    self.assertIsNotNone(field)
                    self.assertNotIn("checked", field)
                    self.assertEqual("disabled" in field, not (enabled and token))
                    self.assertIn("save-analysis-defaults-help", field["aria-describedby"].split())

    def test_author_setting_requires_an_explicit_active_project_capability(self):
        author = 'Synthetic Writer "<img src=x onerror=alert(1)>"'
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                rendered = settings_markup(project_author=author, author_setting_enabled=enabled)
                controls = HtmlControls()
                controls.feed(rendered)
                field = controls.inputs["set-author-name"]
                self.assertEqual(field["value"], author)
                self.assertEqual(field["maxlength"], "500")
                self.assertEqual("disabled" in field, not enabled)
                self.assertIn("set-author-name", controls.labels)
                self.assertIn("aria-describedby", field)
                self.assertNotIn('<img src=x onerror=alert(1)>', rendered)

    def test_identity_check_statuses_are_localized_and_values_are_inert(self):
        for language, labels in WORKSPACE_LABELS.items():
            for status in ("matched", "mismatch", "missing", "unsupported", "unavailable"):
                with self.subTest(language=language, status=status):
                    checks = {key: {"status": status, "value": '<script>synthetic()</script>',
                                    "source": 'metadata "<img src=x>"'}
                              for key in ("title", "author_name")}
                    rendered = settings_markup(language, project_author="Synthetic Writer",
                                               identity_check=checks, author_setting_enabled=True)
                    self.assertIn(f'data-identity-status="{status}"', rendered)
                    self.assertIn(html.escape(labels["project_identity_" + status]), rendered)
                    self.assertNotIn('<script>synthetic()</script>', rendered)
                    self.assertIn('&lt;script&gt;synthetic()&lt;/script&gt;', rendered)
                    self.assertIn(html.escape(labels["project_identity_hint"]), rendered)

    def test_artifact_links_reject_executable_url_schemes(self):
        for href in ("javascript:alert(1)", "java\nscript:alert(1)", "data:text/html,bad"):
            with self.subTest(href=href):
                rendered = render_dashboard([], [], artifacts=[{"name": "Sample", "href": href}])
                artifacts = rendered.split('<div class="artifacts">', 1)[1].split('</section>', 1)[0]
                self.assertNotIn('<a ', artifacts)
        rendered = render_dashboard([], [], artifacts=[{"name": "Sample", "href": "exports/book.pdf"}])
        self.assertIn('href="exports/book.pdf"', rendered)

    def test_chapter_matrix_explains_every_column_in_each_language(self):
        text = "## One\n\nI walk. I see the rain.\n\n## Two\n\nThe door was closed.\n"
        config, _language = resolve_document_config(text)
        result = analyze_document(text, config, FingerprintThresholds())
        for language in LOCALES:
            with self.subTest(language=language):
                labels = get_language_profile(language).labels
                rendered = render_dashboard(result.chapters, result.paragraphs,
                                            fingerprint=result.fingerprint, labels=labels,
                                            language_key=language)
                matrix = rendered.split('id="matrix">', 1)[1].split('</thead>', 1)[0]
                self.assertEqual(matrix.count('scope="col"'), 9)
                self.assertEqual(matrix.count('data-help='), 9)
                self.assertNotIn('help_chapter_', matrix)

    def test_settings_language_matches_analysis_unless_explicitly_overridden(self):
        for language in ("en", "de", "fr", "generic"):
            rendered = render_dashboard([], [], controls=True, language_key=language)
            self.assertIn(f'<option value="{language}" selected>', rendered)
        rendered = render_dashboard([], [], controls=True, language_key="de", current_language="auto")
        self.assertIn('<option value="auto" selected>', rendered)

    def test_controls_have_one_nda_workflow_and_shared_groups(self):
        rendered = render_dashboard([], [], controls=True, enabled_actions=("nda-draft",))
        self.assertEqual(rendered.count('id="nda-name"'), 1)
        self.assertNotIn('data-action="nda"', rendered)
        self.assertEqual(rendered.count('id="nda-draft-form"'), 1)
        self.assertNotIn('id="nda-add-btn"', rendered)
        self.assertIn('class="settings-form ctl-group"', rendered)

    def test_localized_settings_keep_machine_readable_number_values(self):
        for language in LOCALES:
            with self.subTest(language=language):
                rendered = settings_markup(language)
                controls = HtmlControls()
                controls.feed(rendered)
                self.assertEqual(len(controls.numbers), 4)
                for field in controls.numbers:
                    self.assertNotIn(",", field["value"])
                    self.assertGreater(float(field["value"]), 0)
                    self.assertIn(field["id"], controls.labels)
                    self.assertIn("aria-describedby", field)
                self.assertIn('id="settings-form"', rendered)

    def test_matrix_marks_only_the_core_fdr_set(self):
        long_one = "I walk through the rain and I see the lights of the street. " * 9
        long_two = "The house was sold and the door was closed before the night came again. " * 9
        text = f"## One\n\n{long_one}\n\n## Two\n\n{long_two}\n"
        config, language = resolve_document_config(text, "en")
        result = analyze_document(text, config, FingerprintThresholds())
        result.fingerprint.fdr_flagged = {1: ["asl"]}
        rendered = render_dashboard(result.chapters, result.paragraphs, metrics=result.metrics,
                                    fingerprint=result.fingerprint, labels=language.labels)
        self.assertEqual(len(re.findall(r'class="fdr-marker"', rendered)), 1)
        self.assertIn('id="heatmap-fdr-only"', rendered)
        self.assertIn("Normal model: expected threshold exceedances", rendered)
        self.assertIn("Cliff", rendered)

    def test_color_legend_does_not_misrepresent_configured_threshold(self):
        long_one = "I walk through the rain and I see the lights of the street. " * 9
        long_two = "The house was sold and the door was closed before the night came. " * 9
        text = f"## One\n\n{long_one}\n\n## Two\n\n{long_two}\n"
        config, language = resolve_document_config(text, "en")
        result = analyze_document(text, config, FingerprintThresholds(z_mild=1.5))
        rendered = render_dashboard(result.chapters, result.paragraphs, metrics=result.metrics,
                                    fingerprint=result.fingerprint, labels=language.labels,
                                    language_key="en")
        legend = rendered.split('class="z-legend"', 1)[1].split("</div>", 1)[0]
        self.assertIn("Below typical", legend)
        self.assertIn("Above typical", legend)
        method = rendered.split('class="panel-disclosure heatmap-method"', 1)[1].split("</details>", 1)[0]
        self.assertIn('±2.5', method)
        self.assertIn('|z*| ≥ 1.5', method)

    def test_editorial_threshold_presets_round_trip_and_render_selected_state(self):
        from lixity.config import resolve_thresholds
        from lixity.style_fingerprint import THRESHOLD_PRESETS

        for preset_name, expected in THRESHOLD_PRESETS.items():
            with self.subTest(preset=preset_name):
                built = FingerprintThresholds.from_preset(preset_name)
                self.assertEqual(built.preset_name(), preset_name)
                resolved = resolve_thresholds(preset=preset_name, use_project_config=False)
                self.assertEqual(resolved, built)
                for key, value in expected.items():
                    self.assertEqual(getattr(built, key), value)
                rendered = settings_form(
                    labels_for("en"), "Synthetic project", "en",
                    [(code, code) for code in LANGUAGE_CHOICES], built,
                )
                self.assertIn(f'<option value="{preset_name}" selected>', rendered)
        overridden = resolve_thresholds(z_mild=2.2, preset="developmental", use_project_config=False)
        self.assertEqual(overridden.z_mild, 2.2)
        self.assertEqual(overridden.z_strong, 4.0)
        self.assertEqual(overridden.preset_name(), "custom")
        custom_rendered = settings_form(
            labels_for("en"), "Synthetic project", "en",
            [(code, code) for code in LANGUAGE_CHOICES], overridden,
        )
        self.assertIn('<option value="custom" selected>', custom_rendered)
