# Product video production

The homepage tours and guide walkthroughs use the synthetic Warehouse 4
workspace and the lantern example for literary review. The public-domain
case studies have their own reports.
[Effi Briest](../examples/effi-briest.html) · [Pride and Prejudice](../examples/pride-and-prejudice.html)

Use this runbook from the Lixity checkout. Agents can start with the
[Lixity FilmCraft skill](https://github.com/mfahsold/lixity/blob/main/skills/lixity-filmcraft/SKILL.md).

## Choose the work

| Change | Capture and verification |
| --- | --- |
| New product action, changed UI, language or capture timing | Exercise the real workflow in a disposable project, record it and rebuild the affected outputs. |
| Website action such as trying the demo or finding a download | Use the [local staged Pages preview](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#generate-and-preview) and a fresh browser context. Verify that the displayed route reaches its intended destination. |
| Crop, on-frame typography or edit timing within the existing take | Reuse the verified recording when it still matches the shown UI and contains the full action. Rebuild and inspect the affected outputs. |
| Website player, poster selection or caption copy | Exercise the staged player with the current media. When changing cue times, update the shared plan and keep the visible actions in sync. |
| All reviewed guide clips and the product tour | Run `make videos`, then synchronize and review the site. |

For a new beat, note the viewer's question, the starting state, the visible
action, the confirming result and the next destination. Plan the crop and
read time for each format. Use colors and transitions to follow the action.
Keep complete controls in frame and use a separate inset only if it adds
useful context. A source document or dialogue prop belongs inside the actual
product view when its role could be mistaken for a feature.

Record from fresh browser contexts and a temporary project or a staged site.
Use synthetic or reviewed public-domain material. Check what browser chrome,
download names, prompts and tooltips reveal. Keep raw takes and review material
in `.artifacts/`. Maintain the approved outputs and timing plan in `docs/videos/`.

### Capture a new journey

Use `scripts/capture_screenshots.cjs` and `scripts/product_tour_capture.cjs`
as the Playwright entry point and native recording example. For a website
journey, start the staged site on loopback and visit its normal entry URL.
Record at the viewport and theme the film will show. Wait for fonts, act on
the visible control and check the visible result or downloaded artifact. Keep
actions inside the disposable project or staged preview where possible. Record
the build, URL or project, viewport, theme and locale alongside the take so a
reviewer can reproduce the starting state.

When the reading-website export changes, run the targeted browser checks in
`tests/browser/site-preflight.cjs` and `tests/browser/read-only-site.cjs`
with the development `PYTHON_BIN` before recording the updated dialog.
`--only product-tour` records the continuous author journey, including the
new dialog and the reader copy it produces.

## Guide walkthroughs

| File | Purpose |
| --- | --- |
| `warehouse-4-evidence.mp4` / `.png` | Read-only finale walkthrough: generated and authored dossier origins, the route claim and its two qualifying sources |
| `research-timeline.mp4` | H.264 video embedded in the research guide |
| `research-timeline.gif` | Loop for the README and chat previews |
| `research-timeline.png` | Poster frame and video thumbnail |
| `analysis-review.mp4` / `.png` | Chapter cell, paragraph Values and style dimensions walkthrough |
| `editorial-loop.mp4` / `.png` | Flagged passages, an opened paragraph and a marker note written on the passage |

The recorder overlays short step captions in the four Warehouse 4 guide walkthroughs.
The raw take includes a capture marker after the first guide view is ready.
The encoder verifies the recording's hash and starts at the first frame after
that marker. MP4, GIF and poster all use this trimmed take. If the first MP4
exceeds its size limit, the encoder retries at a higher CRF. If the first GIF
exceeds its size limit, the encoder retries with a smaller palette and no
dithering at the same resolution and frame rate.

Two German articles use footage of the English source example with German
WebVTT tracks, `editorial-loop-de.vtt` and `warehouse-4-evidence-de.vtt`.
Check their cue times against the encoded clips after a recapture.

Use the development environment and install pinned Chromium and Playwright
with `make browser-tools`. Guide builds use FFmpeg with `libx264` and `ffprobe`.
To update one guide, use its stem as `--only` for both the recorder and encoder.

```sh
.venv/bin/python scripts/make_screenshots.py --video --only editorial-loop
.venv/bin/python scripts/make_videos.py --only editorial-loop
make docs-sync
```

`scripts/stage_pages.py` stages the reviewed files listed in
`scripts/make_videos.py`. Review the encoded recording and verify that it
contains only the approved fictional project before committing it.

The finale walkthrough records the prepared read-only report through its real
dossier and claim controls. Rebuild the demo first when its publication has
changed.

```sh
make examples
.venv/bin/python scripts/make_screenshots.py --video --only warehouse-4-evidence
.venv/bin/python scripts/make_videos.py --only warehouse-4-evidence
```

### Saved readings and dossier evidence

The [English](../guides/revise-a-manuscript.html#literary-review-video) and
[German](../guides/manuskript-ueberarbeiten.html#literary-review-video)
walkthroughs record a writable local project. The author keeps a reading,
reloads the project and finds it again, records a motif observation in an
existing dossier, then opens the linked passage beside the dossier.
The guides provide written steps alongside the captioned silent films.

Run `.venv/bin/python scripts/literary_review_video.py de` or use `en` for the
English film. Pass `--reuse-capture` to rebuild from verified takes. The
five cues come from `literary-review-timing.json`. Raw takes, editable FilmCraft
projects and export receipts stay in `.artifacts/filmcraft/literary-review/`.

### From first line to reading copy

The [blog series](../blog/index.html) uses three short films in English and
German. Each film comes from a distinct checked action in a disposable copy
of Warehouse 4. The article provides the full written path, exact example
text and stills that can be inspected without playback. The films use native
controls, matching WebVTT tracks and posters made from their own frames.

| Stem | Starting state | Confirming result |
| --- | --- | --- |
| `manuscript-start` | Both chapters in Write and the local save confirmed | Close writing, reopen the same project and find the Office paragraph |
| `manuscript-revise` | The paragraph linked to the customs correction in the browser example | Open Research and Source quotations and read the retained correction |
| `manuscript-finish` | Reading website dialog with the selected background profile | Cap the export at chapter one, check the scope and open the unpacked ZIP in the browser |

Keep the German and English interface captures separate. Before recording the
last shot, check that the revised opening is present, chapter two is absent
from the delivered files, and the original project still contains chapter two.
Raw takes, editable FilmCraft sequences and review frames for this series are
local under `.artifacts/filmcraft/writing-series/`. Publish reviewed MP4s using
the [media asset delivery workflow](#release-asset-storage).

### Why Hansen repeats the line

The [English overview](../blog/what-is-lixity.html) and
[German overview](../blog/was-ist-lixity-de.html) use separate captures of
chapter three in writable Warehouse 4 projects. The development build shows
the selection menu, saved decision and chapter overview. Keep the exercise
linked to Hansen's reply in the matching read-only example.

| Time | Picture and check |
| --- | --- |
| 0–6 s | Select the third reply, including the speech tag. |
| 6–12 s | Open the author decision and choose to keep the repetition. |
| 12–20 s | Type a reason, confirm local storage and save. Check the dialog bounds again when the confirmation appears. |
| 20–27 s | Reload the workspace. Open chapter three's overview and check the reason and exact quotation. |
| 27–33 s | Select only chapter three in the reading website dialog. |
| 33–40 s | Open the unpacked ZIP. Confirm the three replies, original chapter number, absence of the private reason and unchanged source bytes. |

Use the `overview-repetition-en` and `overview-repetition-de` MP4, WebP
poster and WebVTT sets. Both silent 1600 × 900 films run at 25 fps. Use
`make media-check` to decode all 1,000 frames per film. Check the written
walkthrough, disclosures and the 2.6 s poster against the selected language.
Keep portrait excerpts under the local `docs/videos/social/` path.

### Editing a chapter together

`live-editing-en` and `live-editing-de` show the author and an editor deciding
whether to keep a full stop in chapter two of Warehouse 4. Each development
preview uses two independent browser workspaces and a disposable collaboration
service. The film cuts between captured UI states. Elapsed screen time includes
reading holds and cannot be used to measure sync latency.

| Time | What to check in both languages |
| --- | --- |
| 0–7 s | The author selects only chapter two and checks the scope. |
| 7–13 s | Nora Lang has permission to edit. Keep the invitation code out of the recording. |
| 13–21 s | Nora joins the two sentences in the shared chapter. Verify revision 2 in both workspaces. |
| 21–29 s | The author restores the full stop and changes the verb to “creaked” or “knarrte” in revision 3. |
| 29–36 s | The comparison still shows “moved” or “gab nach” in the local manuscript. |
| 36–44 s | The author adopts the change as a draft, then saves. Verify the file changes only on save. |

Use the matching silent MP4, WebP poster at 2.6 s and WebVTT track for each
language. Check both cues per scene against the action with captions enabled.
Keep the written walkthrough available in the article. Keep raw takes, editable
FilmCraft projects and receipts under `.artifacts/lektorat/`. Run `make media-check`
to verify the two 1920 × 1080 exports through frame 1,099 at 25 fps. Only the
two MP4 masters belong in the [media release](#release-asset-storage).

## Localized homepage films

The German, French, Spanish, Italian, Dutch and Portuguese homepages play a
49-second tour of their own published Warehouse 4 edition. Each has a
26-second portrait download with local titles and actual workspace footage
from the same tour. The English homepage has an 83-second tour of the editable
browser workspace and its own landscape and portrait social cuts.

Run the localized recording and FilmCraft composition from the repository root.
It uses the built demo reports, pinned Playwright and Chromium, FilmCraft CLI,
FFmpeg, cwebp or the FFmpeg WebP encoder, and the tour fonts. `make website-media` also records localized stills
and updates the generated pages. Rebuild the example reports first when the
manuscripts, dossiers or demo interface have changed.

```sh
.venv/bin/python scripts/make_videos.py --localized-tour
.venv/bin/python scripts/make_videos.py --localized-tour --locale de
.venv/bin/python scripts/make_videos.py --localized-social --locale de
make docs-sync
```

The browser opens chapter two with its analysis already active. The film shows
the measured sentence, chapter comparison, manual dossier, retained quotations
and return to the marked passage. The recorder verifies the report language,
the sentence and the return to the same paragraph. Captures use local copies
of the read-only public reports. The native Playwright recording is trimmed
at a decoded frame anchor.

Run `make media-check` before publishing. Pages runs the same check after
fetching the release assets. It verifies checksums, decoded frame count,
frame rate, aspect ratio, color metadata, byte budget and the expected audio
track for the English tour variants. An early narration ending is padded
with silence so the final picture remains on the timeline.

The English landscape download `product-tour.mp4` in the public asset manifest
includes an AAC narration track. The WebM and the localized landscape and social
variants remain silent. The published-asset check verifies both stream types
and compares narration duration with the video timeline.

The localized MP4 and poster use `product-tour-<language>` as their basename.
Each MP4 contains 25 fps at 1440 × 900 with a silent H.264 stream of at most
4 MB. The shared `product-tour-localized-timing.json` supplies cue boundaries
to the FilmCraft sequence, WebVTT and text walkthrough. The site preloads
only the matching poster. Encodes load when requested by the viewer.

Use `--localized-social` to reframe approved tour masters without recording
them again. The portrait download is `social-hook-9x16-<language>.mp4`,
a silent 1080 × 1920 H.264 file encoded for progressive playback at 25 fps
with a 4 MB limit. Its three beats are declared in
`docs/videos/localized-social-story.json`. Each beat names its tour cue,
source offset, localized title and caption keys, layout (`statement` or
`evidence-first`), tone (`paper` or `ink`), source-pixel crop and portrait
picture box. Edit that story and rebuild `--localized-social` to revise the
copy or framing without changing render code or re-recording the tour.
`crop` is the fallback in 1440 × 900 master pixels; `crop_by_locale` overrides
it where dialogue width, table rows or dossier scrolling differ by language.
Picture boxes remain inside the portrait social safe area. The footer shows
the address of that language's demo. The film ends with the same invitation
used to start the example on the homepage. On a phone, check the text at feed size and
check both sides of each cut before using the file for a native upload.

The portrait composition passes an explicit 3.0 zoom cap to `Edit.picture`
for these reviewed, pre-encoded masters; the 2.0 default still applies to
newly recorded workspace captures. The editable `.fcproj`, checked chapter
markers, sample frames and receipts with story and master hashes stay under
`.artifacts/filmcraft/localized-social/<language>/`. Localized tour review
files remain under `.artifacts/filmcraft/localized-product-tour/<language>/`.
Review around each cue, seek through every real interaction and verify that the
site's text alternative matches the sequence. Use the linked public example to
repeat the steps independently.

## English homepage product tour

**What can Mara prove?** follows a missing signature through the fictional
Warehouse 4 manuscript, its exhibit book and a revision. The 83-second tour
starts in the running workspace and leads through the teleprompter recording
flow to the exported reading copy.

| Time | Story and evidence |
| --- | --- |
| 0–3 s | Set up the question: what can Mara prove from an unsigned receipt? |
| 3–10 s | Open its explanation and inspect the 22 counted function words out of 31. |
| 10–23 s | Follow the claim to its pinned passage and open the exhibit book to show its manually written origin. |
| 23–38 s | Compare the 31-word sentence with a 12-word draft that keeps Mara’s question about the blank line. |
| 38–46 s | Apply the draft, save it explicitly and verify that the reader reopens the revised paragraph. |
| 46–57 s | Open the revised passage in the teleprompter and record a local voice take. |
| 57–71 s | Choose the scope of the reading website and check the export. |
| 71–79 s | Open the exported reading copy and check the sentence the reader receives. |
| 79–83 s | Invite viewers to read the case and judge the receipt’s evidence. |

The recorder uses one disposable copy of the English project. It verifies the
counted words, the original text during comparison and the revised sentence
after saving. The reading copy comes from the same workspace and shows the
saved revision. The source documents are fictional facsimiles. The tour follows
a chapter-five edit. The short evidence walkthrough uses the exported demo.
It shows the origin labels for the chapter-six scene and route dossiers, then
opens the two sources behind the route claim. Both chapter-six manuscript
versions and the walkthrough appear in the [editorial article](../blog/warehouse-4-dossier-pruefung-de.html).

### Type, picture and motion

Use Georgia for the film title and Inter for editorial labels. Open on the
marked manuscript. Alternate the title alignment and place the save heading
below the capture. Give the main action the largest region. Use a smaller
insert for separate workspace context, such as the marked passage and its
analysis controls. Switch insert placement between beats and keep it outside
the main image. These choices are fixed per beat so a rebuild preserves the
composition.

Choose source windows around complete controls, cards and lines of text.
Record new geometry when a menu opens, a dialog changes height or an action
reveals a result. Record both the cue and the time at which the new crop is
ready. FilmCraft holds the outgoing crop briefly and starts incoming footage
after a short recording buffer, preserving the edit cue. Hold each outcome
long enough to read it. Give successive click targets time to register and
carry a shared object across a change of scale. Keep the paragraph and its
action together when they fit in one crop. FilmCraft opacity masks slightly
round and feather the capture edges in source pixels. Selected entrances
use a short fade against the scene background. The two version panes stay at
matched scale during selection and typing, so each line remains sharp.
[Linear Agent](https://linear.app/changelog/2026-03-24-introducing-linear-agent) · [Screen Studio motion](https://screen.studio/guide/animations) · [Carbon motion guidance](https://www.carbondesignsystem.com/building-blocks/foundations/motion/overview)

Show the current and draft passages side by side in landscape and as a staggered stack
in portrait. Both crops use the same source frames while the draft changes.
Review the mobile controls at their actual display size.

The nine scenes in `docs/videos/product-tour-timing.json` set the boundaries
for the English cues and written walkthrough. The film is silent. The English
homepage displays the cues below the video and updates them on seeking. A
WebVTT track is available in fullscreen playback. The English player prefers
the portrait source in portrait viewports. [Localized homepage films](#localized-homepage-films)
Playback respects reduced motion, data saving, explicit pause and page
visibility. Native controls and the written walkthrough remain available.
If playback fails, the page offers the read-only demo.

### Rebuild and review

The tour also uses `ffprobe`, FFmpeg with `libx264` and an AV1 encoder
(`libsvtav1` or `libaom-av1`), and `cwebp` or FFmpeg with `libwebp` for the
landscape poster. Use Georgia Regular and Inter SemiBold. FilmCraft CLI
0.20.1 is the tested baseline and was the latest stable release at the
2026-11-27 review. Check the local version with `filmcraft-cli --version`.
Use the installed CLI's `commands` and `describe` output for its syntax, and
match the upstream documentation to that release tag.
[FilmCraft 0.20.1 release](https://github.com/storytold/filmcraft/releases/tag/v0.20.1) · [CLI reference for 0.20.1](https://github.com/storytold/filmcraft/blob/v0.20.1/docs/agents.md#2b-command-line-interface)

From the checkout root, run the needed stages in order. Parallel builds need
separate checkouts because each checkout shares its recording and output paths.

```sh
.venv/bin/python scripts/make_screenshots.py --video --only product-tour
.venv/bin/python scripts/make_videos.py --inspect-cuts
.venv/bin/python scripts/make_videos.py --only product-tour
make docs-sync
make video-review
make docs-check
PYTHON_BIN="$PWD/.venv/bin/python" node tests/browser/home-tour.cjs --review-frames
```

Use `--variant landscape`, `--variant portrait`, or `--variant social-16x9`
with `scripts/make_videos.py` to rebuild or `--inspect-cuts` a single tour
format. To inspect the files already on the website, run `make video-review-published`.
It verifies the exact files against the public media manifest and samples
both sides of each documented scene boundary, plus the first and last frames.
The sheets go to `.artifacts/filmcraft/warehouse-4-tour/layout-review/published/`.
Use receipt-based `make video-review` for every individual cut of a local edit.

Deterministic FilmCraft project files (`warehouse-4-*.fcproj`),
marker CSVs (`warehouse-4-*-markers.csv`), and receipts (`receipt-*.json`)
live under `.artifacts/filmcraft/warehouse-4-tour/`. Use `--review-dir PATH` on both `make_videos.py` and
`review_product_tour.py` when another FilmCraft session owns the default project.
Superseded receipts and marker CSVs are pruned automatically. Project lock files are retained and treated
as conflicts; a failed rebuild restores the previous `.fcproj`. An interrupted
rebuild that leaves a `.fcproj.previous` backup requires manual review before the
next build. `--no-keep-projects` removes the `.fcproj` and `*-cuts/` scratch files
only after successful encoding.

```mermaid
flowchart LR
    A[Native author journey] --> B[Raw recording and settled crop geometry]
    B --> C[Editable FilmCraft sequences]
    T[Shared cue plan] --> C
    T --> F[Staged player and localized captions]
    C --> D[Frame sequences and cut samples]
    D --> E[Verified video encodes and posters]
    E --> F
    E --> G[Decoded contact sheets and receipt]
```

The browser records one continuous author session. The manifest under
`.artifacts/screenshots/videos/` stores the decoded frame anchor, action time,
settled source time, crop geometry and fingerprints. `scripts/product_tour_edit.py`
assembles the three FilmCraft projects with named tracks for captures, inserts,
titles and brand elements. It checks source availability with `media.status`,
verifies the fonts and checks FilmCraft's actual text quadrilaterals and
overflow flags. Native chapter markers follow the website cue plan. The build
exports and checks a CSV with names, exact ticks and frame rates for each
sequence. FFmpeg encodes the public variants from the rendered PNG sequences.
Offline media, incomplete timing, incorrect geometry and budget overruns fail
the build.

Both website landscape codecs share the 1440×900 sequence. The website and
social portrait MP4s share the 1080×1920 sequence. The horizontal social frame
is 1600×900. Website encodes cover the complete timeline and share cuts use
the ranges in the timing plan. All encodes use 25 fps, square pixels and one
picture stream. They retain the capture's sRGB transfer
with explicit limited-range BT.709 video metadata. The file budget is 4 MB,
with 3.5 MB for horizontal social.
The landscape WebP and 1080×1920 portrait posters use the opening scene at
two seconds. `make docs-sync` fingerprints the player sources, posters and
download links while preserving the base filenames.

Editable local projects and FilmCraft review frames are in
`.artifacts/filmcraft/warehouse-4-tour/`. Each sequence's `*-cuts/` directory
holds the exact frames used for encoding, sampled at both sides of each cut
and at the midpoint of each interval, plus every frame of a timed reveal.
Filenames carry the zero-based frame
number at 25 fps. The build receipt next to the projects records input and
output hashes, tool versions, encoder settings, sample frame numbers and the
hashes of the `*-markers.csv` reports. `make video-review` checks the current MP4 and WebM bytes against their
build receipts and decodes those samples into
`.artifacts/filmcraft/warehouse-4-tour/layout-review/final/`. Use each format's
`index.md` to find the exact frame, timestamp and media hash. For one format,
use `.venv/bin/python scripts/review_product_tour.py --only portrait`,
`landscape` or `social`.
Legacy receipts use the saved `*-cuts/` frame numbers for sampling.

For visual review, follow the timeline in order. Check the first frame, the
poster, both sides of each cut, each sustained view and the final frame.
Play pointer movement, selection, typing and scrolling at normal speed. Step
through consecutive affected frames when something flashes or disappears.
Check the reading time of intermediate states such as the export preflight as
well as each scene's final hold. Judge the visible text at the delivered size.
For the saved passage, confirm that the sentence stays below the sticky
reader controls after the context dock finishes opening.

```sh
tour_review_dir="$(mktemp -d "${TMPDIR:-/tmp}/lixity-tour-frames.XXXXXX")"
ffmpeg -v error -i docs/videos/product-tour-portrait.mp4 \
  -vf "select='between(n,352,357)'" -fps_mode passthrough "$tour_review_dir/frame-%02d.png"
```

- At the first frame and 2 s, identify the question and the manuscript. The
  poster uses the same opening.
- Between 3 and 10 s, check the transition from the marked sentence to the
  count. Between 10 and 23 s, follow the click from the adjacent paragraph
  into its research. Show where the link opens, then frame the claim, pinned
  versions and quotation closely enough to read at feed width.
- Between 23 and 46 s, read the text as it changes in the comparison. Watch
  for the draft and saved states and verify the revised text in the manuscript.
- Between 46 and 57 s, confirm the revised passage opens in the teleprompter
  and records a local voice take cleanly.
- From 57 to 71 s, review the export choice and its preflight, then between 71
  and 79 s check the exported reading copy. From 79 to 83 s, verify the demo
  invitation. Keep both ends of each relevant line clear of player controls and
  social overlays.
- Play the first and last beats on the desktop and phone layouts. Check the
  page captions and transcript against the visible action. Review the
  downloaded formats before preparing social copy.

### Accessible delivery

The English homepage film is prerecorded video-only. For WCAG 2.2 SC 1.2.1,
provide an equivalent text walkthrough or equivalent audio. Read each written
walkthrough with playback unavailable. The English walkthrough communicates the
22-of-31 count, the passage's retained
claim, the separate apply and save actions, the local teleprompter voice take,
and the export check and result.
Keep on-screen cues and walkthrough timing in step. The cue text describes
what happens on screen. [WCAG 2.2 SC 1.2.1](https://www.w3.org/WAI/WCAG22/Understanding/audio-only-and-video-only-prerecorded.html) · [WAI transcript guidance](https://www.w3.org/WAI/media/av/transcripts/)

If a future cut contains speech or meaningful sound, review synchronized
captions for speech, speaker identification where needed, and meaningful sound
effects. At Level AA, convey essential visual steps in the narration or in
audio description. Review both channels against the final cut.
[WCAG 2.2 SC 1.2.2](https://www.w3.org/WAI/WCAG22/Understanding/captions-prerecorded.html) · [WCAG 2.2 SC 1.2.5](https://www.w3.org/WAI/WCAG22/Understanding/audio-description-prerecorded.html)

The Chromium review checks playback at 390 px and 1440 px viewport widths,
enlarged cue text, keyboard activation, pause, reduced motion and a readable
walkthrough when video requests fail. Check focus visibility and read the
walkthrough with assistive technology when assessing accessibility. For
autoplaying movement lasting more than five seconds alongside other content,
keep a working way to pause, stop or hide it. Review authored text at actual
playback size and aim for at least 4.5:1 contrast for normal text on its
background. [WAI media player guidance](https://www.w3.org/WAI/media/av/player/) · [Pause, stop, hide](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html) · [Minimum contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)

Review text, controls and the call to action in the intended social placement's
preview. Lixity's internal title margins leave space for overlays. Platform
overlays vary by device, format, caption length and add-ons, so check the
actual placement and keep the preview or screenshots with the handoff.
[YouTube vertical ad overlays](https://support.google.com/google-ads/answer/9128498?hl=en-1-2) · [TikTok in-feed ad guidance](https://ads.tiktok.com/resources/help/article/tiktok-auction-in-feed-ads)

### Diagnose a review finding

| First layer with the problem | Investigate and fix |
| --- | --- |
| Native UI | Verify the control's rendered text and hit area. Fix a real layout defect before capturing that state again. |
| Browser take | Inspect the raw recording around the decoded shot anchor. Check the viewport, full element geometry and scroll offset. A transient drawer or confirmation needs its own settled crop. |
| FilmCraft cut | Inspect the exact `*.fcproj` sequence and render the frame. Check the source clip, crop, title bounds and adjacent layers. Reflect durable changes in the composer. |
| Delivered media | Decode the actual output at its displayed frame index and use its receipt to identify the build. Compare it with the corresponding FilmCraft sample. |
| Staged website | Check which source and poster were selected, then verify timing, captions and surrounding layout in the browser. |

On a fresh checkout without receipts, start with the direct FFmpeg spot
check above and the staged player. For a browser-specific problem, open the
staged page in the affected browser. The automated homepage test uses
Chromium. After playback or a seek, inspect the video's `currentSrc`,
`videoWidth`, `videoHeight` and `currentTime` alongside its rendered size.
Compare that exact asset and moment with the decoded frames before rebuilding.
Use a fresh page load in each orientation to verify source selection. HTML
evaluates `<source media>` when selecting a resource. Test rotation separately
for stable playback and layout. [HTML source selection](https://html.spec.whatwg.org/multipage/embedded-content.html#the-source-element)

### FilmCraft tools

Inspect the generated project and its media before rendering a quick range.
Use a scratch directory for the proof files.

```sh
tour_project=.artifacts/filmcraft/warehouse-4-tour/warehouse-4-1080x1920.fcproj
tour_review_dir="$(mktemp -d "${TMPDIR:-/tmp}/lixity-filmcraft-review.XXXXXX")"
filmcraft-cli --project "$tour_project" inspect sequence
filmcraft-cli --project "$tour_project" exec media.status
filmcraft-cli --project "$tour_project" exec markers.exportCsv path="$tour_review_dir/markers.csv"
filmcraft-cli --project "$tour_project" render --seconds 19 --scale 0.333333 \
  --out "$tour_review_dir/warehouse-4-research.png"
filmcraft-cli --project "$tour_project" export "$tour_review_dir/reader-transition.mp4" \
  --start 62 --end 64 --scale 0.5 --gpu-rendering off --no-audio
```

Use `graphics.list` with the clip ID from `inspect sequence` to check text
bounds and overflow. The short native export is useful for judging motion and
cuts. Its codec settings and transfer metadata can differ from the checked
website and social encodes. Use the project composer and encoder for final
delivery. A headless FilmCraft MCP client can inspect a synthetic `.fcproj`
with `sequence_inspect`. Use the desktop bridge for an explicitly selected
open project when a task needs interactive editing. The
[agent setup](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#agent-setup-and-verification)
shows how to verify stdio inspection. Reopen the encoded film after each fix
and record the format, time, frame and result in the handoff.

For a narrated cut or a timed-text review, FilmCraft can import and export
WebVTT in a scratch project. Read the track IDs and languages with
`captions.list`, then export the intended language by ID. Keep Lixity's
published cues in `product-tour-timing.json` and `docs/locales/`. For an
editable project handoff, `file.projectManager` in `collect` mode with
`dryRun=true` lists the dependencies before any copy. Inspect that inventory
against the requested sharing scope. [FilmCraft CLI reference](https://github.com/storytold/filmcraft/blob/v0.20.1/docs/agents.md)

#### Evaluate a FilmCraft upgrade

Check the [latest stable release](https://github.com/storytold/filmcraft/releases/latest)
and its changelog before updating the local baseline. Verify the candidate
CLI's commands. Use an isolated render on the same verified take to compare
chapter timing, font and text bounds, source linking, decoded cuts, color and
size. Use file hashes to identify the delivered bytes. If a WebM container
hash changes, compare the encoded video stream and decoded frame hashes.
Record the tested version in the build receipt. FilmCraft's built-in
vertical social presets can preview alternative delivery settings. Use the
existing Lixity encoder to retain the reviewed crops, silent streams and file
budgets for the canonical assets. [FilmCraft social presets](https://github.com/storytold/filmcraft/releases/tag/v0.17.0)

## Social video downloads

The English `social-hook-16x9.mp4` and `social-hook-9x16.mp4` show a short cut of
the marked sentence, the revised text, the return to the manuscript and
the invitation to try the demo. The shared timing plan records the selected
ranges. The portrait website and social outputs share one FilmCraft composition
but have independent encodes. `--only portrait` rebuilds the portrait pair.
`--only social` also rebuilds the horizontal social cut.
Run `make docs-sync` after either partial build.
The [reviewed asset handoff](../screenshots/README.md#maintain-the-one-package)
packages the available formats with stills, text alternatives and byte hashes.
For other languages, see [localized homepage films](#localized-homepage-films).
Publish reviewed site media through the
[Pages procedure](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#publish-and-verify-pages).

## Release asset storage

Rendered video binaries (`.mp4`, `.webm`, `.gif`) are offloaded from Git to the
dedicated media GitHub Release tag and pinned by SHA-256 and byte length in
`docs/videos/manifest.json`. Lightweight files (`README.md`, `.vtt` captions,
`.json` timing plans, still posters and `manifest.json`) stay tracked in Git.

- `make videos-fetch` downloads any missing or mismatched binaries from the
  release pinned in the manifest into `docs/videos/` and verifies every file's
  SHA-256 and byte length. `.github/workflows/pages.yml` runs this step before
  staging GitHub Pages with `--require-videos`.
- `make videos-manifest` updates `docs/videos/manifest.json` from locally
  rendered binaries after running `make videos` or `make website-media`.
- `make videos-upload` updates `docs/videos/manifest.json`, uploads all
  manifest-listed binaries to the media release via `gh`, and
  verifies that every release asset URL returns HTTP 200 with the expected byte
  length.

When media bytes change, set a new `DEFAULT_RELEASE_TAG` in
`scripts/media_assets.py` and regenerate the manifest. Each Pages build can
then fetch the exact assets for its source commit.

Because `/docs/videos/*.mp4`, `/docs/videos/*.webm` and `/docs/videos/*.gif`
are listed in `.gitignore`, local regeneration (`make videos`) and local
downloads (`make videos-fetch`) never dirty Git status once the binaries are
untracked.
