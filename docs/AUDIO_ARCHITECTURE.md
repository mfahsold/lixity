# Audio integration architecture

Speech planning, local and external rendering, retained audio and capture boundaries.

[Architecture overview](ARCHITECTURE.md)

## Project audio direction, timeline export and external audio pipelines

Local voice recording, the Teleprompter and speech-plan export are stable local
workflows; TTS synthesis adapters (local workers and external OpenAI-compatible
providers) are optional and still evolving.

```mermaid
flowchart LR
    Manuscript[Manuscript structure and scenes] --> Planner[Speech plan compiler]
    Project[Profiles, pronunciations and direction] --> Planner
    Planner --> Export[Timeline JSON and SSML projection]
    Planner -->|CLI| Render[Shared PCM renderer]
    Planner -->|Native HTTP| Jobs[Server-owned SpeechJobs queue]
    Jobs --> Render
    References[Single reference or ordered reference set] --> Policy[Validate identity and engine policy]
    Policy --> Render
    Render -->|Chapter cache hit| Cache[Verified raw PCM segment cache]
    Render -->|Fresh or cache miss| Adapter[Selected native worker or explicit provider]
    Adapter --> PCM[Validated 24 kHz mono PCM segment]
    PCM -.->|Chapter cache enabled| Cache
    PCM --> Assembly[Tempo, level correction, fades and exact pauses]
    Cache --> Assembly
    Assembly --> Cancelled{Cancelled?}
    Cancelled -->|Yes| Stop[No output]
    Cancelled -->|No| Route{CLI or native?}
    Route -->|CLI| CLIGuard[Source, settings, direction and reference check]
    CLIGuard -->|Current| Output[Atomic WAV or MP3 output]
    CLIGuard -->|Stale| Preserve[Preserve prior output]
    Route -->|Native| Temp[Temporary job WAV]
    Temp --> Current{Context still current and not cancelled?}
    Current -->|No| Drop[Discard temporary result]
    Current -->|Yes| Ready[Ready job audio]
    Ready -->|Preview| Download[Job download only]
    Ready -->|Chapter| Artifact[Retain source-bound chapter WAV and pointer]
    Output -->|Chapter WAV| Artifact
    Audio[Imported audio and optional timed transcript] --> Audit[Local signal and plan comparison]
    Export --> Audit
```

`speech_profiles.py` validates root-local audio settings and resolves saved or
explicit draft profiles. `speech_controls.py` defines each adapter's control
semantics and bounds. `AudioProfile.control_support` resolves the effective
capability for a specific profile, including the OpenAI-compatible provider's
explicit instruction declaration. The API reports the same capability
vocabulary. In the browser, `speech.js` exposes the selected profile's support
to settings, Studio and `speech-direction.js`. The server validates the actual
plan before a job can start.

`speech_direction.py` projects manuscript structure into spoken text, applies
saved profiles and exact passage ranges, and compiles one shared speech plan
used by both the CLI and browser (`build_speech_plan`). A structural pause is a
Lixity control; an instruction to a model is an adapter capability whose effect
needs listening review. Preview planning selects the target anchored passage
(up to 6,000 characters) before validating only the directions overlapping it,
and rejects any draft direction whose anchor does not match that passage or
whose manuscript digest (`source_sha256`) is stale. Passage lookup uses an O(1)
anchor-digest index (`_passage_texts`) for range validation and direction
updates. `speech_export.py` exchanges the compiled intent as timeline JSON or
SSML with explicit warnings, retaining original text, substitution provenance
and unsupported controls without reading voice-reference bytes, credentials or
probing any provider. Planned silence is known; speech duration and timing
remain unknown until measured. Plans and timelines retain `/1` where applicable,
use `/2` for extended phonetic/Toucan prosody controls and `/3` for passage spans
or official hidden steering. Pause spans compile to silence-only segments before
transport splitting; supported emphasis becomes a separate controlled subrange;
breath has no renderer and fails explicitly
([automation contract](AGENTS.md#external-audio-exchange-and-inspection)).

The local author-voice synthesis path uses a saved project reference with
ZONOS3; optional IMS-Toucan supports German and English reference voices with
IPA and structured prosody; an explicitly configured OpenAI-compatible provider
offers text delivery instructions when its profile declares support. These
paths have distinct controls and readiness checks. See the
[audio workflow](AUDIO.md) and
[native engine registry](#native-engine-registry-and-phonetic-author-voices).

`speech_pokka.py` opens the pinned full Pokka Q8 bundle in a separate Metal
process. The pinned runtime and model inventory are checked before inference.
The process receives bounded text and, for a reference profile, the selected
single recording. It returns validated mono PCM to the existing renderer for
cache, speed, pauses, leveling and export. The cache identity includes the
model revision and adapter version. Status checks installation prerequisites
and does not load the weights.

`speech_providers.py` owns the explicit provider binding and the fixed local
ZONOS3 adapter. The generic binding accepts HTTPS or explicitly configured
local/private-IP HTTP, rejecting credentials in URLs, queries, fragments and
redirects. Rendering alone sends text, reads any configured credential and
validates the bounded WAV response; provider status stays unknown before
rendering. The fixed ZONOS3 adapter validates the saved reference identity,
materializes the selected single reference or ordered set as temporary WAV input
for the isolated MLX-Audio runtime and applies speed as a model condition. Its
status check and launcher share the same runtime and worker paths, and status
inspects the model cache without loading weights.
ZONOS3 enforces separate worker startup (120 s) and per-segment response
(300 s) deadlines via `SpeechBackendTimeout`, distinguishing both phases in
diagnostics. Only the fixed local binding accepts a project reference; the MLX
HTTP service remains the explicit Parakeet STT transport.

`speech_zonos3_v2.py` handles the capability-gated `zonos3-official`
profile. The module name refers to the HTTP protocol. It verifies the live
checkpoint, decoder, speaker mode, language and steering bundle before sending
bounded `/v2/generate` requests with default or ephemeral uploaded speakers.
It permits only hidden-space controls, rejects raw identity controls and reference
sets, pins CFG/decoder/seed policy and never falls back between reference and
embedding conditioning. Official status distinguishes service readiness from raw
reference, pause-token, reading-follow and CFG availability.

`audio_pcm.py` owns the single integer-PCM WAV reader (`read_pcm_wav`) and
target format (`SPEECH_PCM_FORMAT`, 24 kHz mono 16-bit PCM) enforced uniformly
at worker, provider, cache and assembly boundaries, including rejecting partial
trailing frames. `speech.py` owns adapter dispatch, bounded PCM assembly and
atomic WAV/MP3 publication. When needed, FFmpeg normalizes provider audio to
that format and applies per-segment `atempo` into a fresh output file so an
earlier conversion can never replace a missing segment (ZONOS3 uses its model
rate alone). Independently synthesized segments can vary in level;
`speech_leveling.py` applies
[bounded active-window RMS gain](AUDIO.md#cache-tempo-and-saved-settings) with
a −2 dBFS sample-peak ceiling after tempo and before 5 ms edge fades, preserving
frame counts and exact pauses. Conversion failures, `SpeechBackendTimeout`
deadlines, cancellation and stale context preserve any existing output. The
direct-child FFmpeg deadline does not interrupt an in-process model call.

`speech_cache.py` reuses verified raw PCM (before tempo, leveling, fades and
pauses) in a private project-keyed cache outside the source folder, including
for read-only projects. CLI and Studio chapter renders share it; previews are
always fresh. Cache identity covers effective text, synthesis controls,
model/profile reference identity when applicable, ordered reference-set and
aggregation/fallback policy, and external binding identity.
Reads use bounded regular-file I/O and verify schema version, `request_sha256`,
`byte_length`, `audio_sha256` and PCM format before reuse. Preflight checks
shared native worker endpoints without holding cached audio in memory, and a
cache miss during rendering re-checks that endpoint so mid-render eviction
cannot mix incompatible models. Replays can succeed without a running worker,
but cached segments do not fingerprint local checkpoint bytes or devices; clear
the cache or request fresh audio when underlying assets change.

Native `SpeechJobs` own temporary copies of source text, the compiled plan,
selected reference objects and WAV outputs, one active render plus at most three
FIFO waiters per app, and bounded completion-based retention. Validity callbacks
recheck current source, settings, direction, reference and workspace identities;
every result read checks project settings and the source digest. A monotonic
workspace generation prevents a return to an earlier selection from reviving an
old job. The scheduler performs validity callbacks
outside its lock. An in-flight model call can finish after cancellation, but
an invalid job cannot publish. The browser sends source and profile choices
and displays server progress without assembling its own synthesis plan.

The server-wide `SpeechJobs` scheduler scopes ownership by view API prefix.
Two views of one project cannot read, cancel or download each other’s jobs.

`audio_audit.py` computes local level, clipping, DC offset and heuristic
silence observations. Alignment comparison additionally requires an explicitly
supplied timed transcript. `audio-import-transcript` bridges external recognizer
output to `lixity-audio-transcript/1`, bound to the exact original audio's
SHA-256 hash. Missing alignment evidence stays unknown. The separate
`speech_reference_quality.py` API inspects bounded reference recordings.
Neither path edits audio or manuscripts.

<a id="native-engine-registry-and-phonetic-author-voices-unreleased"></a>

### Native engine registry and phonetic author voices

`speech_engines.py` owns native model identities, fixed endpoints and reference
requirements. `speech_worker.py` owns the bounded loopback HTTP protocol, exact
model and voice checks, serialized inference and sanitized diagnostics. Qwen,
Coqui and Toucan use this transport. Retained F5 profiles remain readable for
export and cached audio while the bundled inference runtime is unavailable.
`speech_toucan.py` loads a pinned acoustic model, vocoder and local ECAPA speaker
encoder in a separate environment. Its German and English eSpeak frontends
reject unsupported phonemes. No speech adapter adds core dependencies or
downloads models during synthesis.

Legacy `pronunciations` are literal spelling substitutions. Profile `phonemes`
are whole-word IPA overrides on effective spoken text. The project
`pronunciation_lexicon` is an optional table in settings schema `/5` that can
pair both forms for one term. The same pronunciation editor offers project
and profile scopes. The planner matches the project rule against original
spoken text, gives it precedence over overlapping spelling substitutions and
chooses IPA when the profile supports it. For a profile without IPA, an
authored respelling supplies the spoken form. An IPA-only match blocks
synthesis and survives export with a warning. Conflicts and direction ranges
that split a pronunciation term fail with a readable error. Transport
segmentation preserves supported phoneme matches. Projects on older schemas
require a reviewed upgrade before adopting the optional table.

Sparse profile and passage `prosody` values scale predicted duration,
intonation and energy variation, and internal pauses. Explicit passage values
override profile defaults. The controls describe model parameters and preserve
authored text and silence separately. See the
[automation contract](AGENTS.md#native-speech) for fields and ranges.

<a id="native-model-residency-unreleased"></a>

### Native model residency

`speech_lifecycle` owns the common native worker policy, spawned inference child,
completion-based idle deadline and shutdown/retry cleanup. Qwen, Coqui/OpenVoice
and Toucan entrypoints validate lightweight local assets and pass picklable
loaders into that shared serving path. Their explicit library loaders and the
shared `speech_worker` transport remain the existing adapter boundaries. Health
separates service readiness from model residency and never creates or refreshes
a model. Child exit releases allocator and device ownership. Browser clients
and generic HTTP provider profiles do not own native model processes.

The fixed ZONOS3 binding instead reuses a separate isolated MLX worker for the
life of the Lixity process or until five idle minutes elapse. A single reference
reuses one speaker embedding keyed by the reference WAV's SHA-256. An ordered set
uses ordered audio hashes plus the aggregation contract/version: ZONOS3 and
IMS-Toucan normalize each part embedding, average in order and renormalize the
result. Qwen Base selects the declared fallback part; Coqui/OpenVoice, retained
F5 and official ZONOS3 reject sets. Embeddings live only in worker memory and
disappear with the worker. Reference WAVs, transcripts and set records remain
private project data. The renderer checks the saved identity before synthesis
and the job checks reference validity before readiness or chapter retention.

### Authored passage direction

`speech_direction.py` owns the versioned project-local ledger and pure speech
plan compiler; `speech_direction_cli.py` is its explicit-project CLI adapter.
The existing renderer consumes resolved `SpeechSegment` values and remains the
single WAV/MP3/cancellation/cache path. Native jobs snapshot the plan and keep
source/settings/ledger validity checks; a completed result cannot survive an
observed ledger change. Each validity check reads only the bounded ledger digest,
not a new linguistic analysis. `speech-direction.js` owns the shared passage
editor. `speech.js` hosts it beside the reader or directly after the active
paragraph at narrow widths. The manuscript stays interactive. Start and end
lines and the paragraph hash identify the exact sibling prose; selections
inside the spoken-text field retain the server's projected character offsets.
The editor sends only direction and context to the API. Static exports omit it.

Direction fields use SSML-like separation of voice, substitution and silence.
The same-narrator check compares compatible saved bindings, including the
reference identity for ZONOS3. Toucan and other native reference adapters that
permit a different delivery recording leave speaker identity to the author's
review. Natural-language instructions are model-interpreted on adapters that
declare support. Toucan accepts IPA and structured prosody. Lixity produces
exact authored silences. Exports preserve unavailable delivery intent, and
rendering rejects unsupported controls instead of silently dropping them.

Design sources checked 2026-10-28: [W3C SSML 1.1](https://www.w3.org/TR/speech-synthesis11/),
[Qwen CustomVoice](https://github.com/QwenLM/Qwen3-TTS#custom-voice-generate),
[ElevenLabs turn-level voice and direction](https://elevenlabs.io/docs/overview/capabilities/text-to-dialogue),
[Gemini structured speech metadata](https://ai.google.dev/gemini-api/docs/speech-generation),
and [QVox segment instruction compilation](https://github.com/tecnomanu/qwen3-tts-api/blob/main/skills/qvox-tts/references/emotion-tags.md).
Their semantics informed the separation of concerns; their model-specific tag
sets, vendor benchmark claims and unknown-tag fallbacks are not adopted.

### Synchronized Teleprompter and Reading Runway

The manuscript teleprompter (`teleprompter.js`, `teleprompter.css`) provides a
focused, distraction-free reading runway embedded directly in the manuscript reader view.
Its architecture coordinates these components:
1. **Dynamic Runway and Auto-Scroll Engine:** Uses `requestAnimationFrame` for
   smooth pixel scrolling with an approximate words-per-minute setting (60–240, default 130).
   This heuristic does not measure narration timing or follow live speech.
   A fixed horizontal eye-level ribbon (~30% viewport height) establishes the focal plane
   for studio narration, with typography size scaling (`A−`/`A+`, 20–56px) and full keyboard navigation.
2. **Canonical Speech Plan:** Requests a manuscript-scope `/api/speech-plan` for the
   selected saved profile, without synthesis. Paragraph identities bind returned segments
   to the displayed source. All current range cues, effective structured prosody and
   pauses come from this plan; failed or stale requests clear previous cues.
3. **Shared Safe Presentation:** `speech-presentation.js` renders spoken text, IPA ruby
   and control summaries for both the prompter and Studio export preview using DOM text
   nodes. Unicode codepoint offsets preserve annotations without interpreting manuscript
   markup. Spelling substitutions and explicit IPA remain separate planner operations.
4. **Research Context:** The dossier drawer consumes the canonical manuscript-review
   passage projection, matching paragraph digest and line range before resolving exact
   dossier revision pins. Retained images use the shared renderer and source-version
   URLs; withdrawn versions remain explicit. A bounded 32-entry per-open detail cache
   and source/project/session guards prevent stale responses replacing the current
   context. With no exact context row, at most two title/tag candidates can appear as
   labelled suggestions. Loading and failure remain visible; no chapter fallback is
   invented. The persistent recording card is separate from this changing projection.
5. **Shared PCM Take Exchange:** `audio-take.js` owns WAV encoding, strict PCM inspection,
   SHA-256 verification and `lixity-audio-take/1` metadata for Studio and prompter captures.
   WAV/JSON downloads are explicit and playback never starts automatically. Missing, draft
   and confirmed transcripts remain distinct. Reference eligibility is narrower than
   portable-take validity; longer or incompatible takes are not silently trimmed or converted.
   Studio handoff carries captured project/source tokens, validates before replacing a draft,
   and requires explicit review before the existing reference-save endpoint is called.
   An operator-configured local SoundCraft CLI can process an explicit sample-range
   edit in a temporary directory. The server validates the returned PCM against
   the requested source slice. The UI keeps the original in the review dialog
   and starts the excerpt with a missing transcript.
   The chapter mixer uses the same configured CLI, version gate and exclusive edit
   slot. Its input IDs resolve to verified recordings for the same source, chapter
   and text fingerprint. SoundCraft imports each input at zero, applies track gain
   and bounces the requested range. Lixity checks the stereo channel count, sample
   rate and frame count, then rechecks the manuscript binding before retaining the
   WAV and recipe. Selecting the result is a separate catalog transaction.
6. **Manuscript audio workbench:** The reader pins direction editing to the exact
   line range and paragraph digest. The same modeless workbench offers chapter
   generation, import and transcript comparison under Chapter audio. Project
   settings own persisted profile defaults. The browser submits their saved ID
   alongside temporary run options. Playback shows elapsed time and preserves the
   selected passage. Text-length weighting is unsuitable as a timing source.

### Microphone hardware calibration and voice reference acquisition

`speech_record.py` owns optional local hardware capture through `arecord`,
`pw-record` or FFmpeg and ALSA mixer access through `amixer`. This is separate from
browser `getUserMedia` permission and capture. Device/control availability is
platform-dependent; the analysis engine has no required audio runtime dependency.

`run_calibration` applies an explicitly supplied gain once, then records one test
window. `analyze_signal` computes PCM peak level, clipping samples and half-second
RMS windows. Its reported noise floor is the quietest such window, and its `snr_db`
field is peak level minus that estimate. These are heuristic signal checks, not a
calibrated acoustic noise measurement or a validated speech-quality score.
The −13 to −7 dBFS peak band controls the displayed verdict and suggested mixer
setting; the suggestion is not automatically applied in a tuning loop.
An explicit ALSA input stays bound to that input through capture and mixer checks.
Stable card IDs identify mixers where one physical input can be attributed. An
ambiguous or unreadable mixer leaves hardware gain unavailable for editing.
The native Rust capture path has a separate calibration implementation. Both
implementations map digital silence to a −120 dBFS display floor.
Consolidate peak, clipping, RMS and verdict in one PCM analyzer while keeping
device capture and mixer access at their respective boundaries. Verify identical
PCM fixtures at the verdict and clipping thresholds, with silence and with
partial windows through both entry points before removing a path.

Browser Studio and Teleprompter captures use the shared `audio-take.js` PCM encoder
and validator. They show permission, recording and failure states, resume their
AudioContext, release streams on cancellation and retain source/project binding
through asynchronous work. An imported take replaces the current draft only after
metadata and SHA-256 verification. Editing its transcript removes confirmation;
invalid text blocks metadata export and Studio handoff while the WAV remains
available. These portable takes do not imply an immutable saved reference until
an explicit reference-save action succeeds.

`speech_recording_settings.py` owns the project-only recording preference and
the reference duration range shared by the backend and CLI. The browser reads
the resolved preference through the speech endpoint. The desktop bridge passes
that duration at capture start. Rust enforces it with both an elapsed-time and
a sample budget under the host's 60-second safety limit. The recording
preference lives in its own project table, independent of saved voice profiles
and reference validation.

The Rust recorder waits up to five seconds for device readiness. Timeout,
cancellation, window close and app exit signal the capture worker to stop.
The recorder reserves the interactive device slot until that worker exits.
An explicit Stop after successful startup finalizes the take for the caller.


## Chapter-based listening editions

The project-local edition catalog lives in `.lixity/audio/editions/catalog.sqlite3`. Its three tables store editions scoped to the relative manuscript path, immutable takes with text fingerprints and content-addressed WAVs, and per-edition chapter selections. The catalog belongs to the project writer lock. Read-only inventory queries use one database snapshot. Blob publication precedes a database commit; an interruption may leave an unreferenced blob. Selecting a take compares the previously observed choice. Rough generation only inserts a choice when that slot is empty.

The existing chapter pointer and its public export contract continue to serve existing callers. Creating an edition can copy verified legacy WAVs; each later browser or CLI chapter completion also archives a candidate for enrolled sources. Editing text under a unique heading preserves the slot and changes its fingerprint. Duplicate headings use the text fingerprint; indistinguishable duplicates also use the observed chapter position. A renamed or ambiguous slot can be reassigned explicitly. Alternate-language synthesis requires an explicitly opened translated source and a matching voice language.

Microphone drafts use offset-checked PCM chunks bound to source revision and slot. The player verifies a single WAV through an open file descriptor and serves byte ranges. Playlist export snapshots take IDs and streams a temporary ZIP. The ordinary project backup excludes audio; the edition option includes logical rows and verified audio for one manuscript.

### Regression checks for edition changes

- Run `tests/test_audio_editions.py` for take retention, independent selections, a stale write, text fingerprints, large metadata-only inventories, recovery after an interrupted microphone session and logical backup/restore.
- Run the edition case in `tests/test_server_speech.py` to exercise background chapter completion and seekable playback through the public HTTP routes.
- Run `tests/browser/audio-chapter-import.cjs` for a desktop and compact authoring journey through creation, listening, microphone capture with a synthetic media stream, accepting a take and downloading a playlist.
- For device acceptance, record in a synthetic project with a real microphone. Disconnect the device, reopen the draft, resume, save and listen across the interruption. Exercise the chosen local synthesis engine separately. The automated fixtures use synthetic samples.
