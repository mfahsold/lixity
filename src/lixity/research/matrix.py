"""Claim-evidence-decision matrix and research gap analysis for local research archives."""

import csv
import io
from collections import Counter
from pathlib import Path
from typing import Any, Literal, get_args

from . import editorial
from .models import (
    Claim,
    Decision,
    Dossier,
    EvidenceLink,
    ManuscriptClaimLink,
    Tombstone,
    evidence_role_counts,
)
from .repository import Repository, ResearchError, Snapshot
from .revisions import EvidenceCitationReader
from .timeline import timeline_data

MatrixFormat = Literal["json", "md", "csv"]
MATRIX_FORMATS: tuple[MatrixFormat, ...] = get_args(MatrixFormat)


def matrix_format(value: object) -> MatrixFormat:
    """Normalise a submitted matrix format or raise a clear error."""
    text = str(value or "").strip().lower()
    for candidate in MATRIX_FORMATS:
        if text == candidate:
            return candidate
    raise ResearchError(f"Unsupported claim matrix format: {value!r}")


def claim_matrix(project: str | Path) -> dict[str, Any]:
    """Return the claim-evidence-decision matrix as plain data.

    For rendered output call `render_claim_matrix`, or `claim_matrix_format`
    to get data and rendering in one call.
    """
    return claim_matrix_data(project)


def claim_matrix_data(project: str | Path) -> dict[str, Any]:
    """Compute the claim-evidence-decision matrix as plain data."""
    repository = Repository(project)
    snapshot = repository.snapshot()
    return _claim_matrix_data(repository, snapshot)


def _claim_matrix_data(
    repository: Repository, snapshot: Snapshot, *, dossier_id: str | None = None,
) -> dict[str, Any]:
    withdrawn_or_purged = {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone) and record.operation in ("withdraw", "purge")
    }

    # Map dossiers by ID (latest revision)
    dossiers_by_id: dict[str, Dossier] = {}
    for record in snapshot.records.values():
        if (
            isinstance(record, Dossier)
            and record.id not in withdrawn_or_purged
            and (
                record.id not in dossiers_by_id
                or record.revision > dossiers_by_id[record.id].revision
            )
        ):
            dossiers_by_id[record.id] = record

    # Map claims by ID (latest revision)
    claims_by_id: dict[str, Claim] = {}
    for record in snapshot.records.values():
        if (
            isinstance(record, Claim)
            and record.id not in withdrawn_or_purged
            and (dossier_id is None or (record.dossier_ref and record.dossier_ref.id == dossier_id))
            and (
                record.id not in claims_by_id or record.revision > claims_by_id[record.id].revision
            )
        ):
            claims_by_id[record.id] = record

    # Evidence links grouped by claim_id
    evidence_by_claim: dict[str, list[dict[str, Any]]] = {}
    total_evidence_count = 0
    reader = EvidenceCitationReader(repository, snapshot)
    for record in snapshot.records.values():
        if isinstance(record, EvidenceLink) and record.id not in withdrawn_or_purged:
            cid = record.claim_ref.id
            if dossier_id is not None and cid not in claims_by_id:
                continue
            if cid not in evidence_by_claim:
                evidence_by_claim[cid] = []
            citation = reader.read(record.passage_ref)
            evidence_by_claim[cid].append(
                {
                    "link_id": record.id,
                    "relation": record.relation,
                    "rationale": record.rationale,
                    "passage_id": record.passage_ref.id,
                    "source_title": citation.get("source_title", ""),
                    "verbatim": citation.get("verbatim", ""),
                    "citation": citation,
                }
            )
            total_evidence_count += 1

    # Decisions grouped by claim_id
    decisions_by_claim: dict[str, list[dict[str, Any]]] = {}
    unlinked_decisions: list[dict[str, Any]] = []
    total_decisions_count = 0
    for record in snapshot.records.values():
        if isinstance(record, Decision) and record.id not in withdrawn_or_purged:
            dec_item = {
                "decision_id": record.id,
                "title": record.title,
                "rationale": record.rationale,
                "deviation_from_fact": record.deviation_from_fact,
                "impact_on_plot": record.impact_on_plot,
            }
            if record.claim_ref:
                cid = record.claim_ref.id
                if cid not in decisions_by_claim:
                    decisions_by_claim[cid] = []
                decisions_by_claim[cid].append(dec_item)
            else:
                unlinked_decisions.append(dec_item)
            total_decisions_count += 1

    matrix_claims: list[dict[str, Any]] = []
    supported_count = 0
    contradicted_count = 0
    unverified_count = 0
    deviation_count = 0

    sorted_claims = sorted(claims_by_id.values(), key=lambda c: str(c.created_at))
    for claim in sorted_claims:
        c_evidence = evidence_by_claim.get(claim.id, [])
        c_decisions = decisions_by_claim.get(claim.id, [])

        counts = evidence_role_counts(e["relation"] for e in c_evidence)

        has_deviation = any(d["deviation_from_fact"] for d in c_decisions)
        if has_deviation:
            deviation_count += 1

        if counts["contradicts"] > 0:
            status = "contradicted"
            contradicted_count += 1
        elif counts["supports"] > 0:
            status = "supported"
            supported_count += 1
        else:
            status = "unverified"
            unverified_count += 1

        dossier_title = None
        claim_dossier_id = claim.dossier_ref.id if claim.dossier_ref else None
        if claim_dossier_id and claim_dossier_id in dossiers_by_id:
            dossier_title = dossiers_by_id[claim_dossier_id].title

        matrix_claims.append(
            {
                "claim_id": claim.id,
                "revision": claim.revision,
                "title": claim.title,
                "statement": claim.statement,
                "confidence": claim.confidence,
                "scope": {
                    "time_period": claim.scope.time_period,
                    "place": claim.scope.place,
                    "actors": claim.scope.actors,
                },
                "dossier_id": claim_dossier_id,
                "dossier_title": dossier_title,
                "status": status,
                "has_deviation": has_deviation,
                "evidence_counts": counts,
                "evidence": c_evidence,
                "decisions": c_decisions,
                "created_at": claim.created_at,
            }
        )

    summary = {
        "total_claims": len(matrix_claims),
        "supported_claims": supported_count,
        "contradicted_claims": contradicted_count,
        "unverified_claims": unverified_count,
        "deviation_claims": deviation_count,
        "total_evidence_links": total_evidence_count,
        "total_decisions": total_decisions_count,
    }

    return {
        "schema_version": "research-claim-matrix-local/1",
        "project_id": snapshot.project.id,
        "project_title": snapshot.project.title,
        "summary": summary,
        "claims": matrix_claims,
        "unlinked_decisions": unlinked_decisions,
    }


def render_claim_matrix(data: dict[str, Any], *, format: Literal["md", "csv"] = "md") -> str:
    """Render a `claim_matrix` result as Markdown or CSV."""
    project_title = data.get("project_title", "")
    summary = data.get("summary", {})
    matrix_claims = data.get("claims", [])

    if format == "csv":
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "claim_id",
                "title",
                "confidence",
                "status",
                "has_deviation",
                "dossier",
                "statement",
                "evidence_relation",
                "source_title",
                "passage_quote",
                "decision_title",
                "deviation_from_fact",
            ]
        )
        for c in matrix_claims:
            ev_list = c["evidence"] or [{}]
            dec_list = c["decisions"] or [{}]
            for ev in ev_list:
                for dec in dec_list:
                    writer.writerow(
                        [
                            c["claim_id"],
                            c["title"],
                            c["confidence"],
                            c["status"],
                            "yes" if c["has_deviation"] else "no",
                            c["dossier_title"] or "",
                            c["statement"],
                            ev.get("relation", ""),
                            ev.get("source_title", ""),
                            ev.get("verbatim", ""),
                            dec.get("title", ""),
                            "yes" if dec.get("deviation_from_fact") else ("no" if dec else ""),
                        ]
                    )
        return out.getvalue()

    lines = [
        f"# Research Claim-Evidence Matrix: {project_title}",
        "",
        f"- **Total Claims:** {summary['total_claims']}",
        f"- **Supported:** {summary['supported_claims']} · **Contradicted:** {summary['contradicted_claims']} · **Unverified:** {summary['unverified_claims']}",
        f"- **Deliberate Deviations from Fact:** {summary['deviation_claims']}",
        f"- **Total Evidence Citations:** {summary['total_evidence_links']}",
        "",
        "| Claim | Confidence | Status | Dossier | Evidence (Supp / Contradict / Total) | Decisions / Deviations |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    if not matrix_claims:
        lines.append("| *(no claims recorded)* | – | – | – | – | – |")
    else:
        for c in matrix_claims:
            counts = c["evidence_counts"]
            ev_str = f"+{counts['supports']} / -{counts['contradicts']} (total: {counts['total']})"
            dec_str = (
                ", ".join(
                    f"{d['title']}{' [DEVIATION]' if d['deviation_from_fact'] else ''}"
                    for d in c["decisions"]
                )
                or "–"
            )
            dossier_str = c["dossier_title"] or "–"
            dev_badge = " [DEVIATION]" if c["has_deviation"] else ""
            clean_stmt = c["statement"].replace("\n", " ").replace("|", "\\|")
            if len(clean_stmt) > 80:
                clean_stmt = clean_stmt[:80] + "..."
            clean_title = c["title"].replace("|", "\\|")
            lines.append(
                f"| **{clean_title}**<br/>*{clean_stmt}* | "
                f"`{c['confidence']}` | `{c['status']}`{dev_badge} | {dossier_str} | {ev_str} | {dec_str} |"
            )

    return "\n".join(lines) + "\n"


def claim_matrix_format(
    project: str | Path, *, format: MatrixFormat = "json"
) -> dict[str, Any] | str:
    """Data and rendering in one call, selected by `format`."""
    data = claim_matrix_data(project)
    return data if format == "json" else render_claim_matrix(data, format=format)


def research_gaps(
    project: str | Path, *, dossier_id: str | None = None, details: bool = False,
) -> dict[str, Any]:
    """Audit one snapshot and include claim details when requested or scoped to a dossier."""
    repository = Repository(project)
    snapshot = repository.snapshot()
    withdrawn_or_purged = {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone) and record.operation in ("withdraw", "purge")
    }
    if dossier_id is not None and (
        not isinstance(snapshot.records.get(dossier_id), Dossier) or dossier_id in withdrawn_or_purged
    ):
        raise ResearchError("Dossier not found or has been withdrawn")

    matrix = _claim_matrix_data(repository, snapshot, dossier_id=dossier_id)
    review = editorial.editorial_review_data(snapshot, dossier_id=dossier_id)
    chrono = timeline_data(snapshot, dossier_id=dossier_id)
    unplaced_timeline = [
        {
            "claim_id": item["claim_id"],
            "title": item["title"],
            "time_period": item["time_period"],
            "reason": item["reason"],
        }
        for item in chrono["unplaced"]
    ]
    timeline_reasons = {item["claim_id"]: item["reason"] for item in unplaced_timeline}
    include_details = details or dossier_id is not None
    manuscript_anchor_counts = Counter(
        record.claim_ref.id
        for record in snapshot.records.values()
        if (
            isinstance(record, ManuscriptClaimLink)
            and record.state == "active"
            and record.id not in withdrawn_or_purged
        )
    )

    claim_details: list[dict[str, Any]] = []
    claims_without_supporting_links: list[dict[str, Any]] = []
    disputed_claims: list[dict[str, Any]] = []
    unanchored_claims: list[dict[str, Any]] = []
    for claim in matrix["claims"]:
        cid = claim["claim_id"]
        counts = claim["evidence_counts"]
        manuscript_anchor_count = manuscript_anchor_counts[cid]
        entry = {
            "claim_id": cid,
            "title": claim["title"],
            "confidence": claim["confidence"],
            "status": claim["status"],
            "dossier_title": claim["dossier_title"],
        }
        if counts["supports"] == 0:
            claims_without_supporting_links.append(entry)
        if counts["contradicts"] > 0 or claim["confidence"] == "disputed":
            disputed_claims.append({**entry, "contradicts": counts["contradicts"]})
        if manuscript_anchor_count == 0:
            unanchored_claims.append(entry)
        if include_details:
            reason = timeline_reasons.get(cid)
            claim_details.append({
                **entry,
                "dossier_id": claim["dossier_id"],
                "evidence_counts": counts,
                "manuscript_anchor_count": manuscript_anchor_count,
                "time_period": claim["scope"]["time_period"],
                "timeline_placement": "unplaced" if reason else "dated",
                "timeline_reason": reason,
            })

    pending_decisions: dict[str, dict[str, Any]] = {}
    for candidate in review["candidates"]:
        decision_id = candidate["decision_id"]
        decision = pending_decisions.setdefault(decision_id, {
            "decision_id": decision_id,
            "title": candidate["title"],
            "reasons": [],
        })
        decision["reasons"] = sorted(set(decision["reasons"]).union(candidate["flags"]))

    result: dict[str, Any] = {
        "schema_version": "research-gaps-local/2" if include_details else "research-gaps-local/1",
        "ok": True,
        "project_id": matrix["project_id"],
        "project_title": matrix["project_title"],
        "summary": {
            "total_claims": len(matrix["claims"]),
            "total_decisions": review["decision_count"],
            "unsupported_claims": len(claims_without_supporting_links),
            "disputed_claims": len(disputed_claims),
            "unanchored_claims": len(unanchored_claims),
            "unplaced_timeline_claims": len(unplaced_timeline),
            "pending_decisions": len(pending_decisions),
        },
        "unsupported_claims": claims_without_supporting_links,
        "disputed_claims": disputed_claims,
        "unanchored_claims": unanchored_claims,
        "unplaced_timeline_claims": unplaced_timeline,
        "pending_decisions": list(pending_decisions.values()),
    }
    if include_details:
        result.update(dossier_id=dossier_id, claims=claim_details)
    return result
