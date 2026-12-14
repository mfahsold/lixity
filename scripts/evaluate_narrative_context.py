"""Offline contrasts of quotation scope, tense evidence and reporting patterns.

Run python -m scripts.evaluate_narrative_context from the checkout. Only the
fixed controls and two public samples are read. No discourse labels are
predicted. The outside-mixture bounds are experimental, never review levels.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from lixity.paragraph_evidence import ReaderEvidenceSource
from lixity.pipeline import profile_document, resolve_document_config
from lixity.quotation import quotation_context
from lixity.style_fingerprint import FingerprintThresholds
from lixity.style_profile import ProfileThresholds


class Contrast(NamedTuple):
    pair: str
    present: str
    past: str
    compound: str
    speech: str
    thought: str
    recollection: str
    earlier: str
    question: str


# The names describe the prompts. They are not gold narrative annotations.
CONTROLS = {
    "de": Contrast("„“", "Sie ist hier.", "Sie war hier.", "Sie ist gekommen.",
                   "Sie sagte, dass es kalt war.", "Sie dachte, dass es kalt war.",
                   "Sie erinnerte sich daran, dass es kalt war.", "Gestern war es kalt.", "Warum gerade jetzt?"),
    "en": Contrast("“”", "She is here.", "She was here.", "She has arrived.",
                   "She said that it was cold.", "She thought that it was cold.",
                   "She remembered that it was cold.", "Yesterday it was cold.", "Why now?"),
    "es": Contrast("«»", "Ella está aquí.", "Ella estaba aquí.", "Ella ha llegado.",
                   "Dijo que hacía frío.", "Pensó que hacía frío.",
                   "Recordó que hacía frío.", "Ayer hacía frío.", "¿Por qué ahora?"),
    "fr": Contrast("«»", "Elle est ici.", "Elle était ici.", "Elle est arrivée.",
                   "Elle dit qu’il faisait froid.", "Elle pensa qu’il faisait froid.",
                   "Elle se souvint qu’il faisait froid.", "Hier, il faisait froid.", "Pourquoi maintenant ?"),
    "it": Contrast("«»", "Lei è qui.", "Lei era qui.", "Lei è arrivata.",
                   "Disse che faceva freddo.", "Pensò che faceva freddo.",
                   "Ricordò che faceva freddo.", "Ieri faceva freddo.", "Perché proprio ora?"),
    "nl": Contrast("\u2018\u2019", "Zij is hier.", "Zij was hier.", "Zij is gekomen.",
                   "Ze zei dat het koud was.", "Ze dacht dat het koud was.",
                   "Ze herinnerde zich dat het koud was.", "Gisteren was het koud.", "Waarom nu?"),
    "pt": Contrast("“”", "Ela está aqui.", "Ela estava aqui.", "Ela tem chegado cedo.",
                   "Disse que estava frio.", "Pensou que estava frio.",
                   "Lembrou-se de que estava frio.", "Ontem estava frio.", "Porquê agora?"),
}


def cases(c: Contrast) -> dict[str, str]:
    left, right = c.pair
    now, then = (" ".join([sentence] * 3) for sentence in (c.present, c.past))
    below_cut = " ".join([c.present] * 9 + [c.past] * 2)
    return {
        "below_cut": below_cut,
        "compound_at_cut": f"{below_cut} {c.compound}",
        "unmarked": f"{now} {then}",
        "paired": f"{now} {left}{then}{right}",
        "unclosed": f"{now} {left}{then}",
        "dash": f"— {then}",
        "tight_dash": f"—{then}",
        "adjacent": f"{now}\n\n{then}",
        "scene": f"{now}\n\n* * *\n\n{then}",
        "chapter": f"{now}\n\n## B\n\n{then}",
        "continued": f"{left}{now}\n\n{then}{right}",
        "interrupted": f"{left}{now}\n\n* * *\n\n{then}{right}",
        "speech": c.speech,
        "thought": c.thought,
        "quoted_thought": f"{left}{c.thought}{right}",
        "recollection": c.recollection,
        "earlier": c.earlier,
        "question": c.question,
    }


def mixture_bounds(p: int, a: int, u: int, v: int) -> tuple[bool, bool]:
    """All and some completions meet the default mix test. See proofs/Context.lean."""
    if min(p, a, u, v) < 0:
        raise ValueError("Counts must be nonnegative")
    all_mixed = min(p, a) >= 2 and a + v <= 3 * p and p + u <= 3 * a
    some_mixed = min(p + u, a + v) >= 2 and a <= 3 * (p + u) and p <= 3 * (a + v)
    return all_mixed, some_mixed


def partition(source: ReaderEvidenceSource) -> dict[str, list[int]]:
    """Use one coordinate space and the reader's actual recognized ranges."""
    result = {key: [0, 0] for key in ("outside", "inside", "uncertain")}
    names = {"outside_quotation": "outside", "in_quotation": "inside"}
    for bucket, spans in enumerate(source.tense_spans):
        for start, end in spans:
            location = quotation_context(start, end, source.quotation.quote_ranges, source.quotation.unclear)
            result[names.get(location, "uncertain")][bucket] += 1
    return result


def measure(source: str, language: str) -> Iterator[dict]:
    """Measure default lexical profiles only. Never load project settings."""
    if language not in CONTROLS:
        raise ValueError("Choose a supported language explicitly")
    config, _ = resolve_document_config(source, language)
    thresholds = FingerprintThresholds()
    profile = ProfileThresholds()
    if (profile.mix_min_hits, profile.mix_min_ratio, thresholds.flag_min_severity) != (2, 0.25, 2):
        raise ValueError("The audit requires the default 2-cue, 25% mixture and level 2 review cut")
    sources, metadata = {}, {}
    paragraphs, _ = profile_document(
        source, config, thresholds, evidence={}, include_reader_details=True,
        _reader_sources=sources, _reader_metadata=metadata,
    )
    for index, paragraph in enumerate(paragraphs):
        groups = partition(sources[index])
        counts = [paragraph.present_hits, paragraph.past_hits]
        if [sum(pair) for pair in zip(*groups.values(), strict=True)] != counts:
            raise ValueError("Reader and profile tense counts disagree")
        if mixture_bounds(*counts, 0, 0) != (paragraph.mixed, paragraph.mixed):
            raise ValueError("Profile mixture criterion differs from the verified rule")
        always, possible = mixture_bounds(*groups["outside"], *groups["uncertain"])
        yield {
            "counts": counts, **groups,
            "outside_mix": "all" if always else "undetermined" if possible else "none",
            "quoted_pct": paragraph.dialogue_pct,
            "unclear_boundary": bool(sources[index].quotation.unclear),
            "indirect_patterns": metadata[index]["counts"].get("indirect_speech", 0),
            "raw_mix": paragraph.mixed, "switch": paragraph.switch,
            "priority": paragraph.severity, "reason": paragraph.tense_priority, "flagged": paragraph.is_flagged,
        }


def controls(language: str) -> dict:
    # Keep both paragraphs when testing continuity, including the first one.
    return {name: list(measure("## A\n\n" + text, language))
            for name, text in cases(CONTROLS[language]).items()}


def sample(path: Path, language: str) -> dict:
    data = path.read_bytes()
    labels = ("all", "none", "undetermined")
    all_rows, mixed_rows, flagged_mixtures = (Counter(dict.fromkeys(labels, 0)) for _ in range(3))
    uncertain = 0
    for row in measure(data.decode("utf-8-sig"), language):
        all_rows[row["outside_mix"]] += 1
        if row["raw_mix"]:
            mixed_rows[row["outside_mix"]] += 1
            if row["flagged"]:
                flagged_mixtures[row["outside_mix"]] += 1
        uncertain += int(any(row["uncertain"]))
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "paragraphs": sum(all_rows.values()), "with_uncertain_cues": uncertain,
        "by_outside_mix": dict(all_rows), "raw_mixtures_by_outside_mix": dict(mixed_rows),
        "flagged_raw_mixtures_by_outside_mix": dict(flagged_mixtures),
    }


def main() -> None:
    root = Path(__file__).resolve().parents[1] / "samples"
    result = {
        "schema_version": "narrative-context-audit/1",
        "scope": "Lexical counts [present, past]. Bounds concern quotation membership only.",
        "controls": {language: controls(language) for language in CONTROLS},
        "samples": {key: sample(root / name, key) for key, name in
                    (("de", "effi-briest.md"), ("en", "pride-and-prejudice.md"))},
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
