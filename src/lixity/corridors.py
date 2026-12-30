"""lixity.corridors – scientifically grounded, non-prescriptive genre reference corridors.

Provides literature-grounded descriptive orientation bands (ASL, dialogue share,
staccato share, average scene length) for broad fiction categories, together
with structured scientific provenance metadata and a reproducible empirical
quantile builder (``derive_empirical_corridor``) for user-supplied reference
corpora.

Scientific principles:
1. Reference bounds are never ungrounded quality norms or pass/fail grades.
2. Each metric band carries an explicit epistemic ``basis`` distinguishing
   peer-reviewed corpus-linguistics synthesis (``literature_synthesis``),
   analytical lower-tail derivation from right-skewed sentence-length
   distributions (``distributional_corollary``), and weaker typographical
   scene-divider orientation bands (``structural_heuristic``).
3. Language, historical period, and within-genre variance caveats are exposed
   directly in the data contract so callers cannot mistake heuristic ranges for
   calibrated population norms.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .sentences import SHORT_SENTENCE_MAX

if TYPE_CHECKING:
    from .pacing import PacingReport

CORRIDOR_SCOPE = (
    "Literature-grounded heuristic genre orientation corridor for editorial "
    "orientation only; not a calibrated population norm, quality score, grade, "
    "or prescription."
)

CORRIDOR_METRIC_KEYS: tuple[str, ...] = (
    "asl",
    "dialogue_pct",
    "staccato_pct",
    "avg_scene_words",
)


@dataclass(frozen=True)
class CorridorCitation:
    """Peer-reviewed scholarly reference grounding a corridor principle or metric."""

    key: str
    authors: str
    year: int
    title: str
    venue: str
    identifier: str
    relevance: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "authors": self.authors,
            "year": self.year,
            "title": self.title,
            "venue": self.venue,
            "identifier": self.identifier,
            "relevance": self.relevance,
        }


CORRIDOR_CITATIONS: dict[str, CorridorCitation] = {
    "biber1988": CorridorCitation(
        key="biber1988",
        authors="Biber, D.",
        year=1988,
        title="Variation across Speech and Writing",
        venue="Cambridge University Press",
        identifier="ISBN 978-0-521-42556-8",
        relevance=(
            "Multi-Dimensional Analysis of fiction subgenres (general, mystery/adventure, "
            "science, romance) on LOB/London-Lund corpora; Dimension 1 (Involved vs. "
            "Informational Production) differentiates interactional dialogue-rich prose "
            "from expository/world-building prose."
        ),
    ),
    "biber_conrad2009": CorridorCitation(
        key="biber_conrad2009",
        authors="Biber, D., & Conrad, S.",
        year=2009,
        title="Register, Genre, and Style",
        venue="Cambridge University Press",
        identifier="ISBN 978-0-521-67789-9",
        relevance=(
            "Distinguishes situational register features from genre conventions and "
            "individual style, motivating non-prescriptive descriptive bands rather "
            "than normative rules."
        ),
    ),
    "sigurd2004": CorridorCitation(
        key="sigurd2004",
        authors="Sigurd, B., Eeg-Olofsson, M., & van de Weijer, J.",
        year=2004,
        title="Word length, sentence length and frequency: Zipf's law revisited",
        venue="Studia Linguistica, 58(1), 37-52",
        identifier="doi:10.1111/j.0039-3193.2004.00109.x",
        relevance=(
            "Models empirical sentence-length distributions in English, Swedish, and "
            "German with gamma-family distributions, grounding the analytical lower-tail "
            "relationship between mean ASL and short-sentence (staccato) share."
        ),
    ),
    "kelih2006": CorridorCitation(
        key="kelih2006",
        authors="Kelih, E., Grzybek, P., Antić, G., & Stadlober, E.",
        year=2006,
        title="Quantitative Text Typology: The Impact of Sentence Length",
        venue="From Data and Information Analysis to Knowledge Engineering, Springer, 382-389",
        identifier="doi:10.1007/3-540-31314-1_47",
        relevance=(
            "Demonstrates that sentence-length distribution parameters vary systematically "
            "across text types and literary registers while remaining sensitive to language "
            "and corpus composition."
        ),
    ),
    "jockers2013": CorridorCitation(
        key="jockers2013",
        authors="Jockers, M. L.",
        year=2013,
        title="Macroanalysis: Digital Methods and Literary History",
        venue="University of Illinois Press",
        identifier="ISBN 978-0-252-07907-8",
        relevance=(
            "Large-scale quantitative differentiation of novelistic genres and stylistic "
            "signals, showing substantial overlap alongside broad distributional tendencies."
        ),
    ),
    "brunner2013": CorridorCitation(
        key="brunner2013",
        authors="Brunner, A.",
        year=2013,
        title=(
            "Automatic recognition of speech, thought, and writing representation "
            "in German narrative texts"
        ),
        venue="Literary and Linguistic Computing, 28(4), 563-575",
        identifier="doi:10.1093/llc/fqt024",
        relevance=(
            "Establishes that typographically marked direct speech captures only one mode "
            "of speech representation; indirect speech and free indirect discourse are "
            "unmeasured by quotation-mark counters."
        ),
    ),
    "hettinger2016": CorridorCitation(
        key="hettinger2016",
        authors="Hettinger, L., Reger, I., Jannidis, F., & Hotho, A.",
        year=2016,
        title="Classification of Literary Subgenres",
        venue="Digital Humanities im deutschsprachigen Raum (DHd 2016)",
        identifier="urn:nbn:de:bvb:20-opus-141326",
        relevance=(
            "Empirical subgenre classification of German novels demonstrating high "
            "within-genre stylistic heterogeneity and the need for cautious interpretation "
            "of surface-feature boundaries."
        ),
    ),
    "piper2018": CorridorCitation(
        key="piper2018",
        authors="Piper, A.",
        year=2018,
        title="Enumerations: Data and Literary Study",
        venue="University of Chicago Press",
        identifier="ISBN 978-0-226-56875-1",
        relevance=(
            "Empirical corpus profiles of punctuation, sentence length, and dialogue "
            "proportions distinguishing commercial fiction registers from literary fiction "
            "and documenting wide dispersion within literary prose."
        ),
    ),
    "underwood2019": CorridorCitation(
        key="underwood2019",
        authors="Underwood, T.",
        year=2019,
        title="Distant Horizons: Digital Evidence and Literary Change",
        venue="University of Chicago Press",
        identifier="ISBN 978-0-226-61283-6",
        relevance=(
            "Documents long-term diachronic shifts in sentence length, narrative pacing, "
            "and genre conventions across 18th-21st-century English fiction, motivating "
            "explicit period-scope caveats."
        ),
    ),
    "zehe2021": CorridorCitation(
        key="zehe2021",
        authors=(
            "Zehe, A., Konle, L., Dümpelmann, L. K., Gius, E., Hotho, A., Jannidis, F., "
            "Kaufmann, L., Krug, M., Puppe, F., Reiter, N., Schreiber, A., & Wiedmer, N."
        ),
        year=2021,
        title="Detecting Scenes in Fiction: A new Segmentation Task",
        venue="Proceedings of EACL 2021, 3167-3177",
        identifier="doi:10.18653/v1/2021.eacl-main.276",
        relevance=(
            "Formalizes narratological scenes (unified time, place, action, character "
            "constellation) in German fiction and shows that semantic scenes do not map "
            "1:1 to explicit typographical scene dividers or chapter boundaries."
        ),
    ),
}


def list_corridor_citations() -> list[dict[str, Any]]:
    """Return all peer-reviewed citations referenced by genre corridors."""
    return [citation.to_dict() for citation in CORRIDOR_CITATIONS.values()]


def gamma_staccato_tail_pct(
    mean_asl: float,
    cv: float = 0.75,
    short_max: int = SHORT_SENTENCE_MAX,
) -> float:
    """Analytical lower-tail share ``P(L <= short_max)`` (%) under a Gamma ASL model.

    Approximates the discrete short-sentence share (``<= short_max`` words) by
    integrating a Gamma(k, theta) density with shape ``k = 1 / cv**2`` and scale
    ``theta = mean_asl / k`` over ``(0, short_max + 0.5]`` (continuity correction;
    Sigurd et al. 2004). Uses deterministic midpoint quadrature with stdlib math.
    """
    if mean_asl <= 0.0 or not math.isfinite(mean_asl):
        raise ValueError("mean_asl must be a positive finite number")
    if cv <= 0.0 or not math.isfinite(cv):
        raise ValueError("cv must be a positive finite number")
    if short_max < 1:
        raise ValueError("short_max must be >= 1")

    k = 1.0 / (cv * cv)
    theta = mean_asl / k
    upper = float(short_max) + 0.5
    steps = 1000
    h = upper / steps
    log_norm = k * math.log(theta) + math.lgamma(k)
    area = 0.0
    for i in range(steps):
        x = (i + 0.5) * h
        area += math.exp((k - 1.0) * math.log(x) - (x / theta) - log_norm) * h
    return round(max(0.0, min(100.0, area * 100.0)), 2)


@dataclass(frozen=True)
class MetricProvenance:
    """Scientific basis and derivation metadata for a single metric band."""

    metric: str
    basis: str
    derivation: str
    citations: tuple[str, ...]
    caveats: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric": self.metric,
            "basis": self.basis,
            "derivation": self.derivation,
            "citations": list(self.citations),
            "caveats": list(self.caveats),
        }


@dataclass(frozen=True)
class CorridorProvenance:
    """Structured scientific provenance metadata for a reference corridor."""

    basis: str
    corpus_scope: str
    language_scope: tuple[str, ...]
    period_scope: str
    methodology: str
    citations: tuple[str, ...]
    caveats: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "basis": self.basis,
            "corpus_scope": self.corpus_scope,
            "language_scope": list(self.language_scope),
            "period_scope": self.period_scope,
            "methodology": self.methodology,
            "citations": [
                CORRIDOR_CITATIONS[key].to_dict()
                for key in self.citations
                if key in CORRIDOR_CITATIONS
            ],
            "caveats": list(self.caveats),
        }


@dataclass(frozen=True)
class GenreCorridor:
    """Descriptive metric orientation ranges and provenance for one fiction category."""

    key: str
    label: str
    asl: tuple[float, float]
    dialogue_pct: tuple[float, float]
    staccato_pct: tuple[float, float]
    avg_scene_words: tuple[float, float]
    provenance: CorridorProvenance
    metric_provenance: Mapping[str, MetricProvenance]

    def bounds_dict(self) -> dict[str, list[float]]:
        return {
            "asl": [self.asl[0], self.asl[1]],
            "dialogue_pct": [self.dialogue_pct[0], self.dialogue_pct[1]],
            "staccato_pct": [self.staccato_pct[0], self.staccato_pct[1]],
            "avg_scene_words": [self.avg_scene_words[0], self.avg_scene_words[1]],
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "non_prescriptive": True,
            "bounds": self.bounds_dict(),
            "provenance": self.provenance.to_dict(),
            "metric_provenance": {
                metric_key: mp.to_dict()
                for metric_key, mp in self.metric_provenance.items()
            },
        }


_SHARED_CAVEATS: tuple[str, ...] = (
    "Within-genre stylistic variance routinely exceeds between-genre differences "
    "(Hettinger et al. 2016; Piper 2018); sitting outside a band is descriptive, not an error.",
    "Primary empirical grounding reflects 20th-21st-century English fiction with German "
    "typological cross-checks; 19th-century prose averages longer sentences (Underwood 2019), "
    "and German subordination/compounding shifts raw word-per-sentence counts.",
    "Quotation-mark dialogue_pct measures typographically marked direct speech only and "
    "omits indirect speech and free indirect discourse (Brunner 2013).",
    "avg_scene_words tracks explicit typographical dividers (falling back to chapters when "
    "none exist), which do not map 1:1 to narratological scenes (Zehe et al. 2021).",
)


def _build_metric_provenance(
    *,
    asl_note: str,
    dialogue_note: str,
    staccato_note: str,
    scene_note: str,
) -> dict[str, MetricProvenance]:
    return {
        "asl": MetricProvenance(
            metric="asl",
            basis="literature_synthesis",
            derivation=asl_note,
            citations=("biber1988", "kelih2006", "piper2018", "underwood2019"),
            caveats=(
                "Sentence length declines diachronically from 19th- to 21st-century prose "
                "(Underwood 2019) and varies by language morphology and punctuation norms.",
            ),
        ),
        "dialogue_pct": MetricProvenance(
            metric="dialogue_pct",
            basis="literature_synthesis",
            derivation=dialogue_note,
            citations=("biber1988", "brunner2013", "piper2018"),
            caveats=(
                "Counts only typographically delimited direct speech; indirect speech and "
                "free indirect discourse are excluded (Brunner 2013).",
            ),
        ),
        "staccato_pct": MetricProvenance(
            metric="staccato_pct",
            basis="distributional_corollary",
            derivation=staccato_note,
            citations=("sigurd2004", "kelih2006"),
            caveats=(
                "Strongly coupled to both mean ASL and dialogue_pct: high direct-speech "
                "shares inject short conversational turns and raise staccato_pct.",
            ),
        ),
        "avg_scene_words": MetricProvenance(
            metric="avg_scene_words",
            basis="structural_heuristic",
            derivation=scene_note,
            citations=("zehe2021",),
            caveats=(
                "Editorial-structural orientation band for explicit scene dividers; when a "
                "manuscript has no explicit dividers, Lixity measures whole chapters instead "
                "of narratological scenes (Zehe et al. 2021).",
            ),
        ),
    }


GENRE_CORRIDORS: dict[str, GenreCorridor] = {
    "crime_thriller": GenreCorridor(
        key="crime_thriller",
        label="Crime / Thriller",
        asl=(10.0, 16.0),
        dialogue_pct=(25.0, 50.0),
        staccato_pct=(15.0, 35.0),
        avg_scene_words=(800.0, 2200.0),
        provenance=CorridorProvenance(
            basis="literature_grounded_heuristic",
            corpus_scope=(
                "Synthesized from corpus-linguistics register profiles of mystery/adventure "
                "and contemporary suspense fiction; not fitted to a single proprietary corpus."
            ),
            language_scope=("en", "de"),
            period_scope="modern_20c_21c_fiction",
            methodology=(
                "ASL and dialogue_pct synthesized from Biber (1988) mystery/adventure "
                "register profiles and contemporary commercial-fiction studies (Piper 2018; "
                "Underwood 2019); staccato_pct derived as the Gamma lower-tail P(L <= 6) "
                "for ASL 10-16 at typical fiction CV 0.65-0.75 (Sigurd et al. 2004); "
                "avg_scene_words reflects an editorial-structural orientation range for "
                "short-cut suspense scenes (caveated per Zehe et al. 2021)."
            ),
            citations=(
                "biber1988",
                "biber_conrad2009",
                "sigurd2004",
                "kelih2006",
                "brunner2013",
                "hettinger2016",
                "piper2018",
                "underwood2019",
                "zehe2021",
            ),
            caveats=_SHARED_CAVEATS,
        ),
        metric_provenance=_build_metric_provenance(
            asl_note=(
                "Paratactic action syntax and rapid dialogue turns place modern mystery/"
                "thriller prose in the lower fiction ASL range (~10-16 words/sentence; "
                "Biber 1988; Piper 2018; Underwood 2019)."
            ),
            dialogue_note=(
                "Investigative/interactional scenes sustain moderate-to-high direct speech "
                "(~25-50% of words) balanced against action and procedural narration "
                "(Biber 1988 Dim. 1; Piper 2018)."
            ),
            staccato_note=(
                "Analytical Gamma tail P(L <= 6) spans ~16.5% (ASL=16, CV=0.65) to ~34.7% "
                "(ASL=10, CV=0.65), yielding the 15-35% orientation band (Sigurd et al. 2004)."
            ),
            scene_note=(
                "Editorial orientation band (~800-2,200 words) for explicit scene cuts in "
                "fast-paced suspense; weaker empirical calibration than ASL/dialogue "
                "(Zehe et al. 2021)."
            ),
        ),
    ),
    "literary": GenreCorridor(
        key="literary",
        label="Literary Fiction",
        asl=(14.0, 24.0),
        dialogue_pct=(15.0, 40.0),
        staccato_pct=(8.0, 25.0),
        avg_scene_words=(1200.0, 3500.0),
        provenance=CorridorProvenance(
            basis="literature_grounded_heuristic",
            corpus_scope=(
                "Synthesized from general/literary fiction register and computational "
                "literary studies; cross-checked against public-domain fixtures "
                "(Austen 1813 Pride and Prejudice: ASL 20.44, dialogue 42.25%, staccato 14.33%; "
                "Fontane 1895 Effi Briest: ASL 15.55, dialogue 55.15%, staccato 30.88%) to "
                "illustrate legitimate dialogue-heavy literary departures."
            ),
            language_scope=("en", "de"),
            period_scope="modern_20c_21c_fiction",
            methodology=(
                "ASL and dialogue_pct synthesized from general/literary fiction studies "
                "(Biber 1988; Jockers 2013; Piper 2018; Underwood 2019); staccato_pct "
                "derived as the Gamma lower-tail P(L <= 6) for ASL 14-24 at CV 0.65-0.75 "
                "(Sigurd et al. 2004); avg_scene_words reflects an editorial-structural "
                "orientation range for extended narrative units (caveated per Zehe et al. 2021)."
            ),
            citations=(
                "biber1988",
                "biber_conrad2009",
                "sigurd2004",
                "kelih2006",
                "jockers2013",
                "brunner2013",
                "hettinger2016",
                "piper2018",
                "underwood2019",
                "zehe2021",
            ),
            caveats=(
                *_SHARED_CAVEATS,
                "Literary fiction exhibits the widest stylistic dispersion of any broad "
                "category (Piper 2018): conversation-driven novels of manners (e.g., Austen, "
                "Fontane) routinely exceed 40% direct speech while interior-monologue works "
                "fall below 15%.",
            ),
        ),
        metric_provenance=_build_metric_provenance(
            asl_note=(
                "Greater syntactic subordination and rhythmic range place literary prose "
                "higher (~14-24 words/sentence), overlapping 19th-century realist norms "
                "(Jockers 2013; Piper 2018; Underwood 2019)."
            ),
            dialogue_note=(
                "Broader narrator mediation and interiority yield a lower central direct-"
                "speech range (~15-40%), though dialogue-driven literary subgenres sit well "
                "above this band (Brunner 2013; Piper 2018)."
            ),
            staccato_note=(
                "Analytical Gamma tail P(L <= 6) spans ~7.8% (ASL=24, CV=0.65) to ~26.0% "
                "(ASL=14, CV=0.75), yielding the 8-25% orientation band (Sigurd et al. 2004)."
            ),
            scene_note=(
                "Editorial orientation band (~1,200-3,500 words) for longer meditative or "
                "chapter-scale narrative units; weaker empirical calibration than ASL/dialogue "
                "(Zehe et al. 2021)."
            ),
        ),
    ),
    "romance": GenreCorridor(
        key="romance",
        label="Romance",
        asl=(11.0, 18.0),
        dialogue_pct=(30.0, 55.0),
        staccato_pct=(12.0, 30.0),
        avg_scene_words=(1000.0, 2800.0),
        provenance=CorridorProvenance(
            basis="literature_grounded_heuristic",
            corpus_scope=(
                "Synthesized from corpus-linguistics register profiles of romance fiction "
                "(Biber 1988) and contemporary commercial-fiction dialogue studies; not "
                "fitted to a single proprietary corpus."
            ),
            language_scope=("en", "de"),
            period_scope="modern_20c_21c_fiction",
            methodology=(
                "ASL and dialogue_pct synthesized from Biber (1988) romance register "
                "profiles (elevated Dimension 1 interactional/involved features) and "
                "contemporary fiction studies (Piper 2018; Underwood 2019); staccato_pct "
                "derived as the Gamma lower-tail P(L <= 6) for ASL 11-18 at CV 0.65-0.75 "
                "(Sigurd et al. 2004); avg_scene_words reflects an editorial-structural "
                "orientation range for relational scenes (caveated per Zehe et al. 2021)."
            ),
            citations=(
                "biber1988",
                "biber_conrad2009",
                "sigurd2004",
                "kelih2006",
                "brunner2013",
                "hettinger2016",
                "piper2018",
                "underwood2019",
                "zehe2021",
            ),
            caveats=(
                *_SHARED_CAVEATS,
                "Historical and fantasy-romance subgenres often show longer expository "
                "sentences and lower dialogue share than contemporary dialogue-led romance.",
            ),
        ),
        metric_provenance=_build_metric_provenance(
            asl_note=(
                "Accessible conversational cadence with moderate emotional interiority places "
                "contemporary romance around ~11-18 words/sentence (Biber 1988; Piper 2018)."
            ),
            dialogue_note=(
                "Interpersonal focus yields the highest Dimension 1 interactional/dialogue "
                "profile among broad fiction categories (~30-55% direct speech; Biber 1988; "
                "Piper 2018)."
            ),
            staccato_note=(
                "Analytical Gamma tail P(L <= 6) spans ~13.4% (ASL=18, CV=0.65) to ~31.6% "
                "(ASL=12, CV=0.75), yielding the 12-30% orientation band (Sigurd et al. 2004)."
            ),
            scene_note=(
                "Editorial orientation band (~1,000-2,800 words) for explicit relational "
                "scenes; weaker empirical calibration than ASL/dialogue (Zehe et al. 2021)."
            ),
        ),
    ),
    "speculative": GenreCorridor(
        key="speculative",
        label="Speculative / Sci-Fi / Fantasy",
        asl=(13.0, 20.0),
        dialogue_pct=(20.0, 45.0),
        staccato_pct=(10.0, 28.0),
        avg_scene_words=(1200.0, 3200.0),
        provenance=CorridorProvenance(
            basis="literature_grounded_heuristic",
            corpus_scope=(
                "Synthesized from Biber (1988) science-fiction register profiles and "
                "computational genre studies of speculative fiction; not fitted to a single "
                "proprietary corpus."
            ),
            language_scope=("en", "de"),
            period_scope="modern_20c_21c_fiction",
            methodology=(
                "ASL and dialogue_pct synthesized from Biber (1988) science-fiction "
                "profiles (higher informational/expository load relative to romance or "
                "mystery) and diachronic genre analyses (Underwood 2019; Piper 2018); "
                "staccato_pct derived as the Gamma lower-tail P(L <= 6) for ASL 13-20 at "
                "CV 0.65-0.75 (Sigurd et al. 2004); avg_scene_words reflects an editorial-"
                "structural orientation range for world-building scenes (caveated per "
                "Zehe et al. 2021)."
            ),
            citations=(
                "biber1988",
                "biber_conrad2009",
                "sigurd2004",
                "kelih2006",
                "brunner2013",
                "hettinger2016",
                "piper2018",
                "underwood2019",
                "zehe2021",
            ),
            caveats=(
                *_SHARED_CAVEATS,
                "Speculative fiction spans minimalist action sci-fi and dense epic fantasy; "
                "subgenre variation is large.",
            ),
        ),
        metric_provenance=_build_metric_provenance(
            asl_note=(
                "World-building exposition and technical/setting description shift syntax "
                "moderately longer (~13-20 words/sentence; Biber 1988; Underwood 2019)."
            ),
            dialogue_note=(
                "Higher expository and descriptive load places direct speech somewhat below "
                "romance (~20-45%; Biber 1988 Dim. 1; Piper 2018)."
            ),
            staccato_note=(
                "Analytical Gamma tail P(L <= 6) spans ~11.0% (ASL=20, CV=0.65) to ~28.4% "
                "(ASL=13, CV=0.75), yielding the 10-28% orientation band (Sigurd et al. 2004)."
            ),
            scene_note=(
                "Editorial orientation band (~1,200-3,200 words) for explicit world-building "
                "or multi-beat scenes; weaker empirical calibration than ASL/dialogue "
                "(Zehe et al. 2021)."
            ),
        ),
    ),
}

GENRE_CORRIDOR_KEYS: tuple[str, ...] = tuple(GENRE_CORRIDORS)


def resolve_genre_corridor(genre: str) -> GenreCorridor:
    """Resolve a genre key case-insensitively, raising ValueError if unknown."""
    if not isinstance(genre, str) or not genre.strip():
        raise ValueError(
            f"Genre corridor must be one of: {', '.join(GENRE_CORRIDOR_KEYS)}"
        )
    key = genre.strip().lower().replace("-", "_")
    if key not in GENRE_CORRIDORS:
        raise ValueError(
            f"Unknown genre corridor {genre!r}; choose from: {', '.join(GENRE_CORRIDOR_KEYS)}"
        )
    return GENRE_CORRIDORS[key]


def list_genre_corridors() -> list[dict[str, Any]]:
    """Return all available non-prescriptive genre corridors as JSON-safe dicts."""
    return [corridor.to_dict() for corridor in GENRE_CORRIDORS.values()]


def _position(value: float | None, low: float | None, high: float | None) -> str:
    if value is None or low is None or high is None:
        return "unavailable"
    if value < low:
        return "below"
    if value > high:
        return "above"
    return "within"


def _linear_quantile(sorted_vals: Sequence[float], q: float) -> float:
    """Linear-interpolated empirical quantile on a non-empty sorted sequence."""
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = q * (len(sorted_vals) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    frac = pos - lo
    return float(sorted_vals[lo]) * (1.0 - frac) + float(sorted_vals[hi]) * frac


def evaluate_genre_corridor(
    genre: str,
    observed: Mapping[str, float | None],
) -> dict[str, Any]:
    """Compare observed corpus/pacing metrics against a non-prescriptive corridor.

    Never computes a quality score or pass/fail grade; reports only whether each
    observed metric sits below, within, or above the reference band alongside
    structured scientific provenance.
    """
    corridor = resolve_genre_corridor(genre)
    metrics: dict[str, dict[str, Any]] = {}
    for field_name, (low, high) in corridor.bounds_dict().items():
        val = observed.get(field_name)
        num_val = float(val) if val is not None else None
        metrics[field_name] = {
            "observed": round(num_val, 2) if num_val is not None else None,
            "low": low,
            "high": high,
            "position": _position(num_val, low, high),
            "basis": corridor.metric_provenance[field_name].basis,
        }
    return {
        "genre": corridor.key,
        "label": corridor.label,
        "non_prescriptive": True,
        "scope": CORRIDOR_SCOPE,
        "provenance": corridor.provenance.to_dict(),
        "metrics": metrics,
    }


def derive_empirical_corridor(
    observations: Sequence[Mapping[str, float | None]],
    *,
    key: str = "custom_corpus",
    label: str = "Custom empirical corpus",
    corpus_scope: str = "User-supplied reference texts",
    language_scope: Sequence[str] = (),
    period_scope: str = "custom",
    lower_quantile: float = 0.25,
    upper_quantile: float = 0.75,
    min_samples: int = 3,
) -> dict[str, Any]:
    """Derive a reproducible, non-prescriptive corridor from empirical observations.

    Computes robust linear-interpolated empirical quantiles (default IQR: 25th-75th
    percentile) and medians per metric across ``observations`` (e.g. produced by
    ``pacing_corridor_observation``). Metrics with fewer than ``min_samples``
    finite observations report ``status: "insufficient_samples"`` with ``null``
    bounds rather than inventing fallback defaults.
    """
    if not (0.0 <= lower_quantile < upper_quantile <= 1.0):
        raise ValueError("Require 0.0 <= lower_quantile < upper_quantile <= 1.0")
    if min_samples < 2:
        raise ValueError("min_samples must be >= 2")

    bounds: dict[str, list[float] | None] = {}
    metric_stats: dict[str, dict[str, Any]] = {}
    for metric_key in CORRIDOR_METRIC_KEYS:
        raw_vals: list[float] = []
        for obs in observations:
            raw = obs.get(metric_key)
            if raw is not None:
                fval = float(raw)
                if math.isfinite(fval):
                    raw_vals.append(fval)
        vals = sorted(raw_vals)
        n = len(vals)
        if n < min_samples:
            bounds[metric_key] = None
            metric_stats[metric_key] = {
                "status": "insufficient_samples",
                "n": n,
                "min_samples": min_samples,
                "low": None,
                "median": None,
                "high": None,
            }
        else:
            low = round(_linear_quantile(vals, lower_quantile), 2)
            med = round(_linear_quantile(vals, 0.5), 2)
            high = round(_linear_quantile(vals, upper_quantile), 2)
            bounds[metric_key] = [low, high]
            metric_stats[metric_key] = {
                "status": "available",
                "n": n,
                "min_samples": min_samples,
                "low": low,
                "median": med,
                "high": high,
            }

    return {
        "key": key,
        "label": label,
        "non_prescriptive": True,
        "bounds": bounds,
        "metric_stats": metric_stats,
        "provenance": {
            "basis": "empirical_corpus_quantile",
            "corpus_scope": corpus_scope,
            "language_scope": list(language_scope),
            "period_scope": period_scope,
            "methodology": (
                f"Linear-interpolated empirical [{lower_quantile:.2f}, {upper_quantile:.2f}] "
                f"quantile corridor across {len(observations)} supplied observations "
                f"(minimum {min_samples} finite samples per metric)."
            ),
            "sample_count": len(observations),
            "quantiles": [lower_quantile, upper_quantile],
            "min_samples": min_samples,
            "caveats": [
                "Reflects only the supplied reference texts under the same tokenization "
                "and quotation-detection settings; not a population genre norm.",
                "Small sample counts yield wide sampling uncertainty on quantile bounds.",
            ],
        },
    }


def evaluate_custom_corridor(
    corridor_spec: Mapping[str, Any],
    observed: Mapping[str, float | None],
) -> dict[str, Any]:
    """Compare observed metrics against an empirically derived custom corridor."""
    raw_bounds = corridor_spec.get("bounds")
    if not isinstance(raw_bounds, Mapping):
        raise ValueError("corridor_spec must contain a 'bounds' mapping")

    metrics: dict[str, dict[str, Any]] = {}
    for field_name in CORRIDOR_METRIC_KEYS:
        val = observed.get(field_name)
        num_val = float(val) if val is not None else None
        pair = raw_bounds.get(field_name)
        low: float | None = None
        high: float | None = None
        if isinstance(pair, (list, tuple)) and len(pair) == 2 and pair[0] is not None and pair[1] is not None:
            low = float(pair[0])
            high = float(pair[1])
        metrics[field_name] = {
            "observed": round(num_val, 2) if num_val is not None else None,
            "low": low,
            "high": high,
            "position": _position(num_val, low, high),
            "basis": "empirical_corpus_quantile",
        }
    return {
        "genre": str(corridor_spec.get("key") or "custom_corpus"),
        "label": str(corridor_spec.get("label") or "Custom empirical corpus"),
        "non_prescriptive": True,
        "scope": (
            "Empirically derived corpus orientation corridor for editorial orientation "
            "only; not a quality score, grade, or prescription."
        ),
        "provenance": corridor_spec.get("provenance"),
        "metrics": metrics,
    }


def pacing_corridor_observation(report: PacingReport) -> dict[str, float | None]:
    """Pool chapter prose by sentence for rhythm, by word for dialogue and by scene for length."""
    chapters = report.chapter_list
    total_words = sum(ch.words for ch in chapters)
    if not total_words:
        return {"asl": None, "dialogue_pct": None, "staccato_pct": None, "avg_scene_words": None}
    return {
        "asl": report.reference_asl,
        "dialogue_pct": sum(ch.dialogue_pct * ch.words for ch in chapters) / total_words,
        "staccato_pct": report.reference_short_pct,
        "avg_scene_words": report.avg_scene_words if report.scenes else None,
    }
