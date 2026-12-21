"""Read-only chronology from explicit calendar labels, not inferred historical dates."""

import calendar
import re
from collections import defaultdict
from datetime import date
from graphlib import CycleError, TopologicalSorter
from typing import Any, Literal, get_args

from .models import Claim, ClaimRelation, Tombstone
from .repository import Snapshot

#: Recognized single values, most precise first: ISO day, ISO month, CE year.
_ENDPOINTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}"), "day"),
    (re.compile(r"[0-9]{4}-[0-9]{2}"), "month"),
    (re.compile(r"[0-9]{4}"), "year"),
)

#: Range separators. A hyphen between two four-digit years is unambiguous
#: (`1929-1933`) and joins the typographic dash; ISO month/day hyphens are
#: never split. The remaining separators cannot appear inside an endpoint.
_RANGE_SPLIT = re.compile(
    r"\s+-\s+|\s*[\u2013\u2014/]\s*|\s*\.\.\s*|(?<=\d{4})[ \t]*-[ \t]*(?=\d{4})"
)

#: Example formats shown in creation warnings; mirror the usage documentation.
PERIOD_FORMATS = "1926, 1926-03, 1926-03-15 or 1924\u20131926 (also 1924-1926)"


class _Unrecognized(ValueError):
    """Label is not an explicit calendar value in the supported grammar."""


def _endpoint(value: str) -> tuple[date, date, str] | None:
    """Parse one calendar value; invalid calendar dates raise ``ValueError``."""
    for pattern, precision in _ENDPOINTS:
        if not pattern.fullmatch(value):
            continue
        if precision == "day":
            moment = date.fromisoformat(value)
            return moment, moment, precision
        if precision == "month":
            year, month = int(value[:4]), int(value[5:7])
            if not 1 <= month <= 12:
                raise ValueError(f"Month out of range: {value}")
            last_day = calendar.monthrange(year, month)[1]
            return date(year, month, 1), date(year, month, last_day), precision
        year = int(value)
        return date(year, 1, 1), date(year, 12, 31), precision
    return None


def _period(value: str) -> tuple[date, date, str]:
    """Resolve a date or same-precision range into inclusive bounds."""
    single = _endpoint(value)
    if single is not None:
        return single
    parts = _RANGE_SPLIT.split(value)
    if len(parts) != 2 or not all(part.strip() for part in parts):
        raise _Unrecognized(value)
    first, last = _endpoint(parts[0].strip()), _endpoint(parts[1].strip())
    if first is None or last is None or first[2] != last[2]:
        raise _Unrecognized(value)
    return first[0], last[1], first[2]


def parse_period(label: str | None) -> tuple[dict[str, str] | None, str | None]:
    """Return calendar bounds or a missing, unrecognized or invalid reason."""
    if not label or not label.strip():
        return None, "missing"
    try:
        start, end, precision = _period(label.strip())
    except _Unrecognized:
        return None, "unrecognized"
    except ValueError:
        return None, "invalid"
    if start > end:
        return None, "invalid"
    return {"start": start.isoformat(), "end": end.isoformat(), "precision": precision}, None


def period_warnings(label: str | None) -> list[str]:
    """Warn when a supplied period will remain unplaced in the chronology."""
    if not label or not label.strip():
        return []
    period, _reason = parse_period(label)
    if period is not None:
        return []
    return [
        f"Time period '{label.strip()}' is not placed in the chronology. "
        f"Use a four-digit year, YYYY-MM, an ISO date or a same-precision range "
        f"({PERIOD_FORMATS})."
    ]


TimelineMode = Literal["calendar", "story", "reading"]
TIMELINE_MODES = get_args(TimelineMode)


def _claim_entries(snapshot: Snapshot, dossier_id: str | None) -> dict[str, dict[str, Any]]:
    unavailable = {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone)
    }
    entries = {}
    for claim in snapshot.records.values():
        if not isinstance(claim, Claim) or claim.id in unavailable:
            continue
        if dossier_id and (claim.dossier_ref is None or claim.dossier_ref.id != dossier_id):
            continue
        entries[claim.id] = {
            "claim_id": claim.id,
            "revision": claim.revision,
            "title": claim.title,
            "statement": claim.statement,
            "confidence": claim.confidence,
            "time_period": claim.scope.time_period,
            "place": claim.scope.place,
            "actors": claim.scope.actors,
            "dossier_id": claim.dossier_ref.id if claim.dossier_ref else None,
            "dossier_revision": claim.dossier_ref.revision if claim.dossier_ref else None,
        }
    return entries


def _entry_key(entry: dict[str, Any]) -> tuple[str, str]:
    return entry["title"].casefold(), entry["claim_id"]


def _view_identity(snapshot: Snapshot, mode: TimelineMode) -> dict[str, Any]:
    return {
        "schema_version": "research-timeline-local/2",
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "mode": mode,
    }


def timeline_data(snapshot: Snapshot, *, dossier_id: str | None = None) -> dict[str, Any]:
    """Project current claims without changing labels, records, caches or HEAD."""
    dated: list[dict[str, Any]] = []
    unplaced: list[dict[str, Any]] = []
    for entry in _claim_entries(snapshot, dossier_id).values():
        period, reason = parse_period(entry["time_period"])
        if period is not None:
            entry["period"] = period
            dated.append(entry)
        else:
            entry["reason"] = reason
            unplaced.append(entry)
    dated.sort(
        key=lambda entry: (entry["period"]["start"], entry["period"]["end"], *_entry_key(entry))
    )
    unplaced.sort(key=_entry_key)
    return {
        "schema_version": "research-timeline-local/1",
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "dated": dated,
        "unplaced": unplaced,
    }


def _story_group(
    identifiers: list[str], relations: list[dict[str, str]], entries: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Only present a sequence where the authored order has a unique solution."""
    ordering: TopologicalSorter[str] = TopologicalSorter()
    for relation in relations:
        ordering.add(relation["to_claim_id"], relation["from_claim_id"])
    state = "ordered"
    sequence: list[str] = []
    try:
        ordering.prepare()
    except CycleError:
        state = "cycle"
    else:
        while ordering.is_active():
            ready = ordering.get_ready()
            if len(ready) > 1:
                state = "partial"
                break
            sequence.extend(ready)
            ordering.done(*ready)
    return {
        "state": state,
        "entries": [entries[identifier] for identifier in (sequence if state == "ordered" else identifiers)],
        "relations": relations,
    }


def story_timeline_data(snapshot: Snapshot, *, dossier_id: str | None = None) -> dict[str, Any]:
    """Project active reviewed precedence links, retaining disconnected groups."""
    from .revisions import claim_relation_view

    entries = _claim_entries(snapshot, dossier_id)
    neighbors: dict[str, set[str]] = defaultdict(set)
    outgoing: dict[str, list[dict[str, str]]] = defaultdict(list)
    review_needed = []
    stale_endpoints: set[str] = set()
    for record in snapshot.records.values():
        if not isinstance(record, ClaimRelation) or record.relation != "precedes" or record.state != "active":
            continue
        start, end = record.from_claim_ref, record.to_claim_ref
        if start.id not in entries or end.id not in entries:
            continue
        if entries[start.id]["revision"] != start.revision or entries[end.id]["revision"] != end.revision:
            review_needed.append(claim_relation_view(snapshot, record))
            stale_endpoints.update((start.id, end.id))
            continue
        outgoing[start.id].append({"relation_id": record.id, "from_claim_id": start.id, "to_claim_id": end.id})
        neighbors[start.id].add(end.id)
        neighbors[end.id].add(start.id)

    groups = []
    unplaced = []
    visited: set[str] = set()
    for entry in sorted(entries.values(), key=_entry_key):
        identifier = entry["claim_id"]
        if identifier in visited:
            continue
        if identifier not in neighbors:
            unplaced.append({**entry, "reason": "review_needed" if identifier in stale_endpoints else "unconnected"})
            continue
        component = [identifier]
        visited.add(identifier)
        next_index = 0
        while next_index < len(component):
            current = component[next_index]
            unvisited = neighbors[current] - visited
            component.extend(unvisited)
            visited.update(unvisited)
            next_index += 1
        component.sort(key=lambda member: _entry_key(entries[member]))
        relations = sorted(
            (relation for member in component for relation in outgoing.get(member, ())),
            key=lambda row: (_entry_key(entries[row["from_claim_id"]]),
                             _entry_key(entries[row["to_claim_id"]]), row["relation_id"]),
        )
        groups.append(_story_group(component, relations, entries))
    return {
        **_view_identity(snapshot, "story"),
        "groups": groups,
        "review_needed": sorted(review_needed, key=lambda row: row["relation_id"]),
        "unplaced": unplaced,
    }


def reading_timeline_data(
    snapshot: Snapshot, review: dict[str, Any] | None, *, dossier_id: str | None = None,
) -> dict[str, Any]:
    """Order explicit current anchors for the selected manuscript, including repeated mentions."""
    claims = _claim_entries(snapshot, dossier_id)
    entries = []
    linked = set()
    review_needed = set()
    for row in review["links"] if review is not None else ():
        identifier = row["claim_id"]
        if identifier not in claims:
            continue
        if row["review_needed"]:
            review_needed.add(identifier)
            continue
        linked.add(identifier)
        entries.append({
            **claims[identifier],
            "link_id": row["link_id"],
            "start_line": row["resolved_start_line"],
            "end_line": row["resolved_end_line"],
            "start": row["resolved_start"],
            "end": row["resolved_end"],
            "chapter_num": row["resolved_chapter_num"],
            "chapter_title": row["resolved_chapter_title"],
        })
    source_state = review["source_state"] if review is not None else "unselected"
    unplaced = []
    for entry in sorted(claims.values(), key=_entry_key):
        if entry["claim_id"] in linked:
            continue
        if source_state == "unselected":
            reason = "no_manuscript"
        elif source_state != "available":
            reason = "source_unavailable"
        elif entry["claim_id"] in review_needed:
            reason = "anchor_review_needed"
        else:
            reason = "unanchored"
        unplaced.append({**entry, "reason": reason})
    entries.sort(key=lambda row: (row["start_line"], row["start"], row["end_line"],
                                  row["end"], *_entry_key(row), row["link_id"]))
    return {
        **_view_identity(snapshot, "reading"),
        "source_path": review["source_path"] if review is not None else None,
        "source_sha256": review["current_source_sha256"] if review is not None else None,
        "source_state": source_state,
        "entries": entries,
        "unplaced": unplaced,
    }
