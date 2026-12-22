"""Research command grammar, help and discoverable output formats."""

import argparse
from typing import Any, NoReturn

from ..cli_help import GroupedHelpFormatter
from ..site import docs_url
from ..status import LANGUAGE_CHOICES
from ._cli_input import REVISION_FIELDS
from .limits import MAX_SOURCE_PAGE_SIZE, SOURCE_PAGE_SIZE

OUTPUT_FORMATS: dict[str, tuple[tuple[str, ...], str]] = {
    "check-dossiers": (("json", "text"), "json"),
    "sources": (("text", "md", "json"), "json"),
    "search": (("json", "text"), "json"),
    "audit": (("text", "md", "json"), "json"),
    "decision-impact": (("text", "md", "json"), "text"),
    "review": (("text", "md", "json"), "text"),
    "compare": (("json", "md"), "json"),
    "matrix": (("md", "csv", "json"), "md"),
    "gaps": (("json",), "json"),
    "timeline": (("text", "md", "json"), "json"),
    "dossier": (("json", "table", "text"), "json"),
    "dossier-drafts": (("json",), "json"),
    "passage-suggestions": (("json",), "json"),
    "dossier-refresh-character": (("json",), "json"),
    "dossier-from-manuscript": (("json",), "json"),
    "dossier-images": (("json",), "json"),
    "media-context": (("json",), "json"),
    "migrate-storage": (("json",), "json"),
    "claim": (("json", "table", "text"), "json"),
    "decision": (("json", "table", "text"), "json"),
    "review-manuscript": (("json", "table", "text"), "json"),
    "manuscript-links": (("json", "table", "text"), "json"),
    "link-manuscript": (("json", "table", "text"), "json"),
    "find-anchor": (("json", "table", "text"), "json"),
    "reconcile-manuscript": (("json", "table", "text"), "json"),
    "unlink-manuscript": (("json", "table", "text"), "json"),
    "terms": (("json", "table", "text"), "json"),
}

_TERMINAL_TEXT_DEFAULTS = {
    "dossier": "text for terminal reads, JSON otherwise",
    "review-manuscript": "text in a terminal, JSON when redirected",
}


class _ResearchCommandParser(argparse.ArgumentParser):
    """Keep parser errors readable when a command has many optional switches."""

    def error(self, message: str) -> NoReturn:
        self.exit(2, f"{self.prog}: error: {message}\nUse '{self.prog} --help' for usage.\n")


def _non_negative(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("Offset must be zero or greater")
    return number


def _add_manuscript_argument(command: argparse.ArgumentParser, *, allow_external: bool = False) -> None:
    """Accept the manuscript path positionally (like analyze/scenes) or via --manuscript."""
    command.epilog = "Omit PATH only when the selected project's config sets manuscript."
    selector = command.add_mutually_exclusive_group()
    path = selector.add_argument(
        "manuscript",
        nargs="?",
        metavar="PATH",
        default=argparse.SUPPRESS,
        help=("Manuscript path (defaults to the project's configured manuscript)" if allow_external else
              "Manuscript inside the project (defaults to its configured manuscript)"),
    )
    flag = selector.add_argument(
        "--manuscript",
        dest="manuscript",
        metavar="PATH",
        help="Same manuscript path as positional PATH",
    )
    command.set_defaults(cli_manuscript_input={
        "positional": path.metavar,
        "flag": flag.option_strings[0],
        "configuration_key": path.dest,
        "allows_external_path": allow_external,
    })
    orig_error = command.error

    def _manuscript_error(message: str) -> NoReturn:
        if (
            "PATH: not allowed with argument --manuscript" in message
            or "--manuscript: not allowed with argument PATH" in message
        ):
            message = (
                "Supply manuscript as either positional PATH or --manuscript, not both. "
                "In configured projects, PATH may be omitted entirely."
            )
        orig_error(message)

    command.error = _manuscript_error  # type: ignore[method-assign]


COMMAND_DEFINITIONS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("init", "Create an explicit local research project", "Sources and captures", ()),
    (
        "sources",
        "List active sources, versions, tags, and passage counts",
        "Sources and captures",
        ("source",),
    ),
    (
        "zotero",
        "Preview a local Zotero library or item attachments (read-only)",
        "Sources and captures",
        (),
    ),
    (
        "zotero-ingest",
        "Capture one selected local Zotero PDF/text attachment",
        "Sources and captures",
        (),
    ),
    (
        "ingest",
        "Archive local UTF-8 text, PDF, PNG or JPEG; PDF scans require configured local OCR",
        "Sources and captures",
        (),
    ),
    (
        "extract-article",
        "Extract clean structured Markdown and metadata from an HTML file offline",
        "Sources and captures",
        ("web-extract",),
    ),
    ("check-dossiers", "Compare selected files with saved dossiers",
     "Dossiers, claims and decisions", ()),
    (
        "dossier",
        "Create, list or inspect research dossiers",
        "Dossiers, claims and decisions",
        ("dossiers",),
    ),
    (
        "canvas",
        "Export dossiers, claims and relations into JSON Canvas 1.0 format (.canvas)",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "dossier-image",
        "Capture a local PNG/JPEG and attach it to a dossier atomically",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "dossier-media",
        "Capture a local PDF, MP4 or WebM and attach it to a dossier atomically",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "media-context",
        "Correct retained media provenance and repin one dossier atomically",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "dossier-images",
        "List retained and ordinary image references across active dossiers; read-only JSON",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "dossier-drafts",
        "Preview deterministic character, scene and place dossiers from a manuscript; read-only JSON",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "passage-suggestions",
        "Preview characters, places or movements from selected lines using a local Ollama model",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "dossier-refresh-character",
        "Preview or apply a reviewed character dossier refresh from manuscript evidence",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "dossier-from-manuscript",
        "Create a dossier explicitly from a deterministic manuscript draft",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "claim",
        "Create, list or revise research claims and hypotheses",
        "Dossiers, claims and decisions",
        ("claims",),
    ),
    (
        "decision",
        "Create, list or revise author decisions and fact deviations",
        "Dossiers, claims and decisions",
        ("decisions",),
    ),
    (
        "relate",
        "Record, inspect or revise an authored cause or precedence relation between claims",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "link-evidence",
        "Create, inspect or revise a passage-to-claim evidence link",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "link",
        "Create an evidence link with positional PASSAGE_ID CLAIM_ID",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "revise-batch",
        "Preview related authored-record revisions, then apply them together explicitly",
        "Dossiers, claims and decisions",
        (),
    ),
    (
        "link-manuscript",
        "Link a quotation to a reviewed claim version (retention required)",
        "Manuscript associations",
        (),
    ),
    (
        "manuscript-links",
        "List saved manuscript quote-claim associations (read-only)",
        "Manuscript associations",
        (),
    ),
    (
        "review-manuscript",
        "Review saved associations against the current manuscript (read-only)",
        "Manuscript associations",
        (),
    ),
    (
        "unlink-manuscript",
        "Retract one saved manuscript association (history retained)",
        "Manuscript associations",
        (),
    ),
    (
        "find-anchor",
        "Find the exact position of a displayed-text quote (read-only)",
        "Manuscript associations",
        (),
    ),
    (
        "reconcile-manuscript",
        "Preview changed manuscript links; accept changes explicitly",
        "Manuscript associations",
        (),
    ),
    (
        "terms",
        "Review or configure author-chosen terms and props against the manuscript",
        "Manuscript associations",
        (),
    ),
    ("search", "Find literal words in source passages or authored records", "Search and review", ()),
    ("cite", "Resolve an immutable source passage", "Search and review", ()),
    (
        "timeline",
        "Read recorded calendar dates, authored story order or manuscript reading order",
        "Search and review",
        (),
    ),
    (
        "matrix",
        "Export a structured claim-evidence-decision matrix (markdown, CSV, or JSON)",
        "Search and review",
        (),
    ),
    (
        "gaps",
        "Audit archive for unsupported, disputed, unanchored, or unplaced claims and pending decisions",
        "Search and review",
        (),
    ),
    (
        "review",
        "List structural editorial review candidates; read-only, not semantic judgment",
        "Search and review",
        (),
    ),
    (
        "decision-impact",
        "Inspect dossiers explicitly linked to an author decision; read-only",
        "Search and review",
        (),
    ),
    (
        "mark-applied",
        "Record an author acknowledgement for exact decision and dossier revisions",
        "Search and review",
        (),
    ),
    (
        "reopen",
        "Explicitly reopen review of exact decision and dossier revisions",
        "Search and review",
        (),
    ),
    (
        "analyze",
        "Analyze verified source text and return metrics and style reference (JSON)",
        "Source analysis",
        (),
    ),
    ("dashboard", "Render local HTML source report", "Source analysis", ()),
    (
        "compare",
        "Compare research source against manuscript (lexical overlap, keyness, register, chapter grounding)",
        "Source analysis",
        (),
    ),
    (
        "audit",
        "Check retained records, hashes and citation positions",
        "Archive and maintenance",
        (),
    ),
    ("reindex", "Rebuild the disposable SQLite/FTS5 search index", "Archive and maintenance", ()),
    (
        "withdraw",
        "Withdraw a source/version or retire a reviewed dossier without deleting retained bytes",
        "Archive and maintenance",
        (),
    ),
    (
        "purge",
        "Physically delete archived source records, passages, and unshared blobs",
        "Archive and maintenance",
        (),
    ),
    (
        "migrate-storage",
        "Verify a portable backup, then migrate manifest storage without changing snapshots",
        "Archive and maintenance",
        (),
    ),
    (
        "export",
        "Export research store to verified archive (.tar.gz)",
        "Archive and maintenance",
        (),
    ),
    (
        "restore",
        "Restore research store from verified archive (.tar.gz)",
        "Archive and maintenance",
        (),
    ),
    (
        "zotero-backup",
        "Back up research and a closed Zotero data directory together",
        "Archive and maintenance",
        (),
    ),
    (
        "zotero-restore",
        "Verify and restore a paired backup into a new directory",
        "Archive and maintenance",
        (),
    ),
    (
        "zotero-export",
        "Export active captures and provenance for additive Zotero import",
        "Archive and maintenance",
        (),
    ),
    (
        "ocr-status",
        "Inspect runtime diagnostic status for OCR and PDF extraction",
        "Archive and maintenance",
        (),
    ),
    ("schema", "Export the research entity JSON schema", "Archive and maintenance", ()),
)


_COMMAND_HELP: dict[str, tuple[str, tuple[str, ...]]] = {
    "check-dossiers": ("Read-only comparison. Repeat --pair for ordinary Markdown or --draft for exported edit files. Add --collection to include unassigned members.",
                       ("check-dossiers --project ./novel --pair DOSSIER_ID notes.md",)),
    "init": (
        "Create a research archive under an explicit project root; writes local project files.\n"
        "The project language defaults to English. Existing manuscripts are not imported.",
        ('init --project ./novel --title "Novel research" --language en',),
    ),
    "canvas": (
        "Export research dossiers, claims and relations into a portable JSON Canvas 1.0 file.\n"
        "Can be opened directly in Obsidian or any tool supporting the open JSON Canvas standard.",
        ("canvas --project ./novel", "canvas --project ./novel --output ./knowledge.canvas"),
    ),
    "extract-article": (
        "Extract clean title, metadata and structured Markdown from an HTML web article offline.\n"
        "Removes boilerplate, navigation and ads using a deterministic Readability-style parser.",
        ("extract-article article.html", "extract-article article.html --url https://example.com/article --output article.md"),
    ),
    "sources": (
        "List active sources, or use show SOURCE_ID to inspect retained passages.\n"
        "JSON lists are complete by default. To page through one archive state, use --limit or --offset,\n"
        "then pass the returned next_offset and snapshot as --offset and --expected-snapshot.",
        ("sources --project ./novel --format text", "sources show SOURCE_ID --project ./novel",
         "sources --project ./novel --json --limit 25",
         "sources --project ./novel --json --limit 25 --offset 25 --expected-snapshot SNAPSHOT"),
    ),
    "zotero": (
        "Read a configured local Zotero bridge without retaining attachments. Choose a library,\n"
        "then inspect an item before using zotero-ingest. This does not synchronize libraries.",
        ('zotero --project ./novel --library users/0 --query "reading room"',),
    ),
    "zotero-ingest": (
        "Capture selected attachments through the configured local Zotero bridge.\n"
        "--allow-retention is required, including for --dry-run; it grants local retention only.\n"
        "Preview with --dry-run before omitting it to save the capture.",
        (
            "zotero-ingest --project ./novel --library users/0 --attachment-key ATTACHMENT_KEY "
            "--allow-retention --dry-run",
        ),
    ),
    "ingest": (
        "Retain authorized local source bytes and extracted text; URLs are provenance metadata.\n"
        "--allow-retention is required, including for --dry-run; it does not grant redistribution.\n"
        "Preview with --dry-run, then omit it to save. --source-id refreshes a known source while\n"
        "preserving old citations. Scanned PDFs need configured local OCR; inspect ocr-status.",
        ("ingest --project ./novel --file notes.txt --allow-retention --dry-run",),
    ),
    "dossier": (
        "List by default; inspect with DOSSIER_ID, or create with --title and --file/--body.\n"
        "Creation and --update save authored records. Collection edits write project configuration.\n"
        "--format table is for lists; use text or JSON for individual records.",
        (
            "dossier list --project ./novel --format text",
            'dossier --project ./novel --title "Reading room" --body "Authored notes."',
        ),
    ),
    "dossier-image": (
        "Retain an authorized image and revise its dossier in one transaction. Supply the reviewed\n"
        "snapshot and dossier revision. --allow-retention is required, including batch previews.\n"
        "Only --batch supports --dry-run; a single --file saves immediately.",
        (
            "dossier-image --project ./novel --dossier-id DOSSIER_ID --batch images.json "
            "--expected-snapshot SNAPSHOT --expected-revision 1 --allow-retention --dry-run",
        ),
    ),
    "dossier-media": (
        "Retain an authorized PDF/video and revise its dossier in one transaction. Supply the\n"
        "reviewed snapshot, dossier revision and --allow-retention. This command saves immediately.\n"
        "Video is retained as a media reference; it is not transcribed or fact-checked.",
        (
            "dossier-media --project ./novel --dossier-id DOSSIER_ID --file reference.pdf "
            "--expected-snapshot SNAPSHOT --expected-revision 1 --allow-retention",
        ),
    ),
    "media-context": (
        "Correct origin_url/provenance_note for one retained media version and repin its dossier.\n"
        "Preview with --dry-run; omit it to save both changes together. Source bytes stay unchanged.",
        (
            "media-context --project ./novel --dossier-id DOSSIER_ID --source-id SOURCE_ID "
            "--source-version-id VERSION_ID --expected-snapshot SNAPSHOT --expected-revision 1 "
            '--context provenance.json --reason "Reviewed origin" --dry-run',
        ),
    ),
    "dossier-images": (
        "Read image references across active dossiers. Missing provenance is a metadata presence\n"
        "check, not a determination of image rights. This command does not capture images.",
        ("dossier-images --project ./novel --missing-provenance",),
    ),
    "passage-suggestions": (
        "Preview unreviewed suggestions for an explicit line range using an installed local Ollama model. "
        "Install the optional langextract extra. The command writes no research records.",
        ("passage-suggestions --project ./novel --kind location --start-line 12 --model gemma4:12b",),
    ),
    "dossier-drafts": (
        "Preview character, scene and place proposals using the selected manuscript\n"
        "and project settings. This command reads without creating dossier revisions.\n"
        "Set [dossier_drafts] in the selected project's lixity.toml to tune inferred\n"
        "character and place limits. A limit of zero disables inference for that kind.\n"
        "See configuration.dossier_drafts_schema in lixity about --json for options.",
        ("dossier-drafts --project ./novel --manuscript ./manuscript.md --kind all",),
    ),
    "dossier-refresh-character": (
        "Preview the generated section of an existing character dossier without writing.\n"
        "Review the staged body, then pass its preview_sha256 to apply the exact refresh.\n"
        "The preview is tied to the archive state. Review a fresh preview after any archive write,\n"
        "including a refresh of another dossier.",
        ("dossier-refresh-character --project ./novel --dossier-id DOSSIER_ID",),
    ),
    "dossier-from-manuscript": (
        "Create a saved dossier from a manuscript draft. When using --draft-id,\n"
        "pass the preview_sha256 from the proposal you reviewed. Use the same\n"
        "manuscript, --project, language and project settings as for the preview.",
        (
            "dossier-from-manuscript --project ./novel --manuscript ./manuscript.md "
            "--draft-id DRAFT_ID --preview-sha256 PREVIEW_SHA256",
        ),
    ),
    "claim": (
        "List by default; inspect with CLAIM_ID; create with --title and --statement.\n"
        "--claim-id alone lists that claim's evidence links; add --inspect to read the claim.\n"
        "Confidence is an author assessment (default: hypothetical), not factual verification.\n"
        "--format table is for lists; use text or JSON for individual records.",
        (
            "claim list --project ./novel --format text",
            'claim --project ./novel --title "Opening time" --statement "The room opened at noon."',
        ),
    ),
    "decision": (
        "List by default; inspect with DECISION_ID; create with --title and --rationale.\n"
        "Decisions record author choices and declared deviations, not machine findings.\n"
        "--format table is for lists; use text or JSON for individual records.",
        (
            "decision list --project ./novel --format text",
            'decision --project ./novel --title "Scene opening" --rationale "Begin at dawn."',
        ),
    ),
    "relate": (
        "Omit both endpoints to list relationships; supply both to save an authored connection.\n"
        "Use --relation-id with --inspect/--history/--update for existing records.\n"
        "Use precedes to record that one event happens before the other in the story.",
        (
            "relate --project ./novel",
            "relate FROM_CLAIM TO_CLAIM --project ./novel --relation causes",
            "relate EARLIER_CLAIM LATER_CLAIM --project ./novel --relation precedes",
        ),
    ),
    "link-evidence": (
        "Create with --claim-id and --passage-id; the default relation is supports.\n"
        "Use --evidence-link-id with --inspect/--history/--update for existing links.\n"
        "The saved relation records a reviewer's interpretation, not automatic verification.",
        (
            "link-evidence --project ./novel --claim-id CLAIM_ID --passage-id PASSAGE_ID "
            '--relation supports --rationale "Reviewed source paragraph"',
        ),
    ),
    "link": (
        "Save an evidence link with positional IDs copied from search/cite and the claim list.\n"
        "Default relation: supports; default reviewer: author. Use link-evidence to revise a link.",
        ("link PASSAGE_ID CLAIM_ID --project ./novel --relation supports",),
    ),
    "revise-batch": (
        "Preview by default, without accepting revisions. Review the returned packet and snapshot;\n"
        "supply --apply and --expected-snapshot together to save all revisions atomically.",
        ("revise-batch --project ./novel --file revisions.json",),
    ),
    "link-manuscript": (
        "Save a quotation associated with an exact reviewed claim revision. --allow-retention\n"
        "confirms permission to retain the quotation; the manuscript itself is not edited.",
        (
            "link-manuscript --project ./novel draft.md --claim-id CLAIM_ID --claim-revision 1 "
            '--quote "reading room" --allow-retention',
        ),
    ),
    "manuscript-links": (
        "Read saved quotation-to-claim associations. Use review-manuscript to compare their anchors\n"
        "and pinned claim revisions with the current manuscript and archive.",
        ("manuscript-links --project ./novel --format text",),
    ),
    "review-manuscript": (
        "Inspect saved associations against the current manuscript without accepting changes.",
        ("review-manuscript --project ./novel draft.md --format text",),
    ),
    "unlink-manuscript": (
        "Save a retraction of one reviewed association; its history and retained quote remain.\n"
        "--expected-revision is required when executing the retraction.",
        ("unlink-manuscript --project ./novel draft.md --link-id LINK_ID --expected-revision 1",),
    ),
    "find-anchor": (
        "Locate an exact displayed-text quote before saving a manuscript association.",
        ('find-anchor --project ./novel draft.md --quote "reading room" --format text',),
    ),
    "reconcile-manuscript": (
        "Inspect the preview first; --accept-moved/--accept-all-moved/--accept-claim-updates save\n"
        "reviewed association changes. The manuscript is never rewritten.",
        ("reconcile-manuscript --project ./novel draft.md --format text",),
    ),
    "terms": (
        "Review configured terms in the manuscript, or explicitly edit a term profile in lixity.toml.\n"
        "--set-term/--delete-term write configuration; occurrence review does not accept evidence.",
        ("terms --project ./novel draft.md --format text",
         "terms --project ./novel --ambiguity-summary --format table"),
    ),
    "search": (
        "Search literal words in current source versions, or select authored records with --scope.\n"
        "The disposable search index may refresh automatically. With --strict, rebuild it with\n"
        "research reindex if it is missing, stale or unreadable.\n"
        "Results are candidates for review, not semantic matches or accepted claims.",
        ('search "reading room" --project ./novel --scope all --format text',),
    ),
    "cite": (
        "Read an immutable passage by ID, or find a source paragraph by literal query words.\n"
        "If selection is needed, review matches and repeat --query with --pick N and its\n"
        "--expected-snapshot. An unresolved selection returns JSON and exit status 1.",
        ("cite --project ./novel --passage PASSAGE_ID",),
    ),
    "timeline": (
        "Read calendar periods, authored precedence or verified anchor locations in one manuscript.",
        ("timeline --project ./novel --format text",
         "timeline --project ./novel --mode story",
         "timeline --project ./novel --mode reading --edition de"),
    ),
    "matrix": (
        "Export current claims, evidence links and author decisions. --output writes a report file\n"
        "(overwriting an existing file) and prints a JSON receipt; otherwise the report is stdout.",
        ("matrix --project ./novel --format csv --output evidence.csv",),
    ),
    "gaps": (
        "Read-only audit of claims and pending decision reviews from one archive snapshot.\n"
        "--details or --dossier-id selects the report with separate source evidence,\n"
        "manuscript links, and calendar placement for each claim.",
        ("gaps --project ./novel", "gaps --project ./novel --dossier-id DOSSIER_ID"),
    ),
    "review": (
        "Read structural review candidates. --prepare-batch previews explicit pin-review actions;\n"
        "it returns JSON regardless of --format. --output writes a new review packet, without\n"
        "accepting revisions; use revise-batch to apply a reviewed packet.",
        ("review --project ./novel",),
    ),
    "decision-impact": (
        "Read explicitly linked dossiers and review state for one decision. Associations describe\n"
        "recorded author intent; they do not infer effects on unlinked text.",
        ("decision-impact --project ./novel --decision-id DECISION_ID",),
    ),
    "mark-applied": (
        "Write an author acknowledgement for the exact reviewed decision and dossier revisions.\n"
        "This does not edit the dossier or independently verify that the decision was applied.",
        (
            "mark-applied --project ./novel --decision-id DECISION_ID --dossier-id DOSSIER_ID "
            "--expected-snapshot SNAPSHOT --expected-decision-revision 1 --expected-dossier-revision 1",
        ),
    ),
    "reopen": (
        "Write a review-needed acknowledgement for exact decision and dossier revisions.\n"
        "This changes review state without editing either authored record.",
        (
            "reopen --project ./novel --decision-id DECISION_ID --dossier-id DOSSIER_ID "
            "--expected-snapshot SNAPSHOT --expected-decision-revision 1 --expected-dossier-revision 1",
        ),
    ),
    "analyze": (
        "Analyze retained, hash-verified source text. Source verification concerns stored bytes,\n"
        "not factual accuracy; measurements remain review signals. Use dashboard for HTML.",
        ("analyze --project ./novel --source-id SOURCE_ID",),
    ),
    "dashboard": (
        "Write a source analysis report as HTML to stdout; redirect it to a file to open locally.\n"
        "This neither starts a server nor opens a browser.",
        ("dashboard --project ./novel --source-id SOURCE_ID > source-report.html",),
    ),
    "compare": (
        "Compare retained source text with the selected project's manuscript. Matching language\n"
        "profiles enable vocabulary overlap and keyness for human review. Use --output to write\n"
        "a report file (overwriting an existing file) and print a JSON receipt.",
        ("compare --project ./novel --source-id SOURCE_ID --manuscript draft.md --format md",),
    ),
    "audit": (
        "Read integrity checks for retained records, hashes and citation positions. A failed audit\n"
        "returns exit status 1 (and ok: false in JSON); it does not repair records.",
        ("audit --project ./novel --format text",),
    ),
    "reindex": (
        "Replace the disposable local SQLite/FTS5 search index from retained records.\n"
        "Authored revisions and source bytes are unchanged.",
        ("reindex --project ./novel",),
    ),
    "withdraw": (
        "Withdraw a source/version, or retire a dossier using its reviewed snapshot and revision.\n"
        "Retained bytes and history remain. --dry-run previews dossier withdrawal only.",
        (
            "withdraw --project ./novel --dossier-id DOSSIER_ID --expected-snapshot SNAPSHOT "
            "--expected-revision 1 --dry-run",
        ),
    ),
    "purge": (
        "Permanently remove source records, passages and unshared blobs. Preview with --dry-run;\n"
        "omitting it deletes retained data. Retained references can then resolve only as purged.\n"
        "Use withdraw when retained citations and history must remain available.",
        ("purge --project ./novel --source-id SOURCE_ID --dry-run",),
    ),
    "migrate-storage": (
        "Explicitly migrate older manifest storage after writing and verifying a portable backup.\n"
        "--project and a new --backup path are required. Snapshots and retained bytes are preserved.",
        ("migrate-storage --project ./novel --backup ./novel-before-migration.tar.gz",),
    ),
    "export": (
        "Write a verified, restorable research archive including retained sources and history.\n"
        "The .tar.gz destination is overwritten if it exists; keep it outside the research store\n"
        "and cache. This is a backup, not a static reading website.",
        ("export --project ./novel --output ./novel-research.tar.gz",),
    ),
    "restore": (
        "Verify a research backup and restore it at the explicit target project. Existing research\n"
        "data is not overwritten. No --project option is used; --to selects the destination.",
        ("restore --from ./novel-research.tar.gz --to ./restored-novel",),
    ),
    "zotero-backup": (
        "Write a new paired backup of research and a Zotero data directory. Close Zotero first,\n"
        "then explicitly confirm that state; the command does not stop Zotero for you.",
        (
            "zotero-backup --project ./novel --data-dir ./Zotero --output ./paired-backup "
            "--confirm-zotero-closed",
        ),
    ),
    "zotero-restore": (
        "Verify a paired research/Zotero backup and write a new destination directory.\n"
        "This does not replace an active Zotero library or start Zotero.",
        ("zotero-restore --from ./paired-backup --to ./restored-pair",),
    ),
    "zotero-export": (
        "Write active captures, RIS metadata and provenance for additive Zotero import into a new\n"
        "directory. --allow-retention is required even for --dry-run. No Zotero library is changed.",
        ("zotero-export --project ./novel --output ./zotero-export --allow-retention --dry-run",),
    ),
    "ocr-status": (
        "Inspect OCR/PDF prerequisites and configured worker status. --project is optional;\n"
        "--probe explicitly runs a live worker test. This does not ingest a document.",
        ("ocr-status --project ./novel",),
    ),
    "schema": (
        "Write the research entity JSON schema without opening or creating a project.\n"
        "Use lixity about --json for command metadata and supported schema versions.",
        ("schema",),
    ),
}


def _command_epilog(command: argparse.ArgumentParser, name: str) -> str:
    """Combine task guidance with output defaults owned by the configured parser."""
    notes, examples = _COMMAND_HELP[name]
    sections = [notes]
    if name in REVISION_FIELDS:
        sections.append(
            "For revisions, inspect the record first; --update requires --expected-revision (or\n"
            "--latest), --change-kind and --reason. --update --dry-run validates without writing;\n"
            "--prepare draft fields require --base-revision; --diff previews against the current\n"
            "record. --diff emits terminal text, even with --json."
        )
    formats = command.get_default("cli_output_formats")
    default = _TERMINAL_TEXT_DEFAULTS.get(name, command.get_default("cli_default_output"))
    sections.append(
        f"Output: {', '.join(formats)} (default: {default}). "
        + ("--json is an alias for --format json." if name in OUTPUT_FORMATS else "Written to stdout.")
    )
    sections.append(
        "Examples (replace IDs, paths and snapshots with reviewed values):\n"
        + "\n".join(f"  lixity research {example}" for example in examples)
    )
    if command.epilog:
        sections.append(command.epilog)
    sections.append(f"Manual: {docs_url('research/USAGE.md')}")
    return "\n\n".join(sections)


def _add_common_arguments(command: argparse.ArgumentParser, name: str, help_text: str) -> None:
    formats, default_format = OUTPUT_FORMATS.get(
        name, (("html",), "html") if name == "dashboard" else (("json",), "json")
    )
    command.set_defaults(
        cli_output_formats=formats, cli_default_output=default_format, cli_purpose=help_text
    )
    if name in OUTPUT_FORMATS:
        output_group = command.add_mutually_exclusive_group()
        output_group.add_argument(
            "--format",
            choices=formats,
            default=None if name in _TERMINAL_TEXT_DEFAULTS else default_format,
            help=f"Output format (default: {_TERMINAL_TEXT_DEFAULTS.get(name, default_format)})",
        )
        output_group.add_argument(
            "--json",
            dest="format",
            action="store_const",
            const="json",
            help="JSON output (alias for --format json)",
        )
    if name in ("sources", "audit"):
        command.add_argument(
            "--pager",
            action="store_true",
            help="Page text/Markdown only when input and output are interactive terminals",
        )
    if name not in ("restore", "ocr-status", "zotero-restore", "extract-article"):
        command.add_argument(
            "--project",
            required=name in ("init", "migrate-storage"),
            help="Explicit project directory"
            if name == "init"
            else "Explicit project directory containing the store to migrate"
            if name == "migrate-storage"
            else "Project directory (default: current directory, only with a valid initialized research archive)",
        )
    elif name == "ocr-status":
        command.add_argument(
            "--project", help="Optional project directory for local OCR settings"
        )
        command.add_argument(
            "--worker-cmd", help="Explicit OCR worker binary or command to inspect"
        )
        command.add_argument(
            "--probe",
            action="store_true",
            help="Execute a live test probe against the configured OCR worker",
        )


def _add_tools_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "check-dossiers":
        command.add_argument("--collection", help="Limit results to a configured collection and show its unassigned members")
        command.add_argument("--pair", action="append", nargs=2, default=[], metavar=("DOSSIER_ID", "FILE"), help="Assign an ordinary Markdown file to a dossier; repeat for more files")
        command.add_argument("--draft", action="append", default=[], metavar="FILE", help="Compare a Lixity edit export using its embedded project and dossier IDs")
    if name == "canvas":
        command.add_argument(
            "-o",
            "--output",
            help="Optional output .canvas file path (default: stdout)",
        )
    elif name == "extract-article":
        command.add_argument(
            "file",
            help="Local HTML file to extract into structured Markdown",
        )
        command.add_argument(
            "--url",
            help="Origin URL for link resolution and provenance",
        )
        command.add_argument(
            "-o",
            "--output",
            help="Optional output .md file path (default: stdout)",
        )
    if name == "zotero" or name.startswith("zotero-"):
        from . import _zotero_cli

        _zotero_cli.configure(command, name)


def _add_revisions_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name in ("dossier", "claim", "link-evidence", "decision", "relate"):
        command.add_argument(
            "--update",
            action="store_true",
            help="Update the record; accepted changes create an immutable version",
        )
        command.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate an --update exactly without writing or acquiring the writer lock",
        )
        command.add_argument(
            "--compact",
            action="store_true",
            help="With --update [--dry-run], return a short receipt without the record body; default JSON stays complete",
        )
        command.add_argument(
            "--prepare",
            action="store_true",
            help="Preview an unsaved draft against the current version; never changes the archive",
        )
        command.add_argument(
            "--diff",
            action="store_true",
            help="Preview the change as a unified terminal diff; never writes",
        )
        command.add_argument(
            "--from-revision",
            type=int,
            help="With --diff, compare this immutable version instead of a draft",
        )
        command.add_argument(
            "--to-revision",
            type=int,
            help="Destination version for --diff --from-revision (default: HEAD)",
        )
        command.add_argument(
            "--base-revision",
            type=int,
            help="Original version required with --prepare draft fields",
        )
        command.add_argument(
            "--resolve",
            action="append",
            metavar="FIELD=current|mine",
            help="Explicit field choice for a --prepare conflict; repeat for each field",
        )
        command.add_argument(
            "--history", action="store_true", help="List immutable record versions"
        )
        command.add_argument("--inspect", action="store_true", help="Inspect the latest record")
        command.add_argument("--revision", type=int, help="Inspect one historical version")
        command.add_argument(
            "--expected-snapshot",
            help="Optional strict archive digest; if omitted, update checks --expected-revision against the current record",
        )
        command.add_argument(
            "--expected-revision",
            type=int,
            help="Reviewed record version required for an update; changed associations need explicit pins when snapshot is omitted",
        )
        command.add_argument(
            "--latest",
            action="store_true",
            help="Use the current HEAD version of the record as --expected-revision "
            "(single-author convenience; implies --expected-snapshot from the same read)",
        )
        command.add_argument(
            "--change-kind",
            choices=("correction", "supersession"),
            help="Reason category required for --update or a reviewed --output packet",
        )
        command.add_argument("--reason", help="Why this authored record is being revised")
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )


def _add_terms_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name in ("link-manuscript", "review-manuscript"):
        _add_manuscript_argument(command)
        command.add_argument(
            "--language",
            choices=("en", "de", "fr", "es", "it", "pt", "nl", "generic"),
            help="Optional manuscript language override",
        )
    if name == "review-manuscript":
        command.epilog = (
            (command.epilog or "")
            + " Read-only: check current chapter locations and review needs. Flags do not prove contradictions."
        )
    if name == "terms":
        _add_manuscript_argument(command)
        command.epilog = (
            (command.epilog or "")
            + " Read-only occurrence lookup unless --set-term or --delete-term is supplied. "
            "Candidate occurrences never create archive revisions or prove contradictions."
        )
        command.add_argument(
            "--term", help="Filter manuscript occurrence review to one configured term"
        )
        term_action = command.add_mutually_exclusive_group()
        term_action.add_argument(
            "--ambiguity-summary",
            action="store_true",
            help="Group ambiguous occurrences by term and chapter, with counts and first lines",
        )
        term_action.add_argument(
            "--set-term",
            metavar="TERM",
            help="Create or update one term/prop profile in lixity.toml",
        )
        term_action.add_argument(
            "--delete-term",
            metavar="TERM",
            help="Remove one term/prop profile from lixity.toml",
        )
        command.add_argument(
            "--aliases", help="Comma-separated unscoped aliases for --set-term"
        )
        command.add_argument(
            "--scoped-alternative",
            action="append",
            dest="scoped_alternatives",
            metavar="FORM:CHAPTERS",
            help="Chapter-scoped alternative for --set-term (e.g. 'Gaslamp:1,2'); repeat as needed",
        )
        command.add_argument(
            "--case-sensitive",
            action="store_true",
            help="Match case-sensitively for --set-term",
        )
        command.add_argument(
            "--strict-boundaries",
            action=argparse.BooleanOptionalAction,
            default=None,
            help="Treat hyphens as word characters for --set-term (implied by --case-sensitive; use --no-strict-boundaries to disable)",
        )
        command.add_argument(
            "--match-compounds",
            action=argparse.BooleanOptionalAction,
            default=None,
            help="Match compound words where the term is head noun or modifier for --set-term",
        )
        command.add_argument(
            "--dossier-id", help="Optional reference dossier UUID for --set-term"
        )
        command.add_argument("--claim-id", help="Optional reference claim UUID for --set-term")
        command.add_argument(
            "--language",
            choices=("en", "de", "fr", "es", "it", "pt", "nl", "generic"),
            help="Optional manuscript language override",
        )


def _add_anchors_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "link-manuscript":
        command.add_argument(
            "--claim-id",
            required=True,
            help="Reviewed claim UUID to associate with the quotation",
        )
        command.add_argument(
            "--claim-revision",
            type=int,
            required=True,
            help="Exact reviewed claim version to pin",
        )
        source_group = command.add_mutually_exclusive_group(required=True)
        source_group.add_argument(
            "--selection",
            help="Selection JSON object (literal or local file) with start_line, "
            "end_line, paragraph_sha256, start, end, quote",
        )
        source_group.add_argument(
            "--quote",
            help="Displayed-text quote; resolved against the manuscript "
            "(combine with --line when the quote is ambiguous)",
        )
        command.add_argument(
            "--line",
            type=int,
            help="Restrict a --quote resolution to the paragraph containing this source line",
        )
        command.add_argument(
            "--expected-snapshot",
            help="Optional strict archive digest; the current snapshot is used when omitted",
        )
        command.add_argument(
            "--expected-source-sha256",
            help="Optional strict source digest; the current file bytes are used when omitted",
        )
        command.add_argument(
            "--allow-retention",
            action="store_true",
            help="Confirm permission to retain the local quote (required)",
        )
        command.add_argument("--note", help="Optional author note stored with the association")
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )
    if name == "manuscript-links":
        command.add_argument("--claim-id", help="Only associations of this claim")
        command.add_argument(
            "--include-retracted",
            action="store_true",
            help="Include associations whose latest revision is retracted",
        )
    if name == "find-anchor":
        _add_manuscript_argument(command)
        command.epilog = (
            command.epilog or ""
        ) + " Read-only lookup. Unicode is not normalized; link/code syntax remains."
        command.add_argument(
            "--query",
            "--quote",
            required=True,
            help="Exact, case-sensitive quote from one displayed paragraph",
        )
        command.add_argument(
            "--query-format",
            choices=("display", "markdown"),
            default="display",
            help="display: reader text; markdown: remove supported inline formatting from a copied quote",
        )
        command.add_argument(
            "--line", type=int, help="Search only the paragraph at this source line"
        )
        command.add_argument(
            "--language",
            choices=("en", "de", "fr", "es", "it", "pt", "nl", "generic"),
            help="Optional manuscript language override",
        )


def _add_reconciliation_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "reconcile-manuscript":
        _add_manuscript_argument(command)
        command.epilog = (
            (command.epilog or "")
            + " Preview by default. Acceptance writes one revision per link "
            "and commits accepted batch updates in one publication transaction; inspect accepted/skipped, "
            "then run review-manuscript again."
        )
        command.add_argument("--link-id", help="Preview or update only this association")
        command.add_argument(
            "--new-quote",
            "--quote",
            help="Replacement quote from the current text; requires --link-id and --accept-moved to save",
        )
        command.add_argument(
            "--line",
            type=int,
            help="Resolve the replacement quote within this source line's paragraph",
        )
        command.add_argument("--reason", help="Reason recorded with the revision")
        command.add_argument(
            "--accept-moved",
            action="store_true",
            help="Accept uniquely moved/adjusted passages with unchanged quotes, or the explicit replacement quote",
        )
        command.add_argument(
            "--accept-all-moved",
            action="store_true",
            help="Batch-accept uniquely adjusted links; unchanged paragraphs keep their saved pins",
        )
        command.add_argument(
            "--accept-claim-updates",
            action="store_true",
            help="Accept newer claim versions; text anchors stay unchanged unless combined with --accept-moved",
        )
        command.add_argument(
            "--update-sha",
            action="store_true",
            help="No additional effect: accepting an anchor already refreshes its source hash",
        )
        command.add_argument(
            "--expected-snapshot", help="Optional strict archive digest for the initial review"
        )
        command.add_argument(
            "--expected-source-sha256",
            help="Optional strict source digest; the current file bytes are used when omitted",
        )
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )
        command.add_argument(
            "--language",
            choices=("en", "de", "fr", "es", "it", "pt", "nl", "generic"),
            help="Optional manuscript language override",
        )
    if name in ("dossier", "claim", "decision", "sources"):
        actions = "list (default), show/inspect ID, or a record UUID to read"
        if name != "sources":
            actions += "; update ID uses the same revision checks as --update"
        command.add_argument(
            "action",
            nargs="?",
            metavar="ACTION_OR_ID",
            help=actions,
        )
        command.add_argument(
            "record_id",
            nargs="?",
            metavar="RECORD_ID",
            help="Record UUID for the selected action (alias for the command's named ID option)",
        )


def _add_ingest_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "init":
        command.add_argument(
            "--title", required=True, help="Title for the new research project"
        )
        command.add_argument(
            "--language",
            choices=("en", "de", "fr", "es", "it", "pt", "nl", "generic"),
            default="en",
            help="Research content language (default: en)",
        )
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )
    elif name == "ingest":
        command.add_argument(
            "--file",
            nargs="+",
            help="Path(s) to local UTF-8 text, PDF, PNG or JPEG file(s); required unless resuming or discarding",
        )
        command.add_argument("--title", help="Source title (default: local filename)")
        command.add_argument(
            "--language",
            choices=("en", "de", "fr", "es", "it", "pt", "nl", "generic"),
            help="Language of retained source text (default: research project language)",
        )
        command.add_argument(
            "--source-id", help="Refresh this source without invalidating old citations"
        )
        command.add_argument(
            "--actor",
            help="Capture actor (default: local-author; resume retains the checkpoint actor)",
        )
        command.add_argument(
            "--allow-retention",
            action="store_true",
            help="Confirm permission to retain a local copy, not to redistribute it",
        )
        command.add_argument(
            "--dry-run", action="store_true", help="Validate and preview; do not write"
        )
        command.add_argument(
            "--context", help="Source criticism JSON object or path to its JSON file"
        )
        command.add_argument(
            "--origin-url", help="Original HTTP(S) source URL (metadata only; never fetched)"
        )
        command.add_argument(
            "--progress", action="store_true", help="Report real-time progress phases on stderr"
        )
        command.add_argument(
            "--fallback",
            "--allow-fallback",
            dest="fallback",
            action="store_true",
            help="Allow fallback to native PDF text layer if OCR worker fails or times out",
        )
        checkpoint_group = command.add_mutually_exclusive_group()
        checkpoint_group.add_argument(
            "--checkpoint",
            metavar="PATH",
            help="Opt-in .json checkpoint under the project's .lixity/research/imports directory",
        )
        checkpoint_group.add_argument(
            "--discard-checkpoint",
            metavar="PATH",
            help="Remove checkpoint preparation without changing accepted research records",
        )
        command.add_argument(
            "--resume",
            action="store_true",
            help="Resume the named checkpoint; files and omitted settings come from it",
        )
        command.add_argument(
            "--expected-snapshot",
            help="Explicit current snapshot acknowledgement for a resumed checkpoint",
        )


def _add_queries_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "search":
        selection = command.add_mutually_exclusive_group(required=True)
        selection.add_argument(
            "query", nargs="?", default=argparse.SUPPRESS, metavar="QUERY",
            help="Literal search words; quote a phrase containing spaces",
        )
        selection.add_argument(
            "--query", metavar="QUERY", help="Same literal query as positional QUERY",
        )
        command.add_argument(
            "--scope",
            choices=("sources", "dossiers", "claims", "decisions", "all"),
            default="sources",
            help="Search sources (default) or current authored records",
        )
        command.add_argument(
            "--limit",
            type=int,
            choices=range(1, 101),
            default=20,
            metavar="1..100",
            help="Maximum returned matches (default: 20)",
        )
        command.add_argument(
            "--strict",
            action="store_true",
            help="Require an existing, readable and current search index",
        )
    elif name == "cite":
        selection = command.add_mutually_exclusive_group(required=True)
        selection.add_argument(
            "--passage", help="Exact retained passage UUID (historical citations supported)"
        )
        selection.add_argument(
            "--query", help="Find a full source paragraph by literal keywords"
        )
        command.add_argument(
            "--pick", type=int, help="Choose numbered query match; requires --expected-snapshot"
        )
        command.add_argument(
            "--expected-snapshot", help="Snapshot displayed by citation search"
        )
    elif name in ("analyze", "dashboard"):
        command.add_argument("--source-id", required=True, help="Source UUID")
        command.add_argument("--version-id", help="Explicit source version UUID")
        command.add_argument(
            "--thresholds", help="Path to JSON file or JSON string of analysis thresholds"
        )
    elif name == "compare":
        command.add_argument("--source-id", required=True, help="Source UUID")
        _add_manuscript_argument(command, allow_external=True)
        command.add_argument("--version-id", help="Explicit source version UUID")
        command.add_argument(
            "--language",
            choices=LANGUAGE_CHOICES,
            help="Manuscript language (default: selected project's root-local language, otherwise en; auto explicitly detects)",
        )
        command.add_argument(
            "--top-n", type=int, default=20, help="Number of top terms to return (default: 20)"
        )
        command.add_argument("--output", help="Optional output file destination")
    elif name == "sources":
        command.add_argument("--source-id", help="Optional source UUID to inspect passages")
        command.add_argument(
            "--limit",
            type=int,
            choices=range(1, MAX_SOURCE_PAGE_SIZE + 1),
            metavar=f"1..{MAX_SOURCE_PAGE_SIZE}",
            help=f"Sources per page in text, Markdown or JSON (default {SOURCE_PAGE_SIZE} when paging)",
        )
        command.add_argument(
            "--offset",
            type=_non_negative,
            help="Zero-based offset for a page (default 0)",
        )
        command.add_argument(
            "--expected-snapshot",
            help="Check the snapshot returned by a previous JSON page",
        )


def _add_dossier_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "dossier":
        command.epilog = (
            "Examples (use --project PATH for an archive outside the current directory):\n"
            "  lixity research dossier ID --section Evidence --format text\n"
            "  lixity research dossier ID --section Evidence --format text --body-only > section.md\n"
            "  lixity research dossier ID --section Evidence --file section.md --diff --format text\n"
            "  lixity research dossier ID --section Evidence --file section.md --update --dry-run \\\n"
            "    --expected-revision 1 --change-kind correction --reason 'Reviewed evidence' --compact\n"
            "  lixity research dossier ID --section Evidence --file section.md --update "
            "--expected-revision 1 --change-kind correction --reason 'Reviewed evidence'\n"
            "  lixity research dossier ID --export-edit dossier-edit.md\n"
            "  lixity research dossier ID --prepare --edit-file dossier-edit.md\n\n"
            "--body-only writes the selected content as UTF-8 without display headings or an added newline.\n"
            "Redirect it to a file for source text containing terminal controls or bidi formatting.\n"
            "Only actual, unique headings listed in editable_sections are section-edit targets;\n"
            "use --preamble to select content before the first heading. A selected heading includes all descendants.\n\n"
            "Inspect an ID with --format text to read recorded places, route context and approximate\n"
            "distances; --summary keeps the body excerpt short. JSON geography_summary describes the\n"
            "selected version without changing stored records. Distances join supplied coordinates\n"
            "on a sphere, "
            "not road routing, elevation or travel time; coordinate digits do not establish accuracy."
        )
        command.add_argument("--dossier-id", help="Dossier UUID to inspect")
        command.add_argument(
            "--title", help="Title for a new dossier or replacement title with --update"
        )
        content = command.add_mutually_exclusive_group()
        content.add_argument(
            "--file", help="Existing readable UTF-8 Markdown file; use --body for literal text"
        )
        content.add_argument(
            "--body", help="Literal authored Markdown body (alternative to --file PATH)"
        )
        content.add_argument(
            "--edit-file",
            nargs="+",
            action="extend",
            help="Exported dossier edit documents to reconcile with --prepare (repeatable)",
        )
        command.add_argument(
            "--export-edit",
            metavar="PATH",
            help="Export a selected version as an editable Markdown draft; never overwrites",
        )
        command.add_argument(
            "--output",
            metavar="PATH",
            help="With --prepare --edit-file, write a ready reviewed packet for revise-batch; never overwrites",
        )
        command.add_argument("--tags", help="Comma-separated tags")
        command.add_argument(
            "--tag",
            action="append",
            dest="filter_tags",
            help="List-only exact stored tag filter (case-sensitive); repeat to require all tags",
        )
        command.add_argument(
            "--collection",
            help="List-only collection filter: a configured collection ID (in reading order), 'unassigned', or 'all'",
        )
        _add_collection_arguments(command)
        command.add_argument("--evidence", help="Comma-separated passage UUIDs")
        command.add_argument(
            "--geography",
            metavar="JSON_OR_FILE",
            help="Dossier GeoJSON FeatureCollection: Point/LineString/Polygon or null geometry, "
            "WGS84 [longitude, latitude], properties.label required; JSON null clears geography",
        )
        command.add_argument(
            "--language",
            choices=("en", "de", "fr", "es", "it", "pt", "nl", "generic"),
            help="Dossier language (new dossiers default to the research project language)",
        )
        command.add_argument(
            "--summary",
            action="store_true",
            help="Return metadata, complete image/media references, geography coverage and route distances, section outline, "
            "and body excerpt without full text; distances are not road routing or travel time",
        )
        selection = command.add_mutually_exclusive_group()
        selection.add_argument(
            "--preamble",
            action="store_true",
            help="Inspect or replace content before the first actual heading",
        )
        selection.add_argument(
            "--section",
            help="Inspect or replace the named heading's content and all descendants; "
            "an H1 can select nearly the entire dossier (preview with --diff)",
        )
        command.add_argument(
            "--body-only",
            action="store_true",
            help="With a selected dossier --format text read, emit its source body (or --section content); "
            "redirect to a file for an editable draft (no added newline)",
        )
        command.add_argument(
            "--omit-citations", action="store_true", help="Omit resolved citations from output"
        )
        command.add_argument(
            "--manuscript",
            help="Optional manuscript path to include read-only manuscript evidence projection",
        )


def _add_media_context_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "media-context":
        for field, field_help in (
            ("dossier-id", "Dossier UUID containing the retained media reference"),
            ("source-id", "Retained media source UUID"),
            ("source-version-id", "Exact retained media version UUID"),
            ("expected-snapshot", "Archive snapshot digest from the reviewed dossier"),
            ("reason", "Author's reason for correcting the provenance"),
        ):
            command.add_argument("--" + field, required=True, help=field_help)
        command.add_argument(
            "--expected-revision", required=True, type=int, help="Reviewed dossier revision"
        )
        command.add_argument(
            "--context",
            required=True,
            help="JSON object or file; only origin_url and provenance_note; null clears a field",
        )
        command.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate the provenance correction without writing revisions",
        )
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )
    elif name == "dossier-images":
        command.add_argument("--dossier-id", help="Limit to one active dossier")
        command.add_argument(
            "--missing-provenance",
            action="store_true",
            help="Only image references missing origin_url or provenance_note; presence check, not rights validation",
        )
        command.add_argument(
            "--limit", type=int, default=100, help="References per page (1..200; default: 100)"
        )
        command.add_argument(
            "--offset", type=int, default=0, help="Zero-based reference offset"
        )
    elif name == "passage-suggestions":
        from .passage_suggestions import KINDS

        _add_manuscript_argument(command)
        command.add_argument("--model", required=True, help="Installed local Ollama model name")
        command.add_argument("--port", type=int, default=11434, help="Loopback Ollama port")
        command.add_argument("--kind", choices=KINDS, required=True, help="Type of suggestion to preview")
        command.add_argument("--start-line", required=True, type=int, help="First manuscript line to include")
        command.add_argument("--end-line", type=int, help="Last manuscript line to include (default: start line)")
        command.add_argument("--language", help="Override the selected edition language")
    elif name == "dossier-refresh-character":
        _add_manuscript_argument(command)
        command.add_argument("--dossier-id", required=True, help="Existing generated character dossier UUID")
        command.add_argument("--language", help="Override the selected project's analysis language")
        command.add_argument(
            "--expected-preview-sha256",
            help="Apply the reviewed preview. Refresh it after any archive write",
        )
        command.add_argument("--actor", default="local-author", help="Author attribution for the revision")
    elif name in ("dossier-drafts", "dossier-from-manuscript"):
        from .manuscript_drafts import DRAFT_KINDS

        creating = name == "dossier-from-manuscript"
        _add_manuscript_argument(command, allow_external=True)
        if not creating:
            command.add_argument("--include-existing", action="store_true", help="Show covered proposals and bound character dossier IDs")
        if creating:
            command.add_argument("--draft-id", help="Specific draft ID from dossier-drafts")
            command.add_argument("--preview-sha256", help="Confirm the preview digest returned for the selected draft")
        command.add_argument(
            "--kind",
            choices=DRAFT_KINDS,
            default="character" if creating else "all",
            help=("Fallback draft kind if --draft-id is omitted (default: character)"
                  if creating else "Draft kind filter (default: all)"),
        )
        command.add_argument(
            "--language", help="Override the selected project's analysis language (en if unset, or auto to detect)"
        )
        if creating:
            command.add_argument(
                "--actor",
                default="local-author",
                help="Author attribution for saved changes (default: local-author)",
            )


def _add_media_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name in ("dossier-image", "dossier-media"):
        command.add_argument("--dossier-id", required=True, help="Dossier UUID to revise")
        command.add_argument(
            "--compact",
            action="store_true",
            help="Return a short revision receipt without the record body; batch previews remain bounded JSON",
        )
        files = command.add_mutually_exclusive_group(required=True)
        files.add_argument("--file", help="Explicit local attachment file")
        if name == "dossier-image":
            files.add_argument(
                "--batch",
                help="Versioned JSON image batch manifest; relative files resolve beside it",
            )
            command.add_argument(
                "--dry-run",
                action="store_true",
                help="With --batch, validate all files and placements without writing",
            )
        command.add_argument(
            "--expected-snapshot",
            required=True,
            help="Snapshot digest from the reviewed dossier",
        )
        command.add_argument(
            "--expected-revision", required=True, type=int, help="Reviewed dossier revision"
        )
        command.add_argument(
            "--allow-retention",
            action="store_true",
            help="Confirm permission to retain a local copy, not to redistribute it",
        )
        command.add_argument(
            "--alt", default="", help="One-line alternative text for the attachment"
        )
        command.add_argument("--caption", help="Optional attachment caption")
        placement = command.add_mutually_exclusive_group()
        placement.add_argument(
            "--section", help="Append inside an existing unique dossier heading"
        )
        placement.add_argument(
            "--replace-reference",
            metavar="MARKDOWN",
            help="Replace one exact ordinary Markdown image marker occurring once outside code; no other text changes",
        )
        command.add_argument("--title", help="Title for the retained attachment source")
        command.add_argument(
            "--context", help="Source criticism JSON object or path to its JSON file"
        )
        command.add_argument(
            "--origin-url", help="Original HTTP(S) source URL (metadata only; never fetched)"
        )
        command.add_argument(
            "--reason", help="Why the attachment is being added (default: name the attachment)"
        )
        command.add_argument(
            "--change-kind",
            choices=("correction", "supersession"),
            default="supersession",
            help="Reason category for the dossier revision (default: supersession)",
        )
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )


def _add_records_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "claim":
        command.add_argument("--claim-id", help="Claim UUID to inspect")
        command.add_argument("--title", help="Title for new claim")
        command.add_argument("--statement", help="Full factual statement or hypothesis")
        command.add_argument(
            "--confidence",
            choices=("hypothetical", "evidenced", "disputed"),
            help="Author-assessed claim state (new claims default to hypothetical)",
        )
        command.add_argument("--time-period", help="Temporal scope")
        command.add_argument("--place", help="Geographic scope")
        command.add_argument(
            "--actors", help="Comma-separated key historical actors or entities"
        )
        command.add_argument("--dossier-id", help="Optional associated dossier UUID")
        command.add_argument(
            "--dossier-revision", type=int, help="Explicit dossier revision to pin on update"
        )
        command.add_argument("--tags", help="Comma-separated tags")
    elif name == "timeline":
        from .timeline import TIMELINE_MODES

        command.add_argument(
            "--dossier-id", help="Limit chronology to claims associated with this dossier"
        )
        command.add_argument(
            "--mode", choices=TIMELINE_MODES, default="calendar",
            help="Choose recorded dates, authored story order, or the order of current manuscript anchors",
        )
        source = command.add_mutually_exclusive_group()
        source.add_argument("--manuscript", help="Choose a project manuscript for reading mode")
        source.add_argument("--edition", help="Choose a named project edition for reading mode")
        command.add_argument("--language", help="Override the selected manuscript language in reading mode")
    elif name == "gaps":
        command.add_argument("--dossier-id", help="Limit claims and decision reviews to an active dossier")
        command.add_argument("--details", action="store_true", help="Include evidence, anchors and calendar placement")
    elif name == "relate":
        from .models import CLAIM_RELATION_OPTIONS

        command.add_argument(
            "from_claim_id",
            nargs="?",
            metavar="FROM_CLAIM",
            help="First claim UUID; omit both endpoints to list",
        )
        command.add_argument(
            "to_claim_id", nargs="?", metavar="TO_CLAIM", help="Second claim UUID"
        )
        command.add_argument(
            "--relation-id", help="Authored relationship UUID to inspect or revise"
        )
        command.add_argument("--claim-id", help="List relationships touching this claim")
        command.add_argument(
            "--include-retracted",
            action="store_true",
            help="Include withdrawn author interpretations in the list",
        )
        command.add_argument(
            "--from-claim-revision", type=int, help="Exact first claim revision to pin"
        )
        command.add_argument(
            "--to-claim-revision", type=int, help="Exact second claim revision to pin"
        )
        command.add_argument(
            "--relation",
            choices=CLAIM_RELATION_OPTIONS,
            help="Cause or story precedence; results_in is an alias for causes",
        )
        command.add_argument("--rationale", help="Why the author proposes this connection")
        command.add_argument(
            "--state",
            choices=("active", "retracted"),
            help="Explicit state change on an authored revision",
        )
    elif name == "link-evidence":
        command.add_argument(
            "--evidence-link-id", help="Evidence-link UUID to inspect or revise"
        )
        command.add_argument("--claim-id", help="Claim UUID")
        command.add_argument(
            "--claim-revision", type=int, help="Explicit claim revision to pin on update"
        )
        command.add_argument("--passage-id", help="Passage citation UUID")
        command.add_argument(
            "--relation",
            choices=("supports", "contradicts", "qualifies", "contextualizes"),
            help="Reviewer-assessed evidence relation (new links default to supports)",
        )
        command.add_argument("--rationale", help="Reviewer rationale for link")
        command.add_argument("--reviewer", help="Reviewer identifier")
    elif name == "link":
        command.add_argument(
            "passage_id",
            metavar="PASSAGE_ID",
            help="Complete passage UUID URN from search or cite",
        )
        command.add_argument(
            "claim_id", metavar="CLAIM_ID", help="Complete claim UUID URN from the claim list"
        )
        command.add_argument(
            "--relation",
            choices=("supports", "contradicts", "qualifies", "contextualizes"),
            help="Evidence relation (default: supports)",
        )
        command.add_argument("--rationale", help="Reviewer rationale for link")
        command.add_argument("--reviewer", help="Reviewer identifier (default: author)")
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )


def _add_decisions_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "unlink-manuscript":
        _add_manuscript_argument(command)
        command.add_argument("--link-id", required=True, help="Association to retract")
        command.add_argument(
            "--reason", default="Withdrawn by user", help="Reason for retraction"
        )
        command.add_argument("--expected-snapshot", help="Optional strict archive digest")
        command.add_argument(
            "--expected-revision", type=int, help="Reviewed link revision required"
        )
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )
    elif name == "decision":
        command.add_argument("--decision-id", help="Decision UUID to inspect or revise")
        command.add_argument("--title", help="Title for new author decision")
        command.add_argument("--rationale", help="Artistic or historical rationale")
        command.add_argument("--claim-id", help="Optional claim UUID being decided upon")
        command.add_argument(
            "--claim-revision", type=int, help="Explicit claim revision to pin on update"
        )
        command.add_argument("--dossier-id", help="Associated dossier UUID")
        command.add_argument(
            "--dossiers", help="Comma-separated dossier UUIDs impacted by this decision"
        )
        command.add_argument(
            "--dossier-revisions",
            help="JSON map of selected dossier UUIDs to explicit revisions on update or preview",
        )
        command.add_argument(
            "--deviation-from-fact",
            action=argparse.BooleanOptionalAction,
            default=None,
            help="Set or clear intentional deviation from historical evidence",
        )
        command.add_argument(
            "--impact-on-plot", help="Description of plot or worldbuilding impact"
        )
    elif name == "decision-impact":
        command.add_argument("--decision-id", required=True, help="Decision UUID")
    elif name == "review":
        command.add_argument(
            "--prepare-batch",
            metavar="FILE",
            help="Prepare an atomic revise-batch packet from a JSON list of pin-review actions",
        )
        command.add_argument(
            "--output",
            metavar="PATH",
            help="With --prepare-batch, write the reviewed batch packet to PATH; never overwrites",
        )
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for the prepared revisions (default: local-author)",
        )
    elif name in ("mark-applied", "reopen"):
        command.add_argument("--decision-id", required=True, help="Reviewed decision UUID")
        command.add_argument("--dossier-id", required=True, help="Reviewed dossier UUID")
        command.add_argument(
            "--expected-snapshot", required=True, help="Archive snapshot digest from the review"
        )
        command.add_argument(
            "--expected-decision-revision",
            type=int,
            required=True,
            help="Exact reviewed decision revision",
        )
        command.add_argument(
            "--expected-dossier-revision",
            type=int,
            required=True,
            help="Exact reviewed dossier revision",
        )
        command.add_argument(
            "--note", help="Optional author note; not independent verification"
        )
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )


def _add_lifecycle_arguments(command: argparse.ArgumentParser, name: str) -> None:
    if name == "revise-batch":
        command.add_argument(
            "--file", required=True, help="UTF-8 JSON operations list or saved batch preview"
        )
        command.add_argument(
            "--apply", action="store_true", help="Apply all reviewed revisions in one commit"
        )
        command.add_argument(
            "--expected-snapshot",
            help="Snapshot digest from the preview, required with --apply",
        )
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )
    elif name in ("withdraw", "purge"):
        if name == "withdraw":
            selection = command.add_mutually_exclusive_group(required=True)
            selection.add_argument("--source-id", help="Source UUID")
            selection.add_argument(
                "--dossier-id", help="Dossier UUID to retire, preserving its history"
            )
            command.add_argument(
                "--expected-snapshot",
                help="Reviewed archive SHA-256 digest; required for a dossier",
            )
            command.add_argument(
                "--expected-revision",
                type=int,
                help="Reviewed current dossier revision; required for a dossier",
            )
            command.add_argument(
                "--dry-run",
                action="store_true",
                help="Preview dossier withdrawal without locking or writing",
            )
        else:
            command.add_argument("--source-id", required=True, help="Source UUID")
        command.add_argument("--version-id", help="Explicit source version UUID")
        command.add_argument(
            "--reason",
            default="Withdrawn by user" if name == "withdraw" else "Purged by user",
            help="Reason for action",
        )
        command.add_argument(
            "--actor",
            default="local-author",
            help="Author attribution for saved changes (default: local-author)",
        )
        if name == "purge":
            command.add_argument(
                "--dry-run",
                action="store_true",
                help="Preview records, passages and blobs to be removed without deleting",
            )
    elif name == "migrate-storage":
        command.add_argument(
            "--backup",
            required=True,
            help="Non-overwriting .tar.gz backup outside research and its cache",
        )
        command.add_argument("--expected-snapshot", help="Reject a different current snapshot")
    elif name == "export":
        command.add_argument("--output", required=True, help="Destination .tar.gz archive path")
    elif name == "restore":
        command.add_argument(
            "--from", dest="archive_source", required=True, help="Source .tar.gz archive path"
        )
        command.add_argument(
            "--to",
            dest="target_dir",
            required=True,
            help="New or empty target project directory",
        )
    elif name == "matrix":
        command.add_argument("--output", help="Optional output file destination")


def configure(
    parser: argparse.ArgumentParser, *, selected_command: str | None = None
) -> None:
    """Register every command name, with full grammar for the selected command if known."""
    parser.formatter_class = GroupedHelpFormatter
    parser.description = (
        "Keep authorized sources, dossiers, claims and author decisions in a local research archive. "
        "Research is separate from manuscript analysis; retained text remains evidence for human review.\n\n"
        "From an initialized research project:\n"
        '  lixity research search "reading room" --format text\n'
        "  lixity research dossier list\n"
        "  lixity research dossier show DOSSIER_ID\n"
        "  lixity research review-manuscript draft.md"
    )
    parser.epilog = (
        "Start a project and preview an authorized source capture:\n"
        '  lixity research init --project ./novel --title "Novel research"\n'
        "  lixity research ingest --project ./novel --file notes.txt --allow-retention --dry-run\n"
        "  lixity research sources --project ./novel --format text\n\n"
        "Use --project PATH to select an initialized archive. It may be omitted only when the\n"
        "current directory itself is a valid initialized research project. init/migrate-storage\n"
        "require --project; restore commands use --to; schema needs no project.\n"
        "With an explicit project, dossier-drafts can preview before archive initialization.\n"
        "Capture requires --allow-retention, including dry runs. It grants local retention only.\n"
        "Help and research terminal output are English; --language selects the content language.\n\n"
        "Use lixity research COMMAND --help for write guards, examples and exact output formats.\n"
        "Most commands emit JSON. Use --json to keep dossier and manuscript review output machine-readable in a terminal.\n"
        f"Manual: {docs_url('research/USAGE.md')}\n"
        f"Documentation map: {docs_url('README.md')}"
    )
    commands = parser.add_subparsers(
        dest="research_command", required=True, metavar="COMMAND", title="Commands",
        parser_class=_ResearchCommandParser,
    )
    for name, help_text, group, aliases in COMMAND_DEFINITIONS:
        command = commands.add_parser(
            name,
            aliases=list(aliases),
            help=help_text,
            description=help_text,
            formatter_class=GroupedHelpFormatter,
        )
        command.set_defaults(research_command=name, cli_group=group, cli_aliases=aliases)
        if selected_command is not None and selected_command not in (name, *aliases):
            continue
        if name == "schema":
            command.set_defaults(
                cli_output_formats=("json",), cli_default_output="json", cli_purpose=help_text
            )
            command.epilog = _command_epilog(command, name)
            continue
        _add_common_arguments(command, name, help_text)
        _add_tools_arguments(command, name)
        _add_revisions_arguments(command, name)
        _add_terms_arguments(command, name)
        _add_anchors_arguments(command, name)
        _add_reconciliation_arguments(command, name)
        _add_ingest_arguments(command, name)
        _add_queries_arguments(command, name)
        _add_dossier_arguments(command, name)
        _add_media_context_arguments(command, name)
        _add_media_arguments(command, name)
        _add_records_arguments(command, name)
        _add_decisions_arguments(command, name)
        _add_lifecycle_arguments(command, name)
        if name in REVISION_FIELDS:
            command.set_defaults(
                cli_draft_arguments=tuple(
                    " / ".join(action.option_strings) or action.metavar or action.dest.upper()
                    for action in command._actions
                    if action.dest in REVISION_FIELDS[name]
                )
            )
        command.epilog = _command_epilog(command, name)


def command_metadata() -> list[dict[str, Any]]:
    """Describe stdout formats and switches from the configured command parsers."""
    parser = argparse.ArgumentParser(add_help=False)
    configure(parser)
    commands = next(
        action for action in parser._actions if isinstance(action, argparse._SubParsersAction)
    )
    return [
        {
            "name": name,
            "purpose": command.get_default("cli_purpose"),
            "output_formats": list(command.get_default("cli_output_formats")),
            "default_output": command.get_default("cli_default_output"),
            "json_flag": "--json" if "--json" in command._option_string_actions else None,
            "aliases": list(command.get_default("cli_aliases")),
            "group": command.get_default("cli_group"),
            **({"manuscript_input": selector} if (selector := command.get_default("cli_manuscript_input")) else {}),
        }
        for name, command in commands.choices.items()
        if name == command.get_default("research_command")
    ]


def _add_collection_arguments(command: argparse.ArgumentParser) -> None:
    collection_edit = command.add_mutually_exclusive_group()
    collection_edit.add_argument(
        "--set-collection",
        metavar="COLLECTION_ID",
        help="Create or update one named dossier collection in lixity.toml without revising dossiers",
    )
    collection_edit.add_argument(
        "--delete-collection",
        metavar="COLLECTION_ID",
        help="Delete one named dossier collection from lixity.toml without revising dossiers",
    )
    command.add_argument(
        "--collection-name",
        metavar="NAME",
        help="Human-readable collection name for --set-collection",
    )
    command.add_argument(
        "--dossiers",
        metavar="UUIDS",
        help="Comma-separated dossier UUIDs in explicit reading order for --set-collection",
    )
