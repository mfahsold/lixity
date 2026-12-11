"""Run research commands and expose the command parser and discovery interface."""

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from ._cli_input import (
    _dossier_content,
    _geography,
    _json_object,
    _json_payload,
    _read_json_file,
    _source_context,
)
from ._cli_parser import COMMAND_DEFINITIONS as COMMAND_DEFINITIONS
from ._cli_parser import OUTPUT_FORMATS as OUTPUT_FORMATS
from ._cli_parser import command_metadata as command_metadata
from ._cli_parser import configure as configure
from ._cli_revisions import _dossier_list_options, _revision_action, _revision_diff_text
from .limits import MAX_IMAGE_BYTES


def _resolve_manuscript_input(args: argparse.Namespace) -> None:
    """Read an omitted manuscript selection only from the explicit project root."""
    if args.research_command == "terms" and (
        getattr(args, "set_term", None) is not None
        or getattr(args, "delete_term", None) is not None
    ):
        return
    if (
        args.research_command
        not in (
            "review-manuscript",
            "find-anchor",
            "link-manuscript",
            "unlink-manuscript",
            "reconcile-manuscript",
            "compare",
            "terms",
            "dossier-drafts",
            "passage-suggestions",
            "dossier-refresh-character",
            "dossier-from-manuscript",
        )
        or getattr(args, "manuscript", None) is not None
    ):
        return
    from ..workspace import configured_manuscript
    from .repository import Repository, ResearchError

    repository = Repository(args.project)
    if args.research_command not in ("dossier-drafts", "passage-suggestions") or repository.data.is_dir():
        repository.snapshot()
    args.manuscript = configured_manuscript(repository.root)
    if args.manuscript is None:
        raise ResearchError(
            "Supply a manuscript path or --manuscript PATH, or set manuscript in the selected project's root-local config"
        )


def _current_project() -> str:
    """Use only a verified initialized archive rooted in the current directory."""
    from .repository import Repository, ResearchError

    try:
        root = Path.cwd()
        Repository(root).snapshot()
    except (OSError, ResearchError) as error:
        raise ResearchError(
            f"No valid initialized research project in the current directory: {error}. "
            "Use --project PATH or run from the project root"
        ) from error
    return str(root)


def _record_text(result: dict[str, Any], *, kind: str | None = None) -> str:
    """Render a record, immutable version history, or an explicit diff preview."""
    from .presentation import geography_report, safe_text

    def prose(value: Any) -> str:
        return "\n".join(safe_text(line) for line in str(value).split("\n"))

    if result.get("schema_version") == "research-revision-write-preview-local/1":
        return _revision_diff_text(result) + "\n"
    if result.get("schema_version") == "research-revision-diff-local/1":
        return str(result["diff"]).rstrip() + "\n"
    if result.get("schema_version") == "research-history-local/1":
        lines = [
            f"# {safe_text(result['kind'])} {safe_text(result['record_id'])} history",
            "",
            f"Latest {'revision' if result['kind'] == 'dossier' else 'version'}: {result['latest_revision']}",
        ]
        for revision in result["revisions"]:
            label = "Revision" if result["kind"] == "dossier" else "Version"
            lines.extend(
                [
                    "",
                    f"{label} {revision['revision']}",
                    f"Created: {safe_text(revision['created_at'])}",
                    f"Actor: {safe_text(revision['created_by'])}",
                ]
            )
            change = revision.get("change")
            if change:
                lines.append(f"{safe_text(change['change_kind'])}: {safe_text(change['reason'])}")
        return "\n".join(lines) + "\n"
    record = result.get("record") or result
    title = record.get("title") or record.get("id") or "record"
    revision = record.get("revision")
    lines = [f"# {safe_text(title)}", ""]
    if revision is not None:
        label = "Revision" if (kind or result.get("kind")) == "dossier" else "Version"
        lines.append(f"{label} {revision}")
    if record.get("section"):
        level = record.get("section_level")
        heading = (
            f"{'#' * level} {safe_text(record['section'])}"
            if level is not None
            else f"Section: {safe_text(record['section'])} (implicit preamble)"
        )
        lines.extend(["", heading])
    body = (
        record["content"]
        if "content" in record
        else (
            record.get("body")
            or record.get("excerpt")
            or record.get("statement")
            or record.get("rationale")
        )
    )
    if body:
        lines.extend(["", prose(body)])
    impact = record.get("impact_on_plot")
    if impact:
        lines.extend(["", f"Impact on plot: {prose(impact)}"])
    if "body_length" in record:
        lines.extend(
            [
                "",
                f"Image references: {len(result.get('images', []))}",
                f"PDF/video references: {len(result.get('media', []))}",
            ]
        )
    if isinstance(summary := result.get("geography_summary"), dict):
        lines.extend(["", geography_report(summary)])
    manuscript_evidence = result.get("manuscript_evidence")
    if isinstance(manuscript_evidence, dict):
        me_summary = manuscript_evidence.get("summary") or {}
        quote_count = int(me_summary.get("quote_link_count", 0) or 0)
        occurrence_count = int(me_summary.get("term_occurrence_count", 0) or 0)
        term_items = manuscript_evidence.get("terms") or []
        lines.extend(["", "## Manuscript evidence (read-only)"])
        lines.append(f"Quote links: {quote_count}; term occurrences: {occurrence_count}")
        for term in term_items:
            if not isinstance(term, dict):
                continue
            term_name = safe_text(term.get("term") or "")
            count = int(term.get("occurrence_count", 0) or 0)
            chapters = term.get("chapters_present") or []
            chapter_text = ", ".join(str(ch) for ch in chapters) if chapters else "-"
            lines.append(f"- {term_name}: {count} occurrence(s) in chapters {chapter_text}")
    return "\n".join(lines).rstrip() + "\n"


def _normalize_cli_identifiers(args: argparse.Namespace) -> None:
    """Accept complete bare UUIDv4 selectors without loosening stored/HTTP IDs."""

    def identifier(value: str) -> str:
        if re.fullmatch(
            r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}",
            value,
            flags=re.IGNORECASE,
        ):
            return "urn:uuid:" + value.lower()
        return value

    for field in (
        "action",
        "record_id",
        "source_id",
        "source_version_id",
        "version_id",
        "passage",
        "passage_id",
        "claim_id",
        "dossier_id",
        "decision_id",
        "relation_id",
        "evidence_link_id",
        "link_id",
        "from_claim_id",
        "to_claim_id",
    ):
        value = getattr(args, field, None)
        if isinstance(value, str):
            setattr(args, field, identifier(value))
    for field in ("evidence", "dossiers"):
        value = getattr(args, field, None)
        if isinstance(value, str):
            setattr(args, field, ",".join(identifier(part.strip()) for part in value.split(",")))
    if getattr(args, "pair", None):
        args.pair = [(identifier(did), path) for did, path in args.pair]
    pins = getattr(args, "dossier_revisions", None)
    if pins is not None:
        value = json.loads(pins)
        if isinstance(value, dict):
            normalized = {identifier(key): revision for key, revision in value.items()}
            if len(normalized) != len(value):
                from .repository import ResearchError

                raise ResearchError("Dossier revision keys identify the same record more than once")
            args.dossier_revisions = json.dumps(normalized)


def run(args: argparse.Namespace) -> int:
    import sqlite3

    from . import api
    from .repository import ResearchError

    try:
        _normalize_cli_identifiers(args)
        command = args.research_command
        section = getattr(args, "section", None)
        if section is not None and not section.strip():
            raise ResearchError("--section requires a nonblank heading")
        if getattr(args, "action", None) == "list":
            creation = (
                "title",
                "statement",
                "rationale",
                "impact_on_plot",
                "file",
                "body",
                "geography",
            )
            if any(getattr(args, name, None) for name in creation):
                raise ResearchError(
                    "The list verb does not create records; drop the list verb or the creation fields"
                )
        if (
            command not in ("schema", "init", "restore", "zotero-restore", "ocr-status", "extract-article")
            and args.project is None
        ):
            args.project = _current_project()
        _resolve_manuscript_input(args)
        # Normalize positional selectors without overriding an explicit revision mode.
        if command in ("dossier", "claim", "decision", "sources"):
            action = getattr(args, "action", None)
            rid = getattr(args, "record_id", None)
            flag = {
                "dossier": "dossier_id",
                "claim": "claim_id",
                "decision": "decision_id",
                "sources": "source_id",
            }[command]
            if action == "list" and (rid is not None or getattr(args, flag, None) is not None):
                raise ResearchError("The list verb takes no record ID")
            # If action is a verb, keep it; if it looks like a record ID, shift.
            if action in ("show", "inspect"):
                if rid is None and getattr(args, flag, None) is None:
                    raise ResearchError("show/inspect requires a record ID")
                # A dossier export owns its explicit mode, like a historical
                # read; the selector verb must not add a conflicting flag.
                if command != "dossier" or (args.revision is None and args.export_edit is None):
                    args.inspect = True
            elif action is not None and action != "list":
                if rid is not None:
                    raise ResearchError(
                        "Choose list, show/inspect RECORD_ID, or one positional record ID"
                    )
                rid = action
                args.action = None
                if not any(
                    getattr(args, mode, None)
                    for mode in (
                        "update",
                        "prepare",
                        "diff",
                        "history",
                        "inspect",
                        "revision",
                        "export_edit",
                    )
                ):
                    args.inspect = True
            if rid is not None:
                if getattr(args, flag, None) not in (None, rid):
                    raise ResearchError("Positional record ID conflicts with the named record ID")
                setattr(args, flag, rid)
        dossier_tags = _dossier_list_options(args) if command == "dossier" else None
        if command == "ingest":
            if (args.resume and not args.checkpoint) or (
                not args.file and not args.resume and not args.discard_checkpoint
            ):
                print(
                    "[error] Supply --file, or --checkpoint PATH --resume, or --discard-checkpoint PATH",
                    file=sys.stderr,
                )
                return 2
            if args.expected_snapshot and not args.checkpoint:
                print("[error] --expected-snapshot requires --checkpoint", file=sys.stderr)
                return 2
            if args.discard_checkpoint and any(
                (
                    args.file,
                    args.resume,
                    args.dry_run,
                    args.source_id,
                    args.title,
                    args.language,
                    args.context,
                    args.origin_url,
                    args.actor,
                    args.fallback,
                )
            ):
                print(
                    "[error] --discard-checkpoint cannot be combined with capture or dry-run options",
                    file=sys.stderr,
                )
                return 2
        if command == "revise-batch" and bool(args.apply) != (args.expected_snapshot is not None):
            print(
                "[error] --apply and --expected-snapshot must be supplied together; omit both for a read-only preview",
                file=sys.stderr,
            )
            return 2
        if command in ("sources", "audit"):
            human = getattr(args, "format", "json") != "json"
            paginated = getattr(args, "limit", None) is not None or getattr(args, "offset", 0) != 0
            if not human and (getattr(args, "pager", False) or paginated):
                print(
                    "[error] --pager, --limit and --offset require --format text or md; JSON output remains complete",
                    file=sys.stderr,
                )
                return 2
            if paginated and getattr(args, "source_id", None):
                print(
                    "[error] --limit and --offset apply to source lists, not --source-id details",
                    file=sys.stderr,
                )
                return 2
        result: dict[str, Any]
        if command == "schema":
            result = api.schema()
        elif command == "init":
            result = api.init(
                args.project, title=args.title, language=args.language, actor=args.actor
            )
        elif command in ("mark-applied", "reopen"):
            result = api.acknowledge_decision(
                args.project,
                args.decision_id,
                args.dossier_id,
                expected_snapshot=args.expected_snapshot,
                expected_decision_revision=args.expected_decision_revision,
                expected_dossier_revision=args.expected_dossier_revision,
                status="applied" if command == "mark-applied" else "review_needed",
                note=args.note,
                actor=args.actor,
            )
        elif command == "media-context":
            result = api.update_dossier_media_context(
                args.project,
                args.dossier_id,
                args.source_id,
                args.source_version_id,
                expected_snapshot=args.expected_snapshot,
                expected_revision=args.expected_revision,
                context=_source_context(args.context) or {},
                reason=args.reason,
                actor=args.actor,
                dry_run=args.dry_run,
            )
        elif command == "dossier-images":
            result = api.list_dossier_images(
                args.project,
                dossier_id=args.dossier_id,
                limit=args.limit,
                offset=args.offset,
                missing_provenance=args.missing_provenance,
            )
        elif command == "dossier-drafts":
            result = api.manuscript_dossier_drafts(
                args.project,
                args.manuscript,
                language=args.language,
                kind=args.kind,
                exclude_existing=not args.include_existing,
            )
        elif command == "passage-suggestions":
            from .passage_suggestions import passage_suggestions

            result = passage_suggestions(
                args.project, args.manuscript, start_line=args.start_line, end_line=args.end_line,
                language=args.language, kind=args.kind, model=args.model, port=args.port,
            )
        elif command == "dossier-refresh-character":
            result = api.refresh_character_dossier(
                args.project, args.manuscript, args.dossier_id,
                language=args.language, expected_preview_sha256=args.expected_preview_sha256, actor=args.actor,
            )
        elif command == "dossier-from-manuscript":
            result = api.create_dossier_from_manuscript(
                args.project,
                args.manuscript,
                draft_id=args.draft_id,
                kind=args.kind,
                language=args.language,
                actor=args.actor,
                preview_sha256=args.preview_sha256,
            )
        elif command in ("dossier-image", "dossier-media"):
            if not args.allow_retention:
                raise ResearchError(
                    "Explicit local retention permission is required (--allow-retention)"
                )
            if getattr(args, "batch", None):
                from .attachments import ImageBatchItem

                if (
                    any(
                        getattr(args, field, None) is not None
                        for field in (
                            "caption",
                            "section",
                            "replace_reference",
                            "title",
                            "context",
                            "origin_url",
                        )
                    )
                    or args.alt
                    or args.change_kind != "supersession"
                ):
                    raise ResearchError(
                        "Put per-image metadata and placement inside the batch manifest"
                    )
                manifest = Path(args.batch).expanduser().resolve()
                with manifest.open("rb") as stream:
                    batch_bytes = stream.read(1024 * 1024 + 1)
                if len(batch_bytes) > 1024 * 1024:
                    raise ResearchError("Image batch manifest exceeds 1 MiB")
                document = json.loads(batch_bytes)
                if (
                    not isinstance(document, dict)
                    or set(document) != {"schema_version", "items"}
                    or document["schema_version"] != "research-dossier-image-batch/1"
                    or not isinstance(document["items"], list)
                    or not 1 <= len(document["items"]) <= 100
                ):
                    raise ResearchError(
                        "Expected research-dossier-image-batch/1 with only schema_version and items"
                    )
                batch_items = [ImageBatchItem.model_validate(item) for item in document["items"]]
                batch_resolved = []
                for batch_item in batch_items:
                    batch_values = batch_item.model_dump()
                    batch_path = Path(batch_item.file).expanduser()
                    batch_values["file"] = str(
                        batch_path if batch_path.is_absolute() else manifest.parent / batch_path
                    )
                    batch_resolved.append(batch_values)
                result = api.attach_dossier_images(
                    args.project,
                    args.dossier_id,
                    batch_resolved,
                    expected_snapshot=args.expected_snapshot,
                    expected_revision=args.expected_revision,
                    allow_retention=True,
                    dry_run=args.dry_run,
                    reason=args.reason or "Attach reviewed image batch.",
                    actor=args.actor,
                )
                if args.compact and not args.dry_run:
                    from .presentation import revision_write_summary

                    result = revision_write_summary(
                        result, expected_revision=args.expected_revision
                    )
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return 0
            if getattr(args, "dry_run", False):
                raise ResearchError("--dry-run currently requires an explicit --batch manifest")
            context = _source_context(args.context)
            image_path = Path(args.file).expanduser()
            with image_path.open("rb") as image_file:
                content = image_file.read(
                    (MAX_IMAGE_BYTES if command == "dossier-image" else api.MAX_PDF_BYTES) + 1
                )
            if command == "dossier-media":
                from .media import validate_media

                validate_media(content, filename=image_path.name)
            attach = (
                api.attach_dossier_image if command == "dossier-image" else api.attach_dossier_media
            )
            result = attach(
                args.project,
                args.dossier_id,
                content,
                filename=image_path.name,
                expected_snapshot=args.expected_snapshot,
                expected_revision=args.expected_revision,
                allow_retention=args.allow_retention,
                alt=args.alt,
                caption=args.caption,
                section=args.section,
                replace_reference=args.replace_reference,
                title=args.title,
                context=context,
                origin_url=args.origin_url,
                reason=args.reason,
                change_kind=args.change_kind,
                actor=args.actor,
            )
            if args.compact:
                from .presentation import revision_write_summary

                result = revision_write_summary(result, expected_revision=args.expected_revision)
        elif command == "ingest":
            context = _source_context(getattr(args, "context", None))
            start_time = time.monotonic()

            def _cli_progress(stage: str, message: str) -> None:
                if getattr(args, "progress", False) or sys.stderr.isatty():
                    elapsed = time.monotonic() - start_time
                    print(f"[{stage}] ({elapsed:.1f}s) {message}", file=sys.stderr, flush=True)

            files = args.file if isinstance(args.file, list) else [args.file] if args.file else None
            if args.discard_checkpoint:
                result = api.discard_ingest_checkpoint(
                    args.project, checkpoint=args.discard_checkpoint
                )
            elif args.checkpoint:
                result = api.ingest_checkpoint(
                    args.project,
                    files,
                    checkpoint=args.checkpoint,
                    resume=args.resume,
                    allow_retention=args.allow_retention,
                    source_id=args.source_id,
                    title=args.title,
                    language=args.language,
                    actor=args.actor,
                    dry_run=args.dry_run,
                    context=context,
                    origin_url=args.origin_url,
                    expected_snapshot=args.expected_snapshot,
                    allow_fallback=True if args.fallback else None,
                    progress_callback=_cli_progress,
                )
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return 0 if result["complete"] else 1
            elif files is not None and len(files) > 1:
                if args.source_id:
                    raise ResearchError("Cannot specify --source-id when ingesting multiple files")
                items: list[dict[str, Any]] = []
                succeeded = 0
                failed = 0

                def _ingest_one(file_item: Any) -> tuple[dict[str, Any], bool]:
                    try:
                        res = api.ingest(
                            args.project,
                            file_item,
                            allow_retention=args.allow_retention,
                            language=args.language,
                            actor=args.actor or "local-author",
                            dry_run=args.dry_run,
                            context=context,
                            origin_url=args.origin_url,
                            allow_fallback=getattr(args, "fallback", False),
                            progress_callback=_cli_progress,
                        )
                        return (
                            {
                                "file": str(file_item),
                                "ok": True,
                                "source_id": res["source_id"],
                                "passages": res["passages"],
                                "warnings": res.get("warnings", []),
                            },
                            True,
                        )
                    except (ResearchError, OSError, ValueError) as exc:
                        return ({"file": str(file_item), "ok": False, "error": str(exc)}, False)

                for f in files:
                    item, ok = _ingest_one(f)
                    items.append(item)
                    if ok:
                        succeeded += 1
                    else:
                        failed += 1
                result = {
                    "schema_version": "research-batch-ingest-local/1",
                    "items": items,
                    "succeeded": succeeded,
                    "failed": failed,
                    "total": len(files),
                    "dry_run": args.dry_run,
                }
                sys.stdout.write(json.dumps(result, indent=2) + "\n")
                return 1 if failed > 0 else 0
            else:
                if files is None:
                    raise ResearchError("Source files are required")
                result = api.ingest(
                    args.project,
                    files[0],
                    allow_retention=args.allow_retention,
                    source_id=args.source_id,
                    title=args.title,
                    language=args.language,
                    actor=args.actor or "local-author",
                    dry_run=args.dry_run,
                    context=context,
                    origin_url=args.origin_url,
                    allow_fallback=getattr(args, "fallback", False),
                    progress_callback=_cli_progress,
                )
        elif command == "zotero" or command.startswith("zotero-"):
            from . import _zotero_cli

            result = _zotero_cli.run(args)
        elif command == "manuscript-links":
            result = api.list_manuscript_links(
                args.project, claim_id=args.claim_id, include_retracted=args.include_retracted
            )
        elif command == "review-manuscript":
            result = api.review_manuscript_links(
                args.project, args.manuscript, language=args.language
            )
        elif command == "terms":
            if getattr(args, "set_term", None) is not None:
                if (
                    getattr(args, "term", None) is not None
                    or getattr(args, "manuscript", None) is not None
                ):
                    raise ResearchError(
                        "--set-term cannot be combined with --term or a manuscript path"
                    )
                raw_aliases = getattr(args, "aliases", "") or ""
                aliases = [item.strip() for item in raw_aliases.split(",") if item.strip()]
                scoped_list: list[dict[str, Any]] = []
                for spec in getattr(args, "scoped_alternatives", None) or []:
                    form_part, sep, ch_part = str(spec).rpartition(":")
                    if not form_part.strip() or not sep or not ch_part.strip():
                        raise ResearchError(
                            "Each --scoped-alternative must have format FORM:CH1,CH2"
                        )
                    try:
                        chapters = [int(ch.strip()) for ch in ch_part.split(",") if ch.strip()]
                    except ValueError:
                        raise ResearchError(
                            "Scoped alternative chapters must be positive integers"
                        ) from None
                    scoped_list.append({"term": form_part.strip(), "chapters": chapters})
                result = api.save_term_profile(
                    args.project,
                    args.set_term,
                    aliases=aliases,
                    scoped_alternatives=scoped_list,
                    case_sensitive=bool(getattr(args, "case_sensitive", False)),
                    strict_boundaries=getattr(args, "strict_boundaries", None),
                    match_compounds=bool(getattr(args, "match_compounds", False)),
                    dossier_id=getattr(args, "dossier_id", None),
                    claim_id=getattr(args, "claim_id", None),
                )
            elif getattr(args, "delete_term", None) is not None:
                if (
                    getattr(args, "term", None) is not None
                    or getattr(args, "manuscript", None) is not None
                    or getattr(args, "aliases", None) is not None
                    or getattr(args, "scoped_alternatives", None) is not None
                    or getattr(args, "case_sensitive", False)
                    or getattr(args, "strict_boundaries", None) is not None
                    or getattr(args, "match_compounds", None) is not None
                    or getattr(args, "dossier_id", None) is not None
                    or getattr(args, "claim_id", None) is not None
                ):
                    raise ResearchError(
                        "--delete-term takes no term profile fields, --term filter or manuscript path"
                    )
                result = api.delete_term_profile(args.project, args.delete_term)
            else:
                if (
                    getattr(args, "aliases", None) is not None
                    or getattr(args, "scoped_alternatives", None) is not None
                    or getattr(args, "case_sensitive", False)
                    or getattr(args, "strict_boundaries", None) is not None
                    or getattr(args, "match_compounds", None) is not None
                    or getattr(args, "dossier_id", None) is not None
                    or getattr(args, "claim_id", None) is not None
                ):
                    raise ResearchError("Term profile fields require --set-term TERM")
                result = api.review_manuscript_terms(
                    args.project,
                    args.manuscript,
                    term=getattr(args, "term", None),
                    language=args.language,
                )
        elif command == "unlink-manuscript":
            from .repository import ResearchConflictError

            link_review = api.review_manuscript_links(args.project, args.manuscript)
            if (
                args.expected_snapshot is not None
                and link_review["snapshot"] != args.expected_snapshot
            ):
                raise ResearchConflictError("Research snapshot changed; reload before retracting")
            row = next(
                (item for item in link_review["links"] if item["link_id"] == args.link_id), None
            )
            if row is None:
                raise ResearchError("Unknown manuscript association for this manuscript")
            expected_revision = (
                args.expected_revision if args.expected_revision is not None else row["revision"]
            )
            result = api.retract_manuscript_link(
                args.project,
                args.manuscript,
                args.link_id,
                expected_project_id=link_review["project_id"],
                expected_snapshot=link_review["snapshot"],
                expected_revision=expected_revision,
                reason=args.reason,
                actor=args.actor,
            )
        elif command == "link-manuscript":
            if not args.allow_retention:
                raise ResearchError(
                    "Explicit local retention permission is required (--allow-retention)"
                )
            from ..io import FileUtils
            from .manuscript import _source_path
            from .repository import Repository

            if args.selection is not None:
                selection_payload = _json_object(args.selection, "Selection")
            else:
                resolved = api.resolve_manuscript_anchor(
                    args.project,
                    args.manuscript,
                    query=args.quote,
                    line=args.line,
                    language=args.language,
                )
                selection_payload = {
                    key: resolved[key]
                    for key in (
                        "start_line",
                        "end_line",
                        "paragraph_sha256",
                        "start",
                        "end",
                        "quote",
                    )
                }
            repository = Repository(args.project)
            snapshot = repository.snapshot()
            source_path, _relative = _source_path(repository, args.manuscript)
            source_sha256 = args.expected_source_sha256
            if source_sha256 is None:
                source_sha256 = FileUtils.read_source_snapshot(str(source_path))[1]
            result = api.link_manuscript_claim(
                args.project,
                args.manuscript,
                args.claim_id,
                claim_revision=args.claim_revision,
                selection=selection_payload,
                expected_project_id=snapshot.project.id,
                expected_snapshot=args.expected_snapshot or snapshot.digest,
                expected_source_sha256=source_sha256,
                allow_retention=True,
                note=args.note,
                actor=args.actor,
                language=args.language,
            )
        elif command == "find-anchor":
            result = api.resolve_manuscript_anchor(
                args.project,
                args.manuscript,
                query=args.query,
                query_format=args.query_format,
                line=args.line,
                language=args.language,
            )
        elif command == "reconcile-manuscript":
            from ..io import FileUtils
            from .manuscript import _source_path
            from .repository import Repository, ResearchConflictError

            repository = Repository(args.project)
            link_review = api.review_manuscript_links(
                args.project, args.manuscript, language=args.language
            )
            if (
                args.expected_snapshot is not None
                and link_review["snapshot"] != args.expected_snapshot
            ):
                raise ResearchConflictError("Research snapshot changed; reload before reconciling")
            source_path, _relative = _source_path(repository, args.manuscript)
            source_sha256 = args.expected_source_sha256
            if source_sha256 is None:
                source_sha256 = FileUtils.read_source_snapshot(str(source_path))[1]
            if args.new_quote is not None and args.link_id is None:
                raise ResearchError("--new-quote requires --link-id")
            if args.new_quote is not None and not args.accept_moved:
                row = next(
                    (item for item in link_review["links"] if item["link_id"] == args.link_id), None
                )
                if row is None:
                    raise ResearchError("Unknown manuscript association for this manuscript")
                resolved = api.resolve_manuscript_anchor(
                    args.project,
                    args.manuscript,
                    query=args.new_quote,
                    line=args.line,
                    language=args.language,
                )
                result = {
                    "schema_version": "research-manuscript-reconcile-local/1",
                    "project_id": link_review["project_id"],
                    "snapshot": link_review["snapshot"],
                    "source_path": link_review["source_path"],
                    "dry_run": True,
                    "candidates": [
                        {
                            "link_id": row["link_id"],
                            "revision": row["revision"],
                            "claim_title": row.get("claim_title"),
                            "anchor_state": row["anchor_state"],
                            "old_quote": row["anchor"]["quote"],
                            "new_quote": resolved["quote"],
                            "candidate_lines": [resolved["start_line"]],
                        }
                    ],
                }
            elif not (
                args.accept_moved
                or args.accept_claim_updates
                or getattr(args, "accept_all_moved", False)
            ):
                movable = [
                    row
                    for row in link_review["links"]
                    if row["anchor_state"] in ("moved", "adjusted")
                    and (args.link_id is None or row["link_id"] == args.link_id)
                ]
                result = {
                    "schema_version": "research-manuscript-reconcile-local/1",
                    "project_id": link_review["project_id"],
                    "snapshot": link_review["snapshot"],
                    "source_path": link_review["source_path"],
                    "dry_run": True,
                    "candidates": [
                        {
                            "link_id": row["link_id"],
                            "revision": row["revision"],
                            "claim_title": row.get("claim_title"),
                            "anchor_state": row["anchor_state"],
                            "candidate_lines": row["candidate_lines"],
                        }
                        for row in movable
                    ],
                }
            elif args.link_id is not None:
                row = next(
                    (item for item in link_review["links"] if item["link_id"] == args.link_id), None
                )
                if row is None:
                    raise ResearchError("Unknown manuscript association for this manuscript")
                claim_revision = (
                    row["claim_current_revision"]
                    if args.accept_claim_updates and row["claim_changed"]
                    else None
                )
                if args.accept_moved:
                    result = api.reanchor_manuscript_link(
                        args.project,
                        args.manuscript,
                        args.link_id,
                        expected_project_id=link_review["project_id"],
                        expected_snapshot=link_review["snapshot"],
                        expected_revision=row["revision"],
                        expected_source_sha256=source_sha256,
                        actor=args.actor,
                        language=args.language,
                        new_claim_revision=claim_revision,
                        new_quote=args.new_quote,
                        line=args.line,
                        reason=args.reason,
                    )
                else:
                    if claim_revision is None:
                        raise ResearchError(
                            "No changed claim revision to accept for this association"
                        )
                    result = api.reanchor_manuscript_claim_revision(
                        args.project,
                        args.manuscript,
                        args.link_id,
                        expected_project_id=link_review["project_id"],
                        expected_snapshot=link_review["snapshot"],
                        expected_revision=row["revision"],
                        expected_source_sha256=source_sha256,
                        new_claim_revision=claim_revision,
                        actor=args.actor,
                        reason=args.reason,
                    )
            else:
                accept_all = getattr(args, "accept_all_moved", False)
                candidates = [
                    row
                    for row in link_review["links"]
                    if (accept_all and row["anchor_state"] in ("resolved", "moved", "adjusted"))
                    or (args.accept_moved and row["anchor_state"] in ("moved", "adjusted"))
                    or (args.accept_claim_updates and row["claim_changed"])
                ]
                batch_snapshot = (
                    link_review["snapshot"] if args.expected_snapshot is not None else None
                )
                result = api.reconcile_manuscript_links(
                    args.project,
                    args.manuscript,
                    candidates,
                    expected_source_sha256=source_sha256,
                    actor=args.actor,
                    language=args.language,
                    accept_moved=args.accept_moved or accept_all,
                    accept_claim_updates=args.accept_claim_updates,
                    accept_all_moved=accept_all,
                    reason=args.reason,
                    expected_project_id=link_review["project_id"] if batch_snapshot else None,
                    expected_snapshot=batch_snapshot,
                )
        elif command == "reindex":
            result = api.reindex(args.project)
        elif command == "search":
            result = api.search(
                args.project,
                args.query,
                limit=args.limit,
                scope=args.scope,
                ensure_fresh=not args.strict,
            )
            warnings = result["warnings"]
            refresh = next((warning for warning in warnings if "refreshed" in warning), None)
            if not args.strict and refresh is not None:
                print(
                    "[search] Search index was refreshed to current snapshot (use --strict to require manual reindexing)",
                    file=sys.stderr,
                )
            if getattr(args, "format", "json") == "text":
                from .presentation import search_report

                notices = [warning for warning in warnings if warning != refresh]
                print(search_report(result["hits"], query=args.query, scope=args.scope, warnings=notices), end="")
                return 0
        elif command == "cite":
            if args.passage:
                if args.pick is not None or args.expected_snapshot is not None:
                    raise ResearchError("--pick and --expected-snapshot apply only to --query")
                result = api.cite(args.project, args.passage)
            else:
                from .citation_selection import resolve_query

                result, selected = resolve_query(
                    args.project,
                    args.query,
                    pick=args.pick,
                    expected_snapshot=args.expected_snapshot,
                )
                if not selected:
                    print(json.dumps(result, ensure_ascii=False, indent=2))
                    return 1
        elif command in ("analyze", "dashboard"):
            thresholds = _json_payload(args.thresholds) if args.thresholds else None
            if command == "dashboard":
                html = api.source_dashboard(
                    args.project, args.source_id, version_id=args.version_id, thresholds=thresholds
                )
                sys.stdout.write(html)
                return 0
            result = api.analyze_source(
                args.project, args.source_id, version_id=args.version_id, thresholds=thresholds
            )
        elif command == "compare":
            language = getattr(args, "language", None)
            if language is None:
                from ..config import read_explicit_project_config
                from ..language import LANGUAGE_CHOICES
                from .repository import Repository

                language = read_explicit_project_config(Repository(args.project).root).get(
                    "language", "en"
                )
                if not isinstance(language, str) or language not in LANGUAGE_CHOICES:
                    raise ResearchError(f"Unsupported project manuscript language: {language!r}")
            format_choice: Literal["json", "md"] = (
                "md" if getattr(args, "format", "json") == "md" else "json"
            )
            raw = api.compare_source(
                args.project,
                args.source_id,
                args.manuscript,
                version_id=args.version_id,
                language=language,
                top_n=getattr(args, "top_n", 20),
                format=format_choice,
            )
            if getattr(args, "output", None):
                out_path = Path(args.output).expanduser().resolve()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(raw, str):
                    out_path.write_text(raw, encoding="utf-8")
                else:
                    out_path.write_text(
                        json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8"
                    )
                result = {"ok": True, "output": str(out_path), "format": format_choice}
            else:
                if isinstance(raw, str):
                    print(raw, end="")
                    return 0
                result = raw
        elif command == "sources":
            if getattr(args, "source_id", None):
                result = api.get_source(args.project, args.source_id)
            else:
                result = api.list_sources(args.project)
        elif command == "decision-impact":
            result = api.decision_impact(args.project, args.decision_id)
        elif command == "review":
            if getattr(args, "prepare_batch", None):
                from .dossier_edit import write_research_draft_file

                raw_actions = _read_json_file(args.prepare_batch)
                if isinstance(raw_actions, dict) and "actions" in raw_actions:
                    actions = raw_actions["actions"]
                elif isinstance(raw_actions, list):
                    actions = raw_actions
                else:
                    raise ResearchError(
                        "Expected a JSON list of pin-review actions or an object with an 'actions' list"
                    )
                batch_res = api.prepare_pin_review_batch(args.project, actions, actor=args.actor)
                if args.output is not None:
                    packet = batch_res.get("batch_packet")
                    if not packet or not packet.get("ready"):
                        raise ResearchError(
                            "Cannot write revision packet: one or more pin-review actions failed"
                        )
                    write_research_draft_file(
                        args.project,
                        args.output,
                        json.dumps(packet, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                    )
                    result = packet
                else:
                    result = batch_res
            else:
                result = api.editorial_review(args.project)
        elif command == "check-dossiers":
            from .dossier_edit import check_dossier_files

            result = check_dossier_files(args.project, args.collection, args.pair, args.draft)
            if args.format == "text":
                from .presentation import safe_text

                for item in result["items"]:
                    print(safe_text(f"{item['status']}  {item.get('title', '')}  {item.get('path', '')}  "
                                    f"{item.get('revision', '')}  {item.get('reason', '')}"))
                return int(not result["ok"])
        elif command == "revise-batch":
            operations = _read_json_file(args.file)
            if not isinstance(operations, (list, dict)):
                raise ResearchError(
                    "Batch file must contain a JSON operations list or a research-revision-batch-local/1 preview"
                )
            if args.apply:
                result = api.apply_record_revisions(
                    args.project,
                    operations,
                    expected_snapshot=args.expected_snapshot,
                    actor=args.actor,
                )
            else:
                result = api.prepare_record_revisions(args.project, operations, actor=args.actor)
        elif (
            command in ("dossier", "claim", "link-evidence", "decision", "relate")
            and (revision_result := _revision_action(args)) is not None
        ):
            result = revision_result
        elif command == "dossier":
            if getattr(args, "set_collection", None) is not None:
                raw_dossiers = getattr(args, "dossiers", "") or ""
                dossier_ids = [item.strip() for item in raw_dossiers.split(",") if item.strip()]
                result = api.save_dossier_collection(
                    args.project,
                    args.set_collection,
                    name=args.collection_name,
                    dossier_ids=dossier_ids,
                )
            elif getattr(args, "delete_collection", None) is not None:
                result = api.delete_dossier_collection(args.project, args.delete_collection)
            elif getattr(args, "dossier_id", None):
                result = api.get_dossier(
                    args.project,
                    args.dossier_id,
                    section=getattr(args, "section", None),
                    preamble=args.preamble,
                    revision=args.revision,
                    summary=getattr(args, "summary", False),
                    include_citations=not getattr(args, "omit_citations", False),
                    manuscript=getattr(args, "manuscript", None),
                )
            elif getattr(args, "title", None) and (args.file is not None or args.body is not None):
                body = _dossier_content(file=args.file, body=args.body)
                if body is None:
                    raise ResearchError("Creating a dossier requires --file PATH or --body TEXT")
                raw_tags = getattr(args, "tags", "") or ""
                tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
                raw_ev = getattr(args, "evidence", "") or ""
                evidence = [e.strip() for e in raw_ev.split(",") if e.strip()]
                result = api.create_dossier(
                    args.project,
                    args.title,
                    body,
                    language=args.language,
                    tags=tags,
                    evidence_ids=evidence,
                    geography=_geography(args.geography),
                    actor=args.actor,
                )
            else:
                result = api.list_dossiers(
                    args.project, collection=getattr(args, "collection", None)
                )
                if dossier_tags is not None:
                    result["dossiers"] = [
                        dossier
                        for dossier in result["dossiers"]
                        if all(tag in dossier["tags"] for tag in dossier_tags)
                    ]
        elif command == "claim":
            if getattr(args, "claim_id", None) and not getattr(args, "title", None):
                result = api.list_evidence_links(args.project, claim_id=args.claim_id)
            elif getattr(args, "title", None) and getattr(args, "statement", None):
                raw_tags = getattr(args, "tags", "") or ""
                tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
                raw_actors = getattr(args, "actors", "") or ""
                actors = [a.strip() for a in raw_actors.split(",") if a.strip()]
                result = api.create_claim(
                    args.project,
                    title=args.title,
                    statement=args.statement,
                    confidence=args.confidence or "hypothetical",
                    time_period=getattr(args, "time_period", None),
                    place=getattr(args, "place", None),
                    actors=actors,
                    dossier_id=getattr(args, "dossier_id", None),
                    tags=tags,
                    actor=args.actor,
                )
            else:
                result = api.list_claims(args.project, dossier_id=getattr(args, "dossier_id", None))
        elif command == "timeline":
            result = api.timeline(args.project, dossier_id=args.dossier_id)
        elif command == "relate":
            if bool(args.from_claim_id) != bool(args.to_claim_id):
                raise ResearchError(
                    "Supply both FROM_CLAIM and TO_CLAIM, or omit both to list relationships"
                )
            if args.state is not None:
                raise ResearchError("--state requires a reviewed --update or --prepare")
            if args.from_claim_id:
                if args.claim_id or args.include_retracted:
                    raise ResearchError(
                        "--claim-id and --include-retracted select lists, not new relationships"
                    )
                result = api.create_claim_relation(
                    args.project,
                    args.from_claim_id,
                    args.to_claim_id,
                    relation=args.relation or "causes",
                    rationale=args.rationale,
                    from_claim_revision=args.from_claim_revision,
                    to_claim_revision=args.to_claim_revision,
                    expected_snapshot=args.expected_snapshot,
                    actor=args.actor,
                )
            else:
                if any(
                    value is not None
                    for value in (
                        args.relation,
                        args.rationale,
                        args.from_claim_revision,
                        args.to_claim_revision,
                        args.expected_snapshot,
                    )
                ):
                    raise ResearchError(
                        "Relationship creation options require both claim endpoints"
                    )
                result = api.list_claim_relations(
                    args.project, claim_id=args.claim_id, include_retracted=args.include_retracted
                )
        elif command in ("link-evidence", "link"):
            if not args.claim_id or not args.passage_id:
                names = (
                    "PASSAGE_ID and CLAIM_ID"
                    if command == "link"
                    else "--claim-id and --passage-id"
                )
                raise ResearchError(f"{names} are required to create an evidence link")
            result = api.link_evidence(
                args.project,
                claim_id=args.claim_id,
                passage_id=args.passage_id,
                relation=args.relation or "supports",
                rationale=getattr(args, "rationale", None),
                reviewer=args.reviewer or "author",
                actor=args.actor,
            )
        elif command == "decision":
            if getattr(args, "title", None) and getattr(args, "rationale", None):
                dossier_ids = []
                if getattr(args, "dossier_id", None):
                    dossier_ids.append(args.dossier_id.strip())
                if getattr(args, "dossiers", None):
                    dossier_ids.extend([d.strip() for d in args.dossiers.split(",") if d.strip()])
                result = api.record_decision(
                    args.project,
                    title=args.title,
                    rationale=args.rationale,
                    claim_id=getattr(args, "claim_id", None),
                    deviation_from_fact=bool(args.deviation_from_fact),
                    impact_on_plot=getattr(args, "impact_on_plot", None),
                    dossier_ids=dossier_ids or None,
                    actor=args.actor,
                )
            else:
                result = api.list_decisions(args.project)
        elif command == "withdraw":
            result = api.withdraw(
                args.project,
                args.source_id,
                version_id=args.version_id,
                dossier_id=args.dossier_id,
                expected_snapshot=args.expected_snapshot,
                expected_revision=args.expected_revision,
                dry_run=args.dry_run,
                reason=args.reason,
                actor=args.actor,
            )
        elif command == "purge":
            result = api.purge(
                args.project,
                args.source_id,
                version_id=args.version_id,
                reason=args.reason,
                actor=args.actor,
                dry_run=args.dry_run,
            )
        elif command == "migrate-storage":
            from .storage import migrate_storage

            result = migrate_storage(
                args.project, args.backup, expected_snapshot=args.expected_snapshot
            )
        elif command == "export":
            result = api.export_archive(args.project, args.output)
        elif command == "restore":
            result = api.restore_archive(args.archive_source, args.target_dir)
        elif command == "canvas":
            from .canvas import export_research_canvas
            from .repository import Repository

            snapshot = Repository(args.project).snapshot()
            canvas_obj = export_research_canvas(snapshot)
            canvas_json = canvas_obj.to_json()
            if getattr(args, "output", None):
                out_path = Path(args.output).expanduser()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(canvas_json, encoding="utf-8")
                print(json.dumps({
                    "ok": True,
                    "path": str(out_path.resolve()),
                    "nodes": len(canvas_obj.nodes),
                    "edges": len(canvas_obj.edges),
                }))
                return 0
            print(canvas_json)
            return 0
        elif command == "extract-article":
            from .article_extract import extract_article
            file_path = Path(args.file).expanduser()
            if not file_path.is_file():
                raise ResearchError(f"File not found: {file_path}")
            html_bytes = file_path.read_bytes()
            doc = extract_article(html_bytes, origin_url=getattr(args, "url", None))
            rendered = doc.to_research_markdown(origin_url=getattr(args, "url", None))
            if getattr(args, "output", None):
                out_path = Path(args.output).expanduser()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(rendered, encoding="utf-8")
                print(json.dumps({
                    "ok": True,
                    "path": str(out_path.resolve()),
                    "title": doc.title,
                    "words": doc.word_count,
                }))
                return 0
            print(rendered)
            return 0
        elif command == "ocr-status":
            result = api.ocr_status(
                getattr(args, "worker_cmd", None), probe=getattr(args, "probe", False)
            )
        elif command == "gaps":
            result = api.research_gaps(args.project)
        elif command == "matrix":
            matrix = api.claim_matrix_data(args.project)
            rendered_matrix: str | None = (
                None
                if args.format == "json"
                else api.render_claim_matrix(matrix, format=args.format)
            )
            payload_text = (
                rendered_matrix
                if rendered_matrix is not None
                else json.dumps(matrix, ensure_ascii=False, indent=2)
            )
            if getattr(args, "output", None):
                out_path = Path(args.output).expanduser().resolve()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(payload_text, encoding="utf-8")
                result = {"ok": True, "output": str(out_path), "format": args.format}
            elif rendered_matrix is not None:
                print(rendered_matrix, end="")
                return 0
            else:
                result = matrix
        else:
            result = api.audit(args.project)
        if (
            command
            in (
                "find-anchor",
                "link-manuscript",
                "manuscript-links",
                "review-manuscript",
                "reconcile-manuscript",
                "unlink-manuscript",
                "terms",
            )
            and args.format != "json"
        ):
            from .presentation import manuscript_report

            print(manuscript_report(command, result, table=args.format == "table"), end="")
            return 0
        if (
            command in ("decision-impact", "review")
            and args.format != "json"
            and not getattr(args, "prepare_batch", None)
        ):
            from .presentation import editorial_report, print_report

            print_report(editorial_report(result, markdown=args.format == "md"), pager=False)
            return 0
        if command == "timeline" and args.format != "json":
            from .presentation import print_report, timeline_report

            print_report(timeline_report(result, markdown=args.format == "md"), pager=False)
            return 0
        if command in ("sources", "audit") and getattr(args, "format", "json") != "json":
            from .presentation import audit_report, print_report, source_report

            markdown = args.format == "md"
            if command == "sources":
                report = source_report(
                    result, markdown=markdown, limit=args.limit or 50, offset=args.offset
                )
            else:
                report = audit_report(result, markdown=markdown)
            print_report(report, pager=args.pager)
            return 1 if result.get("ok") is False else 0
        if (
            result.get("schema_version") == "research-revision-write-summary-local/1"
            and getattr(args, "format", "json") == "text"
        ):
            from .presentation import revision_write_report

            print(revision_write_report(result), end="")
            return 0
        if (
            command in ("dossier", "claim", "decision")
            and getattr(args, "format", "json") == "text"
        ):
            if command == "dossier" and args.body_only:
                from .presentation import safe_text

                record = result.get("record", result)
                content = (
                    record["content"]
                    if args.section is not None or args.preamble
                    else record["body"]
                )
                terminal_text = content.replace("\r\n", "\n").replace("\n", "").replace("\t", "")
                if sys.stdout.isatty() and safe_text(terminal_text) != terminal_text:
                    raise ResearchError(
                        "--body-only source contains terminal controls or Unicode formatting; "
                        "redirect stdout to a file to retain the exact source content"
                    )
                # Binary output avoids newline translation and locale-dependent encodings.
                if (buffer := getattr(sys.stdout, "buffer", None)) is not None:
                    buffer.write(content.encode("utf-8"))
                else:
                    sys.stdout.write(content)
                return 0
            list_keys = ("dossiers", "claims", "decisions")
            if isinstance(result, dict) and any(k in result for k in list_keys):
                from .presentation import record_list_report

                table = record_list_report(command, result)
                if table is not None:
                    print(table)
                    return 0
            print(_record_text(result, kind=command))
            return 0
        if (
            command in ("dossier", "claim", "decision")
            and getattr(args, "format", "json") == "table"
        ):
            from .presentation import record_list_report

            table = record_list_report(command, result)
            if table is None:
                print(
                    "[error] --format table renders the list view; omit record IDs "
                    "and use --json for a single record",
                    file=sys.stderr,
                )
                return 2
            print(table)
            return 0
        if (
            isinstance(result, dict)
            and result.get("schema_version") == "research-revision-diff-local/1"
        ):
            print(result["diff"])
            return 0
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result.get("ok") is False else 0
    except ResearchError as error:
        print(f"[error] {error}", file=sys.stderr)
    except OSError as error:
        detail = f"{error.strerror or error}" if getattr(error, "strerror", None) else str(error)
        path_hint = f" ({error.filename})" if getattr(error, "filename", None) else ""
        print(f"[error] Research operation failed: {detail}{path_hint}", file=sys.stderr)
        import errno

        if error.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", 122)):
            print(
                "[error] Storage space or user quota exhausted. Check both the project filesystem "
                "and temporary storage (TMPDIR/TEMP/TMP); filesystem free space alone may hide a user quota.",
                file=sys.stderr,
            )
        else:
            print("[error] Check paths, permissions, schema and storage integrity", file=sys.stderr)
    except (ValidationError, UnicodeError, sqlite3.Error, ValueError) as error:
        print(f"[error] Research operation failed: {error}", file=sys.stderr)
        print("[error] Check paths, permissions, schema and storage integrity", file=sys.stderr)
    return 1
