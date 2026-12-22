"""Native research CLI revision modes preserve the existing entity commands."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lixity.research import api, cli
from tests.research_support import parse_research_args


class TestResearchRevisionCli(unittest.TestCase):
    parse = staticmethod(parse_research_args)

    def run_json(self, *args: str) -> tuple[int, dict]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = cli.run(self.parse(*args))
        return status, json.loads(output.getvalue())

    def test_dossier_edit_export_selectors_share_current_and_historical_drafts(self):
        from tests.research_support import capture_research, retained_files, revise_record

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "project"
            api.init(project, title="Synthetic export aliases")
            identifier = api.create_dossier(project, "Notes", "Original body.")["dossier_id"]
            revise_record(project, "dossier", identifier, {"body": "Current body."})
            before = retained_files(project)
            for command in ("dossier", "dossiers"):
                selectors = ((identifier,), ("--dossier-id", identifier), ("show", identifier), ("inspect", identifier))
                for index, selector in enumerate(selectors):
                    for revision in (None, 1):
                        with self.subTest(command=command, selector=selector, revision=revision):
                            target = Path(directory) / f"{command}-{index}-{revision}.md"
                            flags = () if revision is None else ("--revision", str(revision))
                            status, output, errors = capture_research(
                                command, *selector, "--project", str(project), "--export-edit", str(target), *flags)
                            self.assertEqual((status, errors), (0, ""))
                            self.assertEqual(json.loads(output), {
                                "schema_version": "research-dossier-edit-export-local/1",
                                "record_id": identifier, "output": str(target.absolute())})
                            self.assertEqual(target.read_text(encoding="utf-8"),
                                             api.export_dossier_edit(project, identifier, revision=revision))
                            self.assertEqual(retained_files(project), before)
                            exported = target.read_bytes()
                            status, output, errors = capture_research(
                                command, *selector, "--project", str(project), "--export-edit", str(target), *flags)
                            self.assertEqual((status, output), (1, ""))
                            self.assertTrue(errors)
                            self.assertEqual(target.read_bytes(), exported)
                            self.assertEqual(retained_files(project), before)

    def test_dossier_export_verbs_keep_explicit_mode_and_mutation_guards(self):
        from tests.research_support import capture_research, retained_files

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "project"
            api.init(project, title="Synthetic export guards")
            identifier = api.create_dossier(project, "Notes", "Original body.")["dossier_id"]
            before = retained_files(project)
            target = Path(directory) / "draft.md"
            for verb in ("show", "inspect"):
                for flags in (("--inspect",), ("--history",), ("--prepare",),
                              ("--update", "--latest", "--change-kind", "correction", "--reason", "Synthetic edit"),
                              ("--body", "Changed body.")):
                    with self.subTest(verb=verb, flags=flags):
                        status, output, errors = capture_research(
                            "dossier", verb, identifier, "--project", str(project), "--export-edit", str(target), *flags)
                        self.assertEqual((status, output), (1, ""))
                        self.assertTrue(errors)
                        self.assertFalse(target.exists())
                        self.assertEqual(retained_files(project), before)

    def test_prepare_dossier_batch_groups_paths_and_rejects_an_explicit_selector(self):
        from lixity.research.dossier_edit import write_dossier_edit
        from tests.research_support import capture_research, retained_files, revise_record

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            api.init(project, title="Synthetic batch preparation")
            identifiers = []
            paths = []
            for index in range(2):
                identifier = api.create_dossier(project, f"Notes {index}", "Original.")["dossier_id"]
                draft = root / f"draft-{index}.md"
                write_dossier_edit(project, identifier, draft)
                draft.write_bytes(draft.read_bytes().replace(b"Original.", b"Updated."))
                identifiers.append(identifier)
                paths.append(str(draft))

            before = retained_files(project)
            command = ("dossier", "--project", str(project), "--prepare")
            grouped = ("--edit-file", *paths)
            repeated = ("--edit-file", paths[0], "--edit-file", paths[1])
            status, output, errors = capture_research(*command, *grouped)
            self.assertEqual((status, errors), (0, ""))
            preview = json.loads(output)
            self.assertEqual([item["record_id"] for item in preview["items"]], identifiers)
            self.assertEqual(preview["changed_files"], 2)

            target = root / "packet.json"
            review = ("--change-kind", "correction", "--reason", "Review notes")
            output_flags = ("--output", str(target), *review)
            status, output, errors = capture_research(*command, "--dossier-id", identifiers[0], *repeated, *output_flags)
            self.assertEqual((status, output), (1, ""))
            self.assertIn("reads each ID and base revision", errors)
            self.assertFalse(target.exists())

            status, output, errors = capture_research(*command, *repeated, *output_flags)
            self.assertEqual((status, errors), (0, ""))
            packet = json.loads(output)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), packet)
            self.assertEqual([operation["id"] for operation in packet["operations"]], identifiers)
            self.assertEqual(packet["snapshot"], preview["snapshot"])
            self.assertEqual(retained_files(project), before)

            revise_record(project, "dossier", identifiers[-1], {"body": "Accepted outside this batch."})
            before_conflict = retained_files(project)
            status, output, errors = capture_research(*command, *repeated)
            self.assertEqual((status, errors), (0, ""))
            conflict = json.loads(output)
            self.assertFalse(conflict["ready"])
            self.assertTrue(conflict["items"][0]["ready"])
            self.assertEqual(conflict["items"][1]["conflicting_fields"], ["body"])
            self.assertIsNone(conflict["batch_packet"])
            new_target = root / "conflicted.json"
            status, output, errors = capture_research(
                *command, *repeated, "--output", str(new_target), *review)
            self.assertEqual((status, output), (1, ""))
            self.assertIn("dossier drafts have conflicts", errors)
            self.assertFalse(new_target.exists())
            self.assertEqual(retained_files(project), before_conflict)

    def test_invalid_dossier_files_fail_before_each_operation_can_write(self):
        from lixity.research.repository import Repository
        from tests.research_support import capture_research

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            api.init(project, title="Synthetic file validation")
            identifier = api.create_dossier(project, "Notes", "Keep authored content.")["dossier_id"]
            invalid_utf8 = project / "invalid.md"
            invalid_utf8.write_bytes(b"\xff")
            before = Repository(project).snapshot().digest
            for bad_file in (project / "missing.md", project, invalid_utf8):
                for mode in ((), ("--prepare", "--base-revision", "1"), ("--diff",),
                             ("--update", "--latest", "--change-kind", "correction", "--reason", "Synthetic update")):
                    selector = (identifier,) if mode else ()
                    with self.subTest(file=bad_file.name, mode=mode):
                        status, output, errors = capture_research("dossier", *selector, "--project", str(project),
                                                                 "--title", "Notes", "--file", str(bad_file), *mode)
                        self.assertEqual((status, output), (1, ""))
                        self.assertIn("--file", errors)
                        self.assertEqual(Repository(project).snapshot().digest, before)

    def test_file_and_literal_body_share_create_prepare_diff_and_update(self):
        from tests.research_support import capture_research

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            api.init(project, title="Synthetic authored inputs")
            content = "# Target\r\n\r\nOriginal.  \r\n"
            draft = project / "note.md"
            draft.write_bytes(content.encode("utf-8"))
            identifiers = []
            for flag, value in (("--file", str(draft)), ("--body", content)):
                status, created = self.run_json("dossier", "--project", str(project), "--title", "Notes", flag, value)
                self.assertEqual(status, 0)
                identifiers.append(created["dossier_id"])
                self.assertEqual(api.get_dossier(project, identifiers[-1])["body"], content)
            for flag, value in (("--file", str(draft)), ("--body", content)):
                identifier = identifiers[0] if flag == "--file" else identifiers[1]
                status, preview = self.run_json("dossier", identifier, "--project", str(project),
                                                "--prepare", "--base-revision", "1", flag, value)
                self.assertEqual(status, 0)
                self.assertFalse(preview["has_changes"])
                status, output, errors = capture_research("dossier", identifier, "--project", str(project),
                                                         "--diff", flag, value)
                self.assertEqual((status, errors), (0, ""))
                self.assertIn("(no changes)", output)
                status, saved = self.run_json("dossier", identifier, "--project", str(project),
                                              "--update", "--latest", "--change-kind", "correction",
                                              "--reason", "Synthetic content update", flag, value)
                self.assertEqual(status, 0)
                self.assertEqual(saved["record"]["body"], content)

    def test_exported_dossier_edits_apply_the_reviewed_packet_not_a_later_file(self):
        from lixity.research.repository import Repository

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            api.init(project, title="Synthetic Markdown workflow")
            identifier = api.create_dossier(project, "Notes", "# Notes\n\nOriginal body.\n")["dossier_id"]
            edit_file, packet_file = project / "draft.md", project / "reviewed.json"
            before = Repository(project).snapshot().digest
            status, _ = self.run_json("dossier", identifier, "--project", str(project),
                                      "--export-edit", str(edit_file))
            self.assertEqual(status, 0)
            self.assertEqual(Repository(project).snapshot().digest, before)
            edit_file.write_bytes(edit_file.read_bytes().replace(b"Original body.", b"Reviewed body."))
            status, preview = self.run_json("dossier", identifier, "--project", str(project),
                                            "--prepare", "--edit-file", str(edit_file))
            self.assertEqual(status, 0)
            self.assertTrue(preview["ready"])
            self.assertIn("Reviewed body.", preview["changes"]["body"])
            status, packet = self.run_json("dossier", identifier, "--project", str(project),
                                           "--prepare", "--edit-file", str(edit_file), "--output", str(packet_file),
                                           "--change-kind", "correction", "--reason", "Reviewed external draft")
            self.assertEqual(status, 0)
            self.assertEqual(packet["schema_version"], "research-revision-batch-local/1")
            self.assertEqual(json.loads(packet_file.read_text(encoding="utf-8")), packet)
            self.assertEqual(Repository(project).snapshot().digest, before)
            edit_file.write_bytes(edit_file.read_bytes().replace(b"Reviewed body.", b"Unreviewed newer body."))
            status, _ = self.run_json("revise-batch", "--project", str(project), "--file", str(packet_file),
                                      "--apply", "--expected-snapshot", packet["snapshot"])
            self.assertEqual(status, 0)
            saved = api.get_record(project, "dossier", identifier)
            self.assertEqual(saved["record"]["revision"], 2)
            self.assertEqual(saved["record"]["body"], "# Notes\n\nReviewed body.\n")
            self.assertEqual(api.list_sources(project)["sources"], [])

    def test_unchanged_or_conflicting_edit_previews_never_emit_a_packet(self):
        from tests.research_support import revise_record

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            api.init(project, title="Synthetic edit reconciliation")
            identifier = api.create_dossier(project, "Notes", "Original body.")["dossier_id"]
            edit_file, packet_file = project / "draft.md", project / "reviewed.json"
            self.run_json("dossier", identifier, "--project", str(project), "--export-edit", str(edit_file))
            arguments = ("dossier", identifier, "--project", str(project), "--prepare", "--edit-file", str(edit_file),
                         "--output", str(packet_file), "--change-kind", "correction", "--reason", "Synthetic review")
            status, preview = self.run_json(*arguments)
            self.assertEqual(status, 0)
            self.assertFalse(preview["has_changes"])
            self.assertFalse(packet_file.exists())
            revise_record(project, "dossier", identifier, {"body": "Concurrent body."})
            edit_file.write_bytes(edit_file.read_bytes().replace(b"Original body.", b"Draft body."))
            status, preview = self.run_json(*arguments)
            self.assertEqual(status, 0)
            self.assertFalse(preview["ready"])
            self.assertEqual(preview["conflicts"][0]["field"], "body")
            self.assertFalse(packet_file.exists())

    def test_reviewed_packet_cannot_be_rebased_by_replacing_the_apply_snapshot(self):
        from lixity.research.repository import Repository
        from tests.research_support import capture_research, retained_files

        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            api.init(project, title="Synthetic packet binding")
            identifier = api.create_dossier(project, "Notes", "Original body.")["dossier_id"]
            packet = api.prepare_record_revisions(project, [{"kind": "dossier", "id": identifier,
                "expected_revision": 1, "changes": {"body": "Reviewed body."},
                "change_kind": "correction", "reason": "Synthetic review"}])
            packet_file = project / "reviewed.json"
            api.create_dossier(project, "Unrelated", "Another writer's note.")
            current = Repository(project).snapshot()
            for changed in ({}, {"snapshot": current.digest,
                                  "project_id": "urn:uuid:00000000-0000-4000-8000-000000000099"}):
                with self.subTest(fields=changed):
                    packet_file.write_text(json.dumps(packet | changed), encoding="utf-8")
                    before = retained_files(project)
                    status, output, errors = capture_research("revise-batch", "--project", str(project),
                        "--file", str(packet_file), "--apply", "--expected-snapshot", current.digest)
                    self.assertEqual((status, output), (1, ""))
                    self.assertTrue("snapshot" in errors.lower() or "project" in errors.lower())
                    self.assertEqual(retained_files(project), before)

    def test_prepare_revision_is_read_only_and_passes_explicit_resolutions(self):
        preview = {"ready": True, "changes": {"title": "Mine"}, "conflicts": []}
        with patch.object(api, "prepare_record_revision", return_value=preview) as prepare, \
                patch.object(api, "revise_record") as revise:
            status, result = self.run_json(
                "claim", "--project", "/synthetic", "--claim-id", "urn:uuid:claim",
                "--prepare", "--base-revision", "1", "--title", "Mine", "--resolve", "title=mine",
            )
        self.assertEqual(status, 0)
        self.assertEqual(result, preview)
        prepare.assert_called_once_with("/synthetic", "claim", "urn:uuid:claim",
                                        base_revision=1, changes={"title": "Mine"}, resolutions={"title": "mine"})
        revise.assert_not_called()

    def test_decision_cli_keeps_explicit_dossier_revision_mapping(self):
        pins = {"urn:uuid:dossier": 1}
        with patch.object(api, "prepare_record_revision", return_value={"ready": True}) as prepare:
            self.run_json("decision", "--project", "/synthetic", "--decision-id", "urn:uuid:decision",
                          "--prepare", "--base-revision", "1", "--dossiers", "urn:uuid:dossier",
                          "--dossier-revisions", json.dumps(pins))
        self.assertEqual(prepare.call_args.kwargs["changes"], {"dossier_ids": ["urn:uuid:dossier"], "dossier_revisions": pins})

    def test_explicit_decision_dossier_pins_require_revision_mode(self):
        with patch.object(api, "record_decision") as create, patch.object(api, "get_record") as inspect:
            for flags in (("--title", "Choice", "--rationale", "Synthetic reason"),
                          ("--decision-id", "urn:uuid:decision", "--inspect"),
                          ("--decision-id", "urn:uuid:decision", "--history")):
                with self.subTest(flags=flags), contextlib.redirect_stderr(io.StringIO()):
                    status = cli.run(self.parse("decision", "--project", "/synthetic", "--dossier-revisions", "{}", *flags))
                    self.assertEqual(status, 1)
            create.assert_not_called()
            inspect.assert_not_called()

    def test_prepare_section_merges_other_sections_and_dossier_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            api.init(project, title="Synthetic section draft")
            identifier = api.create_dossier(project, "Base title", "# Target\n\nBase.\n\n# Other\n\nOriginal.\n")["dossier_id"]
            reviewed = api.get_record(project, "dossier", identifier)
            api.revise_record(project, "dossier", identifier,
                              expected_snapshot=reviewed["snapshot"], expected_revision=1,
                              changes={"body": reviewed["record"]["body"].replace("Original.", "Concurrent other.")},
                              change_kind="correction", reason="Synthetic concurrent section edit")
            before = api.get_record(project, "dossier", identifier)
            status, preview = self.run_json("dossier", identifier, "--project", str(project),
                                           "--prepare", "--base-revision", "1", "--title", "My title",
                                           "--section", "Target", "--body", "Replacement.")
            self.assertEqual(status, 0)
            self.assertTrue(preview["ready"])
            self.assertEqual(preview["changes"]["title"], "My title")
            self.assertIn("Replacement.", preview["changes"]["body"])
            self.assertIn("Concurrent other.", preview["changes"]["body"])
            self.assertEqual(api.get_record(project, "dossier", identifier), before)

    def test_prepare_modes_and_resolution_shape_fail_without_writes(self):
        with patch.object(api, "prepare_record_revision") as prepare, patch.object(api, "revise_record") as revise:
            for flags in (("--prepare", "--title", "Mine"),
                          ("--prepare", "--base-revision", "0", "--title", "Mine"),
                          ("--prepare", "--base-revision", "1", "--update", "--title", "Mine"),
                          ("--prepare", "--base-revision", "1", "--title", "Mine", "--resolve", "title=auto"),
                          ("--prepare", "--base-revision", "1", "--title", "Mine", "--resolve", "title=mine", "--resolve", "title=current"),
                          ("--base-revision", "1"), ("--resolve", "title=mine")):
                with self.subTest(flags=flags), contextlib.redirect_stderr(io.StringIO()):
                    status = cli.run(self.parse("claim", "--project", "/synthetic", "--claim-id", "urn:uuid:claim", *flags))
                    self.assertEqual(status, 1)
            prepare.assert_not_called()
            revise.assert_not_called()

    def test_prepare_then_explicit_save_keeps_the_other_authors_change(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            api.init(project, title="Synthetic reconciliation")
            created = api.create_dossier(project, "Base title", "# Notes\n\nSynthetic notes.")
            identifier = created["dossier_id"]
            base = api.get_record(project, "dossier", identifier)
            api.revise_record(project, "dossier", identifier, changes={"title": "Current title"},
                              expected_snapshot=base["snapshot"], expected_revision=1,
                              change_kind="correction", reason="Synthetic other-author change")
            current = api.get_record(project, "dossier", identifier)
            status, preview = self.run_json(
                "dossier", "--project", str(project), "--dossier-id", identifier,
                "--prepare", "--base-revision", "1", "--tags", "mine",
            )
            self.assertEqual(status, 0)
            self.assertTrue(preview["ready"])
            self.assertEqual(preview["changes"], {"tags": ["mine"]})
            self.assertEqual(api.get_record(project, "dossier", identifier), current)
            status, saved = self.run_json(
                "dossier", "--project", str(project), "--dossier-id", identifier,
                "--update", "--tags", "mine", "--expected-snapshot", preview["current"]["snapshot"],
                "--expected-revision", str(preview["current"]["record"]["revision"]),
                "--change-kind", "correction", "--reason", "Explicitly apply prepared changes",
            )
            self.assertEqual(status, 0)
            self.assertEqual(saved["record"]["title"], "Current title")
            self.assertEqual(saved["record"]["tags"], ["mine"])
            self.assertEqual(saved["record"]["revision"], 3)

    def test_dossier_update_only_sends_supplied_fields(self):
        with patch.object(api, "revise_record", create=True, return_value={"revision": 2}) as revise:
            status, result = self.run_json(
                "dossier", "--project", "/synthetic", "--dossier-id", "urn:uuid:dossier",
                "--update", "--title", "Corrected title", "--tags", "",
                "--expected-snapshot", "a" * 64, "--expected-revision", "1",
                "--change-kind", "correction", "--reason", "Correct a label",
            )
        self.assertEqual(status, 0)
        self.assertEqual(result["revision"], 2)
        revise.assert_called_once_with(
            "/synthetic", "dossier", "urn:uuid:dossier",
            changes={"title": "Corrected title", "tags": []},
            expected_snapshot="a" * 64, expected_revision=1,
            change_kind="correction", reason="Correct a label", actor="local-author",
        )

    def test_claim_update_clears_optional_association_without_default_confidence(self):
        with patch.object(api, "revise_record", create=True, return_value={"revision": 2}) as revise:
            status, _ = self.run_json(
                "claim", "--project", "/synthetic", "--claim-id", "urn:uuid:claim",
                "--update", "--dossier-id", "", "--place", "",
                "--expected-snapshot", "b" * 64, "--expected-revision", "1",
                "--change-kind", "supersession", "--reason", "New interpretation",
            )
        self.assertEqual(status, 0)
        self.assertEqual(revise.call_args.kwargs["changes"], {"dossier_id": None, "place": None})

    def test_decision_update_can_clear_deviation(self):
        with patch.object(api, "revise_record", create=True, return_value={"revision": 2}) as revise:
            status, _ = self.run_json(
                "decision", "--project", "/synthetic", "--decision-id", "urn:uuid:decision",
                "--update", "--no-deviation-from-fact", "--impact-on-plot", "",
                "--expected-snapshot", "c" * 64, "--expected-revision", "1",
                "--change-kind", "correction", "--reason", "Correct classification",
            )
        self.assertEqual(status, 0)
        self.assertEqual(revise.call_args.kwargs["changes"], {
            "deviation_from_fact": False, "impact_on_plot": None,
        })

    def test_evidence_history_and_pinned_inspection(self):
        with patch.object(api, "record_history", create=True, return_value={"revisions": []}) as history:
            status, _ = self.run_json(
                "link-evidence", "--project", "/synthetic",
                "--evidence-link-id", "urn:uuid:link", "--history",
            )
        self.assertEqual(status, 0)
        history.assert_called_once_with("/synthetic", "evidence_link", "urn:uuid:link")
        with patch.object(api, "get_record", create=True, return_value={"revision": 1}) as get_record:
            status, _ = self.run_json(
                "link-evidence", "--project", "/synthetic",
                "--evidence-link-id", "urn:uuid:link", "--revision", "1",
            )
        self.assertEqual(status, 0)
        get_record.assert_called_once_with("/synthetic", "evidence_link", "urn:uuid:link", revision=1)

    def test_explicit_reference_revision_flags_are_update_only(self):
        cases = (
            ("claim", "--claim-id", "urn:uuid:claim", "--dossier-revision", "dossier_revision"),
            ("link-evidence", "--evidence-link-id", "urn:uuid:link", "--claim-revision", "claim_revision"),
            ("decision", "--decision-id", "urn:uuid:decision", "--claim-revision", "claim_revision"),
        )
        for command, id_flag, record_id, revision_flag, revision_key in cases:
            with self.subTest(command=command), patch.object(api, "revise_record", return_value={"revision": 2}) as revise:
                status, _ = self.run_json(
                    command, "--project", "/synthetic", id_flag, record_id,
                    "--update", revision_flag, "2", "--expected-snapshot", "d" * 64,
                    "--expected-revision", "1", "--change-kind", "supersession",
                    "--reason", "Use corrected association",
                )
                self.assertEqual(status, 0)
                self.assertEqual(revise.call_args.kwargs["changes"], {revision_key: 2})
            with self.subTest(command=command, mode="without update"):
                errors = io.StringIO()
                with contextlib.redirect_stderr(errors):
                    status, output = self.run_json_on_error(
                        command, "--project", "/synthetic", id_flag, record_id,
                        revision_flag, "2",
                    )
                self.assertEqual(status, 1)
                self.assertEqual(output, "")
                self.assertIn("requires --update", errors.getvalue())

    def test_existing_claim_inspection_still_lists_links(self):
        with patch.object(api, "list_evidence_links", return_value={"evidence_links": []}) as links:
            status, _ = self.run_json("claim", "--project", "/synthetic", "--claim-id", "urn:uuid:claim")
        self.assertEqual(status, 0)
        links.assert_called_once_with("/synthetic", claim_id="urn:uuid:claim")

    def test_creation_actor_is_recorded_for_each_entity(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            source_file = Path(td) / "source.txt"
            source_file.write_text("A synthetic archive opened in 1924.", encoding="utf-8")
            api.init(project, title="Synthetic research")
            source = api.ingest(project, source_file, allow_retention=True)
            passage_id = api.get_source(project, source["source_id"])["passages"][0]["id"]

            status, dossier = self.run_json(
                "dossier", "--project", str(project), "--title", "Archive note",
                "--body", "Synthetic note.", "--actor", "dossier-author",
            )
            self.assertEqual(status, 0)
            status, claim = self.run_json(
                "claim", "--project", str(project), "--title", "Opening year",
                "--statement", "Opened in 1924.", "--dossier-id", dossier["dossier_id"],
                "--actor", "claim-author",
            )
            self.assertEqual(status, 0)
            status, link = self.run_json(
                "link-evidence", "--project", str(project), "--claim-id", claim["claim_id"],
                "--passage-id", passage_id, "--actor", "link-author",
            )
            self.assertEqual(status, 0)
            status, decision = self.run_json(
                "decision", "--project", str(project), "--title", "Use opening year",
                "--rationale", "The retained source supports it.", "--claim-id", claim["claim_id"],
                "--actor", "decision-author",
            )
            self.assertEqual(status, 0)
            for kind, record_id, actor in (
                ("dossier", dossier["dossier_id"], "dossier-author"),
                ("claim", claim["claim_id"], "claim-author"),
                ("evidence_link", link["evidence_link_id"], "link-author"),
                ("decision", decision["decision_id"], "decision-author"),
            ):
                with self.subTest(kind=kind):
                    self.assertEqual(api.get_record(project, kind, record_id)["record"]["created_by"], actor)

    def test_dossier_update_history_and_stale_write_against_real_archive(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            api.init(project, title="Synthetic research")
            created = api.create_dossier(project, title="Initial", body="Initial note.")
            dossier_id = created["dossier_id"]
            current = api.get_record(project, "dossier", dossier_id)
            update = (
                "dossier", "--project", str(project), "--dossier-id", dossier_id,
                "--update", "--body", "Corrected note.",
                "--expected-snapshot", current["snapshot"], "--expected-revision", "1",
                "--change-kind", "correction", "--reason", "Correct the note",
            )
            status, revised = self.run_json(*update)
            self.assertEqual(status, 0)
            self.assertEqual(revised["record"]["id"], dossier_id)
            self.assertEqual(revised["record"]["revision"], 2)
            self.assertEqual(revised["record"]["body"], "Corrected note.")
            status, history = self.run_json(
                "dossier", "--project", str(project), "--dossier-id", dossier_id, "--history",
            )
            self.assertEqual(status, 0)
            self.assertEqual([entry["revision"] for entry in history["revisions"]], [2, 1])
            status, old = self.run_json(
                "dossier", "--project", str(project), "--dossier-id", dossier_id, "--revision", "1",
            )
            self.assertEqual(status, 0)
            self.assertEqual(old["record"]["body"], "Initial note.")
            with contextlib.redirect_stderr(io.StringIO()):
                stale_status, _ = self.run_json_on_error(*update)
            self.assertEqual(stale_status, 1)
            self.assertTrue(api.audit(project)["ok"])

    def test_evidence_update_repins_claim_without_rewriting_old_link(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            source_file = Path(td) / "source.txt"
            source_file.write_text("The archive opened in 1924.", encoding="utf-8")
            api.init(project, title="Synthetic research")
            source = api.ingest(project, source_file, allow_retention=True)
            passage_id = api.get_source(project, source["source_id"])["passages"][0]["id"]
            claim = api.create_claim(project, title="Opening year", statement="Opened in 1924.")
            link = api.link_evidence(
                project, claim_id=claim["claim_id"], passage_id=passage_id, relation="supports",
            )
            claim_view = api.get_record(project, "claim", claim["claim_id"])
            api.revise_record(
                project, "claim", claim["claim_id"], changes={"statement": "Possibly opened in 1924."},
                expected_snapshot=claim_view["snapshot"], expected_revision=1,
                change_kind="supersession", reason="Reassess the date",
            )
            before = api.get_record(project, "evidence_link", link["evidence_link_id"])
            self.assertEqual(before["record"]["claim_ref"]["revision"], 1)
            status, updated = self.run_json(
                "link-evidence", "--project", str(project),
                "--evidence-link-id", link["evidence_link_id"], "--update",
                "--claim-revision", "2", "--expected-snapshot", before["snapshot"],
                "--expected-revision", "1", "--change-kind", "supersession",
                "--reason", "Attach to corrected claim",
            )
            self.assertEqual(status, 0)
            self.assertEqual(updated["record"]["id"], link["evidence_link_id"])
            self.assertEqual(updated["record"]["claim_ref"]["revision"], 2)
            original = api.get_record(project, "evidence_link", link["evidence_link_id"], revision=1)
            self.assertEqual(original["record"]["claim_ref"]["revision"], 1)
            self.assertTrue(api.audit(project)["ok"])

    def test_cli_batch_ingest_and_progress(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            f1 = Path(td) / "doc1.txt"
            f2 = Path(td) / "doc2.txt"
            f1.write_text("First document content.", encoding="utf-8")
            f2.write_text("Second document content.", encoding="utf-8")
            api.init(project, title="Batch Project")

            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                status, batch_res = self.run_json(
                    "ingest", "--project", str(project),
                    "--file", str(f1), str(f2),
                    "--allow-retention", "--progress",
                )
            self.assertEqual(status, 0)
            self.assertEqual(batch_res["schema_version"], "research-batch-ingest-local/1")
            self.assertEqual(batch_res["succeeded"], 2)
            self.assertEqual(batch_res["failed"], 0)
            self.assertEqual(len(batch_res["items"]), 2)
            self.assertTrue(batch_res["items"][0]["ok"])
            self.assertTrue(batch_res["items"][1]["ok"])
            # stderr contains progress phases
            self.assertIn("[read]", stderr_buf.getvalue())
            self.assertIn("[complete]", stderr_buf.getvalue())

    def test_cli_search_auto_fresh_and_strict(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            f1 = Path(td) / "doc.txt"
            f1.write_text("A distinctive keyword appears here.", encoding="utf-8")
            api.init(project, title="Search Project")
            api.ingest(project, f1, allow_retention=True)
            # Do NOT manually reindex; test that CLI search automatically refreshes
            status, res = self.run_json(
                "search", "--project", str(project),
                "--query", "distinctive",
            )
            self.assertEqual(status, 0)
            self.assertEqual(len(res["hits"]), 1)

            # Test that --strict fails if index is stale
            f2 = Path(td) / "doc2.txt"
            f2.write_text("Another text file added.", encoding="utf-8")
            api.ingest(project, f2, allow_retention=True)

            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                status2 = cli.run(self.parse(
                    "search", "--project", str(project),
                    "--query", "Another", "--strict",
                ))
            self.assertNotEqual(status2, 0)
            self.assertIn("stale", err_buf.getvalue())

    def test_cli_dossier_section_update_validates_heading_and_preserves_other_sections(self):
        from tests.research_support import capture_research, retained_files

        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            api.init(project, title="Dossier Project")
            body = "# Overview\n\nInitial facts.\n\n## Section A\n\nContent of A.\n\n## Section B\n\nContent of B."
            dossier = api.create_dossier(project, "Doc Dossier", body)
            did = dossier["dossier_id"]

            before = retained_files(project)
            modes = (
                (), ("--summary",), ("--history",), ("--diff", "--body", "Replacement."),
                ("--prepare", "--base-revision", "1", "--body", "Replacement."),
                ("--update", "--latest", "--body", "Replacement.",
                 "--change-kind", "correction", "--reason", "Synthetic section update"),
            )
            for heading in ("", " \t"):
                for mode in modes:
                    with self.subTest(section=heading, mode=mode):
                        status, output, errors = capture_research(
                            "dossier", did, "--project", str(project), "--section", heading, *mode)
                        self.assertEqual((status, output), (1, ""))
                        self.assertIn("--section", errors)
                        self.assertIn("heading", errors)
                        self.assertEqual(retained_files(project), before)

            # CLI --update --section
            new_sec = Path(td) / "new_sec.txt"
            new_sec.write_text("Revised content of A.", encoding="utf-8")
            snap = api.get_dossier(project, did)["snapshot"]
            status, updated = self.run_json(
                "dossier", "--project", str(project),
                "--dossier-id", did, "--update",
                "--section", "Section A", "--file", str(new_sec),
                "--expected-snapshot", snap, "--expected-revision", "1",
                "--change-kind", "correction", "--reason", "Update Section A",
            )
            self.assertEqual(status, 0)
            self.assertIn("Revised content of A.", updated["record"]["body"])
            self.assertIn("Content of B.", updated["record"]["body"])

            # CLI --update --section without --file should fail with clear error
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                err_status = cli.run(self.parse(
                    "dossier", "--project", str(project),
                    "--dossier-id", did, "--update",
                    "--section", "Section B",
                    "--expected-snapshot", updated["snapshot"], "--expected-revision", "2",
                    "--change-kind", "correction", "--reason", "Missing file",
                ))
            self.assertNotEqual(err_status, 0)
            self.assertIn("requires --file PATH or --body TEXT", err_buf.getvalue())

    def test_cli_decision_with_dossier_link(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            api.init(project, title="Decision Project")
            dossier1 = api.create_dossier(project, "Dossier 1", "Body text")
            dossier2 = api.create_dossier(project, "Dossier 2", "Second body")
            did1 = dossier1["dossier_id"]
            did2 = dossier2["dossier_id"]

            status, dec = self.run_json(
                "decision", "--project", str(project),
                "--title", "Dramaturgical adjustment",
                "--rationale", "Enhance pacing",
                "--dossier-id", did1,
            )
            self.assertEqual(status, 0)
            self.assertEqual(dec["dossier_ids"], [did1])
            dec_id = dec["decision_id"]

            # Inspect dossier 1 via CLI: should have review_needed
            status, d_info = self.run_json(
                "dossier", "--project", str(project),
                "--dossier-id", did1,
            )
            self.assertEqual(status, 0)
            self.assertTrue(d_info["review_needed"])
            self.assertEqual(len(d_info["decision_reviews"]), 1)

            # Update decision to link both dossiers
            snap = d_info["snapshot"]
            status, updated_dec = self.run_json(
                "decision", "--project", str(project),
                "--decision-id", dec_id, "--update",
                "--dossiers", f"{did1},{did2}",
                "--expected-snapshot", snap, "--expected-revision", "1",
                "--change-kind", "correction", "--reason", "Link second dossier",
            )
            self.assertEqual(status, 0)
            self.assertEqual(updated_dec["record"]["dossier_refs"][0]["id"], did1)
            self.assertEqual(updated_dec["record"]["dossier_refs"][1]["id"], did2)

    def run_json_on_error(self, *args: str) -> tuple[int, str]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = cli.run(self.parse(*args))
        return status, output.getvalue()


class TestResearchRevisionDiffPreview(unittest.TestCase):
    """``--diff`` renders a prepared change for the terminal and never writes."""

    parse = staticmethod(parse_research_args)

    def run_diff(self, *args: str) -> tuple[int, str]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = cli.run(self.parse(*args))
        return status, output.getvalue()

    def test_section_diff_renders_only_the_requested_change_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            api.init(project, title="Synthetic section comparison")
            identifier = api.create_dossier(project, "Notes", "# Target\n\nOriginal.\n\n# Other\n\nKeep this.\n")["dossier_id"]
            draft = project / "draft.md"
            draft.write_text("Replacement.", encoding="utf-8")
            before = api.get_record(project, "dossier", identifier)
            status, text = self.run_diff("dossier", identifier, "--project", str(project),
                                         "--diff", "--section", "Target", "--file", str(draft))
            self.assertEqual(status, 0)
            self.assertIn("-Original.", text)
            self.assertIn("+Replacement.", text)
            self.assertNotIn("-Keep this.", text)
            self.assertEqual(api.get_record(project, "dossier", identifier), before)


if __name__ == "__main__":
    unittest.main()
