"""Tests for configured manuscript terms/props and read-only occurrence derivation."""

from __future__ import annotations

import io
import json
import tempfile
import unicodedata
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from lixity.cli import main as cli_main
from lixity.config import read_explicit_project_config
from lixity.research import api
from lixity.research.repository import Repository
from lixity.site_export import prepare_site
from lixity.terms import _find_variant_spans
from tests.research_support import capture_research


class ManuscriptTermsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "project"
        self.root.mkdir()
        self.manuscript = self.root / "manuscript.md"
        self.manuscript.write_text(
            "## Chapter 1: Arrival\n\n"
            "Mira carried the brass compass and the old pocket-watch into the harbour.\n\n"
            "She walked down the Straße toward the lantern house.\n\n"
            "## Chapter 2: Departure\n\n"
            "At dawn the mariner's dial and the old pocket-watch lay on the chart table.\n",
            encoding="utf-8",
        )
        api.init(self.root, title="Synthetic Terms Project")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_profile_preview_compares_matches_without_saving(self) -> None:
        api.save_term_profile(self.root, "brass compass", aliases=["mariner's dial"])
        saved_config = read_explicit_project_config(self.root)
        digest = Repository(self.root).snapshot().digest
        result = api.review_manuscript_terms(self.root, self.manuscript, term="brass compass",
                                             draft_profile={"aliases": ["pocket-watch"]})
        groups = result["groups"]
        self.assertEqual({name: row["count"] for name, row in groups.items()},
                         {"added": 2, "removed": 1, "retained": 1})
        self.assertEqual(groups["removed"]["hits"][0]["quote"], "mariner's dial")
        self.assertEqual(read_explicit_project_config(self.root), saved_config)
        self.assertEqual(Repository(self.root).snapshot().digest, digest)

    def test_exact_exclusion_filters_one_hit_and_survives_profile_edits(self) -> None:
        from lixity.config import prepare_project_settings

        name = "old pocket-watch"
        preview = api.review_manuscript_terms(self.root, self.manuscript, term=name, draft_profile={})
        exclusion = preview["groups"]["added"]["hits"][0]["exclusion"]
        self.assertNotIn("quote", exclusion)
        prepare_project_settings(self.root, {"terms": {name: {"exclusions": [exclusion]}}}).commit()
        api.save_term_profile(self.root, name, case_sensitive=True)
        report = api.review_manuscript_terms(self.root, self.manuscript, term=name)
        self.assertEqual([hit["chapter"] for hit in report["occurrences"]], [2])
        self.assertNotIn("exclusions", report["terms"][0])
        self.manuscript.write_text(self.manuscript.read_text().replace("brass compass", "compass"))
        report = api.review_manuscript_terms(self.root, self.manuscript, term=name)
        self.assertEqual([hit["chapter"] for hit in report["occurrences"]], [1, 2])

    def test_preview_context_and_unique_exclusion_survive_a_paragraph_move(self) -> None:
        source = "## Aufbruch\n\nMira zahlt. Sie faltet den Beleg. Für die These fehlt ein Beleg.\n"
        self.manuscript.write_text(source)
        api.save_term_profile(self.root, "Beleg")
        preview = api.review_manuscript_terms(self.root, self.manuscript, term="Beleg",
                                             language="de", draft_profile={})
        first, second = preview["groups"]["retained"]["hits"]
        self.assertEqual(first["context_before"] + first["quote"] + first["context_after"],
                         "Sie faltet den Beleg.")
        self.assertEqual(second["context_before"] + second["quote"] + second["context_after"],
                         "Für die These fehlt ein Beleg.")
        self.assertNotIn("source_sha256", first["exclusion"])
        self.manuscript.write_text(source.replace("Mira zahlt.", "Noch ein Absatz.\n\nMira zahlt."))
        api.set_term_profiles(self.root, {"Beleg": {"exclusions": [first["exclusion"]]}})
        report = api.review_manuscript_terms(self.root, self.manuscript, term="Beleg", include_exclusions=True)
        self.assertEqual([item["start"] for item in report["occurrences"]], [second["exclusion"]["start"]])
        self.assertNotIn("exclusion_review", report["terms"][0])
        self.assertEqual(report["terms"][0]["exclusion_lines"], [5])
        self.assertEqual(report["terms"][0]["exclusions"][0]["start_line"], 3)
        self.assertNotIn("Mira zahlt", (self.root / "lixity.toml").read_text())

    def test_ambiguous_or_edited_exclusion_returns_to_review(self) -> None:
        source = "## Arrival\n\nMira pays.\n\nMira pays.\n"
        self.manuscript.write_text(source)
        original = api.review_manuscript_terms(self.root, self.manuscript, term="Mira", draft_profile={})
        first = original["groups"]["added"]["hits"][0]["exclusion"]
        self.assertEqual(first["source_sha256"], original["source_sha256"])
        profile = {"exclusions": [first]}
        api.set_term_profiles(self.root, {"Mira": profile})
        report = api.review_manuscript_terms(self.root, self.manuscript)
        self.assertEqual([row["start_line"] for row in report["occurrences"]], [5])
        for manuscript in (source + "\nThe door opens.\n", source.replace("pays", "leaves")):
            self.manuscript.write_text(manuscript)
            report = api.review_manuscript_terms(self.root, self.manuscript, include_exclusions=True)
            self.assertEqual(report["occurrence_count"], 2)
            self.assertEqual(report["terms"][0]["exclusion_review"], [0])
            preview = api.review_manuscript_terms(self.root, self.manuscript, term="Mira", draft_profile=profile)
            self.assertEqual(preview["exclusion_review"], [0])
            self.assertEqual(preview["exclusion_lines"], [None])
            self.assertEqual(preview["groups"]["retained"]["count"], 2)
        self.manuscript.write_text("## Arrival\n\nMira pays.\n")
        surviving = api.review_manuscript_terms(self.root, self.manuscript, include_exclusions=True)
        self.assertEqual(surviving["occurrence_count"], 1)
        self.assertEqual(surviving["terms"][0]["exclusion_review"], [0])
        other = self.root / "other.md"
        other.write_text(source)
        report = api.review_manuscript_terms(self.root, other, include_exclusions=True)
        self.assertEqual(report["occurrence_count"], 2)
        self.assertNotIn("exclusion_review", report["terms"][0])

    def test_term_profiles_persist_in_config_without_revising_archive(self) -> None:
        before_snapshot = Repository(self.root).snapshot()
        saved = api.save_term_profile(
            self.root,
            "brass compass",
            aliases=["mariner's dial"],
            scoped_alternatives=[
                {"term": "old pocket-watch", "chapters": [1], "note": "Before repair"}
            ],
        )
        self.assertEqual(saved["schema_version"], "research-terms-config-local/1")
        self.assertEqual([item["term"] for item in saved["terms"]], ["brass compass"])
        after_snapshot = Repository(self.root).snapshot()
        self.assertEqual(after_snapshot.digest, before_snapshot.digest)
        self.assertEqual(len(after_snapshot.revisions), len(before_snapshot.revisions))

        raw_cfg = read_explicit_project_config(self.root)
        self.assertIn("brass compass", raw_cfg["terms"])

        report = api.review_manuscript_terms(self.root, self.manuscript)
        self.assertEqual(report["schema_version"], "research-manuscript-terms-local/1")
        self.assertEqual(report["term_count"], 1)
        self.assertEqual(report["occurrence_count"], 4)

        by_chapter = {
            (occ["chapter_num"], occ["matched_form"]): occ
            for occ in report["occurrences"]
        }
        ch1_pref = by_chapter[(1, "brass compass")]
        self.assertEqual(ch1_pref["variant_kind"], "preferred")
        self.assertEqual(ch1_pref["flags"], [])

        ch1_scoped = by_chapter[(1, "old pocket-watch")]
        self.assertEqual(ch1_scoped["variant_kind"], "scoped_alternative")
        self.assertTrue(ch1_scoped["expected_in_chapter"])
        self.assertEqual(ch1_scoped["flags"], [])

        ch2_alias = by_chapter[(2, "mariner's dial")]
        self.assertEqual(ch2_alias["variant_kind"], "alias")
        self.assertEqual(ch2_alias["flags"], [])

        ch2_out = by_chapter[(2, "old pocket-watch")]
        self.assertEqual(ch2_out["variant_kind"], "out_of_scope_alternative")
        self.assertFalse(ch2_out["expected_in_chapter"])
        self.assertIn("out_of_scope_alternative", ch2_out["flags"])

        deleted = api.delete_term_profile(self.root, "brass compass")
        self.assertEqual(deleted["terms"], [])

    def test_overlapping_terms_and_unicode_ambiguity_are_explicitly_flagged(self) -> None:
        api.set_term_profiles(
            self.root,
            {
                "brass compass": {"aliases": []},
                "compass": {"aliases": []},
                "STRASSE": {"aliases": []},
            },
        )
        report = api.review_manuscript_terms(self.root, self.manuscript)
        occurrences = report["occurrences"]

        overlaps = [occ for occ in occurrences if "overlapping_term" in occ["flags"]]
        self.assertEqual(len(overlaps), 2)
        self.assertEqual({occ["term"] for occ in overlaps}, {"brass compass", "compass"})
        for occ in overlaps:
            self.assertTrue(occ["overlapping_terms"])

        unicode_flagged = [occ for occ in occurrences if "unicode_ambiguity" in occ["flags"]]
        self.assertEqual(len(unicode_flagged), 1)
        self.assertEqual(unicode_flagged[0]["term"], "STRASSE")
        self.assertEqual(unicode_flagged[0]["anchor"]["quote"], "Straße")
        self.assertIn("unicode_casefold_length", unicode_flagged[0]["ambiguity_reasons"])

    def test_cli_ambiguity_summary_groups_existing_flags_and_shows_first_lines(self) -> None:
        self.manuscript.write_text(
            "## Chapter 1: Arrival\n\n"
            "Mira carried a brass compass.\n\n"
            "The brass compass was intact.\n\n"
            "## Chapter 2: Departure\n\n"
            "The brass compass lay next to the lantern.\n",
            encoding="utf-8",
        )
        api.set_term_profiles(self.root, {"brass compass": {}, "compass": {}, "lantern": {}})
        command = ("terms", "--project", str(self.root), str(self.manuscript), "--ambiguity-summary")
        status, output, errors = capture_research(*command, "--json")
        self.assertEqual((status, errors), (0, ""))
        summary = json.loads(output)
        default = api.review_manuscript_terms(self.root, self.manuscript)
        self.assertEqual(summary["schema_version"], "research-terms-ambiguity-local/1")
        self.assertEqual(summary["source_sha256"], default["source_sha256"])
        self.assertEqual(summary["snapshot"], default["snapshot"])
        self.assertEqual(summary["ambiguous_count"], 6)
        self.assertNotIn("occurrences", summary)
        self.assertEqual(
            [(row["term"], row["chapter"], row["ambiguous_count"], row["first_line"]) for row in summary["groups"]],
            [("brass compass", 1, 2, 3), ("brass compass", 2, 1, 9), ("compass", 1, 2, 3), ("compass", 2, 1, 9)],
        )
        status, output, errors = capture_research(*command, "--term", "compass", "--format", "table")
        self.assertEqual((status, errors), (0, ""))
        self.assertIn("3 flagged", output)
        self.assertIn("First line", output)
        self.assertIn("Departure", output)
        self.assertNotIn("brass compass", output)

    def test_cli_ambiguity_summary_reports_unavailable_measurement(self) -> None:
        command = ("terms", "--project", str(self.root), str(self.manuscript), "--ambiguity-summary", "--json")
        status, output, errors = capture_research(*command)
        self.assertEqual((status, errors), (0, ""))
        self.assertEqual(json.loads(output)["ambiguous_count"], 0)

        self.manuscript.unlink()
        status, output, errors = capture_research(*command)
        self.assertEqual((status, errors), (0, ""))
        summary = json.loads(output)
        self.assertEqual(summary["source_state"], "missing")
        self.assertIsNone(summary["ambiguous_count"])
        self.assertEqual(summary["groups"], [])

    def test_nfc_paragraph_skips_unicode_probe_only_for_absent_targets(self) -> None:
        with patch("lixity.terms.unicodedata.normalize", wraps=unicodedata.normalize) as normalize:
            self.assertEqual(_find_variant_spans("Die Straße war leer.", "Kompass", case_sensitive=False), [])
            normalize.assert_not_called()
        street, = _find_variant_spans("Die Straße war leer.", "Strasse", case_sensitive=False)
        self.assertEqual(street, (4, 10, ["unicode_normalization", "unicode_casefold_length"]))
        decomposed, = _find_variant_spans("Eine Mu\u0308hle stand dort.", "Mühle", case_sensitive=True)
        self.assertEqual(decomposed, (5, 11, ["unicode_normalization"]))

    def test_terms_keep_visible_link_text_and_ignore_hidden_markdown(self) -> None:
        paragraph = "🧭 [Mu\u0308hle](https://phantom.invalid) and a lantern. `phantom` ![phantom](phantom.png)"
        self.manuscript.write_text(f"## Arrival\n\n{paragraph}\n\n[ref]: https://phantom.invalid\n", encoding="utf-8")
        api.set_term_profiles(self.root, {"Mühle": {"aliases": ["phantom"]}, "lantern": {}})
        hits = api.review_manuscript_terms(self.root, self.manuscript)["occurrences"]
        self.assertEqual([hit["quote"] for hit in hits], ["Mu\u0308hle", "lantern"])
        self.assertIn("unicode_normalization", hits[0]["ambiguity_reasons"])
        for hit in hits:
            self.assertEqual(paragraph[hit["start"]:hit["end"]], hit["quote"])

    def test_scoped_dossier_keeps_overlap_evidence_without_other_rows(self) -> None:
        dossier = api.create_dossier(self.root, title="Object", body="A synthetic prop.")
        dossier_id = dossier["dossier_id"]
        api.set_term_profiles(self.root, {
            "brass compass": {"dossier_id": dossier_id},
            "compass": {},
        })
        full = api.review_manuscript_terms(self.root, self.manuscript)
        scoped = api.review_manuscript_terms(self.root, self.manuscript, dossier_id=dossier_id)
        self.assertEqual(scoped["dossier_id"], dossier_id)
        self.assertEqual(scoped["occurrences"], [hit for hit in full["occurrences"] if hit["dossier_id"] == dossier_id])
        self.assertEqual([profile["term"] for profile in scoped["terms"]], ["brass compass"])
        self.assertEqual(scoped["occurrences"][0]["overlapping_terms"], ["compass"])

    def test_dossier_manuscript_evidence_matches_review_ambiguity_for_overlapping_terms(self) -> None:
        dossier = api.create_dossier(self.root, title="Object", body="A synthetic prop.")
        dossier_id = dossier["dossier_id"]
        api.set_term_profiles(self.root, {
            "brass compass": {"dossier_id": dossier_id},
            "compass": {},
        })

        review = api.review_manuscript_terms(self.root, self.manuscript)
        scoped_review = api.review_manuscript_terms(self.root, self.manuscript, dossier_id=dossier_id)
        evidence = api.dossier_manuscript_evidence(self.root, dossier_id, manuscript=self.manuscript)

        self.assertEqual([item["term"] for item in evidence["terms"]], ["brass compass"])
        self.assertEqual(evidence["terms"], scoped_review["terms"])
        self.assertEqual(evidence["term_occurrences"], scoped_review["occurrences"])
        self.assertEqual(evidence["terms"][0]["ambiguous_count"], 1)

        review_hit = next(hit for hit in review["occurrences"] if hit["term"] == "brass compass")
        dossier_hit = evidence["term_occurrences"][0]
        for field in ("ambiguous", "ambiguity_reasons", "flags", "overlapping_terms"):
            self.assertEqual(dossier_hit[field], review_hit[field])
        self.assertTrue(dossier_hit["ambiguous"])
        self.assertEqual(dossier_hit["overlapping_terms"], ["compass"])
        self.assertIn("overlapping_term", dossier_hit["flags"])

        missing = api.dossier_manuscript_evidence(self.root, dossier_id, manuscript=self.root / "missing.md")
        self.assertFalse(missing["manuscript_available"])
        self.assertEqual(missing["term_occurrences"], [])
        self.assertEqual([item["term"] for item in missing["terms"]], ["brass compass"])
        self.assertEqual(missing["terms"][0]["occurrence_count"], 0)
        self.assertEqual(missing["terms"][0]["ambiguous_count"], 0)

    def test_cli_terms_and_site_export_include_manuscript_terms(self) -> None:
        set_buf = io.StringIO()
        with redirect_stdout(set_buf):
            code = cli_main(
                [
                    "research",
                    "terms",
                    "--project",
                    str(self.root),
                    "--set-term",
                    "brass compass",
                    "--aliases",
                    "mariner's dial",
                    "--scoped-alternative",
                    "old pocket-watch:1",
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(code, 0)
        set_payload = json.loads(set_buf.getvalue())
        self.assertEqual(set_payload["schema_version"], "research-terms-config-local/1")

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(
                [
                    "research",
                    "terms",
                    "--project",
                    str(self.root),
                    "--manuscript",
                    str(self.manuscript),
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["occurrence_count"], 4)
        self.assertEqual(payload["out_of_scope_count"], 1)

        text_buf = io.StringIO()
        with redirect_stdout(text_buf):
            code = cli_main(
                [
                    "research",
                    "terms",
                    "--project",
                    str(self.root),
                    "--manuscript",
                    str(self.manuscript),
                    "--format",
                    "text",
                ]
            )
        self.assertEqual(code, 0)
        self.assertIn("brass compass", text_buf.getvalue())

        bundle = prepare_site(self.root, manuscript=self.manuscript, include_research=True)
        site_html = bundle.files["index.html"].decode("utf-8")
        self.assertIn("/api/research/manuscript-terms", site_html)

    def test_strict_word_boundaries_hyphen_matching(self) -> None:
        manuscript = self.root / "hyphen_test.md"
        manuscript.write_text(
            "## Chapter 1: Codes\n\n"
            "The agent RM entered RM-CURIA-084 into the registry.\n"
            "Later, rm was seen near CURIA-RM-084.\n",
            encoding="utf-8",
        )

        # 1. Default (strict_boundaries=None, case_sensitive=True) -> strict hyphen boundaries
        api.save_term_profile(
            self.root,
            "RM",
            case_sensitive=True,
            strict_boundaries=None,
        )
        report = api.review_manuscript_terms(self.root, manuscript)
        self.assertEqual(report["occurrence_count"], 1)
        self.assertEqual(report["occurrences"][0]["matched_form"], "RM")

        # 2. Legacy override (strict_boundaries=False, case_sensitive=True) -> hyphen is boundary
        api.save_term_profile(
            self.root,
            "RM",
            case_sensitive=True,
            strict_boundaries=False,
        )
        report = api.review_manuscript_terms(self.root, manuscript)
        self.assertEqual(report["occurrence_count"], 3)

        # 3. Default case-insensitive (strict_boundaries=None, case_sensitive=False) -> legacy
        api.save_term_profile(
            self.root,
            "RM",
            case_sensitive=False,
            strict_boundaries=None,
        )
        report = api.review_manuscript_terms(self.root, manuscript)
        self.assertEqual(report["occurrence_count"], 4)

        # 4. Strict override on case-insensitive (strict_boundaries=True, case_sensitive=False)
        api.save_term_profile(
            self.root,
            "RM",
            case_sensitive=False,
            strict_boundaries=True,
        )
        report = api.review_manuscript_terms(self.root, manuscript)
        self.assertEqual(report["occurrence_count"], 2)

        # 5. CLI flag verification: BooleanOptionalAction
        # --strict-boundaries sets true
        cli_buf = io.StringIO()
        with redirect_stdout(cli_buf):
            code = cli_main(
                [
                    "research",
                    "terms",
                    "--project",
                    str(self.root),
                    "--set-term",
                    "RM",
                    "--case-sensitive",
                    "--strict-boundaries",
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(code, 0)
        cfg = read_explicit_project_config(self.root)
        self.assertIs(cfg["terms"]["RM"]["strict_boundaries"], True)

        # --no-strict-boundaries sets false
        with redirect_stdout(cli_buf):
            code = cli_main(
                [
                    "research",
                    "terms",
                    "--project",
                    str(self.root),
                    "--set-term",
                    "RM",
                    "--case-sensitive",
                    "--no-strict-boundaries",
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(code, 0)
        cfg = read_explicit_project_config(self.root)
        self.assertIs(cfg["terms"]["RM"]["strict_boundaries"], False)

        # omitting flag leaves strict_boundaries as None (omitted from config dump)
        with redirect_stdout(cli_buf):
            code = cli_main(
                [
                    "research",
                    "terms",
                    "--project",
                    str(self.root),
                    "--set-term",
                    "RM",
                    "--case-sensitive",
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(code, 0)
        cfg = read_explicit_project_config(self.root)
        self.assertNotIn("strict_boundaries", cfg["terms"]["RM"])

    def test_term_compound_matching(self) -> None:
        compound_ms = self.root / "compounds.md"
        compound_ms.write_text(
            "## Chapter 1\n\n"
            "Er fand den Kupferkompass und die Kompassnadel. Ein Kompass war nützlich.\n",
            encoding="utf-8",
        )
        # Default: match_compounds is False -> only standalone "Kompass" matches
        api.save_term_profile(self.root, "Kompass", match_compounds=False)
        report_default = api.review_manuscript_terms(self.root, compound_ms)
        self.assertEqual(report_default["occurrence_count"], 1)
        self.assertEqual(report_default["occurrences"][0]["quote"], "Kompass")

        # Enabled: match_compounds is True -> matches Kupferkompass, Kompassnadel, Kompass
        api.save_term_profile(self.root, "Kompass", match_compounds=True)
        report_compounds = api.review_manuscript_terms(self.root, compound_ms)
        self.assertEqual(report_compounds["occurrence_count"], 3)
        quotes = {occ["quote"] for occ in report_compounds["occurrences"]}
        self.assertEqual(quotes, {"Kupferkompass", "Kompassnadel", "Kompass"})
        compound_hits = [occ for occ in report_compounds["occurrences"] if "compound_match" in occ["flags"]]
        self.assertEqual(len(compound_hits), 2)

        # CLI flag --match-compounds sets it
        cli_buf = io.StringIO()
        with redirect_stdout(cli_buf):
            code = cli_main(
                [
                    "research",
                    "terms",
                    "--project",
                    str(self.root),
                    "--set-term",
                    "Kompass",
                    "--match-compounds",
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(code, 0)
        cfg = read_explicit_project_config(self.root)
        self.assertIs(cfg["terms"]["Kompass"]["match_compounds"], True)


if __name__ == "__main__":
    unittest.main()
