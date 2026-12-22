"""Research CLI orchestration for guarded authored record revisions."""

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal, cast

from pydantic import ValidationError

from ._cli_input import REVISION_FIELDS, _dossier_content, _geography


def _revision_changes(args: argparse.Namespace) -> dict[str, Any]:
    """Collect only flags supplied for an authored-record update."""
    kind = args.research_command
    changes: dict[str, Any] = {}
    for field in REVISION_FIELDS[kind]:
        # These inputs retain their existing body/geography/association loaders.
        if (kind == "dossier" and field in ("file", "body", "geography")) or (
            kind == "decision" and field in ("dossier_id", "dossiers", "dossier_revisions")
        ):
            continue
        value = getattr(args, field)
        if value is None:
            continue
        key = "evidence_ids" if field == "evidence" else field
        if field in ("tags", "evidence", "actors"):
            value = [item.strip() for item in value.split(",") if item.strip()]
        elif field in ("time_period", "place", "dossier_id", "claim_id", "impact_on_plot") or (
            field == "rationale" and kind in ("link-evidence", "relate")
        ):
            value = value or None
        changes[key] = value
    if kind == "decision":
        dossier_ids = []
        if getattr(args, "dossier_id", None):
            dossier_ids.append(args.dossier_id.strip())
        if getattr(args, "dossiers", None):
            dossier_ids.extend([d.strip() for d in args.dossiers.split(",") if d.strip()])
        if dossier_ids:
            changes["dossier_ids"] = list(dict.fromkeys(dossier_ids))
        if getattr(args, "dossier_revisions", None) is not None:
            changes["dossier_revisions"] = json.loads(args.dossier_revisions)
    if kind == "dossier" and args.geography is not None:
        changes["geography"] = _geography(args.geography)
    if kind == "dossier" and (args.file is not None or args.body is not None):
        changes["preamble" if args.preamble else "body"] = _dossier_content(
            file=args.file, body=args.body
        )
    elif (
        kind == "dossier"
        and (getattr(args, "section", None) or args.preamble)
        and any(getattr(args, flag, False) for flag in ("update", "prepare", "diff"))
    ):
        from .repository import ResearchError

        raise ResearchError(
            "Updating a dossier section or preamble requires --file PATH or --body TEXT with new content"
        )
    return changes


def _missing_draft_message(args: argparse.Namespace) -> str:
    """Derive actionable input names from the owning fields and actual parser."""
    return (
        f"Supply at least one draft field for {args.research_command}: {', '.join(args.cli_draft_arguments)}. "
        "Use --inspect to read the record or --history to list immutable versions"
    )


def _revision_diff_text(comparison: dict[str, Any], *, section: str | None = None) -> str:
    """Render canonical editable-field comparisons without another archive read."""
    import difflib

    from .presentation import safe_text

    color = sys.stdout.isatty()
    paints = (
        ("+++", "\x1b[1m"),
        ("---", "\x1b[1m"),
        ("@@", "\x1b[36m"),
        ("+", "\x1b[32m"),
        ("-", "\x1b[31m"),
    )

    def paint(line: str) -> str:
        line = safe_text(line)
        if color:
            for prefix, code in paints:
                if line.startswith(prefix):
                    return f"{code}{line}\x1b[0m"
        return line

    kind, record_id = comparison["kind"], comparison["record_id"]
    first, last = comparison["from_revision"], comparison["to_revision"]
    destination = f"r{last}" if last is not None else "draft"
    lines = [f"# {kind} {record_id} @r{first} → {destination} – preview only, nothing written"]
    for item in comparison["fields"]:
        name, before, after = item["field"], item["before"], item["after"]
        if name == "body":
            if kind == "dossier" and section is not None:
                from .sections import _section_spans, _section_subtree_end

                spans = _section_spans(str(before or ""))
                selected = next(
                    (span for span in spans if span.title.casefold() == section.strip().casefold()),
                    None,
                )
                if selected is not None:
                    end = _section_subtree_end(spans, selected, len(str(before or "")))
                    descendants = sum(selected.start < span.start < end for span in spans)
                    if descendants:
                        noun = "heading" if descendants == 1 else "headings"
                        lines.append(
                            f"Section scope: H{selected.level} '{selected.title}' includes "
                            f"{descendants} descendant {noun}; replacing this subtree also "
                            "replaces their content."
                        )
            lines.extend(
                difflib.unified_diff(
                    str(before or "").splitlines(),
                    str(after or "").splitlines(),
                    fromfile=f"{kind} r{first}",
                    tofile=destination,
                    lineterm="",
                )
            )
        else:
            lines.extend(
                [
                    f"--- {name}",
                    f"- {json.dumps(before, ensure_ascii=False, sort_keys=True)}",
                    f"+ {json.dumps(after, ensure_ascii=False, sort_keys=True)}",
                ]
            )
    if not comparison["fields"]:
        lines.append("(no changes)")
    return "\n".join(paint(line) for line in lines)


def _revision_resolutions(choices: list[str] | None) -> dict[str, Literal["current", "mine"]]:
    from .repository import ResearchError

    resolutions: dict[str, Literal["current", "mine"]] = {}
    for choice in choices or []:
        field, separator, selection = choice.partition("=")
        if (
            not field
            or not separator
            or selection not in ("current", "mine")
            or field in resolutions
        ):
            raise ResearchError("Each --resolve must name one unique FIELD=current|mine choice")
        resolutions[field] = "current" if selection == "current" else "mine"
    return resolutions


def _dossier_edit_action(args: argparse.Namespace, record_id: str | None) -> dict[str, Any] | None:
    """Adapt explicit edit documents to the existing revision and batch workflows."""
    from . import api
    from .dossier_edit import (
        decode_dossier_edit,
        prepare_dossier_edits,
        read_dossier_edit,
        write_dossier_edit,
        write_research_draft_file,
    )
    from .repository import ResearchConflictError, ResearchError

    if not any(value is not None for value in (args.export_edit, args.edit_file, args.output)):
        return None
    fields = ("title", "file", "body", "tags", "evidence", "geography", "language", "section")
    if any(getattr(args, field, None) is not None for field in fields) or args.summary or args.omit_citations:
        raise ResearchError(
            "Edit documents cannot be combined with ordinary dossier fields or bounded reads"
        )
    edit_files = (
        args.edit_file
        if isinstance(args.edit_file, list)
        else [args.edit_file]
        if args.edit_file
        else []
    )
    if len(edit_files) > 1 or (len(edit_files) == 1 and not record_id):
        if not args.prepare:
            raise ResearchError(
                "Multi-file dossier reconciliation requires --prepare --edit-file PATH ..."
            )
        if record_id or args.base_revision is not None or args.resolve:
            raise ResearchError(
                "Multi-file dossier preparation reads each ID and base revision from its file; "
                "use --resolve with a single selected dossier"
            )
        if any(
            (
                args.update,
                args.diff,
                args.history,
                args.inspect,
                args.revision is not None,
                args.export_edit is not None,
            )
        ):
            raise ResearchError(
                "Multi-file dossier edit preparation requires --prepare without other revision modes"
            )
        if args.output is not None and (not args.change_kind or not args.reason):
            raise ResearchError("A reviewed output packet requires --change-kind and --reason")
        batch_preview = prepare_dossier_edits(
            args.project,
            edit_files,
            change_kind=args.change_kind or "correction",
            reason=args.reason,
            actor=args.actor,
        )
        if args.output is not None:
            packet = batch_preview.get("batch_packet")
            if not isinstance(packet, dict) or not batch_preview["ready"]:
                raise ResearchError(
                    "Cannot write revision packet: one or more dossier drafts have conflicts or no changes"
                )
            write_research_draft_file(
                args.project,
                args.output,
                json.dumps(packet, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
            )
            return packet
        return batch_preview

    if not record_id:
        raise ResearchError("A selected dossier ID is required for edit export or preparation")
    if args.export_edit is not None:
        if any(
            (
                args.update,
                args.prepare,
                args.diff,
                args.history,
                args.inspect,
                args.edit_file is not None,
                args.output is not None,
            )
        ):
            raise ResearchError("--export-edit permits only a selected ID and optional --revision")
        write_dossier_edit(args.project, record_id, args.export_edit, revision=args.revision)
        return {
            "schema_version": "research-dossier-edit-export-local/1",
            "record_id": record_id,
            "output": str(Path(args.export_edit).expanduser().absolute()),
        }
    if not args.prepare or not edit_files:
        raise ResearchError("--edit-file and --output require --prepare --edit-file PATH")
    if any((args.update, args.diff, args.history, args.inspect, args.revision is not None)):
        raise ResearchError("Edit documents require --prepare without other revision modes")
    document = read_dossier_edit(edit_files[0])
    if (
        args.base_revision is not None
        and args.base_revision != decode_dossier_edit(document)["base_revision"]
    ):
        raise ResearchError("--base-revision differs from the exported edit document")
    preview = api.prepare_dossier_edit(
        args.project, record_id, document, resolutions=_revision_resolutions(args.resolve)
    )
    if args.output is None:
        if args.change_kind is not None or args.reason is not None:
            raise ResearchError(
                "A revision reason and change kind accompany --output PATH for a reviewed packet"
            )
        return preview
    if not args.change_kind or not args.reason:
        raise ResearchError("A reviewed output packet requires --change-kind and --reason")
    if not preview["ready"] or not preview["has_changes"]:
        return preview
    current = preview["current"]
    operations: list[Mapping[str, Any]] = [
        {
            "kind": "dossier",
            "id": record_id,
            "expected_revision": current["record"]["revision"],
            "changes": preview["changes"],
            "change_kind": args.change_kind,
            "reason": args.reason,
        }
    ]
    packet = api.prepare_record_revisions(args.project, operations, actor=args.actor)
    if packet["snapshot"] != current["snapshot"]:
        raise ResearchConflictError(
            "Research snapshot changed between reconciliation and packet preparation; prepare again"
        )
    write_research_draft_file(
        args.project,
        args.output,
        json.dumps(packet, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
    )
    return packet


def _revision_action(args: argparse.Namespace) -> dict[str, Any] | None:
    """Dispatch explicit history, inspection and revision modes for existing commands."""
    from . import api
    from .repository import ResearchConflictError, ResearchError

    command = args.research_command
    kind = {"link-evidence": "evidence_link", "relate": "claim_relation"}.get(command, command)
    record_id = getattr(
        args,
        {
            "dossier": "dossier_id",
            "claim": "claim_id",
            "link-evidence": "evidence_link_id",
            "decision": "decision_id",
            "relate": "relation_id",
        }[command],
    )
    prepare = getattr(args, "prepare", False)
    if args.compact and (
        not args.update
        or prepare
        or args.diff
        or args.history
        or args.inspect
        or args.revision is not None
        or getattr(args, "format", "json") not in ("json", "text")
        or getattr(args, "action", None) == "list"
        or any(
            getattr(args, field, None)
            for field in (
                "body_only",
                "summary",
                "omit_citations",
                "export_edit",
                "edit_file",
                "output",
            )
        )
    ):
        raise ResearchError(
            "--compact requires --update [--dry-run] with JSON or text output; "
            "it does not apply to reads, diffs, preparation or export modes"
        )
    if command == "dossier" and args.body_only:
        fields = (*REVISION_FIELDS["dossier"], "export_edit", "edit_file", "output")
        if (
            not record_id
            or args.format != "text"
            or getattr(args, "action", None) == "list"
            or any((args.update, prepare, args.diff, args.history, args.summary, args.dry_run))
            or any(getattr(args, field, None) is not None for field in fields)
        ):
            raise ResearchError(
                "--body-only requires a selected dossier ID and --format text; "
                "it applies only to source body reads, without authored fields or write/history modes"
            )
    if command == "dossier" and args.preamble and (args.export_edit or args.edit_file):
        raise ResearchError(
            "--preamble does not select whole-dossier edit packets; use --file or --body"
        )
    bounded_dossier = command == "dossier" and (
        args.section is not None
        or args.preamble
        or args.summary
        or args.omit_citations
        or getattr(args, "manuscript", None) is not None
    )
    if bounded_dossier:
        if not record_id:
            raise ResearchError(
                "Dossier --section, --preamble, --summary and --omit-citations reads require a selected ID"
            )
        if (args.section is not None or args.preamble) and args.summary:
            raise ResearchError(
                "Choose --section/--preamble or --summary for a bounded dossier read"
            )
        if (args.section is not None or args.preamble) and (
            args.history or (args.diff and args.from_revision is not None)
        ):
            raise ResearchError(
                "--section/--preamble select dossier body reads or draft edits, not history or saved-revision comparisons"
            )
        read_flags = [
            flag
            for flag, selected in (
                ("--summary", args.summary),
                ("--omit-citations", args.omit_citations),
            )
            if selected
        ]
        if read_flags and any((args.update, prepare, args.diff, args.history)):
            raise ResearchError(
                f"{' and '.join(read_flags)} apply only to dossier reads, not revision or history modes"
            )
    if args.dry_run and not args.update:
        raise ResearchError(
            "--dry-run requires --update; --prepare and --diff already leave the archive unchanged"
        )
    if (args.from_revision is not None or args.to_revision is not None) and (
        not args.diff or args.from_revision is None
    ):
        raise ResearchError(
            "Historical comparison requires --diff --from-revision N [--to-revision M]"
        )
    if getattr(args, "latest", False):
        if not args.update:
            raise ResearchError(
                "--latest requires --update; --diff already previews the current record"
            )
        if args.expected_revision is not None:
            raise ResearchError("Choose --latest or --expected-revision, not both")
    if not args.update and (
        args.expected_revision is not None or args.expected_snapshot is not None
    ):
        raise ResearchError("--expected-revision and --expected-snapshot require --update")
    packet_requested = (
        command == "dossier"
        and prepare
        and getattr(args, "edit_file", None) is not None
        and getattr(args, "output", None) is not None
    )
    if not (args.update or packet_requested) and (
        args.change_kind is not None or args.reason is not None
    ):
        if command != "dossier":
            raise ResearchError("--change-kind and --reason require --update; use --update --dry-run to preview")
        raise ResearchError(
            "--change-kind and --reason require --update or --prepare --edit-file PATH --output PATH"
        )
    if not prepare and (
        getattr(args, "base_revision", None) is not None or getattr(args, "resolve", None)
    ):
        raise ResearchError("--base-revision and --resolve require --prepare")
    association_revision = (
        getattr(args, "dossier_revision", None)
        if command == "claim"
        else getattr(args, "claim_revision", None)
    )
    if (
        association_revision is not None or getattr(args, "dossier_revisions", None) is not None
    ) and not (args.update or prepare or getattr(args, "diff", False)):
        raise ResearchError(
            "An explicit associated revision requires --update, --prepare or --diff; omit it to create a new record"
        )
    if command == "dossier" and (edit_result := _dossier_edit_action(args, record_id)) is not None:
        return edit_result
    if getattr(args, "action", None) == "list":
        if (
            record_id
            or args.update
            or prepare
            or getattr(args, "diff", False)
            or args.history
            or args.inspect
            or args.revision is not None
        ):
            raise ResearchError("The list verb takes no record ID or revision flags")
        return None
    requested = (
        args.update
        or prepare
        or getattr(args, "diff", False)
        or args.history
        or args.inspect
        or args.revision is not None
    )
    if command in ("link-evidence", "decision", "relate") and record_id:
        requested = True
    if not requested:
        return None
    if not record_id:
        raise ResearchError(f"{kind} ID is required for revision, history or inspection")
    if (
        sum(
            bool(mode)
            for mode in (
                args.update,
                prepare,
                getattr(args, "diff", False),
                args.history,
                args.inspect,
                args.revision is not None,
            )
        )
        > 1
    ):
        raise ResearchError(
            "Choose one of --update, --prepare, --diff, --history, --inspect or --revision"
        )
    if prepare:
        if args.base_revision is None or args.base_revision < 1:
            raise ResearchError("--prepare requires a positive --base-revision")
        resolutions = _revision_resolutions(args.resolve)
        changes = _revision_changes(args)
        if not changes:
            raise ResearchError(_missing_draft_message(args))
        return api.prepare_record_revision(
            args.project,
            kind,
            record_id,
            base_revision=args.base_revision,
            changes=changes,
            resolutions=resolutions,
            **({"section": args.section} if getattr(args, "section", None) else {}),
        )
    if getattr(args, "diff", False):
        changes = _revision_changes(args)
        if args.from_revision is not None:
            if changes or getattr(args, "section", None):
                raise ResearchError(
                    "Historical comparison takes no draft fields or section selector"
                )
            comparison = api.compare_record_revisions(
                args.project,
                kind,
                record_id,
                from_revision=args.from_revision,
                to_revision=args.to_revision,
            )
        elif not changes:
            raise ResearchError(_missing_draft_message(args))
        else:
            comparison = api.preview_record_changes(
                args.project,
                kind,
                record_id,
                changes=changes,
                **({"section": args.section} if getattr(args, "section", None) else {}),
            )
        return {
            "schema_version": "research-revision-diff-local/1",
            "diff": _revision_diff_text(
                comparison,
                section=getattr(args, "section", None) if args.format == "text" else None,
            ),
        }
    if args.update:
        if getattr(args, "latest", False) and args.expected_revision is None:
            current = api.get_record(args.project, kind, record_id)
            args.expected_revision = current["record"]["revision"]
            if args.expected_snapshot is None:
                args.expected_snapshot = current["snapshot"]
        if args.expected_revision is None or not args.change_kind or not args.reason:
            raise ResearchError(
                "Updates require --expected-revision (or --latest), --change-kind and --reason; run --inspect first to read the current revision"
            )
        if args.expected_revision < 1:
            raise ResearchError("Expected revision must be positive")
        try:
            changes = _revision_changes(args)
            if not changes:
                raise ResearchError(_missing_draft_message(args))
            options: dict[str, Any] = {}
            if getattr(args, "section", None):
                options["section"] = args.section
            if args.dry_run:
                options["dry_run"] = True
            result = api.revise_record(
                args.project,
                kind,
                record_id,
                changes=changes,
                expected_snapshot=args.expected_snapshot,
                expected_revision=args.expected_revision,
                change_kind=args.change_kind,
                reason=args.reason,
                actor=args.actor,
                **options,
            )
            if args.compact:
                from .presentation import revision_write_summary

                return revision_write_summary(result, expected_revision=args.expected_revision)
            return result
        except ResearchConflictError as error:
            raise ResearchConflictError(
                f"{error}. Use --prepare --base-revision {args.expected_revision} "
                "with your draft fields to review current changes before saving"
            ) from None
    if args.history:
        return api.record_history(args.project, kind, record_id)
    if args.revision is not None and args.revision < 1:
        raise ResearchError("Revision must be positive")
    if bounded_dossier:
        # The ordinary dossier branch owns bounded details for every selector.
        return None
    if kind == "dossier" and args.revision is None:
        from .dossier_metrics import DossierMetricsSource

        return api.get_record(args.project, kind, record_id, metrics_source=DossierMetricsSource())
    return api.get_record(args.project, kind, record_id, revision=args.revision)


def _dossier_list_options(args: argparse.Namespace) -> list[str] | None:
    from .repository import ResearchError

    list_incompatible_fields = (
        *REVISION_FIELDS["dossier"],
        "section",
        "revision",
        "export_edit",
        "edit_file",
        "output",
    )
    record_modes = (
        "summary",
        "omit_citations",
        "update",
        "prepare",
        "diff",
        "history",
        "inspect",
    )
    has_record_selector = args.dossier_id or any(
        getattr(args, field, None) is not None for field in list_incompatible_fields
    ) or any(getattr(args, mode, False) for mode in record_modes)
    conflicts_with_collection = has_record_selector or args.preamble or args.body_only
    if (
        getattr(args, "set_collection", None) is not None
        or getattr(args, "delete_collection", None) is not None
    ):
        if (
            conflicts_with_collection
            or getattr(args, "action", None) is not None
            or getattr(args, "filter_tags", None) is not None
            or getattr(args, "collection", None) is not None
        ):
            raise ResearchError(
                "--set-collection and --delete-collection cannot be combined with record selectors, filters or dossier revision fields"
            )
        if getattr(args, "set_collection", None) is not None and not getattr(
            args, "collection_name", None
        ):
            raise ResearchError("--set-collection requires --collection-name NAME")
        if getattr(args, "delete_collection", None) is not None and (
            getattr(args, "collection_name", None) is not None
            or getattr(args, "dossiers", None) is not None
        ):
            raise ResearchError(
                "--delete-collection takes no --collection-name or --dossiers"
            )
    elif (
        getattr(args, "collection_name", None) is not None
        or getattr(args, "dossiers", None) is not None
    ):
        raise ResearchError(
            "--collection-name and --dossiers require --set-collection COLLECTION_ID"
        )
    if getattr(args, "collection", None) is not None and conflicts_with_collection:
        raise ResearchError(
            "--collection filters dossier lists only; do not combine it with a selected record or creation/revision fields"
        )

    filter_tags = getattr(args, "filter_tags", None)
    if filter_tags is None:
        return None

    from pydantic import TypeAdapter

    from .models import Dossier

    if has_record_selector:
        raise ResearchError(
            "--tag filters dossier lists only; do not combine it with a selected record or creation/revision fields"
        )
    try:
        adapter: TypeAdapter[list[str]] = TypeAdapter(cast(Any, Dossier.model_fields["tags"].annotation))
        dossier_tags = adapter.validate_python(filter_tags, strict=True)
    except ValidationError as error:
        raise ResearchError(f"Invalid --tag filter: {error}") from None
    if any(not tag.strip() for tag in dossier_tags):
        raise ResearchError("--tag requires a nonblank stored tag")
    return dossier_tags
