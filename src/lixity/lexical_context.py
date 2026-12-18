"""Language-specific constraints for default surface tense candidates.

A fully licensed adjacent perfect contributes one cue. For ambiguous be +
participle forms, prefer evidence from the finite auxiliary alone. The motion
and change-of-state lists extend verb_grammar's lemma policy.
"""

import re

ENGLISH_PARTICIPLES = frozenset({
    "been", "done", "gone", "seen", "written", "spoken", "taken", "given", "known", "eaten",
    "driven", "ridden", "risen", "chosen", "broken", "stolen", "frozen", "woken", "fallen",
    "forgotten", "hidden", "bitten", "beaten", "blown", "drawn", "flown", "grown", "shown",
    "thrown", "worn", "torn", "sworn", "born", "borne", "begun", "drunk", "rung", "sung", "sunk",
    "sprung", "stunk", "swum", "run", "come", "become", "laid", "lain", "shaken", "mistaken",
    "undertaken", "forgiven", "forbidden", "proven", "gotten", "built", "sold", "bought", "told",
    "paid", "held", "won", "lost", "slept", "kept", "left", "sent", "heard", "found", "taught",
    "caught", "thought", "felt", "fought", "led", "met", "got", "hung", "meant", "brought",
    "sought", "stood", "understood",
})
# An isolated string such as "I read" gives no evidence for choosing either bucket.
ENGLISH_UNCHANGED = frozenset({
    "read", "put", "hit", "cut", "set", "split", "shut", "let", "hurt", "spread", "cost", "burst",
    "cast",
})
ENGLISH_NOT_PAST = frozenset({
    "hundred", "indeed", "speed", "seed", "need", "breed", "feed", "wicked", "crooked", "sacred",
    "naked", "rugged", "beloved", "gifted", "talented",
})

DUTCH_BE_PERFECT = frozenset({
    "gekomen", "gegaan", "gestorven", "ontstaan", "geweest", "geworden", "vertrokken",
    "begonnen", "thuisgekomen", "gebeurd", "gebleven", "verdwenen",
})
DUTCH_NON_PARTICIPLES = frozenset({
    "gezond", "geduld", "gezicht", "gerecht", "geweld", "gebied", "gebed", "geluid",
})
_PERFECT_EXCLUSIONS = {
    "nl": DUTCH_NON_PARTICIPLES,
    "it": frozenset({"marito", "appetito", "diritto"}),
}
_HAVE = {
    "fr": frozenset({"ai", "as", "a", "avons", "avez", "ont", "avais", "avait", "avions", "aviez", "avaient"}),
    "it": frozenset({
        "ho", "hai", "ha", "abbiamo", "avete", "hanno", "avevo", "avevi", "aveva", "avevamo", "avevate",
        "avevano",
    }),
    "nl": frozenset({"heb", "hebt", "heeft", "hebben", "had", "hadden"}),
    "es": frozenset({
        "he", "has", "ha", "hemos", "habéis", "han", "había", "habías", "habíamos", "habíais", "habían",
    }),
}
_BE = {
    "fr": frozenset({
        "suis", "es", "est", "sommes", "êtes", "sont", "étais", "était", "étions", "étiez", "étaient",
    }),
    "it": frozenset({
        "sono", "sei", "è", "siamo", "siete", "era", "ero", "eri", "erano", "eravamo", "eravate",
    }),
    "nl": frozenset({"ben", "bent", "is", "zijn", "was", "waren"}),
}
_HAVE_PART = {
    "fr": re.compile(
        r"(?:[^\W\d_]{2,}é(?:e?s?)|(?:fini|choisi|réussi|grandi|rempli|suivi|servi|senti)e?s?|"
        r"(?:appris|compris|pris|mis|fait|dit|écrit|lu|vu|bu|su|eu|été|pu|dû|voulu|connu|"
        r"attendu|entendu|répondu|perdu|vendu|couru|cru|reçu|ouvert|offert|rendu|tenu)(?:e?s?))"
    ),
    "it": re.compile(
        r"(?:[^\W\d_]{2,}(?:at|ut|it)|fatt|dett|scritt|lett|vist|pres|mess|apert|chius|"
        r"scelt|rispost|pers|dat|avut|bevut|saput)[oaie]"
    ),
    "nl": re.compile(
        r"(?:ge[a-z]{3,}[td]|gesproken|geschreven|gelachen|gezien|gelezen|gegeten|gedronken|gevonden|"
        r"gekregen|gedaan|genomen|gegeven|geholpen|gedragen|gehouden|begrepen|vergeten|verloren)"
    ),
    "es": re.compile(
        r"(?:[a-záéíóúüñ]{2,}(?:ado|ido|ído)|hecho|dicho|escrito|visto|puesto|vuelto|roto|"
        r"abierto|muerto|resuelto|leído|oído|ido|sido|dado)"
    ),
}
_BE_PART = {
    "fr": re.compile(
        r"(?:allé|arrivé|venu|devenu|revenu|parti|sorti|entré|rentré|retourné|passé|monté|descendu|né|mort|resté|tombé)e?s?"
    ),
    "it": re.compile(
        r"(?:andat|arrivat|venut|divenut|partit|uscit|entrat|tornat|stat|nat|mort|restat|rimast)[oaie]"
    ),
    "nl": re.compile("|".join(sorted(DUTCH_BE_PERFECT))),
}
# These apply only to the lexical matcher. A parser can use other evidence
# for verb valency, passive voice and the regional choice of auxiliary.
GERMAN_EXTRA_PARTICIPLES = {
    "sein": frozenset({
        "gestanden", "gesessen", "gelegen", "gekippt", "gezogen", "weggegangen", "ausgegangen",
        "aufgestanden", "entstanden", "erschienen", "gestorben", "passiert", "verschwunden", "losgefahren",
        "eingestiegen", "ausgestiegen", "umgezogen", "abgereist", "gereist",
    }),
    "haben": frozenset({
        "geflogen", "gelaufen", "gesprungen", "vorbereitet", "wiedergutgemacht", "versucht", "verkauft",
        "bekommen", "erhalten", "erreicht", "entwickelt", "erlebt", "besucht",
    }),
}
_ARTICLES_DE = frozenset({
    "der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "einem", "einer", "eines", "mein",
    "meine", "sein", "seine", "ihre", "dieser", "diese", "dieses",
})
_NOMINAL = {
    "pt": frozenset({
        "o", "a", "os", "as", "um", "uma", "uns", "umas", "na", "nas", "no", "nos", "da", "das", "do", "dos",
        "pela", "pelas", "pelo", "pelos", "de",
    }),
    "es": frozenset({"el", "la", "los", "las", "un", "una", "unos", "unas", "del", "al", "de", "su", "sus"}),
    "fr": frozenset({
        "le", "la", "les", "des", "un", "une", "du", "au", "aux", "ces", "ses", "mes", "nos", "vos", "deux",
        "plusieurs",
    }),
}


_PASSIVE = {"fr": {"été"}, "it": {"stato", "stata", "stati", "state"}, "es": {"sido"}, "nl": {"geweest"}}


def passive_part(language: str, auxiliary: str, following: str) -> bool:
    """A complement of be may be a passive or a state, without a new finite cue."""
    if auxiliary not in _BE.get(language, ()) and auxiliary not in _PASSIVE.get(language, ()):
        return False
    return _HAVE_PART[language].fullmatch(following) is not None


def perfect_pair(language: str, auxiliary: str, following: str, previous: str) -> bool:
    """Check a punctuation-free pair. The caller owns original text boundaries."""
    if following in _PERFECT_EXCLUSIONS.get(language, ()):
        return False
    if (
        language == "it"
        and auxiliary in _HAVE["it"]
        and following.endswith(("iti", "ite", "ita"))
        and previous not in {"lo", "la", "li", "le", "mi", "ti", "ci", "vi", "ne"}
    ):
        return False
    if auxiliary in _HAVE.get(language, ()):
        return _HAVE_PART[language].fullmatch(following) is not None
    if auxiliary in _BE.get(language, ()):
        return _BE_PART[language].fullmatch(following) is not None
    return False


def skip_surface(language: str, raw: str, word: str, previous: str, *, productive: bool) -> bool:
    """Discount a local nonfinite, nominal or connective use of a candidate."""
    if language == "de":
        return (previous == "zu" and word.endswith(("en", "eln", "ern", "tun"))) or (
            raw.istitle() and previous in _ARTICLES_DE
        )
    if language == "it":
        # -iva/-ivo also occur in common adjective and noun families.
        return productive and word.endswith((
            "ativa", "ativo", "ativi", "itiva", "itivo", "itivi", "ettiva", "ettivo", "ettivi",
            "ssiva", "ssivo", "ssivi", "ensiva", "ensivo", "ensivi",
        ))
    if language == "nl":
        return (previous == "te" and word.endswith(("en", "aan", "ijn", "oen"))) or (
            word == "zijn" and previous in {"op", "met", "bij", "van", "in", "voor", "naar", "uit"}
        )
    if language == "fr":
        # -ions is shared with plural nouns. A subject can license the
        # first-person plural even for stems ending in t or s.
        if word.endswith("ions") and previous in _NOMINAL["fr"]:
            return True
        return productive and (
            word in {"français", "anglais", "désormais"}
            or (word.endswith(("tions", "sions")) and previous != "nous")
        )
    if language in {"es", "pt"}:
        # Without a subject, como is also a common marker of comparison.
        if word == "como":
            return previous not in (
                {"yo", "no", "siempre", "nunca"} if language == "es" else {"eu", "não", "sempre", "nunca"}
            )
        if language == "es" and (word == "todavía" or (word == "trabajo" and previous in _NOMINAL["es"])):
            return True
        if language == "pt" and word == "trabalho" and previous in _NOMINAL["pt"]:
            return True
        if language == "pt" and productive and raw.istitle() and word.endswith("eu"):
            return True
        if productive and word.endswith(("ia", "ias", "ía", "ías")):
            # Personal clitics can look exactly like a preceding article.
            if word.endswith(("guía", "guia", "lvía", "lvia")):
                return False
            return previous in _NOMINAL[language] or (bool(previous) and raw.istitle())
    return False


_PT_PRETERITE = re.compile(r"[^\W\d_]{2,}(?:aram|eram|iram|iu|ou|eu)")


def portuguese_preterite(word: str) -> bool:
    """Additional regular third-person forms with frequent homographs excluded."""
    return (
        word.endswith(("aram", "eram", "iram", "iu", "ou", "eu"))
        and word not in {"estou", "museu", "europeu", "liceu", "ateu", "pneu", "judeu", "troféu", "chapeu"}
        and _PT_PRETERITE.fullmatch(word) is not None
    )
