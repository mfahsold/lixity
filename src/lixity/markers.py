"""Read and edit manuscript work markers stored as HTML comments.

The writer emits `<!-- LIXITY-MARKER id="..." kind="..." note="..." -->`.
Updating a marker preserves its ID. Resolving it removes every line with that ID.
"""

import hashlib
import re
from dataclasses import dataclass
from html import escape, unescape
from typing import Literal

MARKER_PREFIX = "LIXITY-MARKER"
MARKER_KINDS = ("pruefen", "sachcheck", "todo", "achtung")
MarkerState = Literal["open", "done"]
MARKER_STATES: tuple[MarkerState, ...] = ("open", "done")

_MARKER_RE = re.compile(r"<!--\s*LIXITY-MARKER\s+(.*?)\s*-->")
_LINE_END = re.compile(r"\r\n|[\r\n]")
_ATTR_RE = re.compile(r'([a-zA-Z_][\w-]*)="([^"]*)"')
_LEGACY_NOTE_RE = re.compile(r'id="([0-9a-f]{8})" kind="([a-z]+)" note="(.*)"')


@dataclass(frozen=True)
class Marker:
    """A work marker with the 1-based line number of its comment.

    ``state`` is ``open`` for active work and ``done`` once it was completed.
    Completed markers stay in the manuscript so line anchors do not shift;
    removing them is a separate, explicit cleanup.
    """

    id: str
    kind: str
    note: str
    line: int
    state: MarkerState = "open"

    def render(self) -> str:
        return f"<!-- {MARKER_PREFIX} {self.render_attrs()} -->"

    def render_attrs(self) -> str:
        note = _sanitize(self.note)
        attrs = f'id="{self.id}" kind="{self.kind}" state="{_state(self.state)}"'
        if '"' in note:
            return f'{attrs} note_encoding="html" note="{escape(note)}"'
        return f'{attrs} note="{note}"'


def _state(value: object) -> MarkerState:
    """Unknown or missing states read as open; never guess 'done'."""
    return value if value in MARKER_STATES else "open"


def _sanitize(note: str) -> str:
    """Keeps the note inside the comment boundary (never contains ``-->``)."""
    return str(note or "").replace("-->", "->").replace("\r", " ").replace("\n", " ").strip()


def marker_id(kind: str, note: str, line: int) -> str:
    """Deterministic 8-hex id from kind, note and anchor line (no randomness)."""
    digest = hashlib.sha1(  # noqa: S324 – non-cryptographic content hash for stable ids
        f"{kind}\u0000{note}\u0000{line}".encode()
    ).hexdigest()
    return digest[:8]


def _parse_attrs(raw: str) -> dict[str, str]:
    legacy = _LEGACY_NOTE_RE.fullmatch(raw)
    # Preserve valid extended markers. Recover the raw tail only when it
    # cannot be interpreted as a complete list of quoted attributes.
    if legacy and legacy[2] in MARKER_KINDS and '"' in legacy[3] and _ATTR_RE.sub("", raw).strip():
        return {"id": legacy[1], "kind": legacy[2], "note": legacy[3]}
    attrs = dict(_ATTR_RE.findall(raw))
    if attrs.get("note_encoding") == "html" and "note" in attrs:
        attrs["note"] = unescape(attrs["note"])
    return attrs


def list_markers(text: str) -> list[Marker]:
    """Read the first marker match per line and skip matches without an ID."""
    markers = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        match = _MARKER_RE.search(line)
        if not match:
            continue
        attrs = _parse_attrs(match.group(1))
        marker_id_value = attrs.get("id", "")
        if not marker_id_value:
            continue
        markers.append(
            Marker(
                id=marker_id_value,
                kind=attrs.get("kind", "pruefen"),
                note=attrs.get("note", ""),
                line=line_no,
                state=_state(attrs.get("state")),
            )
        )
    return markers


def add_marker(
    text: str, kind: str, note: str, target_line: int, marker_id_value: str | None = None
) -> tuple[str, Marker]:
    """Insert a marker above the 1-based target line or append at EOF.

    Return the resulting text and marker. An identical rendered marker at or
    immediately above the clamped target leaves the text unchanged.
    """
    if kind not in MARKER_KINDS:
        allowed = ", ".join(MARKER_KINDS)
        raise ValueError(f"Unknown marker kind: {kind} (allowed: {allowed})")
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    body = text[len(bom):]
    lines = body.splitlines(keepends=True)
    anchor = max(1, min(int(target_line), len(lines) + 1))
    marker_id_value = marker_id_value or marker_id(kind, note, anchor)
    marker = Marker(id=marker_id_value, kind=kind, note=_sanitize(note), line=anchor)
    rendered = marker.render()
    if anchor <= len(lines) and lines[anchor - 1].strip() == rendered:
        return text, marker
    if anchor - 2 >= 0 and anchor - 2 < len(lines) and lines[anchor - 2].strip() == rendered:
        return text, marker
    ending_match = _LINE_END.search(body)
    ending = ending_match.group() if ending_match else "\n"
    if anchor <= len(lines) or body.endswith(("\n", "\r")):
        lines.insert(anchor - 1, rendered + ending)
    else:
        if lines:
            lines[-1] += ending
        lines.append(rendered)
    return bom + "".join(lines), marker


def _set_marker_state(text: str, marker_id_value: str, state: MarkerState) -> str:
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    lines = text[len(bom):].splitlines(keepends=True)
    for idx, line in enumerate(lines):
        match = _MARKER_RE.search(line)
        if not match:
            continue
        attrs = _parse_attrs(match.group(1))
        if attrs.get("id") != marker_id_value:
            continue
        marker = Marker(
            id=marker_id_value,
            kind=attrs.get("kind", "pruefen"),
            note=attrs.get("note", ""),
            line=idx + 1,
            state=state,
        )
        lines[idx] = line[:match.start()] + marker.render() + line[match.end():]
    return bom + "".join(lines)


def resolve_marker(text: str, marker_id_value: str) -> str:
    """Mark every marker with this id as done; the line stays so anchors do not shift."""
    return _set_marker_state(text, marker_id_value, "done")


def reopen_marker(text: str, marker_id_value: str) -> str:
    """Return a completed marker to open work."""
    return _set_marker_state(text, marker_id_value, "open")


def remove_marker(text: str, marker_id_value: str) -> str:
    """Delete matching marker comments while retaining surrounding prose.

    This is the explicit cleanup: removing a line shifts later line anchors.
    """
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    kept = []
    for line in text[len(bom):].splitlines(keepends=True):
        match = _MARKER_RE.search(line)
        if match and _parse_attrs(match.group(1)).get("id") == marker_id_value:
            remainder = line[:match.start()] + line[match.end():]
            if remainder.strip():
                kept.append(remainder)
            elif not line.endswith(("\r", "\n")) and kept:
                # A terminal marker without a line ending follows an added separator.
                kept[-1] = kept[-1].rstrip("\r\n")
        else:
            kept.append(line)
    return bom + "".join(kept)


def update_marker(
    text: str, marker_id_value: str, kind: str | None = None, note: str | None = None,
    state: MarkerState | None = None,
) -> tuple[str, Marker | None]:
    """Updates kind/note/state of the first marker with the given id (id stays stable)."""
    if state is not None and state not in MARKER_STATES:
        raise ValueError(f"Unknown marker state: {state}")
    lines = text.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        match = _MARKER_RE.search(line)
        if not match:
            continue
        attrs = _parse_attrs(match.group(1))
        if attrs.get("id") != marker_id_value:
            continue
        new_kind = kind if kind is not None else attrs.get("kind", "pruefen")
        new_note = note if note is not None else attrs.get("note", "")
        if new_kind not in MARKER_KINDS:
            raise ValueError(f"Unknown marker kind: {new_kind}")
        marker = Marker(id=marker_id_value, kind=new_kind, note=_sanitize(new_note), line=idx + 1,
                        state=_state(state if state is not None else attrs.get("state")))
        lines[idx] = line[:match.start()] + marker.render() + line[match.end():]
        return "".join(lines), marker
    return text, None


def count_open_markers(text: str) -> int:
    """Count active work items; completed markers remain in the text."""
    return sum(1 for marker in list_markers(text) if marker.state == "open")
