"""Select a contiguous manuscript excerpt for a single reference recording."""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Mapping
from itertools import pairwise
from typing import Any

from .language import compile_word_pattern
from .pipeline import resolve_document_config
from .sentences import split_sentence_spans
from .speech import extract_audio_cues
from .speech_probe import _explicit_term_forms
from .speech_profiles import parse_audio_settings
from .terms import parse_terms


def select_reference_take(text: str, *, language: str, settings: Mapping[str, Any],
                          seconds: float = 60, words_per_minute: float = 130) -> dict[str, Any]:
    """Rank contiguous passage windows and estimate their read-aloud duration."""
    if not math.isfinite(seconds) or not 1 <= seconds <= 60:
        raise ValueError("A reference take must target between 1 and 60 seconds")
    if not math.isfinite(words_per_minute) or not 60 <= words_per_minute <= 250:
        raise ValueError("Calibration rate must be between 60 and 250 words per minute")
    _config, resolved = resolve_document_config(text, language, project_config=settings)
    pattern = compile_word_pattern(resolved.word_regex)
    cues = [cue for cue in extract_audio_cues(text, resolved.key, project_config=settings, segment=False)
            if cue.anchor and cue.kind in ("narrative", "dialogue")]
    terms = [pattern.findall(cue.text.casefold()) for cue in cues]
    frequency = Counter(word for row in terms for word in row)
    dispersion = Counter((cue.chapter_num, word) for cue, row in zip(cues, terms, strict=True) for word in set(row))
    chapters = Counter(word for _, word in dispersion)
    paragraphs = Counter(word for row in terms for word in set(row))
    units = chapters if len({cue.chapter_num for cue in cues}) > 1 else paragraphs
    # Discount ubiquitous words and give distributed characteristic forms more weight.
    weights = {word: math.log1p(count) * math.log1p(units[word]) / (1 + count / 40)
               for word, count in frequency.items() if len(word) >= 5 and count >= 2}
    explicit = _explicit_term_forms(settings, parse_terms(settings.get("terms")),
                                    parse_audio_settings(settings.get("audio"), language=resolved.key))
    explicit_pattern = (re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(explicit, key=lambda x: (-len(x), x))))
                                   + r")(?!\w)") if explicit else None)
    best_rank: tuple[float, float] | None = None
    best: dict[str, Any] | None = None
    budget = max(0.0, seconds - 1.0)
    for cue in cues:
        spans = split_sentence_spans(cue.text, resolved.key)
        counts = []
        for start, end in spans:
            sentence = cue.text[start:end]
            surface = pattern.findall(sentence)
            duration = sum(max(1.0, len(word) / 8) for word in surface) * 60 / words_per_minute + .25
            counts.append((duration, len(surface)))
        for start_index, (start, _) in enumerate(spans):
            elapsed = 0.0
            words = 0
            for index in range(start_index, len(spans)):
                duration, count = counts[index]
                elapsed += duration
                words += count
                if elapsed > budget:
                    break
                excerpt = cue.text[start:spans[index][1]].strip()
                forms = set(pattern.findall(excerpt.casefold()))
                # Written transitions are a lightweight proxy when phonemes are unavailable.
                letters = unicodedata.normalize("NFC", excerpt.casefold())
                transitions = {(a, b) for a, b in pairwise(letters) if a.isalpha() and b.isalpha()}
                diversity = min(excerpt.count("?") + excerpt.count("\uff1f"), 2) * 2
                diversity += 2 * any(mark in excerpt for mark in ("„", "«", "“", '"'))
                important = set(explicit_pattern.findall(excerpt.casefold())) if explicit_pattern else set()
                coverage = sum(weights.get(word, 0) for word in sorted(forms))
                rank = (coverage + 8 * len(important) + .16 * len(transitions) + diversity + elapsed * .7, elapsed)
                if best_rank is None or rank > best_rank:
                    best_rank = rank
                    best = {"text": excerpt, "chapter": cue.chapter_num, "anchor": cue.anchor,
                            "estimated_seconds": round(elapsed, 1), "word_count": words,
                            "shorter_text": cue.text[start:spans[index-1][1]].strip() if index > start_index else None,
                            "terms": sorted(important) + sorted((forms & weights.keys()) - important, key=lambda word: (-weights[word], word))[:10]}
    return {"schema_version": "lixity-reference-take/1", "language": resolved.key,
            "status": "ready" if best is not None else "insufficient_source",
            "target_seconds": seconds, "words_per_minute": words_per_minute,
            "duration_method": "length_weighted_words_plus_sentence_pauses",
            "selection": best}
