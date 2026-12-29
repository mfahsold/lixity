"""Read the selected Word revision in source order without following external links."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_STRICT = "{http://purl.oclc.org/ooxml/wordprocessingml/main}"
_VAL = _W + "val"
_CHANGES = {"ins": "final", "moveTo": "final", "del": "original", "moveFrom": "original"}
_TEXT_REVISIONS = {_W + name for name in _CHANGES}
_REVISION_TAGS = _TEXT_REVISIONS | {_W + "pPrChange", _W + "rPrChange", _W + "sectPrChange"}
_CONTAINERS = {"sdtContent", "smartTag", "customXml", "hyperlink", "dir", "bdo", "fldSimple"}
_MARKERS = {
    "bookmarkStart", "bookmarkEnd", "proofErr", "permStart", "permEnd",
    "commentRangeStart", "commentRangeEnd", "moveFromRangeStart", "moveFromRangeEnd",
    "moveToRangeStart", "moveToRangeEnd", "lastRenderedPageBreak", "smartTagPr", "customXmlPr",
}
_CHARACTERS = {
    "tab": "\t", "ptab": "\t", "br": "\n", "cr": "\n",
    "noBreakHyphen": "\u2011", "softHyphen": "\u00ad",
}
_NOTES = {
    "drawing": "Embedded drawing or image omitted; images can be attached to research dossiers.",
    "footnote": "Footnote reference omitted from primary manuscript text.",
    "endnote": "Endnote reference omitted from primary manuscript text.",
    "comment": "Review comment omitted from primary manuscript text.",
    "hyperlink": "Link text retained without the link destination.",
    "field": "Cached field result retained as text. Update fields in Word before importing.",
}
_REFERENCES = {"footnoteReference": "footnote", "endnoteReference": "endnote", "commentReference": "comment"}
TrackedChanges = Literal["final", "original"]


class TrackedChangesRequired(ValueError):
    """The author must choose which version of tracked prose to import."""


class UnsupportedDocxContent(ValueError):
    """A Word structure cannot safely be reduced to the selected manuscript text."""


@dataclass(frozen=True)
class ImportLossItem:
    """A skipped, simplified or converted non-prose element from the source."""

    element: str
    location: str
    detail: str
    position: int | None = None


class _DocumentBuilder(ET.TreeBuilder):
    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        raise UnsupportedDocxContent("Word document type declarations are unsupported")


def _text_count(element: ET.Element) -> int:
    """Count Word text independently of the grammar used to render it."""
    return sum(1 for tag in (_W + "t", _W + "delText") for item in element.iter(tag) if item.text)


def _body(xml: bytes) -> ET.Element:
    try:
        root = ET.fromstring(xml, parser=ET.XMLParser(target=_DocumentBuilder()))  # noqa: S314
    except (ET.ParseError, LookupError) as exc:
        raise ValueError("Malformed XML in 'word/document.xml'") from exc
    if root.tag == _STRICT + "document":
        for element in root.iter():
            if element.tag.startswith(_STRICT):
                element.tag = _W + element.tag[len(_STRICT):]
            for key in list(element.attrib):
                if key.startswith(_STRICT):
                    element.set(_W + key[len(_STRICT):], element.attrib.pop(key))
    bodies = root.findall(_W + "body")
    if root.tag != _W + "document" or len(bodies) != 1:
        raise UnsupportedDocxContent("Expected a single Word document body")
    if any(_text_count(child) for child in root if child is not bodies[0]):
        raise UnsupportedDocxContent("Unexpected Word text outside the manuscript body")
    return bodies[0]


def _formatted(text: str, properties: ET.Element | None) -> str:
    """Retain every leading and trailing space outside the Markdown delimiters."""
    if properties is None or not text.strip():
        return text

    def enabled(tag: str) -> bool:
        flag = properties.find(_W + tag)
        return flag is not None and flag.get(_VAL, "true").lower() not in ("0", "false", "none", "off")

    start = len(text) - len(text.lstrip())
    end = len(text.rstrip())
    emphasis = ("**" if enabled("b") else "") + ("*" if enabled("i") else "")
    strike = "~~" if enabled("strike") or enabled("dstrike") else ""
    return text[:start] + strike + emphasis + text[start:end] + emphasis + strike + text[end:]


class WordContent:
    """Walk paragraphs and runs through known wrappers, resolving tracked text once."""

    def __init__(self, xml: bytes, tracked_changes: TrackedChanges | None) -> None:
        if tracked_changes not in (None, "final", "original"):
            raise ValueError("Choose the final or original Word revision")
        self.body = _body(xml)
        self.view = tracked_changes
        self.loss_report: list[ImportLossItem] = []
        self._notes: dict[str, str] = {}
        self._fields: list[str] = []
        self._check_revisions()
        # Every nonempty text node must be read exactly once, belong to the
        # unselected revision, or be accounted for by a reported table omission.
        self._unread_text = _text_count(self.body)

    def _check_revisions(self) -> None:
        change_count = sum(element.tag in _REVISION_TAGS for element in self.body.iter())
        if not change_count:
            return
        if self.view is None:
            raise TrackedChangesRequired("Tracked changes found. Choose the final or original Word text.")
        for properties in self.body.iter(_W + "rPr"):
            if any(child.tag in _TEXT_REVISIONS for child in properties):
                raise UnsupportedDocxContent("Resolve tracked paragraph breaks in Word before importing")
        self.loss_report.append(ImportLossItem(
            element="tracked_changes", location="Document",
            detail=f"Selected {self.view} text for {change_count} tracked changes. "
                   "Current formatting applies in both views.",
        ))

    def _children(
        self, parent: ET.Element, deleted: bool = False, depth: int = 0,
    ) -> Iterator[tuple[str, ET.Element, bool]]:
        """Yield direct content in order. Never mine a drawing or an alternate representation for runs."""
        if depth > 64 or (parent.text or "").strip():
            raise UnsupportedDocxContent("Unexpected Word text or excessive nesting")
        for child in parent:
            if not child.tag.startswith(_W) or (child.tail or "").strip():
                raise UnsupportedDocxContent("Unrecognized Word content may contain manuscript text")
            tag = child.tag[len(_W):]
            if tag in _CHANGES:
                if _CHANGES[tag] == self.view:
                    yield from self._children(child, self.view == "original", depth + 1)
                else:
                    self._unread_text -= _text_count(child)
            elif tag == "sdt":
                contents = child.findall(_W + "sdtContent")
                if len(contents) != 1:
                    raise UnsupportedDocxContent("A Word content control has no unique text representation")
                yield from self._children(contents[0], deleted, depth + 1)
            elif tag in _CONTAINERS:
                if tag == "hyperlink":
                    self._notes["hyperlink"] = _NOTES["hyperlink"]
                if tag == "fldSimple":
                    self._start_field("result")
                yield from self._children(child, deleted, depth + 1)
                if tag == "fldSimple":
                    self._end_field()
            elif tag not in _MARKERS:
                yield tag, child, deleted

    def _start_field(self, phase: str) -> None:
        self._notes["field"] = _NOTES["field"]
        self._fields.append(phase)

    def _end_field(self) -> None:
        if not self._fields or self._fields.pop() != "visible":
            raise UnsupportedDocxContent("A Word field has no confirmed display text. Update fields in Word.")
        if self._fields and self._fields[-1] == "result":
            self._fields[-1] = "visible"

    def _field_marker(self, node: ET.Element) -> None:
        kind = node.get(_W + "fldCharType")
        if kind == "begin":
            self._start_field("instruction")
        elif kind == "separate" and self._fields and self._fields[-1] == "instruction":
            self._fields[-1] = "result"
        elif kind == "end":
            self._end_field()
        else:
            raise UnsupportedDocxContent("Unexpected Word field boundary")

    def _run_text(self, run: ET.Element, deleted: bool) -> str:
        pieces = []
        for tag, child, removed in self._children(run, deleted):
            if tag == "rPr":
                continue
            if tag == "fldChar":
                self._field_marker(child)
            elif tag in ("instrText", "delInstrText") and self._fields and self._fields[-1] == "instruction":
                continue
            elif tag in _REFERENCES:
                note = _REFERENCES[tag]
                self._notes[note] = _NOTES[note]
            elif tag in ("drawing", "pict"):
                if any((part.text or "").strip() for part in child.iter()):
                    raise UnsupportedDocxContent("A drawing contains text. Move it to ordinary Word paragraphs.")
                self._notes["drawing"] = _NOTES["drawing"]
            elif tag in _CHARACTERS:
                pieces.append(_CHARACTERS[tag])
            elif (tag == "t" or (tag == "delText" and removed)) and not len(child):
                text = child.text or ""
                self._unread_text -= int(bool(text))
                if text and self._fields:
                    if "instruction" in self._fields:
                        raise UnsupportedDocxContent("Ambiguous Word field text")
                    self._fields[-1] = "visible"
                pieces.append(text)
            else:
                raise UnsupportedDocxContent("Unsupported Word run content may contain manuscript text")
        return _formatted("".join(pieces), run.find(_W + "rPr"))

    def _paragraph(self, paragraph: ET.Element, deleted: bool) -> tuple[str, str]:
        style = paragraph.find(f"{_W}pPr/{_W}pStyle")
        name = style.get(_VAL, "").strip().lower() if style is not None else ""
        runs = []
        for tag, child, removed in self._children(paragraph, deleted):
            if tag == "pPr":
                continue
            if tag != "r":
                raise UnsupportedDocxContent("Unsupported Word paragraph content may contain manuscript text")
            runs.append(self._run_text(child, removed))
        return name, "".join(runs)

    def paragraphs(self) -> Iterator[tuple[str, str]]:
        paragraph = 0
        for block, (tag, child, deleted) in enumerate(self._children(self.body), start=1):
            if tag == "tbl":
                self._unread_text -= _text_count(child)
                self.loss_report.append(ImportLossItem(
                    element="table", location=f"Block {block}", position=block,
                    detail="Table structure and cell text omitted from the narrative manuscript.",
                ))
            elif tag == "p":
                paragraph += 1
                style, text = self._paragraph(child, deleted)
                self.loss_report.extend(
                    ImportLossItem(element, f"Paragraph {paragraph}", detail, paragraph)
                    for element, detail in self._notes.items()
                )
                self._notes.clear()
                yield style, text
            elif tag != "sectPr":
                raise UnsupportedDocxContent("Unsupported Word block may contain manuscript text")
        if self._fields:
            raise UnsupportedDocxContent("Incomplete Word field. Update fields in Word before importing.")
        if self._unread_text:
            raise UnsupportedDocxContent("Unresolved Word text outside recognised paragraphs and runs")
