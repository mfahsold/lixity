"""Resolve evidence batches from the published analysis, without reading files."""

from collections import OrderedDict
from collections.abc import Iterator, Mapping
from threading import Lock

from .._json import dumps_bytes
from ..language import ResolvedLanguage
from ..models import CorpusConfig
from ..paragraph_evidence import ParagraphEvidence, ParagraphMatcher, ReaderEvidenceSource
from ..sentences import reuse_sentence_spans
from ..style_profile import ParagraphProfile

_BATCH_PARAGRAPHS = 64
_CACHE_BYTES = 1024 * 1024


class ReaderEvidenceBatches:
    """One view's captured projections and a bounded cache of materialized batches."""

    def __init__(
        self, paragraphs: list[ParagraphProfile], sources: Mapping[int, ReaderEvidenceSource],
        config: CorpusConfig, language: ResolvedLanguage,
    ) -> None:
        self.assignments: dict[int, str] = {}
        self._indices: dict[str, list[int]] = {}
        self._paragraphs = paragraphs
        self._sources = sources
        self._config = config
        self._language = language
        self._lock = Lock()
        self._cache: OrderedDict[str, bytes] = OrderedDict()
        self._bytes = 0

        chapter, batch = None, ""
        for index in sources:
            current = paragraphs[index].chapter_num
            if current != chapter or len(self._indices[batch]) >= _BATCH_PARAGRAPHS:
                chapter, batch = current, str(len(self._indices))
                self._indices[batch] = []
            self._indices[batch].append(index)
            self.assignments[index] = batch

    def __iter__(self) -> Iterator[str]:
        return iter(self._indices)

    def get(self, batch: str) -> bytes | None:
        indices = self._indices.get(batch)
        if indices is None:
            return None
        with self._lock:
            if batch in self._cache:
                self._cache.move_to_end(batch)
                return self._cache[batch]
            paragraphs: dict[str, ParagraphEvidence] = {}
            matcher = ParagraphMatcher(self._config, self._language)
            with reuse_sentence_spans():
                for index in indices:
                    source = self._sources[index]
                    paragraph = self._paragraphs[index]
                    counts = matcher.count(source.clean, quotation=source.quotation)
                    detail = matcher.evidence(
                        source.clean, paragraph.text, counts, tense_spans=source.tense_spans,
                        grammar=paragraph.tense_analysis, constructions=source.constructions, links=source.links,
                        include_reader_details=True, quotation=source.quotation,
                    )
                    detail["tense"]["trigger"] = paragraph.tense_trigger
                    if paragraph.tense_analysis is not None:
                        detail["tense"]["grammar"] = paragraph.tense_analysis
                    paragraphs[f"p-{index}"] = detail
            body = dumps_bytes({"ok": True, "schema_version": "lixity-paragraph-evidence-batch/1",
                                 "paragraphs": paragraphs})
            if len(body) <= _CACHE_BYTES:
                while self._bytes + len(body) > _CACHE_BYTES:
                    self._bytes -= len(self._cache.popitem(last=False)[1])
                self._cache[batch] = body
                self._bytes += len(body)
            return body
