# Offline manuscript analysis: compare four tools on the same passage

Start with the question you need to answer about the manuscript. Grammar checking, corpus patterns and chapter comparison are different jobs, so choose the tool for that task and try the same passage before committing to a workflow.

**Short answer:** Check the same repeated word in each tool and return to its occurrences in the draft. Lixity connects passage evidence to comparisons of chapters and saved versions.

[Werkzeugvergleich auf Deutsch](manuskriptanalyse-werkzeuge.html)

Updated 9 December 2026

<a id="same-passage"></a>

## Try the same passage in four tools

We ran the passage exercise in Lixity and novelWriter. For ProWritingAid and AutoCrit, the steps below come from the vendors’ documentation. The edition table is a separate documentation review.

Open the [English scene draft](../sandbox/index.html?lang=en&preset=rough-draft-en) and use the same passage in each tool. Find `hall`, check whether you can open all three occurrences in context, and decide whether the repetition helps orient the reader.

- **Lixity** Select the scene draft in the browser exercise, then choose **hall ×3** to highlight all three occurrences. In the [Warehouse 4 chapter comparison](first-look.html#contrast), open the counted sentences behind the chapter result. The exercise uses simpler rules than the manuscript workspace. [Open exercise](../sandbox/index.html?lang=en&preset=rough-draft-en)

- **ProWritingAid** Open the Echoes report under Repeats and inspect any highlighted instances. Distance, phrase length and frequency settings affect what the report highlights. [Documented workflow](https://help.prowritingaid.com/article/296-getting-started-with-prowritingaid)

- **AutoCrit** Open Repeated Words and inspect nearby occurrences. The documented report groups nearby repetition. Word Frequency answers the separate question of how often a word appears across a manuscript. [Documented workflow](https://help.autocrit.com/en/articles/4052492-repeated-words)

- **novelWriter** Search for the literal word in the editor or across the project and open a match in context. This route locates occurrences of the word you entered. [Documented workflow](https://novelwriter.io/docs/user_interface/main_window.html#project-search)

On 30 November 2026, the Lixity exercise surfaced **hall** three times automatically. In novelWriter 2026.3, a whole-word project search returned the same three matches, and the first result opened with the word selected in the editor. Both tools also returned three matches for **want** in the [public-domain Austen excerpt](../sandbox/index.html?lang=en&preset=pride-prejudice). These runs verified the reported matches. Comparable task times are unavailable. [Methods](https://github.com/mfahsold/lixity/blob/main/docs/METHODS.md) · [Measurement limits](https://github.com/mfahsold/lixity/blob/main/docs/STABILITY.md)

![Three occurrences of hall highlighted in the Lixity exercise](../assets/comparison/lixity-hall-matches.png)

*The exercise highlights the repeated word in the scene.*

![Three occurrences of hall in novelWriter project search](../assets/comparison/novelwriter-search.png)

*novelWriter project search gives a context snippet for each match.*

<a id="open-source"></a>

## Open-source tools for a book project

- **Lixity** brings Markdown writing, passage-level analysis and research dossiers into one local project. Draft a scene, compare chapters or saved versions, reopen the retained source behind a passage and export a PDF or reading website. [Follow the worked example](#lixity)

- **novelWriter** organizes a draft into separate scene and chapter files. Assemble them into a manuscript and export it as DOCX or Markdown, among other formats. [Building a manuscript in novelWriter](https://novelwriter.io/docs/user_interface/manuscript.html)

- **Zotero with LibreOffice Writer** suits books that require dynamic citations and a bibliography or a DOCX handoff. Lixity's research links connect evidence to passages, and its reading exports are PDF and web. Use a separate export tool for DOCX or EPUB. [Zotero word processor integration](https://www.zotero.org/support/word_processor_integration)

<a id="side-by-side"></a>

## Side-by-side task and edition comparison

Licensing, pricing and feature scope checked against each vendor’s public documentation (verified December 2026; check vendor pages for current regional taxes or seasonal discounts).

| Tool | Offline / local-first | Chapter-vs-manuscript drift | Source & claim dossiers | License & pricing (verified Dec 2026) | Complementary use with Lixity |
| --- | --- | --- | --- | --- | --- |
| **Lixity** | Yes (local engine, files and exports; optional external speech service only if configured) | Yes (self-calibrating chapter corridor + saved-version diffs linked to passages) | Yes (retained source revisions, claims, decisions and dossier PDFs) | Open source (`AGPL-3.0-or-later`), free for writing, research and self-publishing; commercial license available | Primary local revision and research workspace, or companion via Markdown / `.docx` chapter import. |
| **[Papyrus](https://papyrus.de/pricing)** (v12, formerly Papyrus Autor) | Local desktop app (Windows, macOS; periodic online license check) | Style & readability analysis plus chapter chart against document average | Integrated organizer, character sheets and Thinkboard (no versioned source archive) | One-time purchase. German price list: €349 full (up to 3 devices), €279 Education, €149 upgrade. The [US price list](https://papyrus.de/en/pricing) shows US$349 full and US$279 Education. Free trial. | Keep Papyrus for German/English drafting and Duden grammar; import chapters into Lixity for chapter-drift corridors or versioned source dossiers. |
| **[ProWritingAid](https://prowritingaid.com/pricing)** | No (cloud analysis requires internet access) | 25+ grammar, style and echoes reports; optional AI chapter/manuscript critiques | No (focused on line editing and critiques) | Free tier. Euro price list: Premium €30/month, €120/year or €399 one-time; Premium Pro €36/month, €144/year or €699 one-time. | Use for English grammar/spelling and line-level rephrasing; use Lixity locally for chapter comparisons and retained evidence. |
| **[AutoCrit](https://www.autocrit.com/pricing/)** | No (web platform requires internet access) | 25+ fiction reports (Repeated Words, Pacing, Dialogue) + genre/bestseller benchmarks | Digital noteboards and planning cards (no versioned source archive) | Free tier (selected tools). Pro US$30/month or US$180/year (US$15/month billed annually). | Use for English fiction benchmarks and workshops; use Lixity for offline multilingual analysis and source traceability. |
| **[novelWriter](https://novelwriter.io/)** | Yes (local plain-text/Markdown project files on Linux, macOS, Windows) | Project search, word counts and outline stats (no statistical style-drift suite) | Structured character, plot and world notes with cross-references | Free and open source (`GPL-3.0`); optional donations | Draft scenes and assemble DOCX/Markdown in novelWriter; export a copy into Lixity for style drift and revision diffs. |

<a id="families"></a>

## Choose a tool by task

| Your task | Examples to evaluate | What to try |
| --- | --- | --- |
| Polish sentences or review an entire draft | [ProWritingAid](https://help.prowritingaid.com/article/318-what-is-manuscript-analysis), [AutoCrit](https://www.autocrit.com/story-analyzer-plus/), [Papyrus](https://papyrus.de/features/style-analysis) | Open a passage-level suggestion and review the same issue across the book. |
| Draft and organize chapters | [Scrivener](https://www.literatureandlatte.com/scrivener/overview), [Papyrus](https://papyrus.de/) | Move a scene, compare an earlier version and export the draft. |
| Review story structure | [Fictionary](https://fictionary.co/writers-software/) | Tag a scene, inspect the arc across scenes and check the editorial notes. |
| Collaborate or keep Markdown notes | [Ellipsus](https://help.ellipsus.com/support/solutions/articles/205000067329), [Obsidian](https://obsidian.md/help/data-storage) | Use Ellipsus to review a shared draft and comments. Use Obsidian to link and read notes stored as local files. |
| Explore a collection or run a study | [AntConc](https://www.laurenceanthony.net/software/antconc/), [Voyant](https://docs.voyant-tools.org/docs/tutorial-local.html), [stylo](https://cran.r-project.org/package=stylo) | Inspect a concordance or reproduce a measurement across a collection. Voyant also offers a local server. |
| Write a draft, analyse it and review sources beside the text | [Lixity](#lixity) | Read the words behind a measurement, revisit a saved quotation and compare an edit with the previous version. |

<a id="checkers"></a>

## Grammar and style review

Use a checker for suggested corrections or feedback on clarity. AutoCrit and ProWritingAid offer reports that cover a manuscript and point to individual passages. Papyrus combines style and readability analysis with book-writing tools. Its chapter chart compares each chapter with the document average and links back to the text. Check the edition you plan to use. ProWritingAid, for example, requires internet access. [AutoCrit reports](https://help.autocrit.com/en/collections/2339242-interpreting-autocrit-results) · [ProWritingAid requirements](https://help.prowritingaid.com/article/99-what-do-i-need-to-use-prowritingaid) · [Papyrus chapter statistics](https://support.papyrusauthor.com/wiki/style-statistics/)

<a id="corpus"></a>

## Explore a collection of texts

Use a corpus tool to compare word frequencies, recurring combinations or passages across a collection. [AntConc](https://www.laurenceanthony.net/software/antconc/) and [Voyant Tools](https://voyant-tools.org/) let you examine words in context. Try a small collection first and see how you can return to the source passage.

<a id="stylometry"></a>

## Run a study from a shell or notebook

Use a statistical or language-processing package for work such as authorship attribution, vocabulary measurement or syntactic annotation. The R package [stylo](https://cran.r-project.org/package=stylo), [spaCy](https://spacy.io/) and [NLTK](https://www.nltk.org/) provide different building blocks. Run a small test with a known input, record the settings and check whether you can reproduce the result.

<a id="story"></a>

## Plan scenes and review structure

Fictionary organizes story elements by scene. Scrivener lets you arrange chapters and scenes and compare a section with an earlier snapshot. If you already draft in another app, export a chapter as `.docx`, Markdown or plain text to review a copy in Lixity. [Fictionary](https://fictionary.co/writers-software/) · [Scrivener](https://www.literatureandlatte.com/scrivener/overview) · [Import a manuscript](installation.html#first-dashboard)

<a id="assistants"></a>

## Review suggestions from an AI assistant

Before sharing a manuscript with an assistant, check the service’s features, costs and data-handling terms. Read any proposed change in context. Lixity’s chapter comparisons can help you find a passage to revisit. Open the paragraph’s measurements and line references to see what changed in the text.

<a id="lixity"></a>

## Follow a result back to the manuscript

![Lixity marks A board moved. and shows a three-word sentence count.](../screenshots/dashboard-measurement-focus.png)

*Warehouse 4 shows three words in “A board moved.” Open the passage and read what happens just before it.*

Draft or revise a scene in Lixity’s Markdown editor, then open the words behind a measurement such as sentence length, quoted words or a repeated phrase. Compare chapters using the same manuscript as a reference, or compare an edit with the saved version under the same settings. Use what you notice to decide where to read next. [Methods and limits](interpretation.html)

When the background matters, open the dossier beside the passage and revisit the retained source revision behind a saved quotation. Then choose what to share in a dossier PDF or a reading copy. In **Story rehearsal**, you can also write a beat such as a delayed answer and try a different order for your cards. [Research and exports](research-pdf.html) · [Story rehearsal](https://github.com/mfahsold/lixity/blob/main/docs/WORKSPACE.md#compare-scene-evidence-and-rehearse-an-intent)

Start with [the blank signature in Warehouse 4](first-look.html#receipt). The walkthrough takes you from a sentence about the receipt into the linked research. You can inspect the same material in the [read-only demo](../demo/report.html) without installing Lixity. To feel the difference with one paragraph and simpler rules, [try the browser exercise](../sandbox/index.html?lang=en). If you draft in Scrivener, keep it: export chapters and compare versions in Lixity instead of moving your draft. For an example on a public-domain novel, read the [Fontane case study](../blog/effi-briest-case-study.html).

<a id="limits"></a>

## Where Lixity does not fit

- **Grammar and spelling correction.** Use a checker for suggested corrections or wording.

- **Plot and character development.** Lixity helps you inspect scenes and named characters you define. Use developmental editing for advice on their arcs.

- **Fact checking.** A retained quotation records what its source says. Verify the claim against the evidence yourself.

- **Collaborative editing.** Lixity is a local, single-user workspace. Use a shared editor for simultaneous writing.

- **Publishing production.** Lixity exports PDFs and reading websites for review. Use other tools for DOCX, EPUB or print preflight.

<a id="faq"></a>

## Frequently asked questions

**Can I use Lixity alongside Scrivener or novelWriter?**

Yes. Export a chapter copy to inspect text patterns or compare it with an earlier draft.

**Do I need to install Lixity to try the exercise?**

The browser exercise runs without installation. Use the local workspace to compare chapters and saved manuscript versions.

**Does a repeated word indicate a mistake?**

The matches show where the word occurs. Read them in context and decide whether repetition supports pace, orientation or voice.

Use the linked documentation to check platform support and how the tool handles your files. When you try your passage, see how easily you can return to the draft from a result.

[All guides](../#guides) [Articles](../blog/index.html) [Source code](https://github.com/mfahsold/lixity) [License](https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md) [Website measurement](../#website-measurement) [Legal notice](../#impressum)
