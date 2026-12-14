"""Optional research marks for excerpts, called only by the CLI and the server.

The excerpt core stays free of ``lixity.research``. This adapter turns one
verified manuscript review into bounded mark inputs: exact anchors only, with
review-needed links reported instead of silently dropped.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..excerpt import ExcerptReason
from ..status import ManuscriptState
from .api import review_manuscript_links


def manuscript_marks(
    project_root: str | Path,
    manuscript: str | Path,
    *,
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
) -> tuple[list[dict[str, Any]] | None, list[ExcerptReason]]:
    """Project active claim links onto excerpt marks.

    Returns ``(None, [])`` when the project has no research archive: the core
    then reports ``research_not_initialized``. A present archive returns a
    list (possibly empty) and a reason per unresolved link group.
    """
    root = Path(project_root).expanduser()
    if not (root / "research").is_dir():
        return None, []
    review = review_manuscript_links(
        root, manuscript, language=language, project_config=project_config
    )
    marks: list[dict[str, Any]] = []
    unresolved = 0
    for row in review.get("links", []):
        anchor = row.get("anchor")
        if (row.get("anchor_state") != ManuscriptState.RESOLVED
                or row.get("resolved_start_line") is None
                or not isinstance(anchor, Mapping)):
            unresolved += 1
            continue
        summary = {
            key: value for key, value in {
                "claim_id": row.get("claim_id"),
                "title": row.get("claim_title"),
                "revision": row.get("claim_revision"),
                "anchor_state": str(row.get("anchor_state")),
            }.items() if value is not None
        }
        evidence = {
            key: value for key, value in {
                "dossier_id": row.get("dossier_id"),
                "dossier_revision": row.get("dossier_revision"),
                "link_id": row.get("link_id"),
                "flags": list(row.get("flags") or []),
            }.items() if value not in (None, [])
        }
        marks.append({
            "paragraph_sha256": anchor.get("paragraph_sha256"),
            "start": anchor.get("start"),
            "end": anchor.get("end"),
            "line": row["resolved_start_line"],
            "summary": summary,
            "evidence": evidence,
        })
    reasons = [] if not unresolved else [ExcerptReason(
        code="research_link_needs_review",
        source="research",
        message=(
            f"{unresolved} manuscript link(s) need review; "
            "only exact anchors are included"
        ),
    )]
    return marks, reasons
