# Audio automation contracts

Speech planning, synthesis, native jobs, reference handling and audio exchange.

[Automation entry point](AGENTS.md)

<a id="external-audio-exchange-and-inspection-unreleased"></a>

## External audio exchange and inspection

`audio-export-plan --project PATH [--chapter N]` emits the versioned audio
timeline. Add `--ssml` for the SSML projection. `read-aloud --timeline` and
`--ssml` imply plan-only behavior. `--plan-only` alone emits the versioned
speech plan. Export does not invoke synthesis, read local
voice-reference bytes or inspect credential values. JSON retains effective
spoken text and source/substitution provenance, direction, voice-profile choices
and pause values. The native JSON preview summarizes the saved direction
setting, matching free-text instructions (null when unavailable), pronunciation
substitutions and planned pause seconds for the selected scope. Playback timing
and pronunciation require listening. Unmeasured speech timing is null.
SSML limitations are
explicit; a provider voice name is not a portable voice identity, and free-form
direction and reference recordings do not have a standard SSML equivalent.

`lixity-audio-settings/4` supports `engine="openai-compatible"` with required
`base_url`, `model`, `voice`, optional `api_key_env` and boolean
`supports_instructions` (default false). `api_key_env` is an environment-variable
name. Fixed ZONOS3 uses `engine="mlx-audio"` and the default local binding
for project reference voices. Both engine IDs require schema `/4`–`/6`
when stored in a project. Older projects can preview an upgrade through
`audio-migrate --to-schema-4` and apply the reviewed snapshot with a backup.

`lixity-audio-settings/5` supports `engine="ims-toucan"` with
`voice="reference"`, a saved `reference_id`, language `de|en`, separate `phonemes`
(term→IPA mapping) and sparse `prosody` scalars. `audio-migrate --to-schema-5`
uses the same reviewed snapshot and external backup contract. Existing profiles
keep their model, identity and settings. `prosody` fields are
`duration_scaling_factor` (0.5–2), `pitch_variance_scale` (0–2),
`energy_variance_scale` (0–2), `pause_duration_scaling_factor` (0–3) and
`prosody_creativity` (0–1.2). Per-direction explicit keys override profile defaults.
No natural-language acting interpretation or absolute pitch calibration is
implemented. Free instructions can be retained/exported but fail Toucan rendering.
Unsupported engines reject phonetic and structured controls.

`lixity-audio-settings/6` adds the explicit `advanced`-tier
`engine="zonos3-official"` profile. It requires `base_url`, `model="zonos3"`, an
exact default speaker ID or `voice="reference"` with one saved `reference_id`,
`speaker_mode="reference"|"embedding"`, `decoder="keep2_plain"`, `seed` and
`temperature`. Sparse `controls` contain whole-request hidden-space doses;
`span_controls` are reserved for span-only emphasis. Reference sets, raw-space
identity/pitch/texture/accent controls, free-text instructions and `full_mr` are
rejected. `audio-migrate --to-schema-6` retains existing profiles. The adapter
uses `/v2/generate`, verifies the live checkpoint/control bundle, never falls back
between reference and embedding modes and keeps speed in FFmpeg postprocessing.

Structured direction records use `lixity-audio-directions/2`, or `/3` when
`spans` or official hidden `controls` are present. Plans and timelines use
`/2` for phonetic/Toucan prosody controls and `/3` for passage spans or hidden
steering; otherwise they use `/1`. Span offsets are absolute Unicode code points
in the pre-substitution spoken passage. Pause spans compile to exact silence;
emphasis is model-interpreted or officially steered only where advertised; breath
has no configured renderer and fails explicitly. Audio verification accepts `/1`,
`/2` and `/3`. SSML carries advisory pause/emphasis projections and explicit loss
warnings for breath and hidden steering. Native engine metadata binds Qwen and
Coqui locally to 8769, the Qwen Jetson tunnel to 8770, retained F5 to 8771 and
Toucan to 8772. Identify inventory rows by `engines` as well as `target`.
A ready worker is still checked for the exact selected model.

Only an explicit render sends a bounded JSON request to `/v1/audio/speech`.
The payload is `model`, `input`, `voice`, `response_format="wav"`, plus
`instructions` only with declared support. Model/voice values are not Qwen
presets. Local reference identities and voice descriptions are unsupported and
rejected for this adapter. HTTPS or explicitly configured localhost/private-IP
HTTP is allowed; URL credentials, queries, fragments and redirects are rejected.
The request timeout is 300 seconds and each response is limited to 32 MiB.
No native identity headers are required. WAV normalization uses FFmpeg when the
response is not mono 16-bit 24 kHz PCM. Missing decoders, invalid/truncated audio,
HTTP failures and absent configured key variables fail explicitly, without
returning credential values or provider response bodies. Provider readiness is
`unknown` until rendering, even when configuration is valid.

`audio-inspect FILE [--plan JSON] [--transcript JSON] [--language CODE]` and
`audio-verify FILE --plan JSON [--transcript JSON] [--language CODE]` return
`lixity-audio-audit/1`. Audio and JSON are read locally; no speech recognizer runs.
The audit contains `audio`, `signal`, `alignment` and `pauses`. Signal metrics
preserve channel observations. Text comparison is `compared`, not `verified`;
missing transcript evidence is unknown. `audio-import-transcript AUDIO TRANSCRIPT [-o OUTPUT] [--model MODEL] [--language CODE]`
converts external ASR word timestamps (e.g. OpenAI Whisper segments/words or timestamped word lists)
into a valid `lixity-audio-transcript/1` JSON document cryptographically bound to the audio's SHA-256.
Supplied `lixity-audio-transcript/1` has exact `audio_sha256`, `words` entries `{text,start,end}`, and optional
`model`. Each entry is one token in the selected language, with ordered,
nonoverlapping finite second timestamps within the recording. Wrong hashes
and malformed timing fail. Missing expected words have no invented timestamp;
neighboring transcript timings only provide bounds. An inter-word gap is not
necessarily silence. See [Usage](AUDIO.md#audio-export-and-external-providers),
[Methods](METHODS.md) and [Stability](STABILITY.md) for limits.

The native `POST <prefix>/speech-plan` response keeps `plan` and adds `timeline`,
`ssml` and `export_warnings`. `mode="manuscript"` is export-only and does not
select a chapter; preview and chapter scopes retain their source binding.
The timeline includes the source SHA-256 and requested scope. If the legacy
render plan cannot represent export text, `plan` is null with `legacy_plan_error`;
the complete timeline remains available. Invalid XML text or an unsupported
SSML language tag yields null `ssml` and an `ssml_unavailable` warning without
discarding the JSON timeline.
Warnings use stable codes such as `voice_binding_required`,
`unsupported_instructions`, `rate_is_advisory` and
`pronunciation_markup_unavailable`. CLI SSML output stays on stdout; limitation
messages go to stderr. Timeline segment `start_seconds`, `end_seconds` and
`duration_seconds` are null with a reason. `substitutions` address original spoken
projection text with Unicode-codepoint offsets. In timeline `/2`, `phonemes`
address each segment's effective `spoken_text` after substitution. Neither
offset space addresses raw Markdown bytes.

`POST <prefix>/audio-audit` accepts the usual `project_token` and `source_sha256`,
base64 `audio`, a `filename` supplying only its supported extension, `mode`
(`chapter` or `manuscript`), a chapter when applicable, optional draft `profile`,
boolean `ignore_direction` and optional parsed `transcript`. With a transcript it
builds the plan from the current project source; signal-only inspection needs no
voice profile. It audits a temporary upload, rechecks source/settings/direction
context and returns `{ok,audit}`. It does not retain the uploaded audio or transcript.
The browser limits audio to 96 MiB and transcript JSON to 8 MiB; larger bounded
jobs use the CLI. No arbitrary server file path or browser-supplied prose is an
audit input.

`POST <prefix>/audio-schema` previews schema `/4` by default; explicit
`schema_version="lixity-audio-settings/5"` or `"lixity-audio-settings/6"` selects
those upgrades. All use the usual source/project
binding and returns `{ok,migration}`. Apply additionally requires `apply=true`
and the exact preview `snapshot`. It writes a new private configuration backup
under `$XDG_DATA_HOME/lixity/audio-backups` (default `~/.local/share`), performs
the existing guarded migration, and returns its backup path. It neither replaces
native profile identities nor edits retained source/reference bytes.
Schema upgrade previews include `source_schema`, `retained_profile_count`,
`creates_default_profile` and `configuration_required`. Schemas `/4` and `/5` permit
only the explicit unconfigured pair `selected=""`, `profiles={}` when no voice
has been chosen; older schemas retain their nonempty-profile invariant.
Unconfigured projects require a profile before export/render. Explicit external
CLI or HTTP draft profiles do not need a valid implicit native narrator.

## Native speech

`audio` is a project-only setting with a schema version, selected profile ID
and a bounded profile map. The installed configuration schema exposes
its validation contract. `read-aloud --profile` and the native dialog share it;
explicit CLI control overrides are per invocation, not project writes. In the
published 0.7.6 release the engine is `qwen3`, pinned to `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice`, with nine
preset voices and ten explicit speech languages. Dutch analysis projects need
an explicit supported speech language. In 0.7.7 `speed` is a 0.5–2.0
FFmpeg postprocessing factor. The current implicit speed is 1.1. Explicit
saved values and the legacy default for omitted saved values are retained. CLI
`--speed` overrides all profiles for that run without saving. Non-1.0 factors
require FFmpeg for postprocessing adapters. The pinned ZONOS3 model consumes
speed as a synthesis condition. Structural pauses stay unchanged and delivery
instructions do not establish an exact rate.

Version 0.8.0 retains `f5-tts` profile/transport support (port 8771), with its
bundled loader unavailable, and adds `coqui` (German Thorsten VITS) and
`coqui-reference` (Thorsten plus OpenVoice V2). Single-narrator checks
(`same_narrator`) reject incompatible profile assignments; they cannot establish
that different reference recordings contain the same speaker. The author must
review speaker identity and resulting delivery. Saved profiles require audio schema `/3`
and a reviewed `audio-migrate --to-schema-3` upgrade. They require a matching optional local
worker, reject free-text delivery instructions and use existing pronunciation,
pause and reference mechanisms. Older versions cannot read these engine IDs.

Version 0.8.0 additionally accepts schema `lixity-audio-settings/2`, which adds
optional project-wide `pronunciations`. Each profile's same-key entries override
the project map when a speech plan is compiled; profile settings remain raw.
Matching defaults to case-sensitive literal substitution, including within words.
Schemas `/2`–`/5` accept optional `pronunciation_matching` with boolean `case_sensitive`
(default true) and `whole_words` (default false), applying to both project and
profile terms. Case-insensitive matching follows Python Unicode regex semantics;
regex-equivalent distinct keys within an effective profile are rejected. Whole
terms require no adjacent Unicode word character or combining mark, including
across directed-range boundaries. No normalization, language-specific tokenization
or automatic capitalization is applied. Exact-key profile overrides remain valid.
The merged map is limited to 200 unique entries per profile. The pronunciation
editor preserves the older global map. Changed synthesized text changes the
segment cache key. Schema `/1` remains valid on current versions. Versions
that predate `/2` require updating before opting into the newer settings.

Audio settings can also store the optional
`pronunciation_lexicon` table, with its own
`schema_version = "lixity-pronunciation-lexicon/1"` and up to 200 `entries`,
in audio settings `/5`. Each term (1–100 characters) keys an object with
`ipa`, `respelling`, or both (1–300 characters each).
Terms match case-sensitive whole words in the spoken projection before
text substitution. The paired rule wins over overlapping older text
substitutions. Conflicting effective phonetic rules and direction ranges that
split a matching term fail validation.
For an IPA-capable profile, the selected segment receives an IPA override.
Other profiles synthesize only an explicitly supplied respelling. An
unsupported IPA-only match blocks synthesis and remains portable in a
timeline or SSML export. Export warning codes
`pronunciation_ipa_unsupported` and `pronunciation_respelling_used` describe
the effective route. Projects without the optional table retain their
previous configuration and output contracts.

Version 0.7.7 also supports `qwen3-base` profiles with `voice=reference` and a
project-local `reference_id`. `audio-reference create --project PATH --audio WAV
--transcript-file TXT` stores an immutable `lixity-audio-reference/1` object and
returns its ID with a `quality` object (`lixity-audio-reference-quality/1`:
descriptive level, noise, clipping and bandwidth measurements with
uncalibrated heuristic notes, not a quality score). `audio-reference inspect
--project PATH --reference-id ID` returns the same object plus `reference_id`
for an existing reference. Inspect is read-only; create retains the reviewed WAV
and transcript under `.lixity/audio-references/` (separate from Research backups). `audio-reference record --project PATH
[--duration SEC] [--gain N] [--calibration-text] [--variant phonetic|short] [--language de|en] [--transcript TXT | --transcript-file FILE] [-o OUT.wav]` records directly
from hardware via OSS tools (`arecord`, `pw-record`, `ffmpeg`). With a supplied
transcript or calibration text, it saves a reference; without either, no reference
is created. `-o` separately writes the captured WAV. The supplied text is not
automatically verified against the recorded speech.
When `--calibration-text` is passed, a live teleprompter prints the phonetically balanced text ("Nordwind und Sonne").
`audio-reference generate --project PATH [--language de|en] [--variant phonetic|short] [--voice-description DESC]` generates
a synthetic reference audio from the calibration text via VoiceDesign.
`audio-reference calibration-text [--language de|en] [--variant phonetic|short]` prints the calibration passage.
`audio-microphone [status|set|devices|calibrate] [--device DEVICE] [--gain N] [--card C] [--control NAME] [--json]` inspects or sets hardware capture gain and enumerates detected audio devices. Use `--device` with `status` or `calibrate`. `status` and `set` accept `--card` and `--control`.
`audio-calibrate [--device DEVICE] [--gain N] [--duration SEC] [--json]` measures one test recording,
optionally setting the requested gain once. It returns `lixity-audio-calibration/1`
with peak dBFS, clipping, a quietest-window RMS floor estimate and a heuristic
gain recommendation when a specific physical input can be attributed to its
mixer. `mixer` gives that ALSA card ID and control when available. A missing
association leaves `recommended_gain` null. `signal_present` indicates whether
the measured sample contains any nonzero PCM values. The check can run without
a gain change.
The browser teleprompter (`#reader-teleprompter`, key `P`) reads the selected profile's
canonical manuscript speech plan without synthesis. It displays all current range controls,
spelling substitutions and explicit IPA ruby with approximate scrolling. Dossier context
is a separate presentation; a heuristic title/tag match is not a verified research association.
Portable browser takes use `lixity-audio-take/1` JSON sidecars: `audio` contains filename,
SHA-256, PCM format/channels/rate/width, frames and duration; `transcript` contains text and
`missing|draft|confirmed` status. Import validates bytes and metadata before replacing a draft.
The reading script is not automatically a confirmed transcript. This contract is distinct
from the timestamped `lixity-audio-transcript/1` evidence used by `audio-verify`.
The browser handoff uses the existing `lixity:open-speech-studio` document event
with `mode:"reference"`, the validated `take` and captured
`context:{project_token,source_sha256}`. It does not save a reference. Current
context is checked before accepting the draft; confirmation and the normal
reference-save endpoint remain explicit actions.
The `quality` field is additive
to `lixity-audio-reference-created/1`. Reference bytes and transcript are private project data,
not cache; they are validated and bound to job context and cache identity.
Base profiles and passage ranges reject nonempty delivery instructions. A Base
worker must be selected explicitly; it does not infer or assign character voices.
Older installations that do not support the new engine reject these profiles.
The [reference-voice workflow](AUDIO.md#experimental-reference-voices) describes
human-controlled recording and review, the 1–60 second PCM format, exact
transcript and an unsaved Base preview. Format and immutable-record checks do
not verify that the transcript matches the sound or that a voice is suitable.

`POST <prefix>/voice-reference-take` accepts the selected `project_token` and
`source_sha256`, plus optional numeric `target_seconds` (1–60, default 60)
and `words_per_minute` (60–250, default 130). It returns the read-only CLI
selection contract `lixity-reference-take/1` under `take`, with the source
digest and either a passage or `status: insufficient_source`. A stale
project or manuscript returns the same context conflict as other speech routes.

<a id="project-voice-probes-and-reference-sets-unreleased"></a>

#### Project voice probes and reference sets

`lixity audio-reference probe-script --project PATH [--target-seconds N]`
reads the project's configured manuscript and prints `lixity-voice-probe-script/1`
JSON to stdout. `N` is a strict integer from 120 through 180 (default 150). It is
read-only and creates no reference or settings state. The
existing `create`, `inspect`, `record`, `generate` and `calibration-text` actions
are unchanged. The complete set workflow is HTTP/UI-only.

`POST <prefix>/voice-probe` accepts exactly the required `project_token` and
`source_sha256`, plus optional strict integer `target_seconds` (120–180, default
150). It derives the current script from the selected manuscript and root-local
settings and returns `{ok:true, probe:...}` without writing project files. The
probe contains `schema_version`, `status`, `language`, `target_seconds`,
`estimated_seconds`, `duration_method`, `method_version`, `source_sha256`,
`settings_sha256`, `selected_terms`, `covered_terms`, `term_provenance`,
structured `warnings`, `parts` and `probe_sha256`. Each 1-based part contains its
text, word count, terms, sentence records, `substitutions` and `phonemes`.
Span offsets are Unicode code points with an exclusive end
in that part's text, not Markdown bytes or UTF-16 positions.

Only `status: "ready"` permits saving. See the [voice probe workflow](AUDIO.md#project-specific-voice-calibration-probe)
for all three statuses and the 3–6 sentence-aligned part and 120–180 second
estimate rules. See [methods](METHODS.md#145-project-specific-voice-probe-script)
and [limits](STABILITY.md#voice-probe-and-reference-set-limits).

`POST <prefix>/audio-reference-set` implements `action: "save"|"inspect"|"delete"`.
All actions require the current `project_token` and `source_sha256`; tokens guard
selected context, not authentication. Unknown fields fail. Invalid input returns
400; changed selected context returns 409 with `code:"stale-context"`.

For `save`, the required fields are `action`, `project_token`, `source_sha256`,
`probe_sha256`, `target_seconds`, `allow_retention`, `fallback_part_index` and
`parts`; `profile_id` is optional. The server regenerates the current probe and
accepts only its exact 64-hex `probe_sha256`; arbitrary browser-supplied script
text is not a save input. A changed probe returns `code:"stale-probe"`, a non-ready
probe returns `code:"probe-not-ready"`, and retention must be the JSON boolean
`true` (`code:"retention-required"` otherwise). `fallback_part_index` is a strict
1-based integer within the current part count.

`parts` must contain one object per current probe part, in order, with exactly
`index`, base64 `audio`, `transcript` and `confirmed`. Indices are consecutive
from 1 and every `confirmed` value must be the JSON boolean `true`. Audio uses the
existing single-reference WAV rules (1–60 seconds, mono 24 kHz 16-bit PCM), and
transcripts are nonblank exact reviewed text. Lixity does not run ASR or compare
the transcript with the script/audio. Before any write it validates 3–6 distinct
members, the complete probe, hashes, fallback and actual summed PCM duration of
120–180 seconds inclusive. The set and its members are immutable
`lixity-audio-reference-set/1` and `lixity-audio-reference/1` records under
`.lixity/audio-references/`; identical retries reuse the same records.

A successful save returns
`schema_version:"lixity-audio-reference-set-created/1"`, `reference_set`,
`activation`, `reload_required`, optional `refresh_warning`, and separate
`references` and `reference_sets` arrays. `activation.state` is `activated`,
`failed` or `not_requested`; saving never implicitly changes the profile engine.
The inspection projection contains the set ID, `kind:"set"`, part count, actual
total duration, language, source/settings/probe hashes, fallback index, terms,
complete probe and ordered parts. Each part has its 1-based `index`, opaque `id`,
exact `transcript`, measured duration, on-demand `quality` projection and
`fallback` boolean. Set list summaries omit transcripts and remain separate from
single-reference summaries.

For `inspect` and `delete`, send exactly `action`, `project_token`,
`source_sha256` and `reference_id`. Inspect returns
`schema_version:"lixity-audio-reference-set-inspection/1"` with the same
`reference_set` projection. Delete removes only the set manifest and returns the
updated `references` and `reference_sets` arrays; all member recordings remain.
Delete is blocked while a saved profile uses the set or any member. The existing
single-reference delete action is likewise blocked while a set references that
member (`code:"reference-in-use"` for a profile conflict).

`GET <prefix>/speech` keeps `lixity-speech-local/1` and additively returns
`references`, `reference_sets`, `voice_probe_format` (schema, minimum/maximum/default
seconds and 3–6 part bounds) and
`reference_set_format:"lixity-audio-reference-set/1"`. `GET /api` advertises
`capabilities.voice_calibration_probe` and `capabilities.audio_reference_sets`.
`GET <prefix>/speech-audio` accepts a set `reference_id` only with a valid
1-based `part_index`; a single `reference_id` rejects `part_index`. The response
is that exact member WAV.

A schema `/5` profile's existing opaque 64-hex `reference_id` accepts either a
single or set identity; no settings-schema migration is needed, and
`lixity-audio-reference/1` is unchanged. Engine capability `reference_modes`
identifies support. ZONOS3 and IMS-Toucan use all ordered parts and the
normalized-mean embedding aggregation described above. Qwen Base uses only the
set's fallback part through the existing singular request fields. Coqui/OpenVoice
and retained F5-TTS reject sets. OpenAI-compatible providers receive no local
reference data.

See [audio privacy and compatibility](AUDIO.md#privacy-and-compatibility)
for provider inputs, cache and logging boundaries, and
[reference-set limits](STABILITY.md#voice-probe-and-reference-set-limits)
for interpretation.

Removed Piper profiles are rejected with actionable migration guidance. Existing
Qwen records retain the `/1` wire contract; saved profiles without an explicit
engine are not silently reinterpreted. `audio-migrate --project PATH --replace
PROFILE=VOICE` emits a read-only JSON replacement summary and `snapshot` token.
Optional repeated `--instructions PROFILE=TEXT` supplies new styles explicitly.
Apply repeats those choices and requires `--apply --backup OUTSIDE.zip
--expected-snapshot TOKEN`. The new private, non-overwriting ZIP backs up root
configs and a verification manifest, without manuscript bytes. Migration retains
IDs, selection, names, languages, pauses and pronunciation replacements, sets
speed to `1.0` and clears style unless explicitly supplied. Source/configuration
or replacement/style changes fail the snapshot checks; only validated audio
settings are atomically persisted. Manuscripts and retained research records are never rewritten.

The v0.7.6 Qwen-only transition intentionally changes the direct Python
`speech` module API. `render_speech_audio` removes `voice_name`, `base_speed` and
`piper_bin`; pass validated delivery choices through `profile=AudioProfile(...)`
and use keyword arguments for `language`, `chapter` and `target`.
`extract_audio_cues` removes `has_emotional_voice` and `base_speed`.
`AudioCue` removes the Piper-specific `length_scale`, `sentence_silence`,
`speaker_id`, `noise_scale` and `noise_w_scale` fields; retained cue fields are
`text`, `kind`, `chapter_num`, `pause_after` and `join_before`.
Both speech functions now default to English. `generate_silence_wav` defaults to
24,000 Hz instead of 22,050 Hz, matching the Qwen PCM path. Callers relying on
those removed arguments, positional layouts or earlier defaults must update;
there is no compatibility engine or native model rate control.

All native speech reads require same-origin access and exactly one
`project_token` plus `source_sha256`. Tokens guard context, not authentication.
`GET /api/speech` returns `lixity-speech-local/1`, settings (or an explicit
configuration error), backend capabilities and source chapter bounds.
The status request also accepts one optional `engine` with a key from the
backend capabilities. This lets a settings editor check an engine before
saving the profile. Other speech reads keep their required context and fields.
`audio_settings_present` reports whether the project has stored audio settings.
Engine capabilities can include a `short_name` for compact controls. The
`name` remains the full display name, and the engine key identifies saved profiles.
When `settings` is null, this distinguishes missing configuration from an
existing configuration that could not be read.
`profile_constraints` supplies the profile count limit and default paragraph and
scene pauses. The Qwen preset capabilities supply their initial `default_voice`.
`reference_format` supplies the WAV sample rate, channel count, bit width,
minimum and maximum seconds, maximum WAV bytes, and maximum transcript length
in characters.
`reference_recording` gives `default_seconds`, the effective `duration_seconds`,
the project `reference_seconds` override or null, and `configuration_error`.
A malformed recording preference has a null effective duration. The project
key is `[audio_recording] reference_seconds` in `lixity.toml`. Use the existing
`POST /api/settings` with the current `project_token` and
`"audio_recording": {"reference_seconds": 45}` to save the preference. An empty
recording object restores the built-in default. See
[author voice recording](AUDIO.md#author-voice-recording-and-listening).
A `control_support` object per engine reports `pronunciation: "text_substitution"`,
`direction: "model_interpreted" | "unsupported"`, `pauses: "explicit_silence"`,
`pause_seconds` bounds, and boolean `phonemes`, `ssml` and `precise_rate`.
When present, `prosody` describes each supported field's bounds, default and
implementation. This is adapter support. If an engine advertises
`configurable_instructions`, resolve direction against the selected profile's
`supports_instructions` declaration, as the server does when compiling a
render plan. Model-interpreted delivery still requires listening review.
For native profiles, the additive `workers` list probes each distinct registered
native endpoint once. Entries identify supported `engines`, a readable `service_name`, `target`, `state`
(`ready`, `starting` or `unavailable`), `transport` (`loopback` or `ssh`),
`model` (an allowlisted native model name or null) and `model_matches`
(always null in this endpoint because it does not supply a comparison model).
The native UI compares the returned model with the currently selected profile;
unknown identities stay unknown. A snapshot does not guarantee future readiness,
and the UI does not switch or download a worker. After validating the workspace,
the server probes those endpoints concurrently outside the workspace lock, with a
1.5-second timeout per endpoint. For a selected external profile, the single
worker entry identifies that profile's engine in `engines`. The fixed local
MLX-Audio binding checks the runtime and model cache. An HTTP provider reports
unknown readiness without a network probe.
The strict `requires_migration` boolean identifies retained Piper profiles: normal settings
saves cannot replace them, and the dialog disables replacement controls until
explicit migration. Unrelated settings saves remain available.
`GET /api/speech` reports `can_trim_take` when the server has an explicitly
configured SoundCraft executable and `take_trim_limit_seconds` for its input
limit. `POST /api/audio-take-trim` accepts exactly
`project_token`, `source_sha256`, base64 WAV `audio`, `start_frame` and
exclusive `end_frame`. It processes 24 kHz mono PCM16 takes of up to 120 seconds
and returns `ok` with base64 `audio` for a verified 1–60 second excerpt. The
server checks the workspace context before and after processing and the exact
PCM slice before returning. The request includes neither a file path nor a
transcript and leaves project files untouched. See the
[optional SoundCraft setup](AUDIO.md#trim-a-take-locally-with-soundcraft).
`POST /api/audio-microphone` action `status` accepts the selected ALSA `device`
and returns the available devices and that input's mixer status. `gain_info`
is available when the capture control and its bounds are verified. Its `writable`
flag tells whether Lixity can write across the reported hardware range. Action
`set_gain` reads back the requested `card` and `control` after applying gain.
`POST /api/audio-microphone` action `save_reference` accepts captured `project_token` and
`source_sha256` together. A partial binding fails with 400; changed complete bindings
fail with 409 before any reference or settings write. Current browser clients always
send both. Tokenless callers retain legacy current-workspace behavior and must not
use it for a recording captured before a workspace change. Reference storage and
activation have distinct outcomes: `activation.state` is `activated`, `failed` or
`not_requested`, with a readable message. Saving never implicitly changes the profile's
engine. If settings publication succeeds but view refresh fails, activation remains
`activated`; `reload_required` and `refresh_warning` report the separate refresh issue.
`POST /api/audio-microphone` action `delete_reference` requires the same project and
source binding plus one exact `reference_id`. A saved profile that uses the recording
causes a 409 response with code `reference-in-use`. Success returns the deleted ID.
The operation leaves profile settings and other project files intact.
`POST /api/speech-render` accepts those context fields, `mode: preview|chapter`,
a positive `chapter`, and either `profile_id` or a validated draft `profile`.
Optional `fresh_audio` is a strict boolean: true bypasses reuse for that render.
In 0.8.0, optional `ignore_direction` is a strict boolean, default false,
for both `/api/speech-render` and `/api/speech-plan`.
When true, both preview and chapter rendering omit saved passage directions,
including range-specific voice assignments and pauses. A directly supplied
`draft_direction` may still be applied in a preview subject to its normal
validation; the native UI omits its draft from the request when the switch is on.
This is an invocation-only choice: profile instructions,
pronunciation, speed and standard pauses remain active, and saved direction is
not modified. The native switch starts off each time its dialog opens.
Optional `target` is `local` (default) or `jetson`; unavailable targets fail
explicitly without switching to another machine or model.
Execution location is per render and is not stored in `audio` voice profiles.
Preview may include the exact displayed `paragraph` identity (`start_line`,
`end_line`, `paragraph_sha256`). Browser-provided text, paths and unknown request
fields are rejected. In 0.8.0, an anchored preview without an explicit
paragraph selects all planned segments of the first anchored paragraph, just as
the CLI preview does. Both explicit and implicit anchored previews reject plans
over 6,000 spoken characters rather than silently shortening them. The context
excerpt identifies the selected original passage; it is capped at 600 characters
plus an ellipsis. For an anchored preview, `truncated` is false because the
selected paragraph is rendered in full, even when its display excerpt is shorter.
If the chapter has no anchored paragraph or list item, preview fails explicitly;
quote blocks cannot currently be selected for preview. Chapter renders retain
their existing handling of headings and quote blocks.

Rendering returns HTTP 202 with `job` (`id`, `state`, `done`, `total`, `message`,
`context`, plus optional `queue_position`). `GET /api/speech-job` polls it with the same context and `id`. States
are `pending|running|ready|cancelled|stale|error`; model segment cancellation may
remain running until that call returns. `POST /api/speech-cancel` takes the same
context and job ID. `GET /api/speech-audio` downloads only ready, still-current
WAV bytes. At most one render is active; completed temporary jobs expire after
30 minutes or bounded store eviction. Source/project/settings changes invalidate
results, including an earlier selection revisited later. No manuscript bytes or
research archive records are changed.

The optional Qwen worker listens on 127.0.0.1:8769. Its adapter can also select
the fixed loopback port 8770 for an externally configured Jetson SSH forward.
The worker accepts bounded requests for its configured model at
`/v1/audio/speech`. The native adapter checks model, voice, format and response
size, and rejects redirects. To use another endpoint, explicitly configure an
eligible provider profile. Heavy dependencies and weights are separate machine
resources. There is no automatic backend fallback. See the
[native worker setup](AUDIO.md#native-audio-model-lifecycle).
Worker-only `--codec-device cpu` explicitly places decoding on CPU while a CUDA
talker remains on GPU. Its default `model` follows `--device`; browser payloads
and portable voice profiles cannot change this machine configuration. The same
boundary applies to `--attention auto|eager|sdpa`: `auto` selects eager on CPU
and SDPA on CUDA; operator overrides need actual workload measurements.

Chapter jobs retain verified raw PCM in a private project-keyed user cache
(`$XDG_CACHE_HOME/lixity/speech/<project-hash>/`, default `~/.cache`, 2 GiB per
project). The CLI uses the same store. `--fresh-audio` recomputes entries and
previews remain uncached. A chapter retry starts a new context-bound job and
can reuse matching segments. Cache identity includes effective synthesis inputs,
including the external endpoint or reference identity when applicable. For a
reference set it also includes the aggregation contract/version and the Qwen
Base fallback index. It does not fingerprint local checkpoint bytes. Clear or
refresh the cache after those assets change.

PCM assembly applies bounded internal 5 ms edge fades after any
per-segment tempo conversion. Frame counts and explicit pause lengths stay
unchanged. The raw cache is stored before tempo, fades and pauses so reads can
reuse the same synthesis in a different sequence. Audio cache entries remain
distinct from retained references and from generated chapter artifacts.

## Passage speech direction

`lixity audio-direction inspect --project PATH [--manuscript PATH]` is read-only.
It emits `lixity-audio-direction-view/1`: `source_path`, source/settings/direction
SHA-256 snapshots, `passages` with exact `anchor`, `chapter`, spoken `text`, and
`directions` with stable `id` and `stale`. Offsets are Unicode code points in
that spoken projection rather than Markdown bytes or browser UTF-16 positions.
`save --input FILE` and `remove --id ID` require all three observed hashes via
`--expected-source`, `--expected-settings`, `--expected-direction`. JSON input is
bounded to 4 MiB. Output contains private text. The ledger uses
`lixity-audio-directions/1` or `/2` with structured prosody, with a 4 MiB and
10,000-entry limit.

In 0.8.0, `add --chapter N --line N` resolves one spoken passage and
captures its three snapshots internally. Supply at least `--instruction`,
`--profile-id`, `--pause-before`, or `--pause-after`; optional `--start` and
`--end` address Unicode code-point offsets in the spoken projection. The write
uses the same concurrency and overlap checks as `save`, and refuses an existing
identical range instead of replacing it. Inspect the returned state to verify the
selected passage. This does not infer or assign speakers.

Direction object: `anchor={start_line,end_line,paragraph_sha256}`, `start=0`,
nullable `end` (whole remaining passage), nullable saved `profile_id`,
`instructions` (maximum 2,000 characters), `pause_before=0.0`, nullable
`pause_after` (each explicit pause 0–10 seconds), optional sparse `prosody`, up to
100 `spans` and up to 16 official hidden `controls`. Pause spans use
`{kind:"pause",at,seconds}`, breath spans `{kind:"breath",at}`, and emphasis spans
`{kind:"emphasis",start,end,level:"moderate"|"strong"}`. Unknown fields, invalid
ranges, combining or joiner splits, overlaps and missing profiles fail. Stale
records remain available for explicit review.

Native `GET <prefix>/speech` adds `direction` with that view. POST
`<prefix>/speech-direction` accepts the existing project/source binding,
`expected_settings_sha256`, `expected_direction_sha256`, and exactly one of
`direction` or `remove_id`; saving may also supply the observed original
`replace_id` when adjusting range bounds. Guarded conflicts return 409, invalid requests 400.
POST `<prefix>/speech-plan` accepts the existing render scope and returns
`ok`, `plan`, `context` without inference, a job, audio caching or file creation.
Each plan segment carries effective text, profile, pauses and an anchor when
available. Read the returned `schema_version` and `controls`; extended plans
use `/2` or `/3`. The same endpoint returns the exchange timeline and SSML projection
with explicit limitations. Export supports passage, chapter and manuscript
scope. Render supports preview and chapter scope. `read-aloud --ssml` outputs
markup to stdout without synthesis. `--timeline` outputs the exchange JSON.

Render/plan accept `draft_direction` and optional original `draft_replace_id`
only for preview, never chapter output;
`ignore_direction` is an optional strict boolean for an explicit baseline.
No browser-supplied synthesis text or manuscript filename is accepted. External
provider URLs belong only to validated, explicitly selected profile bindings.
Saving direction changes its ledger snapshot and makes pending/completed jobs
from the old snapshot stale. Profile-only drafts and per-render hardware targets
remain distinct. CLI `--no-direction` ignores saved direction for that render.
Adapters consume validated typed controls. SSML is an exchange export.

When an adapter lacks free-text direction, the compiler retains the instruction
for export with an `unsupported_instructions` warning and rejects a render
that tries to execute it. Supported text direction remains model-interpreted.
For ZONOS3, a passage profile must keep the same model, binding, voice and
reference identity as the narrator. Toucan allows reviewable delivery takes of
the same narrator. The check cannot establish who speaks in a recording.

Version 0.7.7 added the `advanced` `qwen3-design` profile variant with
`voice="design"` and a required `voice_description`. The existing `instructions`
field remains delivery direction; both strings are sent separately to an
explicitly configured VoiceDesign worker, which joins them for Qwen's `instruct`.
The worker's `model` identity is exposed in audio target health. An incompatible
active model is an error, never an automatic model change or fallback. Existing
CustomVoice profile serialization and worker request fields remain unchanged.
Each directed or transport segment is synthesized separately; identical profile
identifiers and descriptions do not establish a shared speaker identity. The
model interprets delivery text together with the voice description, so character
or voice instructions can alter the result. The cache identity includes model,
description and effective instructions; it reuses a segment but does not align
independently generated speaker identities. A `qwen3-base` reference can be
reused, but Base rejects nonempty text direction and still needs listening review.


## CLI audio status and previews

Use `audio-status --help` for engine names supported by the installed version.
`audio-status --json [--project PATH] [--engine ENGINE]` returns `lixity-audio-status/1` with
actual per-target state, model identity and nullable comparison with the selected
project profile or explicitly selected engine. Omitted/unknown information is not a negative match. No
manuscript prose, pronunciations or delivery descriptions are included.
Native target observations can include
`model_state` (`unloaded|loading|loaded|failed`), strict boolean `active`, and
actual `idle_timeout_seconds`. Missing residency is unknown, not proof that a
model is loaded. `state=ready` means the service accepts requests. Health probes
never start inference or extend the idle interval. The raw worker `/health`
includes `runtime` only when the loaded renderer provides resolved values.
For `--engine pokka`, the status returns one local isolated-process target
for the pinned full `bgub/pokka` bundle and its Metal runtime. Readiness
describes installation prerequisites. A saved Pokka profile uses audio
settings schema `/6`, a language-specific preset or a single project
reference, and no provider URL. [Pokka setup](AUDIO.md#pokka-on-apple-silicon)
All native worker entrypoints share configurable 300-second completion-based
idle release; lifecycle policy belongs to the shared worker/service, not the
project profile. See [worker configuration](AUDIO.md#native-audio-model-lifecycle).

`read-aloud --preview` or `--preview-line N` selects a bounded source paragraph,
uses a fresh render and a separate preview output by default; `--plan-only`
retains its existing speech-plan JSON contract. In 0.8.0, `--progress`
writes segment counts and a coarse remaining-time estimate to stderr after two
segments; this estimate excludes final encoding and publication.
CLI publication checks source, effective settings and active direction snapshots
throughout rendering and before atomic replacement.
The `--no-direction` preview is not free of profile instructions, pronunciation,
speed or standard pauses; it also omits saved passage voice assignments and
custom pauses. Separate previews can differ due to sampling or segmentation, so
their audible difference alone does not prove the effect of a single setting.

The existing `lixity.*` logger records audio job/render lifecycle and summaries
at INFO; `LIXITY_SPEECH_LOG_LEVEL=DEBUG` enables the data-flow trace without
enabling unrelated debug branches. Current audio events use
`schema_version="lixity-audio-event/1"`, a random operational ID, per-render
sequence and random span IDs. The operational ID is distinct from the job access
identifier and appears in the Services & audio queue.

DEBUG events cover source/plan access, reference validation/materialization and
embedding or prompt reuse, cache preflight/lookup/store/prune, synthesis
request/response boundaries, pause/tempo/level/fade/encode assembly, atomic
publication, chapter retention and opt-in site-audio selection.
`audio_profile_switch` warns when effective identity or delivery
fields change between segments, using only change booleans. The strict event
registry omits source text, instructions, transcripts, probe terms, IPA, reference
and speaker IDs, paths, URLs, cache/audio hashes, custom provider bindings,
credentials and raw exceptions. A separate worker logs model-load/request outcomes
with its own IDs. Clients may pass the render ID through `X-Lixity-Render-Id`;
the worker accepts only 16 lowercase hexadecimal characters and records `unknown`
otherwise. This untrusted correlation hint is not authentication. CLI stdout and
versioned JSON are unchanged. Service stderr is captured by the managed service;
standalone CLI and worker stderr must be retained separately. These diagnostics
do not prove speaker identity or the loaded model weights behind a cached segment.


### Listening editions (checkout builds)

Use the same explicit project and source tokens as chapter rendering. GET `/api/audio-editions` returns the chapter slots, text fingerprints, editions, takes and selections for the active manuscript. POST to the same route with `action=create`, `name`, `language`, optional `duplicate` or `import_current=true`. Use `action=preview` to verify legacy recordings before copying. Use `action=reassign` to explicitly attach an orphaned take to a current slot. Select with `action=select`, `edition`, `slot`, `take` and the observed `expected` take (null for an empty slot). Include `expected_revision` from the choice, or zero for an empty slot, to detect intervening changes even if the same take was reselected. A stale selection returns HTTP 409. GET `/api/audio-edition-take?id=…` serves verified audio. GET `/api/audio-edition-export?id=…` packages the selected edition. Both require the same context tokens.

When the inventory reports `can_mix`, POST `action=mix` with the context tokens, a current chapter `slot`, and one or two distinct `tracks` of the form `{"take":"…","gain_db":-6}`. The tracks share the same time origin. Optional `start` and `end` are seconds on that timeline. A successful response contains the new take ID under `mixed`. Read the inventory again to retrieve its verified duration, input recipe and available SoundCraft level measurements. Edition selection is a separate author action.

A chapter render may include `fill_edition`. Completion fills a still-empty slot. POST `/api/chapter-recording` with the slot and action `status`, `append`, `preview`, `save` or `discard`. Append accepts base64 mono signed little-endian 16-bit PCM at 24 kHz with the observed byte offset. Preview, save and discard also require the observed offset. Preview returns a PCM WAV without consuming the draft. Save returns the candidate take ID in `take`. Saved microphone takes have origin `recorded`.
