# From counting to finding again: How Lixity grew out of my questions about the text

By [Matthias Fahsold](https://github.com/mfahsold) · Published 29 November 2026 · 5 minutes · [Deutsche Fassung](vom-zaehlen-zum-wiederfinden-de.html)

I didn’t build Lixity because I wanted to build a writing program. I built it because I had questions while writing that I couldn’t answer.

One was: What does this sentence do to the rhythm of my text? Another: Which source does this scene rest on – and which version did I read?

Lixity is the local, open-source workspace that grew out of those questions. I develop and maintain it myself.

<a id="first-question"></a>

## The first question: What does my text do?

It began while I was working on my autobiographical novel, *Eigentlich werde ich nie wütend*. I had documented the manuscript in Markdown files and wanted more than a general impression. I wanted concrete observations: Where do sentences get shorter? Where do repetitions accumulate? Which passages differ stylistically from the rest?

The individual scripts for linguistic analysis formed the beginning. They weren’t supposed to rate literary quality, but make what happens in the text inspectable.

A small example:

> She waited at the gate. Footsteps. A key fell. Nobody picked it up.

The short sentences might build tension. In a quiet passage, the same rhythm could interrupt the narrative flow. Sentence length alone cannot make that decision.

In the chapter comparison, I therefore see not only a difference but a way to follow it: Which sentences were counted? How does the paragraph read in context? Does the shift suit the scene – or was it just a habit or lapse of attention while writing? Sometimes the passage stays exactly as it is. That result is just as valuable as a change.

![Sentence-length card for A board moved: three counted words, with the paragraph average and a question about whether the change fits the scene](../screenshots/dashboard-measurement-focus.png)

*The count stays small and concrete: one selected sentence, its three words and the reading question beside it.*

<a id="second-question"></a>

## The second question: Where does this scene come from?

With the second novel, a crime novel, another question became increasingly important: Where does a historical detail come from, and which source did I rely on?

It quickly became clear that research is more than collecting links and bundling findings and ideas in text files. A source can be updated. A quotation can stand in the manuscript while it remains unclear why I used it. That was where the research module became important.

Lixity keeps sources, claims and my own decisions in a dossier beside the text. A piece of evidence can be linked to a passage. Later, I can find not only the source but also the saved version on which the decision was based.

This is not an automatic truth check. An archived quotation documents what a source said – not whether the claim drawn from it is true. It does make the basis for a decision inspectable.

*Editorial excerpt from the read-only Warehouse 4 demo*

Later, I can find not only the source but also the saved version on which the decision was based.

<a id="third-question"></a>

## The third question: What does the other person need?

Before I thought about handing work over, another question appeared: how does a passage sound? So I experimented with audio: reading aloud myself, pauses and audible review of a scene. Lixity grew step by step – not according to a feature plan, but along the questions that arose while writing.

For collaboration with editors and publishers, another question became concrete: What does the other person need to see in order to understand the work?

Not the whole project. A readable version, the selected chapters and the evidence that matters for this round. Lixity can export a manuscript as a PDF or prepare a reading website. A dossier with source quotations comes along when it is relevant to the feedback. Before handing it over, I explicitly choose what it contains.

Such a reading copy is a snapshot. It is neither a complete project backup nor a collaboratively editable document. That boundary matters so everyone knows what they are receiving – and what they are not.

I’m sure the current collaboration with my editor will reveal tasks I haven’t considered yet.

<a id="thread"></a>

## The thread: back to the text

The questions changed. The core remained the same.

Lixity should not read or decide in my place. It should prevent an observation from becoming detached from the text, a source from its use, or a reading copy from the state it came from. I want to look up sources and ideas without losing focus on the writing process.

A measurement shows what was counted. A piece of evidence shows what a source said. A reading copy shows what I pass on. The decision about what follows remains with the writing and editing.

That is why the number is not the goal. It is a way back to the text – more precisely, back to the place where I need to make a decision.

<a id="walkthrough"></a>

## The path in 74 seconds

The walkthrough shows this connection in a fictional project: from the marked passage through the draft comparison and the evidence to the reading copy. Watch the decision move back into the text, not just the number change.

[Video walkthrough](../videos/product-tour.mp4?v=c97d5e842b7f)

[Video walkthrough](../videos/product-tour.webm?v=3def85dd5acd)

*A silent, 74-second film with English on-screen titles. It follows one marked sentence through its evidence, a shorter draft, a local voice take and the exported reading copy.*

[Read the written walkthrough](../#tour-transcript) · [Watch with German captions](../index-de.html#product-tour-preview) · [Open the read-only demo](../demo/report.html)

Lixity is open source under AGPL-3.0-or-later. Built-in analysis runs offline. Desktop previews are available for macOS, Windows and Linux; the current builds are not fully signed. The walkthrough is enough for a first look without installing anything.

Which evidence genuinely helps during an editorial round – and which should be requested only when needed?

[All guides](../#guides)[Articles](index.html)[Source code](https://github.com/mfahsold/lixity)[License](https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md)[Website measurement](../#website-measurement)[Legal notice](../#impressum)
