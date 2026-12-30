"""Curated analysis data, including lexicons, grammar and readability formulas."""

from typing import Any, TypedDict

from .lexical_context import (
    DUTCH_BE_PERFECT,
    DUTCH_NON_PARTICIPLES,
    ENGLISH_NOT_PAST,
    ENGLISH_PARTICIPLES,
    ENGLISH_UNCHANGED,
    GERMAN_EXTRA_PARTICIPLES,
)

# Language-dependent UI labels (missing keys fall back to English)
PROFILE_DATA: dict[str, dict[str, Any]] = {
    "de": {
        "name": "Deutsch",
        "word_regex": r"\b[^\W_]+(?:[-_][^\W_]+)*\b",
        "dialogue_regex": r"[„»\"]([^“«\"]+)[“«\"]",
        "praesens_regex": (
            r"\b("
            "bin|bist|ist|sind|seid|habe|hast|hat|"
            "haben|habt|werde|wirst|wird|werden|werdet|kann|"
            "kannst|können|könnt|muss|musst|müssen|müsst|will|"
            "willst|wollen|wollt|soll|sollst|sollen|sollt|darf|"
            "darfst|dürfen|dürft|mag|magst|mögen|mögt|weiß|"
            "weißt|wissen|wisst|denke|denkst|denkt|denken|glaube|"
            "glaubst|glaubt|glauben|brauche|brauchst|braucht|brauchen|mache|"
            "machst|macht|machen|sage|sagst|sagt|sagen|frage|"
            "fragst|fragt|fragen|trinke|trinkst|trinkt|trinken|esse|"
            "isst|esst|essen|sehe|siehst|sieht|sehen|seht|"
            "komme|kommst|kommt|kommen|gehe|gehst|geht|gehen|"
            "stehe|stehst|steht|stehen|sitze|sitzt|sitzen|liege|"
            "liegst|liegt|liegen|fahre|fährst|fährt|fahren|laufe|"
            "läufst|läuft|laufen|lese|liest|lesen|schreibe|schreibst|"
            "schreibt|schreiben|höre|hörst|hört|hören|fühle|fühlst|"
            "fühlt|fühlen|spüre|spürst|spürt|spüren|merke|merkst|"
            "merkt|merken|nehme|nimmst|nimmt|nehmen|gebe|gibst|"
            "gibt|geben|finde|findest|findet|finden|halte|hältst|"
            "hält|halten|ziehe|ziehst|zieht|ziehen|tue|tust|"
            "tut|tun|lasse|lässt|lassen|rufe|rufst|ruft|"
            "rufen|bleibe|bleibst|bleibt|bleiben|koche|kochst|kocht|"
            "kochen|setze|setzt|setzen|lege|legst|legt|legen|"
            "warte|wartest|wartet|warten|rede|redest|redet|reden|"
            "erzähle|erzählst|erzählt|erzählen|spiele|spielst|spielt|spielen|"
            "lache|lachst|lacht|lachen|schaue|schaust|schaut|schauen|"
            "hole|holst|holt|holen|stelle|stellst|stellt|stellen|"
            "packe|packst|packt|packen|drehe|drehst|dreht|drehen|"
            "arbeite|arbeitest|arbeitet|arbeiten|übe|übst|übt|üben|"
            "singe|singst|singt|singen"
            r")\b"
        ),
        "praeteritum_regex": (
            r"\b("
            "war|warst|wart|waren|hatte|hattest|hattet|hatten|"
            "wurde|wurdest|wurdet|wurden|konnte|konntest|konntet|konnten|"
            "musste|musstest|musstet|mussten|wollte|wolltest|wolltet|wollten|"
            "sollte|solltest|solltet|sollten|durfte|durftest|durftet|durften|"
            "mochte|mochtest|mochtet|mochten|wusste|wusstest|wusstet|wussten|"
            "ging|gingst|gingen|kam|kamst|kamen|sah|sahst|"
            "sahen|trank|trankst|tranken|sprach|sprachst|sprachen|stand|"
            "standen|lag|lagst|lagen|saß|saßen|fand|fanden|"
            "hieß|hießen|ließ|ließen|rief|riefen|lief|liefen|"
            "schrieb|schrieben|blieb|blieben|gab|gabst|gaben|nahm|"
            "nahmst|nahmen|hielt|hielten|zog|zogen|tat|taten|"
            "bat|baten|bot|boten|fuhr|fuhren|flog|flogen|"
            "fiel|fielen|fing|fingen|schlug|schlugen|schnitt|schnitten|"
            "schloss|schlossen|trat|traten|wuchs|wuchsen|wusch|wuschen|"
            "brachte|brachten|dachte|dachten|kannte|kannten|nannte|nannten|"
            "rannte|rannten|warf|warfen|wies|wiesen|aß|aßen|"
            "genoss|genossen|entschied|entschieden|versprach|versprachen|vergaß|vergaßen|"
            "verlor|verloren|verstand|verstanden|verließ|verließen|begann|begannen|"
            "gewann|gewannen|schwieg|schwiegen|stieg|stiegen|schien|schienen|"
            "stieß|stießen|griff|griffen|spürte|spürten|hörte|hörten|"
            "fühlte|fühlten|merkte|merkten|fragte|fragten|sagte|sagten|"
            "machte|machten|setzte|setzten|legte|legten|holte|holten|"
            "drehte|drehten|schaute|schauten|wartete|warteten|redete|redeten|"
            "erzählte|erzählten|lächelte|lächelten|küsste|küssten|streichelte|streichelten|"
            "wischte|wischten|packte|packten|stellte|stellten|atmete|atmeten|"
            "weinte|weinten|nickte|nickten|zuckte|zuckten|zitterte|zitterten|"
            "kippte|kippten|öffnete|öffneten|tanzte|tanzten|lachte|lachten|"
            "kochte|kochten|träumte|träumten|arbeitete|arbeiteten|"
            "tastete|tasteten|übte|übten|sang|sangen"
            r")\b"
        ),
        # Listed finite forms are lexical cues, not a syntactic perception parse.
        "filter_verbs_regex": (
            r"\b(spüre|spürst|spürt|spüren|spürte|spürtest|spürten|"
            r"fühle|fühlst|fühlt|fühlen|fühlte|fühltest|fühlten|"
            r"merke|merkst|merkt|merken|merkte|merktest|merkten|"
            r"bemerke|bemerkst|bemerkt|bemerken|bemerkte|bemerktest|bemerkten|"
            r"glaube|glaubst|glaubt|glauben|glaubte|glaubtest|glaubten|"
            r"denke|denkst|denkt|denken|dachte|dachtest|dachten|"
            r"sehe|siehst|sieht|sehen|sah|sahst|sahen|"
            r"höre|hörst|hört|hören|hörte|hörtest|hörtet|hörten|"
            r"rieche|riechst|riecht|riechen|roch|rochst|rocht|rochen)\b"
        ),
        # Signal keywords are deliberately project-neutral: authors configure
        # their own leitmotifs and signal words via CorpusConfig.signal_keywords.
        "signal_keywords": {},
        "stopwords": (
            "der",
            "die",
            "das",
            "und",
            "ist",
            "sind",
            "war",
            "waren",
            "ich",
            "du",
            "er",
            "sie",
            "es",
            "wir",
            "ihr",
            "nicht",
            "mit",
            "auf",
            "für",
            "von",
            "zu",
            "den",
            "dem",
            "des",
            "ein",
            "eine",
            "einen",
            "einem",
            "einer",
            "dass",
            "wie",
            "auch",
            "aber",
            "wenn",
            "dann",
            "noch",
            "nur",
            "schon",
            "sich",
            "im",
            "in",
            "an",
            "am",
            "als",
            "aus",
            "bei",
            "nach",
            "über",
            "vor",
            "durch",
            "um",
            "oder",
            "weil",
            "doch",
            "mich",
            "mir",
            "dir",
            "ihm",
            "ihn",
            "uns",
            "euch",
            "mein",
            "dein",
            "sein",
            "ihre",
            "ihren",
            "dieser",
            "diese",
            "dieses",
            "so",
            "mehr",
            "man",
            "wieder",
            "immer",
            "etwas",
            "jetzt",
            "hier",
            "da",
            "mal",
            "ganz",
            "sehr",
            "selbst",
            "nichts",
            "alles",
            "nie",
            "oft",
            "fast",
            "kaum",
            "eben",
            "wohl",
            "halt",
            "ja",
            "nein",
            "denn",
            "etwa",
            "ziemlich",
            "vielleicht",
            "gerade",
            "meine",
            "meinen",
            "meinem",
            "meiner",
            "deine",
            "deinen",
            "deinem",
            "seine",
            "seinen",
            "seinem",
            "seiner",
            "unser",
            "unsere",
            "unseren",
            "unserem",
            "euer",
            "eure",
            "kein",
            "keine",
            "keinen",
            "keinem",
            "keiner",
            "viel",
            "viele",
            "vielen",
            "wenig",
            "wenige",
            "beide",
            "beiden",
            "andere",
            "anderen",
            "solche",
            "solch",
            "zum",
            "zur",
            "ins",
            "ans",
            "vom",
            "beim",
            "unter",
            "ohne",
            "gegen",
            "zwischen",
            "seit",
            "bis",
            "per",
            "je",
            "pro",
            "plus",
            "minus",
        ),
    },
    "en": {
        "name": "English",
        "word_regex": r"\b[^\W_]+(?:['’-][^\W_]+)*\b",
        "dialogue_regex": r"[“\"]([^”\"]+)[”\"]",
        "praesens_regex": (
            r"\b("
            "am|is|are|have|has|do|does|will|"
            "can|must|shall|may|go|goes|come|comes|"
            "see|sees|look|looks|feel|feels|think|thinks|"
            "know|knows|want|wants|need|needs|make|makes|"
            "take|takes|say|says|ask|asks|drink|drinks|"
            "eat|eats|sit|sits|stand|stands|walk|walks|"
            "drive|drives|reads|write|writes|hear|hears|"
            "smile|smiles|laugh|laughs|cook|cooks|love|loves|"
            "remember|remembers|forget|forgets|try|tries|stop|stops|"
            "start|starts|turn|turns|open|opens|close|closes|"
            "put|puts|give|gives|find|finds|tell|tells|"
            "talk|talks|speak|speaks|live|lives|work|works|"
            "sleep|sleeps|wake|wakes|wait|waits|watch|watches|"
            "play|plays|hold|holds|keep|keeps|leave|leaves|"
            "meet|meets|send|sends|understand|understands|wear|wears|"
            "win|wins|notice|notices|sense|senses|seem|seems|"
            "sound|sounds|smell|smells|taste|tastes|check|checks|"
            "rise|rises|shake|shakes|cut|cuts|set|sets|remain|remains|"
            "hurry|hurries|wipe|wipes|hum|hums|click|clicks|warm|warms|"
            "rattle|rattles|cross|crosses|run|runs|move|moves|"
            "fall|falls|ring|rings|bring|brings|"
            "pick|picks|pull|pulls|push|pushes|decide|decides|"
            "reach|reaches|answer|answers|nod|nods|step|steps|"
            "return|returns|change|changes|begin|begins|end|ends|"
            "believe|believes|mean|means|happen|happens|wonder|wonders|"
            "breathe|breathes|whisper|whispers|"
            "catch|catches|pass|passes|arrive|arrives|pause|pauses|"
            "drop|drops|break|breaks|follow|follows|"
            "cry|cries|wish|wishes|stay|stays|"
            "get|gets|use|uses|help|helps|hope|hopes"
            r")\b"
        ),
        "praeteritum_regex": (
            r"\b("
            "was|were|had|did|could|would|should|might|"
            "went|came|saw|drank|spoke|stood|sat|found|"
            "said|asked|felt|thought|knew|wanted|needed|made|"
            "took|heard|smiled|laughed|cooked|loved|liked|tried|"
            "stopped|started|turned|opened|closed|gave|told|talked|"
            "lived|worked|slept|woke|drove|read|wrote|ate|"
            "ran|walked|looked|watched|played|held|kept|left|"
            "met|sent|understood|wore|won|got|became|began|"
            "brought|bought|caught|chose|fell|fought|forgot|grew|"
            "hung|hit|hurt|lost|paid|rose|sang|shot|"
            "showed|shut|spent|taught|threw|rang|rode|swam|shook|broke|meant"
            r")\b"
        ),
        # Candidate spellings. FilterMatcher checks each occurrence in its local context.
        "filter_verbs_regex": (
            r"\b(feel|feels|feeling|felt|notice|notices|noticing|noticed|"
            r"sense|senses|sensing|sensed|think|thinks|thinking|thought|"
            r"see|sees|seeing|saw|seen|hear|hears|hearing|heard)\b"
        ),
        # Signal keywords: project-neutral (configure via CorpusConfig.signal_keywords).
        "signal_keywords": {},
        "stopwords": (
            "the",
            "and",
            "is",
            "are",
            "was",
            "were",
            "of",
            "to",
            "in",
            "a",
            "an",
            "that",
            "it",
            "he",
            "she",
            "they",
            "we",
            "you",
            "i",
            "not",
            "with",
            "for",
            "on",
            "as",
            "at",
            "but",
            "if",
            "then",
            "this",
            "his",
            "her",
            "their",
            "our",
            "my",
            "your",
            "from",
            "by",
            "or",
            "so",
            "there",
            "what",
            "when",
            "who",
            "how",
            "all",
            "would",
            "could",
            "should",
            "will",
            "have",
            "has",
            "had",
            "be",
            "been",
            "do",
            "does",
            "did",
            "me",
            "him",
            "them",
            "us",
            "no",
            "yes",
            "just",
            "still",
            "even",
            "again",
            "always",
            "never",
            "often",
            "almost",
            "quite",
            "rather",
            "really",
            "maybe",
            "perhaps",
            "though",
            "yet",
            "too",
            "very",
            "much",
            "many",
            "more",
            "most",
            "less",
            "least",
            "only",
            "also",
            "here",
            "now",
            "away",
            "well",
            "ever",
            "once",
            "already",
            "enough",
            "nothing",
            "everything",
            "something",
            "anything",
            "everyone",
            "someone",
            "nobody",
            "mr",
            "mrs",
            "ms",
            "miss",
            "sir",
            "lady",
            "lord",
            "such",
            "than",
            "any",
            "some",
            "both",
            "each",
            "other",
            "another",
            "own",
            "same",
            "few",
            "little",
            "one",
            "herself",
            "himself",
            "myself",
            "yourself",
            "itself",
            "themselves",
            "ourselves",
            "soon",
            "upon",
            "into",
            "onto",
            "within",
            "without",
            "toward",
            "towards",
        ),
    },
    "fr": {
        "name": "Français",
        "word_regex": r"\b[^\W\d_]+(?:['’][^\W\d_]+)*\b",
        "dialogue_regex": r"[«\"“][^»\"”]+[»\"”]|(?m:^[—–][^\S\n]+[^\n]+)",
        "praesens_regex": (
            r"\b("
            "suis|es|est|sommes|êtes|sont|ai|as|"
            "a|avons|avez|ont|vais|vas|va|allons|"
            "allez|vont|fais|fait|faisons|font|dis|dit|"
            "disons|disent|prends|prend|prenons|prennent|veux|veut|"
            "voulons|veulent|sais|sait|savons|savent|peux|peut|"
            "pouvons|peuvent|dois|doit|devons|doivent|vois|voit|"
            "voyons|voient|viens|vient|venons|viennent|pars|part|"
            "partons|partent|sors|sort|sortons|sortent|mets|met|"
            "mettons|mettent|connais|connaît|connaissons|connaissent|crois|croit|"
            "croyons|croient|pense|pensons|pensent|trouve|trouvons|trouvent|"
            "regarde|regardons|regardent|parle|parlons|parlent|mange|mangeons|"
            "mangent|bois|boit|buvons|boivent|dors|dort|dormons|"
            "dorment|vis|vit|vivons|vivent|écris|écrit|écrivons|"
            "écrivent|lis|lit|lisons|lisent|attends|attend|attendons|"
            "attendent|cherche|cherchons|cherchent|donne|donnons|donnent|aime|"
            "aimons|aiment|marche|marchons|marchent|rentre|rentrons|rentrent"
            r")\b"
        ),
        "praeteritum_regex": (
            r"\b("
            "étais|était|étions|étaient|avais|avait|avions|avaient|"
            "allais|allait|allions|allaient|faisais|faisait|faisions|faisaient|"
            "disais|disait|disions|disaient|prenais|prenait|prenions|prenaient|"
            "voulais|voulait|voulions|voulaient|savais|savait|savions|savaient|"
            "pouvais|pouvait|pouvions|pouvaient|devais|devait|devions|devaient|"
            "voyais|voyait|voyions|voyaient|venais|venait|venions|venaient|"
            "partais|partait|partions|partaient|sortais|sortait|sortions|sortaient|"
            "mettais|mettait|mettions|mettaient|connaissais|connaissait|connaissions|connaissaient|"
            "croyais|croyait|croyions|croyaient|pensais|pensait|pensions|pensaient|"
            "trouvais|trouvait|trouvions|trouvaient|regardais|regardait|regardions|regardaient|"
            "parlais|parlait|parlions|parlaient|mangeais|mangeait|mangions|mangeaient|"
            "buvais|buvait|buvions|buvaient|dormais|dormait|dormions|dormaient|"
            "vivais|vivait|vivions|vivaient|écrivais|écrivait|écrivions|écrivaient|"
            "lisais|lisait|lisions|lisaient|attendais|attendait|attendions|attendaient|"
            "cherchais|cherchait|cherchions|cherchaient|donnais|donnait|donnions|donnaient|"
            "aimais|aimait|aimions|aimaient|marchais|marchait|marchions|marchaient|"
            "fus|fut|furent|eut|eurent|alla|allèrent|fit|"
            "firent|dit|dirent|prit|prirent|vit|virent|vint|"
            "vinrent|sut|surent|put|purent|voulut|voulurent|dut|"
            "durent"
            r")\b"
        ),
        "filter_verbs_regex": (
            r"\b(sens|sent|sentais|sentait|sentaient|sentit|sentirent|"
            r"ressens|ressent|ressentais|ressentait|ressentaient|ressentit|ressentirent|"
            r"remarque|remarquais|remarquait|remarquaient|remarqua|remarquèrent|"
            r"pense|pensais|pensait|pensaient|pensa|pensèrent|"
            r"crois|croit|croyais|croyait|croyaient|crut|crurent|"
            r"vois|voit|voyais|voyait|voyaient|vit|virent|"
            r"entends|entend|entendais|entendait|entendaient|entendit|entendirent|"
            r"aperçois|aperçoit|apercevais|apercevait|apercevaient|aperçut|aperçurent)\b"
        ),
        # Signal keywords: project-neutral (configure via CorpusConfig.signal_keywords).
        "signal_keywords": {},
        "stopwords": (
            "le",
            "la",
            "les",
            "et",
            "est",
            "sont",
            "était",
            "étaient",
            "je",
            "tu",
            "il",
            "elle",
            "nous",
            "vous",
            "ils",
            "elles",
            "ne",
            "pas",
            "de",
            "des",
            "du",
            "un",
            "une",
            "que",
            "qui",
            "dans",
            "pour",
            "avec",
            "sur",
            "mais",
            "comme",
            "se",
            "ce",
            "cette",
            "ces",
            "son",
            "sa",
            "ses",
            "mon",
            "ma",
            "mes",
            "ton",
            "ta",
            "tes",
            "au",
            "aux",
            "en",
            "y",
            "dont",
            "où",
            "quand",
            "si",
            "plus",
            "moins",
            "très",
            "tout",
            "tous",
            "toute",
            "aussi",
            "encore",
            "déjà",
            "bien",
            "même",
        ),
    },
    "es": {
        "name": "Español",
        "word_regex": r"\b[^\W\d_]+(?:['’][^\W\d_]+)*\b",
        "dialogue_regex": r"[«\"“][^»\"”]+[»\"”]|(?m:^[—–][^\S\n]+[^\n]+)",
        "praesens_regex": (
            r"\b("
            "soy|eres|es|somos|sois|son|estoy|estás|"
            "está|estamos|estáis|están|tengo|tienes|tiene|tenemos|"
            "tenéis|tienen|he|has|ha|hemos|habéis|han|"
            "voy|vas|va|vamos|vais|van|hago|haces|"
            "hace|hacemos|hacéis|hacen|digo|dices|dice|decimos|"
            "decís|dicen|veo|ves|ve|vemos|veis|ven|"
            "sé|sabes|sabe|sabemos|sabéis|saben|puedo|puedes|"
            "puede|podemos|podéis|pueden|quiero|quieres|quiere|queremos|"
            "queréis|quieren|hablo|hablas|habla|hablamos|habláis|hablan|"
            "como|comes|come|comemos|coméis|comen|bebo|bebes|"
            "bebe|bebemos|bebéis|beben|vivo|vives|vive|vivimos|"
            "vivís|viven|pienso|piensas|piensa|pensamos|pensáis|piensan|"
            "miro|miras|mira|miramos|miráis|miran|espero|esperas|"
            "espera|esperamos|esperáis|esperan|necesito|necesitas|necesita|necesitamos|"
            "necesitáis|necesitan|trabajo|trabajas|trabaja|trabajamos|trabajáis|trabajan|"
            "llamo|llamas|llama|llamamos|llamáis|llaman|siento|sientes|"
            "siente|sentimos|sentís|sienten|duermo|duermes|duerme|dormimos|"
            "dormís|duermen|salgo|sales|sale|salimos|salís|salen|"
            "vengo|vienes|viene|venimos|venís|vienen|pongo|pones|"
            "pone|ponemos|ponéis|ponen|doy|das|da|damos|"
            "dais|dan|traigo|traes|trae|traemos|traéis|traen|"
            "conozco|conoces|conoce|conocemos|conocéis|conocen"
            r")\b"
        ),
        "praeteritum_regex": (
            r"\b("
            "era|eras|éramos|eran|estaba|estabas|estábamos|estaban|"
            "tenía|tenías|teníamos|tenían|había|habías|habíamos|habían|"
            "iba|ibas|íbamos|iban|hacía|hacías|hacíamos|hacían|"
            "decía|decías|decíamos|decían|veía|veías|veíamos|veían|"
            "sabía|sabías|sabíamos|sabían|podía|podías|podíamos|podían|"
            "quería|querías|queríamos|querían|hablaba|hablabas|hablaban|comía|"
            "comías|comían|vivía|vivías|vivían|pensaba|pensabas|pensaban|"
            "miraba|mirabas|miraban|esperaba|esperabas|esperaban|necesitaba|necesitabas|"
            "necesitaban|trabajaba|trabajabas|trabajaban|llamaba|llamabas|llamaban|sentía|"
            "sentías|sentían|dormía|dormías|dormían|salía|salías|salían|"
            "venía|venías|venían|ponía|ponías|ponían|daba|dabas|"
            "daban|traía|traías|traían|conocía|conocías|conocían|fui|"
            "fue|fuimos|fueron|estuve|estuvo|estuvimos|estuvieron|tuve|"
            "tuvo|tuvimos|tuvieron|hice|hizo|hicimos|hicieron|dije|"
            "dijo|dijimos|dijeron|vi|vio|vimos|vieron|supe|"
            "supo|supimos|supieron|pude|pudo|pudimos|pudieron|quise|"
            "quiso|quisimos|quisieron|hablé|habló|hablamos|hablaron|comí|"
            "comió|comimos|comieron|viví|vivió|vivimos|vivieron|pensé|"
            "pensó|pensamos|pensaron|miré|miró|miramos|miraron|esperé|"
            "esperó|esperamos|esperaron|trabajé|trabajó|trabajamos|trabajaron|llamé|"
            "llamó|llamamos|llamaron|sentí|sintió|sentimos|sintieron|dormí|"
            "durmió|dormimos|durmieron|salí|salió|salimos|salieron|vine|"
            "vino|vinimos|vinieron|puse|puso|pusimos|pusieron|di|"
            "dio|dimos|dieron|traje|trajo|trajimos|trajeron|conocí|"
            "conoció|conocimos|conocieron|llegué|llegó|llegamos|llegaron|pasé|"
            "pasó|pasamos|pasaron|empecé|empezó|empezamos|empezaron"
            r")\b"
        ),
        "filter_verbs_regex": (
            r"\b(siento|siente|sienten|sentía|sentían|sintió|sintieron|"
            r"noto|notaba|notaban|notó|notaron|"
            r"percibo|percibe|perciben|percibía|percibían|percibió|percibieron|"
            r"pienso|piensa|piensan|pensaba|pensaban|pensó|pensaron|"
            r"creo|cree|creen|creía|creían|creyó|creyeron|"
            r"veo|veía|veían|vio|vieron|"
            r"oigo|oye|oyen|oía|oían|oyó|oyeron)\b"
        ),
        # Signal keywords: project-neutral (configure via CorpusConfig.signal_keywords).
        "signal_keywords": {},
        "stopwords": (
            "el",
            "la",
            "los",
            "las",
            "y",
            "es",
            "son",
            "era",
            "eran",
            "de",
            "del",
            "un",
            "una",
            "que",
            "en",
            "por",
            "para",
            "con",
            "no",
            "se",
            "lo",
            "su",
            "sus",
            "mi",
            "mis",
            "tu",
            "tus",
            "al",
            "como",
            "pero",
            "si",
            "más",
            "menos",
            "muy",
            "todo",
            "todos",
            "también",
            "ya",
            "bien",
            "mismo",
            "cuando",
            "donde",
            "quien",
            "este",
            "esta",
            "estos",
            "estas",
            "ese",
            "esa",
            "aquel",
            "yo",
            "él",
            "ella",
            "nosotros",
            "ellos",
            "ellas",
        ),
    },
    "it": {
        "name": "Italiano",
        "word_regex": r"\b[^\W\d_]+(?:['’][^\W\d_]+)*\b",
        "dialogue_regex": r"[«\"“][^»\"”]+[»\"”]|(?m:^[—–][^\S\n]+[^\n]+)",
        "praesens_regex": (
            r"\b("
            "sono|sei|è|siamo|siete|ho|hai|ha|"
            "abbiamo|avete|hanno|sto|stai|sta|stiamo|state|"
            "stanno|vado|vai|va|andiamo|andate|vanno|faccio|"
            "fai|fa|facciamo|fate|fanno|dico|dici|dice|"
            "diciamo|dite|dicono|vedo|vedi|vede|vediamo|vedete|"
            "vedono|so|sai|sa|sappiamo|sapete|sanno|posso|"
            "puoi|può|possiamo|potete|possono|voglio|vuoi|vuole|"
            "vogliamo|volete|vogliono|devo|devi|deve|dobbiamo|dovete|"
            "devono|parlo|parli|parla|parliamo|parlate|parlano|mangio|"
            "mangi|mangia|mangiamo|mangiate|mangiano|bevo|bevi|beve|"
            "beviamo|bevete|bevono|vivo|vivi|vive|viviamo|vivete|"
            "vivono|penso|pensi|pensa|pensiamo|pensate|pensano|guardo|"
            "guardi|guarda|guardiamo|guardate|guardano|aspetto|aspetti|aspetta|"
            "aspettiamo|aspettate|aspettano|lavoro|lavori|lavora|lavoriamo|lavorate|"
            "lavorano|chiamo|chiami|chiama|chiamiamo|chiamate|chiamano|sento|"
            "senti|sente|sentiamo|sentite|sentono|dormo|dormi|dorme|"
            "dormiamo|dormite|dormono|esco|esci|esce|usciamo|uscite|"
            "escono|vengo|vieni|viene|veniamo|venite|vengono|metto|"
            "metti|mette|mettiamo|mettete|mettono|do|dai|dà|"
            "diamo|date|danno|porto|porti|porta|portiamo|portate|"
            "portano|trovo|trovi|trova|troviamo|trovate|trovano"
            r")\b"
        ),
        "praeteritum_regex": (
            r"\b("
            "ero|eri|era|eravamo|eravate|erano|avevo|avevi|"
            "aveva|avevamo|avevate|avevano|stavo|stavi|stava|stavamo|"
            "stavate|stavano|andavo|andavi|andava|andavamo|andavano|facevo|"
            "facevi|faceva|facevamo|facevano|dicevo|dicevi|diceva|dicevamo|"
            "dicevano|vedevo|vedevi|vedeva|vedevamo|vedevano|sapevo|sapevi|"
            "sapeva|sapevamo|sapevano|potevo|potevi|poteva|potevamo|potevano|"
            "volevo|volevi|voleva|volevamo|volevano|dovevo|dovevi|doveva|"
            "dovevamo|dovevano|parlavo|parlavi|parlava|parlavamo|parlavano|mangiavo|"
            "mangiavi|mangiava|mangiavamo|mangiavano|bevevo|bevevi|beveva|bevevamo|"
            "bevevano|vivevo|vivevi|viveva|vivevamo|vivevano|pensavo|pensavi|"
            "pensava|pensavamo|pensavano|guardavo|guardavi|guardava|guardavamo|guardavano|"
            "aspettavo|aspettavi|aspettava|aspettavamo|aspettavano|lavoravo|lavoravi|lavorava|"
            "lavoravamo|lavoravano|chiamavo|chiamavi|chiamava|chiamavamo|chiamavano|sentivo|"
            "sentivi|sentiva|sentivamo|sentivano|dormivo|dormivi|dormiva|dormivamo|"
            "dormivano|uscivo|uscivi|usciva|uscivamo|uscivano|venivo|venivi|"
            "veniva|venivamo|venivano|mettevo|mettevi|metteva|mettevamo|mettevano|"
            "davo|davi|dava|davamo|davano|portavo|portavi|portava|"
            "portavamo|portavano|trovavo|trovavi|trovava|trovavamo|trovavano|fui|"
            "fu|furono|ebbi|ebbe|andai|andò|feci|fece|"
            "dissi|disse|vidi|vide|seppi|seppe|potei|poté|"
            "volli|volle|dovetti|dovette|parlai|parlò|mangiai|mangiò|"
            "vissi|visse"
            r")\b"
        ),
        "filter_verbs_regex": (
            r"\b(sento|sente|sentono|sentivo|sentiva|sentivano|sentì|sentirono|"
            r"noto|notavo|notava|notavano|notò|notarono|"
            r"penso|pensa|pensano|pensavo|pensava|pensavano|pensò|pensarono|"
            r"credo|crede|credono|credevo|credeva|credevano|credette|credettero|"
            r"vedo|vede|vedono|vedevo|vedeva|vedevano|vide|videro|"
            r"odo|ode|odono|udivo|udiva|udivano|udì|udirono|"
            r"accorgo|accorge|accorgono|accorgevo|accorgeva|accorgevano|accorse|accorsero)\b"
        ),
        # Signal keywords: project-neutral (configure via CorpusConfig.signal_keywords).
        "signal_keywords": {},
        "stopwords": (
            "il",
            "lo",
            "la",
            "i",
            "gli",
            "le",
            "e",
            "è",
            "sono",
            "era",
            "erano",
            "di",
            "del",
            "un",
            "una",
            "che",
            "in",
            "per",
            "con",
            "non",
            "si",
            "su",
            "suo",
            "sua",
            "mio",
            "mia",
            "tuo",
            "tua",
            "al",
            "come",
            "ma",
            "se",
            "più",
            "meno",
            "molto",
            "tutto",
            "tutti",
            "anche",
            "già",
            "bene",
            "stesso",
            "quando",
            "dove",
            "chi",
            "questo",
            "questa",
            "quello",
            "quella",
            "io",
            "lui",
            "lei",
            "noi",
            "loro",
        ),
    },
    "pt": {
        "name": "Português",
        "word_regex": r"\b[^\W\d_]+(?:['’][^\W\d_]+)*\b",
        "dialogue_regex": r"[«\"“][^»\"”]+[»\"”]|(?m:^[—–][^\S\n]+[^\n]+)",
        "praesens_regex": (
            r"\b("
            "sou|és|é|somos|são|estou|estás|está|"
            "estamos|estão|tenho|tens|tem|temos|têm|vou|"
            "vais|vai|vamos|vão|venho|vens|vem|vimos|"
            "vêm|faço|fazes|faz|fazemos|fazem|digo|dizes|"
            "diz|dizemos|dizem|vejo|vês|vê|vemos|veem|"
            "sei|sabes|sabe|sabemos|sabem|posso|podes|pode|"
            "podemos|podem|quero|queres|quer|queremos|querem|falo|"
            "falas|fala|falamos|falam|como|comes|come|comemos|"
            "comem|bebo|bebes|bebe|bebemos|bebem|vivo|vives|"
            "vive|vivemos|vivem|penso|pensas|pensa|pensamos|pensam|"
            "olho|olhas|olha|olhamos|olham|espero|esperas|espera|"
            "esperamos|esperam|trabalho|trabalhas|trabalha|trabalhamos|trabalham|chamo|"
            "chamas|chama|chamamos|chamam|sinto|sentes|sente|sentimos|"
            "sentem|durmo|dormes|dorme|dormimos|dormem|saio|sais|"
            "sai|saímos|saem|ponho|pões|põe|pomos|põem|"
            "dou|dás|dá|damos|dão|trago|trazes|traz|"
            "trazemos|trazem|conheço|conheces|conhece|conhecemos|conhecem|chego|"
            "chegas|chega|chegamos|chegam|passo|passas|passa|passamos|"
            "passam|começo|começas|começa|começamos|começam"
            r")\b"
        ),
        "praeteritum_regex": (
            r"\b("
            "era|eras|éramos|eram|estava|estavas|estávamos|estavam|"
            "tinha|tinhas|tínhamos|tinham|havia|havias|havíamos|haviam|"
            "ia|ias|íamos|iam|vinha|vinhas|vínhamos|vinham|"
            "fazia|fazias|fazíamos|faziam|dizia|dizias|dizíamos|diziam|"
            "via|vias|víamos|viam|sabia|sabias|sabíamos|sabiam|"
            "podia|podias|podíamos|podiam|queria|querias|queríamos|queriam|"
            "falava|falavas|falávamos|falavam|comia|comias|comíamos|comiam|"
            "bebia|bebias|bebíamos|bebiam|vivia|vivias|vivíamos|viviam|"
            "pensava|pensavas|pensávamos|pensavam|olhava|olhavas|olhávamos|olhavam|"
            "esperava|esperavas|esperávamos|esperavam|trabalhava|trabalhavas|trabalhávamos|trabalhavam|"
            "chamava|chamavas|chamávamos|chamavam|sentia|sentias|sentíamos|sentiam|"
            "dormia|dormias|dormíamos|dormiam|saía|saías|saíamos|saíam|"
            "punha|punhas|púnhamos|punham|dava|davas|dávamos|davam|"
            "trazia|trazias|trazíamos|traziam|conhecia|conhecias|conhecíamos|conheciam|"
            "chegava|chegavas|chegávamos|chegavam|passava|passavas|passávamos|passavam|"
            "começava|começavas|começávamos|começavam|fui|foi|fomos|foram|"
            "estive|esteve|estivemos|estiveram|tive|teve|tivemos|tiveram|"
            "houve|fiz|fez|fizemos|fizeram|disse|dissemos|disseram|"
            "vi|viu|vimos|viram|soube|soubemos|souberam|pude|"
            "pôde|pudemos|puderam|quis|quisemos|quiseram|falei|falou|"
            "falamos|falaram|comi|comeu|comemos|comeram|vivi|viveu|"
            "vivemos|viveram|pensei|pensou|pensamos|pensaram|olhei|olhou|"
            "olhamos|olharam|esperei|esperou|esperamos|esperaram|trabalhei|trabalhou|"
            "trabalhamos|trabalharam|chamei|chamou|chamamos|chamaram|senti|sentiu|"
            "sentimos|sentiram|dormi|dormiu|dormimos|dormiram|saí|saiu|"
            "saímos|saíram|pus|pôs|pusemos|puseram|dei|deu|"
            "demos|deram|trouxe|trouxemos|trouxeram|conheci|conheceu|conhecemos|"
            "conheceram|cheguei|chegou|chegamos|chegaram|passei|passou|passamos|"
            "passaram|comecei|começou|começamos|começaram"
            r")\b"
        ),
        "filter_verbs_regex": (
            r"\b(sinto|sente|sentem|sentia|sentiam|sentiu|sentiram|"
            r"noto|notava|notavam|notou|notaram|"
            r"percebo|percebe|percebem|percebia|percebiam|percebeu|perceberam|"
            r"penso|pensa|pensam|pensava|pensavam|pensou|pensaram|"
            r"acho|acha|acham|achava|achavam|achou|acharam|"
            r"vejo|vê|veem|via|viam|viu|viram|"
            r"ouço|ouve|ouvem|ouvia|ouviam|ouviu|ouviram)\b"
        ),
        # Signal keywords: project-neutral (configure via CorpusConfig.signal_keywords).
        "signal_keywords": {},
        "stopwords": (
            "o",
            "a",
            "os",
            "as",
            "e",
            "é",
            "são",
            "era",
            "eram",
            "de",
            "do",
            "da",
            "um",
            "uma",
            "que",
            "em",
            "para",
            "com",
            "não",
            "se",
            "seu",
            "sua",
            "meu",
            "minha",
            "teu",
            "tua",
            "ao",
            "como",
            "mas",
            "mais",
            "menos",
            "muito",
            "todo",
            "todos",
            "também",
            "já",
            "bem",
            "mesmo",
            "quando",
            "onde",
            "quem",
            "este",
            "esta",
            "esse",
            "essa",
            "aquele",
            "eu",
            "ele",
            "ela",
            "nós",
            "eles",
            "elas",
        ),
    },
    "nl": {
        "name": "Nederlands",
        "word_regex": r"\b[^\W\d_]+(?:['’][^\W\d_]+)*\b",
        "dialogue_regex": r"[„“\"]([^”\"]+)[”\"]",
        "praesens_regex": (
            r"\b("
            "ben|bent|is|zijn|heb|hebt|heeft|hebben|"
            "ga|gaat|gaan|kom|komt|komen|kan|kunt|"
            "kunnen|moet|moeten|wil|wilt|willen|mag|mogen|"
            "zie|ziet|zien|weet|weten|denk|denkt|denken|"
            "zeg|zegt|zeggen|maak|maakt|maken|doe|doet|"
            "doen|vind|vindt|vinden|loop|loopt|lopen|sta|"
            "staat|staan|zit|zitten|lig|ligt|liggen|blijf|"
            "blijft|blijven|neem|neemt|nemen|geef|geeft|geven|"
            "kijk|kijkt|kijken|hoor|hoort|horen|voel|voelt|"
            "voelen|praat|praten|werk|werkt|werken|woon|woont|"
            "wonen|drink|drinkt|drinken|eet|eten|slaap|slaapt|"
            "slapen|schrijf|schrijft|schrijven|lees|leest|lezen|rijd|"
            "rijdt|rijden|word|wordt|worden"
            r")\b"
        ),
        "praeteritum_regex": (
            r"\b("
            "was|waren|had|hadden|ging|gingen|kwam|kwamen|"
            "kon|konden|moest|moesten|wilde|wou|wilden|mocht|"
            "mochten|zag|zagen|wist|wisten|dacht|dachten|zei|"
            "zeiden|maakte|maakten|deed|deden|vond|vonden|liep|"
            "liepen|stond|stonden|zat|zaten|lag|lagen|bleef|"
            "bleven|nam|namen|gaf|gaven|keek|keken|hoorde|"
            "hoorden|voelde|voelden|praatte|praatten|werkte|werkten|woonde|"
            "woonden|dronk|dronken|at|aten|sliep|sliepen|schreef|"
            "schreven|las|lazen|reed|reden|werd|werden"
            r")\b"
        ),
        "filter_verbs_regex": (
            r"\b(voel|voelt|voelde|voelden|"
            r"merk|merkt|merkte|merkten|"
            r"denk|denkt|dacht|dachten|"
            r"vind|vindt|vond|vonden|"
            r"zie|ziet|zag|zagen|"
            r"hoor|hoort|hoorde|hoorden)\b"
        ),
        # Signal keywords: project-neutral (configure via CorpusConfig.signal_keywords).
        "signal_keywords": {},
        "stopwords": (
            "de",
            "het",
            "een",
            "en",
            "is",
            "zijn",
            "was",
            "waren",
            "ik",
            "je",
            "jij",
            "hij",
            "zij",
            "ze",
            "wij",
            "we",
            "jullie",
            "niet",
            "van",
            "op",
            "voor",
            "met",
            "dat",
            "die",
            "deze",
            "dit",
            "maar",
            "als",
            "dan",
            "nog",
            "ook",
            "al",
            "wel",
            "geen",
            "mijn",
            "jouw",
            "haar",
            "ons",
            "hun",
            "om",
            "door",
            "naar",
            "over",
            "onder",
            "tussen",
            "omdat",
            "terwijl",
            "toen",
            "wanneer",
            "waar",
            "wie",
            "wat",
            "hoe",
        ),
    },
    "generic": {
        "name": "Generic",
        "word_regex": r"\b[^\W\d_]+(?:['’][^\W\d_]+)*\b",
        "dialogue_regex": r'[“”„«"]([^“”„«"]+)[“”„«"]',
        "praesens_regex": "",
        "praeteritum_regex": "",
        "filter_verbs_regex": "",
        "signal_keywords": {},
        "stopwords": (),
    },
}

# Curated German perfect cues, separated by compatible auxiliary. Restricting
# sein to listed motion/change forms avoids resolving a present state such as
# "ist geöffnet" as perfect. Unlisted pairings keep ambiguous cues; auxiliary
# variants depend on context. This inventory is not a participle/POS analyzer.
# Auxiliary selection: https://grammis.ids-mannheim.de/fragen/86
GERMAN_ARTICLE_CONTRACTIONS = frozenset({"am", "ans", "aufs", "beim", "im", "ins", "vom", "zum"})
GERMAN_FILTER_NOUN_MARKERS = GERMAN_ARTICLE_CONTRACTIONS | frozenset({
    "der", "den", "dem", "das", "ein", "einen", "einem", "kein", "keinen", "keinem",
    "mein", "dein", "sein", "ihr", "unser", "euer", "meinen", "deinen", "seinen", "ihren",
    "unseren", "euren", "meinem", "deinem", "seinem", "ihrem", "unserem", "eurem",
})

GERMAN_PERFECT_FORMS: dict[str, tuple[str, ...]] = {
    "haben": ("habe", "hast", "hat", "haben", "habt", "hatte", "hattest", "hatten", "hattet"),
    "sein": ("bin", "bist", "ist", "sind", "seid", "war", "warst", "waren", "wart"),
}
GERMAN_PERFECT_PARTICIPLES: dict[str, frozenset[str]] = {
    "haben": frozenset({
        "gearbeitet", "gemacht", "gesagt", "gefragt", "getrunken", "gegessen", "gesehen", "gehört",
        "gefühlt", "gespürt", "gemerkt", "gedacht", "geglaubt", "gebraucht", "genommen", "gegeben",
        "gefunden", "gehalten", "gezogen", "getan", "gelassen", "gerufen", "gekocht", "gesetzt",
        "gelegt", "gewartet", "geredet", "erzählt", "gesprochen", "gespielt", "gelacht", "geschaut",
        "geholt", "gestellt", "gepackt", "gedreht", "geschrieben", "gelesen", "gekannt", "gewusst",
        "gewarnt", "geöffnet", "geschlossen", "verstanden", "vergessen", "verloren", "begonnen",
        "entschieden", "versprochen", "genossen", "gebracht", "gesucht", "gelernt", "gelebt", "erklärt",
        "berichtet", "geantwortet", "gelächelt", "geweint", "genickt", "gezuckt", "gezittert", "gekippt",
        "getanzt", "geträumt", "gesessen", "gelegen", "gestanden", "geschwommen", "gefahren",
    }),
    "sein": frozenset({
        "gegangen", "gekommen", "gefahren", "gelaufen", "geblieben", "geflogen", "gefallen", "gestiegen",
        "gesprungen", "geworden", "gewesen", "eingeschlafen", "aufgewacht", "angekommen", "zurückgekehrt",
        "eingetroffen", "geschwommen",
    }),
}

# Productive candidates, not lexical/POS classifications. The matcher requires
# an auxiliary and a bounded predicate-head context before resolving them.
# https://grammis.ids-mannheim.de/kontrastive-grammatik/3769
# Admit short weak stems (üb/öl) and listed separable preverbs, not arbitrary
# text before ge-. The longer -en floor limits adjective collisions; this is
# a bounded pattern inventory, not a complete morphological analyzer.
_DE_PREVERB = r"(?:ab|an|auf|aus|bei|ein|fort|her|hin|los|mit|nach|vor|weg|weiter|wieder|zu|zurück|zusammen)"
GERMAN_PRODUCTIVE_PARTICIPLE = (
    rf"(?:{_DE_PREVERB}?"
    r"ge(?:[^\W\d_]{2,}t|[^\W\d_]{3,}en)|[^\W\d_]{3,}iert)"
)

# Share irregular spellings with tense analysis, excluding common intransitive forms.
_EN_PASSIVE_HEADS = "|".join(sorted(
    (ENGLISH_PARTICIPLES | ENGLISH_UNCHANGED | {"made", "said"})
    - {"been", "gone", "risen", "fallen", "come", "become", "lain", "slept", "stood", "swum", "stunk", "cost"}
))
_EN_NOT_PAST = "|".join(sorted(ENGLISH_NOT_PAST))
ENGLISH_PASSIVE_PATTERN = (
    r"\b(?:is|are|was|were|am|be|been|(?<!human[ \t])being)[ \t]+"
    r"(?:(?:not|never|just|already|still|often|always|also|yet|\w+ly)[ \t]+){0,2}"
    rf"(?!(?:{_EN_NOT_PAST})\b)(?:\w{{2,}}ed|{_EN_PASSIVE_HEADS})\b"
)

# Dutch worden can also mean "become". Require a nearby participle and
# keep the evidence in one clause, including in verb-final constructions.
_NL_AUX = r"(?:word|wordt|werd|werden|worden|ben|bent|is|zijn|was|waren)"
_NL_EXCLUDED = "|".join(sorted(DUTCH_NON_PARTICIPLES | DUTCH_BE_PERFECT | {
    "geleden", "gelegenheid", "gelegenheden", "gelegen", "gezichten",
}))
_NL_PARTICIPLE = (
    rf"(?!(?:{_NL_EXCLUDED})\b)"
    r"(?:(?:aan|af|in|mee|op|open|over|terug|uit|weg|voor)?ge[a-z]{2,}(?:t|d|en)|"
    r"gedaan|verstuurd|verzonden|betaald|besteld|verkocht|ontvangen)"
)
_NL_GAP = rf"(?:(?!(?:{_NL_AUX}|maar|en|of|heeft|hebben|had|hadden)\b)[^\W\d_]+[ \t]+){{0,5}}?"
DUTCH_PASSIVE_PATTERN = (
    rf"\b(?:{_NL_AUX}[ \t]+{_NL_GAP}{_NL_PARTICIPLE}|{_NL_PARTICIPLE}[ \t]+{_NL_AUX})\b"
)

# German passive cues share the tense inventory. Keep gaps within a clause
# and stop before another auxiliary, including in coordinated predicates.
_DE_WERDEN = r"(?:werde|wirst|wird|werden|werdet|wurde|wurdest|wurden|wurdet)"
_DE_SEIN = r"(?:bin|bist|ist|sind|seid|war|warst|waren|wart)"
# Finite modal verbs start another predicate. Keep coordinated time phrases
# such as "gestern und heute" eligible for the same passive auxiliary.
GERMAN_MODAL_PAST = r"(?:konn|könn|muss|müss|woll|soll|durf|dürf|moch|möch)te(?:n|st|t)?"
_DE_MODAL_PRESENT = r"(?:kann|will|soll|darf|mag)(?:st)?|musst?"
_DE_PREDICATE_BOUNDARY = (
    rf"(?:{_DE_WERDEN}|{_DE_SEIN}|{GERMAN_MODAL_PAST}|{_DE_MODAL_PRESENT}|aber|"
    r"hätte(?:n|st|t)?|ha(?:be|st|t|ben|tte|tten))\b"
)
_DE_PASSIVE_GAP = rf"(?:(?!{_DE_PREDICATE_BOUNDARY})[^\W_]+[ \t]+){{0,14}}?"
_DE_LISTED_PARTICIPLES = "|".join(sorted(
    GERMAN_PERFECT_PARTICIPLES["haben"] | GERMAN_EXTRA_PARTICIPLES["haben"] | {
        "beschrieben", "betroffen", "bewiesen", "empfohlen", "entlassen", "entsprochen",
        "erfunden", "erhoben", "erzwungen", "übernommen", "überschrieben", "überwiesen",
        "unterschrieben", "verboten", "verbunden", "vergeben", "verschlossen", "entfernt",
        "behoben", "betrieben", "verschoben", "vertrieben", "verliehen", "verurteilt",
        "unterstützt", "benutzt", "verletzt", "überprüft", "behandelt", "entdeckt",
        "beschränkt", "verteilt", "erfasst", "freigegeben", "durchgeführt", "vorgestellt",
        "bezahlt", "vertreten", "vorgenommen", "erkannt", "eröffnet", "verwendet",
    }
))
_DE_PARTICIPLE = (
    r"(?!(?:gerecht|geistigen|gestatten|geschehen|gewesen|geworden|gewinnen|bekommen)\b)"
    r"(?!ge[^\W\d_]+(?:enen|ten)[ \t]+(?-i:[A-ZÄÖÜ]))"
    r"(?:[^\W\d_]{3,}(?:t|en)(?=[ \t]+worden\b)|"
    rf"{GERMAN_PRODUCTIVE_PARTICIPLE}|{_DE_LISTED_PARTICIPLES}|"
    r"(?:be|ent|er|ver|zer|über|unter)[^\W\d_]{3,}(?:et|igt|ert|cht|llt|uft|agt|hlt|ckt|sst)|"
    r"festge[^\W\d_]{2,}(?:t|en))"
)
_DE_ACTIVE_PERFECT = "|".join(sorted(
    GERMAN_PERFECT_PARTICIPLES["sein"] | GERMAN_EXTRA_PARTICIPLES["sein"]
    | {"verlaufen", "ausgekühlt", "herübergekommen", "gefolgt", "gescheitert", "begegnet",
       "verhungert", "abgebrannt", "gewachsen"}
))
# A noun such as "Gelegenheit" also fits ge-...-t. Inside a predicate
# require a lowercase head. Allow fronted participles at sentence start.
_DE_LOWER_PARTICIPLE = rf"(?-i:(?=[a-zäöüß])){_DE_PARTICIPLE}"
# In a subordinate clause the participle can immediately precede sein.
# Keep motion and change-of-state perfects out in either word order.
_DE_STATE_HEAD = (
    rf"(?!(?:{_DE_ACTIVE_PERFECT}|{_DE_PREVERB}ge(?:gangen|kommen|laufen|fahren|flogen|fallen|"
    r"stiegen|treten|schritten|zogen)|ge\w+sten|gewillt|gesinnt|gewohnt|gescheit|kompliziert|genant)\b)"
    r"(?!geschmolzen\b(?![ \t]+worden\b))"
    rf"{_DE_LOWER_PARTICIPLE}"
)
# Unlike future "wird empfangen", a past auxiliary supports these
# ambiguous heads. Do not cross a coordinating conjunction for this fallback.
_DE_PAST_PASSIVE = r"wurde(?:n|st|t)?"
_DE_AMBIGUOUS_PAST_HEAD = r"(?-i:empfangen|zerrissen)"
GERMAN_PASSIVE_PATTERN = (
    rf"\b(?:{_DE_WERDEN}[ \t]+{_DE_PASSIVE_GAP}{_DE_LOWER_PARTICIPLE}(?![ \t]+haben\b)"
    rf"|{_DE_SEIN}[ \t]+{_DE_PASSIVE_GAP}{_DE_STATE_HEAD}(?:[ \t]+worden)?"
    rf"|(?:^|(?<=[.!?] )|(?<=\n)|(?-i:(?=[a-zäöüß]))){_DE_PARTICIPLE}[ \t]+"
    rf"(?:{_DE_WERDEN}|worden(?:[ \t]+(?:{_DE_SEIN}|sei|seien))?)"
    rf"|{_DE_PAST_PASSIVE}[ \t]+(?:(?!und\b|oder\b|{_DE_PREDICATE_BOUNDARY})[^\W_]+[ \t]+){{0,14}}?"
    rf"{_DE_AMBIGUOUS_PAST_HEAD}|{_DE_AMBIGUOUS_PAST_HEAD}[ \t]+{_DE_PAST_PASSIVE}"
    rf"|{_DE_STATE_HEAD}[ \t]+(?-i:{_DE_SEIN}|sei|seien|wäre|wären))\b"
)

DUTCH_SUBJECT_PAST = r"\b(?:ik|je|jij|hij|zij|ze|wij|we|jullie|u)\s+\w{3,}(?:te|de|ten|den)\b"

# Regular tense candidates complement the curated forms; they remain heuristic.
# Captures the productive endings/auxiliary constructions of the narrative tense,
# protected against noun false positives by stop lists.
LANGUAGE_PATTERNS = {
    "de": {
        "praeteritum": [
            # Unknown weak-looking endings alone are not sufficient evidence:
            # attributive adjectives and nouns share -te/-ten morphology.
            # Perfekt/Plusquamperfekt: haben/sein + Partizip II (ge-/ver-/er-/be-/ent-/zer-/miss-…).
            r"\b(?:habe|hast|hat|haben|habt|hatte|hatten|hattet|bin|bist|ist|sind|seid|war|warst|waren|wart)\s+\w*(?:ge|ver|er|be|ent|zer|miss|hinter|wider)\w+(?:t|en)\b",
        ],
    },
    "en": {
        "praeteritum": [
            # Regular preterite (-ed/-ied); the whole-word stop list keeps
            # the listed forms (red, tired, limited) out while the regular
            # past of those bases (reduced, promised, raised) still counts.
            r"\b(?!(?:red|bed|led|wed|shed|spread|tread|disease|noise|nose|poise|promise|surprise|raise|praise|paradise|expertise|franchise|merchandise|disguise|compromise|exercise|precise|concise|advise|revise|devise|supervise|improvise|arise|house|spouse|blouse|tired|bored|scared|excited|interested|worried|pleased|sophisticated|complicated|dedicated|involved|advanced|related|detailed|limited)\b)\w{3,}(?:ied|ed)\b",
        ],
    },
    "fr": {
        "praeteritum": [
            r"\b(?!mais|jamais|frais|vrais|palais|délais|essais|succès|progrès|après|près|très)\w{3,}(?:ais|ait|aient|ions|iez)\b",
            r"\b(?:ai|as|a|avons|avez|ont|suis|es|est|sommes|êtes|sont)\s+\w{3,}(?:é|ée|és|ées|i|is|it|u|us|ut)\b",
        ],
    },
    "es": {
        "praeteritum": [
            r"\b\w{4,}(?:aba|abas|aban|ábamos)\b",
            r"\b(?!día|tía|fría|mía|alegría|policía|energía|geografía|compañía|fantasía|teoría|ironía|armonía|melodía|categoría|biografía|filosofía|batería|panadería|carnicería|peluquería|lavandería|zapatería|librería|joyería|minoría|mayoría)\w{4,}(?:ía|ías|ían|íamos)\b",
            r"\b(?:he|has|ha|hemos|habéis|han)\s+\w{3,}(?:ado|ido)\b",
        ],
    },
    "it": {
        "praeteritum": [
            r"\b(?!brava|slava|prova|nuova|cava|lava|bava|fava)\w{4,}(?:avo|avi|ava|avamo|avano|evo|evi|eva|evamo|evano|ivo|ivi|iva|ivamo|ivano)\b",
            r"\b(?:ho|hai|ha|abbiamo|avete|hanno|sono|sei|è|siamo|siete)\s+\w{3,}(?:ato|uto|ito|ati|uti|iti|ata|uta|ita|ate|ute|ite)\b",
        ],
    },
    "pt": {
        "praeteritum": [
            r"\b\w{4,}(?:ava|avas|ávamos|avam)\b",
            r"\b(?!dia|tia|fria|mia|alegria|polícia|energia|geografia|companhia|fantasia|teoria|ironia|harmonia|melodia|categoria|biografia|filosofia|bateria|padaria|sapataria|livraria|minoria|maioria)\w{4,}(?:ia|ias|íamos|iam)\b",
            r"\b(?!estou|vou|dou|sou)\w{4,}ou\b",
        ],
    },
    "nl": {
        "praeteritum": [
            DUTCH_SUBJECT_PAST,
            r"\b(?:heb|hebt|heeft|hebben|had|hadden|ben|bent|is|zijn|was|waren)\s+\w*ge\w+(?:t|d|en)\b",
        ],
    },
}


# Standard linguistic lists per language (closed word classes).
# Function: style metrics (function word ratio), tense context and extensible basis
# for further analyses. All lists are deliberately designed as open standard collections
# and can be extended per project.
LEXICON: dict[str, dict[str, list[str]]] = {
    "de": {
        "auxiliaries": [
            "sein",
            "haben",
            "werden",
            "bin",
            "bist",
            "ist",
            "sind",
            "seid",
            "war",
            "warst",
            "waren",
            "habe",
            "hast",
            "hat",
            "habt",
            "hatte",
            "hattest",
            "hatten",
            "werde",
            "wirst",
            "wird",
            "werdet",
            "wurde",
            "wurden",
        ],
        "modals": [
            "können",
            "müssen",
            "wollen",
            "sollen",
            "dürfen",
            "mögen",
            "kann",
            "kannst",
            "muss",
            "musst",
            "will",
            "willst",
            "soll",
            "sollst",
            "darf",
            "darfst",
            "mag",
            "magst",
            "konnte",
            "musste",
            "wollte",
            "sollte",
            "durfte",
            "mochte",
        ],
        "articles": [
            "der",
            "die",
            "das",
            "den",
            "dem",
            "des",
            "ein",
            "eine",
            "einen",
            "einem",
            "einer",
            "eines",
        ],
        "pronouns": [
            "ich",
            "du",
            "er",
            "sie",
            "es",
            "wir",
            "ihr",
            "mich",
            "dich",
            "sich",
            "uns",
            "euch",
            "mir",
            "dir",
            "ihm",
            "ihn",
            "ihnen",
            "mein",
            "dein",
            "sein",
            "ihre",
            "unser",
            "euer",
            "dieser",
            "diese",
            "dieses",
            "jener",
            "welcher",
            "wer",
            "was",
        ],
        "prepositions": [
            "in",
            "an",
            "auf",
            "über",
            "unter",
            "vor",
            "hinter",
            "neben",
            "zwischen",
            "mit",
            "ohne",
            "gegen",
            "für",
            "um",
            "durch",
            "von",
            "zu",
            "zur",
            "nach",
            "bei",
            "aus",
            "seit",
            "bis",
            "während",
            "wegen",
            "trotz",
            "statt",
        ],
        "conjunctions": [
            "und",
            "oder",
            "aber",
            "denn",
            "sondern",
            "weil",
            "dass",
            "wenn",
            "als",
            "ob",
            "obwohl",
            "damit",
            "sodass",
            "bevor",
            "nachdem",
            "während",
            "sobald",
            "falls",
            "doch",
        ],
        "particles": [
            "doch",
            "mal",
            "ja",
            "eben",
            "halt",
            "wohl",
            "denn",
            "eigentlich",
            "vielleicht",
            "irgendwie",
            "einfach",
            "schon",
            "noch",
            "nur",
            "auch",
        ],
        "irregular_past": [
            "ging",
            "kam",
            "sah",
            "trank",
            "sprach",
            "stand",
            "lag",
            "saß",
            "fand",
            "hieß",
            "ließ",
            "rief",
            "lief",
            "schrieb",
            "blieb",
            "gab",
            "nahm",
            "hielt",
            "zog",
            "tat",
            "bat",
            "bot",
            "fuhr",
            "flog",
            "fiel",
            "fing",
            "schlug",
            "schnitt",
            "schloss",
            "trat",
            "wuchs",
            "wusch",
            "brachte",
            "dachte",
            "kannte",
            "nannte",
            "rannte",
            "warf",
            "wies",
            "aß",
            "genoss",
            "verlor",
            "verstand",
            "verließ",
            "begann",
            "gewann",
            "stieg",
            "schien",
            "stieß",
            "griff",
        ],
    },
    "en": {
        "auxiliaries": [
            "be",
            "am",
            "is",
            "are",
            "was",
            "were",
            "been",
            "have",
            "has",
            "had",
            "do",
            "does",
            "did",
            "will",
            "would",
        ],
        "modals": [
            "can",
            "could",
            "may",
            "might",
            "must",
            "shall",
            "should",
            "ought",
            "need",
            "dare",
        ],
        "articles": ["a", "an", "the"],
        "pronouns": [
            "i",
            "you",
            "he",
            "she",
            "it",
            "we",
            "they",
            "me",
            "him",
            "her",
            "us",
            "them",
            "my",
            "your",
            "his",
            "its",
            "our",
            "their",
            "this",
            "that",
            "these",
            "those",
            "who",
            "what",
            "which",
        ],
        "prepositions": [
            "in",
            "on",
            "at",
            "by",
            "for",
            "with",
            "about",
            "against",
            "between",
            "into",
            "through",
            "during",
            "before",
            "after",
            "above",
            "below",
            "to",
            "from",
            "up",
            "down",
            "of",
            "off",
            "over",
            "under",
        ],
        "conjunctions": [
            "and",
            "or",
            "but",
            "nor",
            "for",
            "yet",
            "so",
            "because",
            "although",
            "while",
            "if",
            "when",
            "since",
            "unless",
            "until",
            "though",
        ],
        "particles": [
            "just",
            "even",
            "only",
            "still",
            "yet",
            "well",
            "actually",
            "really",
            "simply",
            "quite",
        ],
        "irregular_past": [
            "went",
            "came",
            "saw",
            "drank",
            "spoke",
            "stood",
            "sat",
            "found",
            "said",
            "left",
            "met",
            "wrote",
            "gave",
            "took",
            "held",
            "kept",
            "brought",
            "bought",
            "caught",
            "chose",
            "fell",
            "fought",
            "forgot",
            "grew",
            "heard",
            "knew",
            "made",
            "ran",
            "sang",
            "sent",
            "shut",
            "slept",
            "spent",
            "taught",
            "thought",
            "threw",
            "understood",
            "woke",
            "wore",
            "won",
        ],
    },
    "fr": {
        "auxiliaries": [
            "être",
            "avoir",
            "suis",
            "es",
            "est",
            "sommes",
            "êtes",
            "sont",
            "étais",
            "était",
            "étions",
            "étaient",
            "ai",
            "as",
            "a",
            "avons",
            "avez",
            "ont",
            "avais",
            "avait",
            "avions",
            "avaient",
        ],
        "modals": [
            "pouvoir",
            "devoir",
            "vouloir",
            "savoir",
            "peux",
            "peut",
            "pouvons",
            "peuvent",
            "dois",
            "doit",
            "devons",
            "doivent",
            "veux",
            "veut",
            "voulons",
            "veulent",
            "sais",
            "sait",
            "savons",
            "savent",
        ],
        "articles": ["le", "la", "les", "un", "une", "des", "du", "au", "aux"],
        "pronouns": [
            "je",
            "tu",
            "il",
            "elle",
            "on",
            "nous",
            "vous",
            "ils",
            "elles",
            "me",
            "te",
            "se",
            "lui",
            "leur",
            "moi",
            "toi",
            "mon",
            "ma",
            "mes",
            "ton",
            "ta",
            "tes",
            "son",
            "sa",
            "ses",
            "notre",
            "votre",
            "ce",
            "cette",
            "ces",
            "qui",
            "que",
            "quoi",
        ],
        "prepositions": [
            "à",
            "de",
            "en",
            "dans",
            "sur",
            "sous",
            "avec",
            "sans",
            "pour",
            "par",
            "vers",
            "chez",
            "entre",
            "contre",
            "depuis",
            "pendant",
            "avant",
            "après",
            "devant",
            "derrière",
        ],
        "conjunctions": [
            "et",
            "ou",
            "mais",
            "car",
            "donc",
            "or",
            "ni",
            "que",
            "quand",
            "comme",
            "si",
            "parce",
            "lorsque",
            "puisque",
            "quoique",
        ],
        "particles": [
            "bien",
            "même",
            "encore",
            "déjà",
            "toujours",
            "jamais",
            "surtout",
            "peut-être",
            "vraiment",
            "simplement",
        ],
        "irregular_past": [
            "fus",
            "fut",
            "furent",
            "eut",
            "eurent",
            "alla",
            "allèrent",
            "fit",
            "firent",
            "dit",
            "dirent",
            "prit",
            "prirent",
            "vit",
            "virent",
            "vint",
            "vinrent",
            "sut",
            "surent",
            "put",
            "purent",
            "voulut",
            "dut",
        ],
    },
    "es": {
        "auxiliaries": [
            "ser",
            "estar",
            "haber",
            "tener",
            "soy",
            "eres",
            "es",
            "somos",
            "sois",
            "son",
            "estoy",
            "estás",
            "está",
            "estamos",
            "estáis",
            "están",
            "he",
            "has",
            "ha",
            "hemos",
            "habéis",
            "han",
            "tengo",
            "tienes",
            "tiene",
            "tenemos",
            "tienen",
            "era",
            "estaba",
            "había",
            "tenía",
        ],
        "modals": [
            "poder",
            "deber",
            "querer",
            "saber",
            "puedo",
            "puede",
            "podemos",
            "pueden",
            "debo",
            "debe",
            "debemos",
            "deben",
            "quiero",
            "quiere",
            "queremos",
            "quieren",
            "sé",
            "sabe",
            "sabemos",
            "saben",
        ],
        "articles": ["el", "la", "los", "las", "un", "una", "unos", "unas", "lo"],
        "pronouns": [
            "yo",
            "tú",
            "él",
            "ella",
            "nosotros",
            "vosotros",
            "ellos",
            "ellas",
            "me",
            "te",
            "se",
            "le",
            "les",
            "nos",
            "os",
            "mi",
            "mis",
            "tu",
            "tus",
            "su",
            "sus",
            "este",
            "esta",
            "estos",
            "estas",
            "ese",
            "esa",
            "aquel",
            "quien",
            "que",
        ],
        "prepositions": [
            "a",
            "de",
            "en",
            "por",
            "para",
            "con",
            "sin",
            "sobre",
            "bajo",
            "entre",
            "hacia",
            "hasta",
            "desde",
            "durante",
            "contra",
            "según",
            "tras",
            "ante",
            "al",
            "del",
        ],
        "conjunctions": [
            "y",
            "o",
            "u",
            "pero",
            "sino",
            "porque",
            "aunque",
            "mientras",
            "si",
            "cuando",
            "como",
            "pues",
            "ni",
        ],
        "particles": [
            "ya",
            "aún",
            "todavía",
            "solo",
            "sólo",
            "también",
            "tampoco",
            "quizá",
            "quizás",
            "realmente",
            "simplemente",
        ],
        "irregular_past": [
            "fui",
            "fue",
            "fueron",
            "estuve",
            "estuvo",
            "tuve",
            "tuvo",
            "hice",
            "hizo",
            "dije",
            "dijo",
            "vi",
            "vio",
            "supe",
            "supo",
            "pude",
            "pudo",
            "quise",
            "quiso",
            "vine",
            "vino",
            "puse",
            "puso",
            "di",
            "dio",
            "traje",
            "trajo",
            "llegué",
            "llegó",
        ],
    },
    "it": {
        "auxiliaries": [
            "essere",
            "avere",
            "sono",
            "sei",
            "è",
            "siamo",
            "siete",
            "ero",
            "eri",
            "era",
            "eravamo",
            "erano",
            "ho",
            "hai",
            "ha",
            "abbiamo",
            "avete",
            "hanno",
            "avevo",
            "aveva",
            "avevamo",
            "avevano",
        ],
        "modals": [
            "potere",
            "dovere",
            "volere",
            "sapere",
            "posso",
            "può",
            "possiamo",
            "possono",
            "devo",
            "deve",
            "dobbiamo",
            "devono",
            "voglio",
            "vuole",
            "vogliamo",
            "vogliono",
            "so",
            "sa",
            "sappiamo",
            "sanno",
        ],
        "articles": ["il", "lo", "la", "i", "gli", "le", "un", "uno", "una"],
        "pronouns": [
            "io",
            "tu",
            "lui",
            "lei",
            "noi",
            "voi",
            "loro",
            "mi",
            "ti",
            "si",
            "ci",
            "vi",
            "lo",
            "la",
            "li",
            "le",
            "mio",
            "mia",
            "tuo",
            "tua",
            "suo",
            "sua",
            "nostro",
            "vostro",
            "questo",
            "questa",
            "quello",
            "quella",
            "chi",
            "che",
        ],
        "prepositions": [
            "di",
            "a",
            "da",
            "in",
            "con",
            "su",
            "per",
            "tra",
            "fra",
            "senza",
            "sotto",
            "sopra",
            "verso",
            "contro",
            "durante",
            "dopo",
            "prima",
            "nel",
            "nello",
            "nella",
            "nei",
            "negli",
            "nelle",
            "nell'",
            "nell’",
            "del",
            "dello",
            "della",
            "dei",
            "degli",
            "delle",
            "dell'",
            "dell’",
            "al",
            "allo",
            "alla",
            "ai",
            "agli",
            "alle",
            "all'",
            "all’",
            "dal",
            "dallo",
            "dalla",
            "dai",
            "dagli",
            "dalle",
            "dall'",
            "dall’",
            "sul",
            "sullo",
            "sulla",
            "sui",
            "sugli",
            "sulle",
            "sull'",
            "sull’",
            "col",
            "coi",
        ],
        "conjunctions": [
            "e",
            "o",
            "ma",
            "perché",
            "siccome",
            "mentre",
            "se",
            "quando",
            "come",
            "dunque",
            "quindi",
            "né",
        ],
        "particles": [
            "già",
            "ancora",
            "solo",
            "anche",
            "neanche",
            "forse",
            "davvero",
            "proprio",
            "semplicemente",
        ],
        "irregular_past": [
            "fui",
            "fu",
            "furono",
            "ebbi",
            "ebbe",
            "andai",
            "andò",
            "feci",
            "fece",
            "dissi",
            "disse",
            "vidi",
            "vide",
            "seppi",
            "seppe",
            "potei",
            "poté",
            "volli",
            "volle",
            "dovetti",
            "dovette",
            "venni",
            "venne",
            "misi",
            "mise",
            "diedi",
            "diede",
        ],
    },
    "pt": {
        "auxiliaries": [
            "ser",
            "estar",
            "ter",
            "haver",
            "sou",
            "és",
            "é",
            "somos",
            "são",
            "estou",
            "está",
            "estamos",
            "estão",
            "tenho",
            "tem",
            "temos",
            "têm",
            "era",
            "estava",
            "tinha",
            "havia",
        ],
        "modals": [
            "poder",
            "dever",
            "querer",
            "saber",
            "posso",
            "pode",
            "podemos",
            "podem",
            "devo",
            "deve",
            "devemos",
            "devem",
            "quero",
            "quer",
            "queremos",
            "querem",
            "sei",
            "sabe",
            "sabemos",
            "sabem",
        ],
        "articles": ["o", "a", "os", "as", "um", "uma", "uns", "umas"],
        "pronouns": [
            "eu",
            "tu",
            "ele",
            "ela",
            "nós",
            "vós",
            "eles",
            "elas",
            "me",
            "te",
            "se",
            "lhe",
            "nos",
            "vos",
            "meu",
            "minha",
            "teu",
            "tua",
            "seu",
            "sua",
            "este",
            "esta",
            "esse",
            "essa",
            "aquele",
            "quem",
            "que",
        ],
        "prepositions": [
            "a",
            "de",
            "em",
            "por",
            "para",
            "com",
            "sem",
            "sobre",
            "sob",
            "entre",
            "até",
            "desde",
            "durante",
            "contra",
            "após",
            "no",
            "na",
            "nos",
            "nas",
            "do",
            "da",
            "dos",
            "das",
            "ao",
            "à",
            "aos",
            "às",
            "pelo",
            "pela",
            "pelos",
            "pelas",
            "num",
            "numa",
            "nuns",
            "numas",
            "dum",
            "duma",
            "duns",
            "dumas",
            "deste",
            "desta",
            "destes",
            "destas",
            "desse",
            "dessa",
            "desses",
            "dessas",
            "daquele",
            "daquela",
            "daqueles",
            "daquelas",
            "neste",
            "nesta",
            "nestes",
            "nestas",
            "nesse",
            "nessa",
            "nesses",
            "nessas",
            "naquele",
            "naquela",
            "naqueles",
            "naquelas",
        ],
        "conjunctions": [
            "e",
            "ou",
            "mas",
            "porque",
            "embora",
            "enquanto",
            "se",
            "quando",
            "como",
            "pois",
            "nem",
        ],
        "particles": [
            "já",
            "ainda",
            "só",
            "também",
            "tampouco",
            "talvez",
            "realmente",
            "simplesmente",
            "mesmo",
        ],
        "irregular_past": [
            "fui",
            "foi",
            "foram",
            "estive",
            "esteve",
            "tive",
            "teve",
            "fiz",
            "fez",
            "disse",
            "vi",
            "viu",
            "soube",
            "pude",
            "pôde",
            "quis",
            "vim",
            "veio",
            "pus",
            "pôs",
            "dei",
            "deu",
            "trouxe",
        ],
    },
    "nl": {
        "auxiliaries": [
            "zijn",
            "hebben",
            "worden",
            "ben",
            "bent",
            "is",
            "was",
            "waren",
            "heb",
            "hebt",
            "heeft",
            "had",
            "hadden",
            "word",
            "wordt",
            "werden",
            "werd",
        ],
        "modals": [
            "kunnen",
            "moeten",
            "willen",
            "mogen",
            "zullen",
            "kan",
            "kunt",
            "moet",
            "wil",
            "wilt",
            "mag",
            "zal",
            "kon",
            "konden",
            "moest",
            "moesten",
            "wilde",
            "wilden",
            "mocht",
            "mochten",
            "zou",
            "zouden",
        ],
        "articles": ["de", "het", "een"],
        "pronouns": [
            "ik",
            "je",
            "jij",
            "hij",
            "zij",
            "ze",
            "wij",
            "we",
            "jullie",
            "mij",
            "me",
            "hem",
            "haar",
            "ons",
            "hen",
            "hun",
            "mijn",
            "jouw",
            "zijn",
            "onze",
            "deze",
            "dit",
            "die",
            "dat",
            "wie",
            "wat",
        ],
        "prepositions": [
            "in",
            "op",
            "aan",
            "bij",
            "met",
            "zonder",
            "voor",
            "na",
            "van",
            "tot",
            "door",
            "over",
            "onder",
            "tussen",
            "tegen",
            "tijdens",
            "naar",
        ],
        "conjunctions": [
            "en",
            "of",
            "maar",
            "want",
            "omdat",
            "als",
            "toen",
            "terwijl",
            "hoewel",
            "zodat",
            "noch",
        ],
        "particles": [
            "al",
            "nog",
            "wel",
            "eens",
            "even",
            "toch",
            "maar",
            "juist",
            "eigenlijk",
            "misschien",
            "gewoon",
        ],
        "irregular_past": [
            "ging",
            "gingen",
            "kwam",
            "kwamen",
            "zag",
            "zagen",
            "dronk",
            "dronken",
            "at",
            "aten",
            "stond",
            "stonden",
            "zat",
            "zaten",
            "lag",
            "lagen",
            "vond",
            "vonden",
            "zei",
            "zeiden",
            "liet",
            "lieten",
            "schreef",
            "schreven",
            "gaf",
            "gaven",
            "nam",
            "namen",
            "hield",
            "hielden",
            "trok",
            "trokken",
            "deed",
            "deden",
            "bleef",
            "bleven",
            "werd",
            "werden",
        ],
    },
}


# Metric and UI labels of the dashboard (dashboard follows the configured language)
# Help texts for tooltips (abbreviations, technical terms, actions).
# de/en complete; other languages fall back to English.
# Style-pattern data for the self-calibrating style fingerprint (register-neutral).
# All patterns are curated, transparent heuristics: markers/suffixes per language
# are documented, comparable within one language only, and degrade gracefully
# (empty for 'generic'). Not prescriptive – they describe, the author judges.
# Nominal endings include listed number variants, not a lemmatizer or POS tagger.
FIRST_PERSON_PLURAL = {
    "de": ("wir",), "en": ("we",), "fr": ("nous",), "es": ("nosotros", "nosotras"),
    "it": ("noi",), "pt": ("nós",), "nl": ("wij", "we"),
}

STYLE_DATA: dict[str, dict[str, Any]] = {
    "de": {
        "first_person_starters": ["ich"],
        "passive_regex": GERMAN_PASSIVE_PATTERN,
        "nominal_suffixes": [
            "ung",
            "heit",
            "keit",
            "nis",
            "schaft",
            "tion",
            "ität",
            "tät",
            "ismus",
            "erei",
            "ling",
            "ion",
            "ik",
            "ur",
            "ungen", "heiten", "keiten", "nisse", "nissen", "schaften",
            "tionen", "itäten", "täten", "ismen", "ereien", "linge", "lingen",
            "ionen", "iken", "uren",
        ],
        "adjective_suffixes": [
            "lich",
            "ig",
            "isch",
            "sam",
            "bar",
            "haft",
            "los",
            "mäßig",
            "voll",
            "frei",
            "arm",
            "reich",
            "iv",
            "al",
        ],
        "sensory_regex": (
            r"\b(?:"
            r"dröhn\w*|knall\w*|hall\w*|schall\w*|klirr\w*|zisch\w*|summ\w*|flüster\w*|"
            # Keep Schrei and schreit, excluding schreiben and schreiten.
            r"schrei(?!b|te)\w*|rausch\w*|krach\w*|klang\w*|polter\w*|stöhn\w*|wimmer\w*|piep\w*|"
            r"quietsch\w*|knack\w*|brüll\w*|"
            r"blitz\w*|funkel\w*|leucht\w*|glänz\w*|flacker\w*|schimmer\w*|strahl\w*|"
            r"dämmer\w*|glimm\w*|düster\w*|schatten\w*|blend\w*|erstrahl\w*|"
            r"frost\w*|kält\w*|hitz\w*|feucht\w*|nass\w*|klamm\w*|eisig\w*|schwitz\w*|"
            r"glatt\w*|rauh\w*|brenn\w*|kratz\w*|zitter\w*|pulsier\w*|stechend\w*|drückend\w*|"
            r"geruch\w*|gestank\w*|duft\w*|stink\w*|dampf\w*|qualm\w*|schwefel\w*|"
            r"beißend\w*|muffig\w*|faulig\w*|aroma\w*|süßlich\w*|bitter\w*|salzig\w*|sauer\w*"
            r")\b"
        ),
    },
    "en": {
        "first_person_starters": ["i"],
        "passive_regex": ENGLISH_PASSIVE_PATTERN,
        "nominal_suffixes": [
            "tion",
            "sion",
            "ment",
            "ness",
            "ity",
            "ism",
            "ship",
            "ance",
            "ence",
            "hood",
            "dom",
            "th",
            "tions", "sions", "ments", "nesses", "ities", "isms", "ships",
            "ances", "ences", "hoods", "doms", "ths",
        ],
        "adjective_suffixes": ["ous", "ful", "less", "able", "ible", "ive", "ish"],
        "sensory_regex": (
            r"\b(?:"
            r"roar\w*|bang\w*|clang\w*|hiss\w*|buzz\w*|whisper\w*|scream\w*|screech\w*|"
            r"shout\w*|rustle\w*|groan\w*|whimper\w*|rattle\w*|snap\w*|thud\w*|hum(?:s|med|ming)?|"
            r"gleam\w*|glow\w*|flash\w*|spark\w*|glimmer\w*|flicker\w*|shimmer\w*|glare\w*|"
            r"shadow\w*|blaze\w*|dazzl\w*|"
            r"frost\w*|chill\w*|heat\w*|damp\w*|wet\w*|clammy\w*|icy\w*|sweat\w*|"
            r"smooth\w*|rough\w*|burn\w*|shiver\w*|tingl\w*|prickl\w*|searing\w*|"
            r"scent\w*|stench\w*|odor\w*|reek\w*|smell\w*|fume\w*|smoke\w*|sulfur\w*|"
            r"acrid\w*|musty\w*|putrid\w*|fragran\w*|sweet\w*|bitter\w*|salty\w*|sour(?!c)\w*"
            r")\b"
        ),
    },
    "fr": {
        "first_person_starters": ["je", "j"],
        "passive_regex": (
            r"\b(?:est|sont|était|étaient|fut|furent|été|sera|seront)\s+"
            r"(?:\w{2,}(?:é|ée|és|ées)|\w{3,}(?:i|is|it|u|us|ut)"
            r"|(?:écrit|fait|dit|mis|pris|vu|ouvert|offert|couvert|construit|"
            r"détruit|produit|conduit|lu|su|reçu|aperçu|connu|vendu|rendu|"
            r"entendu|perdu)(?:e|es|s)?)\b"
        ),
        "nominal_suffixes": [
            "tion",
            "sion",
            "ment",
            "té",
            "ité",
            "isme",
            "ance",
            "ence",
            "age",
            "eur",
            "esse",
            "tions", "sions", "ments", "tés", "ités", "ismes", "ances",
            "ences", "ages", "eurs", "esses",
        ],
        "adjective_suffixes": [
            "eux",
            "euse",
            "ique",
            "able",
            "ible",
            "el",
            "elle",
            "aire",
            "if",
            "ive",
        ],
        "sensory_regex": (
            r"\b(?:"
            r"vromb\w*|griff\w*|grond\w*|claqu\w*|siffl\w*|bourdonn\w*|chuchot\w*|murmur\w*|"
            r"cri\w*|hurl\w*|fracas\w*|tint\w*|gémir\w*|gémit\w*|sanglot\w*|cliquet\w*|grinc\w*|"
            r"brill\w*|étincel\w*|luir\w*|luit\w*|scintill\w*|éclair\w*|lueur\w*|flamb\w*|"
            r"ombr\w*|sombr\w*|obscur\w*|ténèbr\w*|ébloui\w*|rayonn\w*|miroit\w*|"
            r"froid\w*|chaud\w*|chaleur\w*|brûl\w*|gel\w*|glacé\w*|glac\w*|humide\w*|moit\w*|"
            r"frissonn\w*|trembl\w*|picot\w*|rugueux\w*|lisse\w*|poisseux\w*|"
            r"odeur\w*|parfum\w*|sentir\w*|puant\w*|puanteur\w*|arôme\w*|fumée\w*|soufre\w*|"
            r"âcre\w*|rance\w*|sucré\w*|amer\w*|amère\w*|salé\w*|acid\w*|aigre\w*"
            r")\b"
        ),
    },
    "es": {
        "first_person_starters": ["yo"],
        "passive_regex": (
            r"\b(?:es|son|era|eran|fue|fueron|será|serán|sido)\s+"
            r"(?:\w{2,}(?:ad[oa]|id[oa]|íd[oa])s?"
            r"|(?:escrit|hech|vist|dich|puest|abiert|rot|vuelt|cubiert|resuelt)[oa]s?)\b"
        ),
        "nominal_suffixes": [
            "ción",
            "sión",
            "miento",
            "dad",
            "tad",
            "ismo",
            "ancia",
            "encia",
            "ura",
            "eza",
            "ciones", "siones", "mientos", "dades", "tades", "ismos",
            "ancias", "encias", "uras", "ezas",
        ],
        "adjective_suffixes": [
            "oso",
            "osa",
            "ico",
            "ica",
            "ivo",
            "iva",
            "able",
            "ible",
            "ante",
            "ente",
        ],
        "sensory_regex": (
            r"\b(?:"
            r"rugi\w*|rugid\w*|estruend\w*|estall\w*|silb\w*|zumb\w*|susurr\w*|murmur\w*|"
            r"grit\w*|chill\w*|estrépit\w*|crujid\w*|gemid\w*|solloz\w*|chirrid\w*|retumb\w*|"
            r"brill\w*|destell\w*|respland\w*|relámpag\w*|centell\w*|fulgor\w*|sombr\w*|"
            r"tiniebl\w*|oscur\w*|deslumbr\w*|titil\w*|parpade\w*|"
            r"frí\w*|calor\w*|ardor\w*|ardient\w*|quem\w*|helad\w*|escarch\w*|húmed\w*|mojad\w*|"
            r"estremec\w*|tembl\w*|tirit\w*|ásper\w*|suav\w*|punzant\w*|palpit\w*|"
            r"olor\w*|arom\w*|fraganci\w*|apest\w*|hedor\w*|pestilenc\w*|humo\w*|azufre\w*|"
            r"acre\w*|dulz\w*|amarg\w*|salad\w*|agri\w*|ácid\w*"
            r")\b"
        ),
    },
    "it": {
        "first_person_starters": ["io"],
        "passive_regex": (
            r"\b(?:è|sono|era|erano|fu|furono|sarà|saranno|stat[oaie])\s+"
            r"(?!stat[oaie]\b)(?:\w{2,}(?:at[oaie]|ut[oaie]|it[oaie])"
            r"|(?:scritt|fatt|dett|vist|mess|pres|apert|chius|rott|lett|"
            r"scelt|pers|res|offert|copert|scopert|prodott|condott)[oaie])\b"
        ),
        "nominal_suffixes": [
            "zione",
            "sione",
            "mento",
            "ità",
            "ismo",
            "anza",
            "enza",
            "ura",
            "tà",
            "ezza",
            "zioni", "sioni", "menti", "ismi", "anze", "enze", "ure", "ezze",
        ],
        "adjective_suffixes": [
            "oso",
            "osa",
            "ico",
            "ica",
            "ivo",
            "iva",
            "abile",
            "ibile",
            "ante",
            "ente",
        ],
        "sensory_regex": (
            r"\b(?:"
            r"romb\w*|boat\w*|fragor\w*|fischi\w*|ronz\w*|sussurr\w*|bisbigli\w*|grid\w*|"
            r"url\w*|strill\w*|rimbomb\w*|scricchiol\w*|gemito\w*|gemit\w*|singhiozz\w*|strident\w*|"
            r"brill\w*|scintill\w*|luccic\w*|baglior\w*|lampeggi\w*|folgore\w*|ombr\w*|"
            r"tenèbr\w*|oscur\w*|abbagli\w*|luce\w*|sfavill\w*|chiaror\w*|"
            r"fredd\w*|calor\w*|caldo\w*|ardent\w*|bruci\w*|gel\w*|ghiacci\w*|umid\w*|bagnat\w*|"
            r"brivid\w*|trem\w*|pungent\w*|ruvid\w*|lisci\w*|viscid\w*|"
            r"odor\w*|profum\w*|puzz\w*|lezzo\w*|fetor\w*|fum\w*|zolfo\w*|acri\w*|aspr\w*|"
            r"dolciastr\w*|amar\w*|salat\w*|acid\w*"
            r")\b"
        ),
    },
    "pt": {
        "first_person_starters": ["eu"],
        "passive_regex": (
            r"\b(?:é|são|era|eram|foi|foram|será|serão|sido)\s+"
            r"(?:\w{2,}(?:ad[oa]|id[oa])s?"
            r"|(?:escrit|feit|dit|vist|post|abert|cobert|descobert|impress|"
            r"aceit|pag|pres|mort|ocult|lid|rot)[oa]s?|entregues?)\b"
        ),
        "nominal_suffixes": [
            "ção",
            "são",
            "mento",
            "dade",
            "ismo",
            "ância",
            "ência",
            "ura",
            "eza",
            "ções", "sões", "mentos", "dades", "ismos", "âncias", "ências",
            "uras", "ezas",
        ],
        "adjective_suffixes": [
            "oso",
            "osa",
            "ico",
            "ica",
            "ivo",
            "iva",
            "ável",
            "ível",
            "ante",
            "ente",
        ],
        "sensory_regex": (
            r"\b(?:"
            r"rugid\w*|estondo\w*|estrond\w*|estalo\w*|assobi\w*|sussurr\w*|murmur\w*|grit\w*|"
            r"berr\w*|zunid\w*|zumb\w*|rangid\w*|gemi\w*|soluço\w*|eco\w*|"
            r"brilh\w*|cintil\w*|reluz\w*|clarão\w*|faísc\w*|fulgor\w*|sombr\w*|escur\w*|"
            r"trev\w*|ofusc\w*|vislumbr\w*|respland\w*|"
            r"fri\w*|calor\w*|quent\w*|ardor\w*|queim\w*|gelad\w*|gead\w*|úmid\w*|molhad\w*|"
            r"arrepi\w*|trem\w*|ásper\w*|suav\w*|pungent\w*|latej\w*|"
            r"cheir\w*|odor\w*|perfum\w*|arom\w*|fed\w*|fedor\w*|fumaç\w*|enxofre\w*|acre\w*|"
            r"adoci\w*|amarg\w*|salgad\w*|azed\w*|ácid\w*"
            r")\b"
        ),
    },
    "nl": {
        "first_person_starters": ["ik"],
        "passive_regex": DUTCH_PASSIVE_PATTERN,
        "nominal_suffixes": [
            "heid",
            "ing",
            "nis",
            "schap",
            "isme",
            "tie",
            "teit",
            "atie",
            "dom",
            "heden", "ingen", "nissen", "schappen", "ismen", "ties", "tieën",
            "teiten", "aties", "atieën", "dommen",
        ],
        "adjective_suffixes": ["lijk", "ig", "isch", "baar", "loos", "vol", "achtig"],
        "sensory_regex": (
            r"\b(?:"
            r"dreun\w*|knal\w*|galm\w*|sis\w*|zoem\w*|fluister\w*|schreeuw\w*|brul\w*|"
            r"kreet\w*|ruis\w*|kraak\w*|piep\w*|kreun\w*|gejank\w*|geritsel\w*|"
            r"flits\w*|fonkel\w*|glans\w*|glinster\w*|schitter\w*|gloei\w*|flakker\w*|glim\w*|"
            r"donker\w*|duister\w*|schaduw\w*|schemer\w*|verblind\w*|"
            r"kou\w*|koud\w*|hitte\w*|heet\w*|warm\w*|brand\w*|ijzig\w*|vorst\w*|klam\w*|"
            r"vochtig\w*|nat(?:te|ter|tere|st|ste|heid)?|riller\w*|bever\w*|trill\w*|stekend\w*|ruw\w*|glad\w*|"
            r"geur\w*|stank\w*|ruik\w*|stink\w*|walm\w*|rook\w*|zwavel\w*|aroma\w*|"
            r"doordringend\w*|zoet\w*|bitter\w*|zout\w*|zuur\w*"
            r")\b"
        ),
    },
    "generic": {
        "first_person_starters": [],
        "passive_regex": "",
        "nominal_suffixes": [],
        "adjective_suffixes": [],
    },
}


# Named language-specific readability coefficient sets; arithmetic checks do not
# validate reader comprehension or the original calibration (docs/STABILITY.md).
# Flesch-type: score = constant - asl_coef * ASL - asw_coef * ASW (unclipped; higher = easier).
class ReadabilityFormula(TypedDict):
    """Coefficients of one named Flesch-type adaptation."""

    variant: str
    name: str
    constant: float
    asl_coef: float
    asw_coef: float
    long_word_min: int


# LIX uses words longer than six characters across the supported profiles.
LIX_LONG_WORD_MIN = 6

READABILITY: dict[str, ReadabilityFormula] = {
    "de": {
        "variant": "Amstad",
        "name": "Flesch Reading Ease (Amstad)",
        "constant": 180.0,
        "asl_coef": 1.0,
        "asw_coef": 58.5,
        "long_word_min": LIX_LONG_WORD_MIN,
    },
    "en": {
        "variant": "Flesch",
        "name": "Flesch Reading Ease",
        "constant": 206.835,
        "asl_coef": 1.015,
        "asw_coef": 84.6,
        "long_word_min": LIX_LONG_WORD_MIN,
    },
    "fr": {
        "variant": "Kandel-Moles",
        "name": "Flesch-Kandel-Moles",
        "constant": 207.0,
        "asl_coef": 1.015,
        "asw_coef": 73.6,
        "long_word_min": LIX_LONG_WORD_MIN,
    },
    "es": {
        "variant": "Szigriszt-Pazos",
        "name": "INFLESZ (Szigriszt-Pazos)",
        "constant": 206.835,
        "asl_coef": 1.0,
        "asw_coef": 62.35,
        "long_word_min": LIX_LONG_WORD_MIN,
    },
    "it": {
        "variant": "Franchina-Vacca",
        "name": "Flesch-Vacca-Franchina",
        "constant": 217.0,
        "asl_coef": 1.3,
        "asw_coef": 60.0,
        "long_word_min": LIX_LONG_WORD_MIN,
    },
    "pt": {
        "variant": "Martins",
        "name": "Flesch (Martins et al.)",
        "constant": 248.835,
        "asl_coef": 1.015,
        "asw_coef": 84.6,
        "long_word_min": LIX_LONG_WORD_MIN,
    },
    "nl": {
        "variant": "Douma",
        "name": "Flesch-Douma",
        "constant": 206.84,
        "asl_coef": 0.93,
        "asw_coef": 77.0,
        "long_word_min": LIX_LONG_WORD_MIN,
    },
    "generic": {
        "variant": "Flesch",
        "name": "Flesch Reading Ease",
        "constant": 206.835,
        "asl_coef": 1.015,
        "asw_coef": 84.6,
        "long_word_min": LIX_LONG_WORD_MIN,
    },
}


# Group captions for the dashboard KPI grid (scope · rhythm · language · lexis · style).
# Style-layer legend, per-layer guidance and heatmap affordances.
# Cross-cutting UI strings (load hints, onboarding).
