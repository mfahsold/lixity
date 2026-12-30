"""Shared help presentation; parser registration remains the command authority."""
from __future__ import annotations

import argparse
import textwrap


class GroupedHelpFormatter(argparse.RawDescriptionHelpFormatter):
    """Group registered commands without changing their grammar or aliases."""

    def _fill_text(self, text: str, width: int, indent: str) -> str:
        # Keep copyable command lines intact while wrapping explanatory prose.
        lines = []
        for line in text.splitlines():
            if line.startswith("  ") or "https://" in line or not line.strip():
                lines.append(indent + line)
            else:
                lines.append(textwrap.fill(line, width=width, initial_indent=indent,
                                           subsequent_indent=indent, break_long_words=False,
                                           break_on_hyphens=False))
        return "\n".join(lines)

    def _split_lines(self, text: str, width: int) -> list[str]:
        return textwrap.wrap(" ".join(text.split()), width, break_long_words=False,
                             break_on_hyphens=False)

    def _format_action(self, action: argparse.Action) -> str:
        if not isinstance(action, argparse._SubParsersAction):
            return super()._format_action(action)
        groups: dict[str, list[argparse.Action]] = {}
        for choice in action._choices_actions:
            command = action.choices[choice.dest]
            group = command.get_default("cli_group") or "Commands"
            groups.setdefault(group, []).append(choice)
        parts: list[str] = []
        for group, choices in groups.items():
            parts.append(" " * self._current_indent + group + ":\n")
            self._indent()
            parts.extend(self._format_action(choice) for choice in choices)
            self._dedent()
        return "".join(parts)


def command_group(name: str) -> str:
    """Give the top-level entrypoints task-oriented headings."""
    if name in {"project", "project-backup", "project-restore", "service"}:
        return "Projects and local app"
    if name == "research":
        return "Research"
    if name == "read-aloud" or name.startswith("audio-"):
        return "Audio"
    if name in {"dashboard", "export-site", "pdf", "build"}:
        return "Reports and sharing"
    if name in {"serve", "doctor", "about", "completion", "mcp"}:
        return "Setup and automation"
    return "Manuscript analysis"


# Canonical manuals, workflow notes and parseable example invocations.
COMMAND_HELP: dict[str, tuple[str, str, tuple[str, ...]]] = {
    'project-backup': (
        'PROJECT_BACKUP.md',
        'Stop project writers first. Only explicitly selected visible files and retained research '
        'are included by default. Add --include-recovery to retain private editor copies for the selected manuscript. '
        'Output is a new directory; exclusions are reported as JSON.',
        ('lixity project-backup --project ./novel --manuscript manuscript.md --output ./backup',),
    ),
    'project-restore': (
        'PROJECT_BACKUP.md',
        'Verify SHA-256 inventory and research integrity before placing a new project. '
        'Existing destinations are refused. Reports JSON.',
        ('lixity project-restore --from ./backup --to ./restored-novel',),
    ),
    'project': (
        'USAGE.md#lixity-project',
        (
            'Inspects bounded project metadata; does not create folders or rewrite files. An explicit '
            'root uses only its local configuration. Findings are structural observations, not repair '
            'instructions.'
        ),
        ('lixity project --project ./novel', 'lixity project --project ./novel --json'),
    ),
    'analyze': (
        'USAGE.md#lixity-analyze',
        (
            'Prints corpus measurements without editing the manuscript. English is the default unless '
            'project or edition settings choose another language; auto explicitly requests detection. Review '
            'units, coverage and unavailable values. Shared style/tense threshold switches do not alter '
            'these corpus metrics; use style or profile for those comparisons.'
        ),
        ('lixity analyze manuscript.md --language en', 'lixity analyze --project ./novel --edition en --json',
         'lixity analyze --project ./novel --json -o analysis.json'),
    ),
    'profile': (
        'USAGE.md#lixity-profile',
        (
            'The default output is a paragraph profile in JSON. With --layer, use --json for structured '
            'evidence. Preview either tense pattern to check the impact on both counts before editing project settings.'
        ),
        ('lixity profile manuscript.md --language en',
         'lixity profile manuscript.md --layer asl --evidence --json',
         r"lixity profile manuscript.md --language en --preview-past-regex '\b(was|were)\b'"),
    ),
    'excerpt': (
        'AGENTS.md',
        (
            'Prints lixity-excerpt/1 (exact text, source SHA-256, line spans, Unicode codepoint offsets). '
            'Paragraphs are 1-based; #p-N anchors are 0-based. Missing marks report unavailability unless '
            '--strict triggers non-zero exit.'
        ),
        ('lixity excerpt manuscript.md --paragraph 3 --context 1',
         'lixity excerpt manuscript.md --chapter 2 --marks analysis --evidence --json',
         'lixity excerpt manuscript.md --selection-file selection.json --marks research'),
    ),
    'analysis-review': (
        'USAGE.md#lixity-analysis-review',
        (
            'Inspection writes nothing. Saving requires an observation, a status and all three current '
            "--expected-*-sha256 values from the inspection. changed is the author's assertion, not a "
            'verified manuscript edit.'
        ),
        ('lixity analysis-review --project ./novel --json',
         'lixity analysis-review --project ./novel --chapter 2 --json'),
    ),
    'dialogue': (
        'USAGE.md#lixity-dialogue',
        (
            'Reports recognized quoted speech; it does not infer every speaker or detect all dialogue '
            'conventions. Manuscript language defaults to project settings or en.'
        ),
        ('lixity dialogue manuscript.md --language en', 'lixity dialogue --project ./novel --json'),
    ),
    'characters': (
        'USAGE.md#lixity-characters',
        (
            'Uses supplied names or root-local configured character profiles. Counts mentions, not '
            'inferred identities or relationships.'
        ),
        ('lixity characters manuscript.md --names Anna,Ben', 'lixity characters --project ./novel --json'),
    ),
    'pacing': (
        'USAGE.md#lixity-pacing',
        (
            'Measures scene structure, length entropy, sticky-sentence glue and lexical ending cues. '
            'These are heuristic reading aids, not a validated suspense or pacing score.'
        ),
        ('lixity pacing manuscript.md --language en', 'lixity pacing --project ./novel --json'),
    ),
    'scenes': (
        'USAGE.md#scene-registers-and-project-targets',
        (
            'Measures scenes individually across quote shares, half-shifts, opening connectors, closing '
            'hooks (0–3), plateaus and 4-quarter story arcs (--arc for tables and prompts). Filters '
            'narrow output without shrinking the project baseline; latest selects the last measured scene.'
        ),
        ('lixity scenes --project ./novel --latest', 'lixity scenes --project ./novel --arc',
         'lixity scenes manuscript.md --scene 1:1 --json'),
    ),
    'canvas': (
        'USAGE.md#lixity-canvas',
        (
            'Exports scenes and chapters as JSON Canvas 1.0 with word counts, transitions, hooks and '
            'plateau/dynamic color cues (-o writes a file; omit for stdout). Use research canvas for dossiers.'
        ),
        ('lixity canvas --project ./novel', 'lixity canvas --project ./novel -o ./story.canvas'),
    ),
    'motifs': (
        'USAGE.md#lixity-motifs',
        (
            'Repeat --motif NAME=REGEX to declare multiple motifs. Quote patterns in the shell. Results '
            'do not establish whether repetition is accidental.'
        ),
        ('lixity motifs manuscript.md --motif "weather=rain|wind"',
         'lixity motifs --project ./novel --phrases 3 --json'),
    ),
    'showing': (
        'USAGE.md#lixity-showing',
        (
            'Compares lexical cue groups, quotation and short-sentence signals. This does not classify '
            'prose as showing or telling and does not prescribe a rewrite.'
        ),
        ('lixity showing manuscript.md --language en', 'lixity showing --project ./novel --json'),
    ),
    'style': (
        'USAGE.md#lixity-style',
        (
            "Compares usable chapters against this manuscript's reference. Unknown values remain "
            'unavailable; a difference is not a literary-quality score. Explicit overrides take '
            'precedence over project settings.'
        ),
        ('lixity style manuscript.md --language en', 'lixity style --project ./novel --json'),
    ),
    'diff': (
        'USAGE.md#lixity-diff',
        (
            'Compare two manuscript files or recorded revisions across words, sentence dispersion, '
            'length entropy, sticky sentences, and indirect speech. To review editing history, pass '
            'one file or use the configured manuscript of the selected project. Paths passed with '
            '--project are relative to that project. --base-rev and --target-rev select history only.'
        ),
        ('lixity diff draft1.md draft2.md --json', 'lixity diff manuscript.md --json',
         'lixity diff --project ./novel --json'),
    ),
    'dashboard': (
        'USAGE.md#lixity-dashboard',
        (
            'Writes a self-contained manuscript/analysis snapshot; it has no live project writes. Use '
            'service start --open for the interactive app, or export-site for a project reading '
            'website. Review embedded manuscript text before sharing.'
        ),
        ('lixity dashboard manuscript.md --language en -o dashboard.html',),
    ),
    'pdf': (
        'USAGE.md#lixity-pdf',
        (
            'Writes a printable PDF; default layout is report (analysis). Choose editor for annotated '
            'A4, book for A5, sheet for a submission grid or document for neutral A4 prose.'
        ),
        ('lixity pdf manuscript.md --layout editor -o editorial.pdf',
         'lixity pdf --project ./novel --layout book -o reading.pdf'),
    ),
    'export-site': (
        'WORKSPACE.md#export-a-reading-website',
        (
            'Choose --preflight for inspection or --output for an export directory. The default review '
            'mode can include research; reader/companion require --publication-profile. Analysis and '
            'saved chapter audio are reader-only opt-ins. Chapter limits remove later content before '
            'assembly; hidden notes are not access control.'
        ),
        ('lixity export-site --project ./novel --preflight --json',
         'lixity export-site --project ./novel --output ./reading-copy'),
    ),
    'build': (
        'USAGE.md#lixity-build',
        (
            'Runs analysis and compares the artifact set with existing exports. --dry-run performs '
            'those reads/computations but writes nothing. A normal build writes changed exports and '
            'archives replaced artifacts; it never rewrites the manuscript.'
        ),
        ('lixity build --project ./novel --dry-run', 'lixity build manuscript.md --language en'),
    ),
    'serve': (
        'INSTALLATION.md#running-the-server',
        (
            'Runs in the foreground. Ctrl+C stops this process; service stop only manages instances '
            'created by the service controller. Use --no-project for an empty workspace.'
        ),
        ('lixity serve --no-project', 'lixity serve ./novel --port 9000'),
    ),
    'doctor': (
        'USAGE.md#lixity-doctor',
        (
            'Inspects installation metadata and local service state without repairs or restarts. A '
            'healthy stopped service is valid. Exit 1 means reported issues or unavailable diagnostics; '
            'it does not authorize a repair.'
        ),
        ('lixity doctor', 'lixity doctor --port 9000 --json'),
    ),
    'about': (
        'AGENTS.md#choose-the-interface',
        (
            'Describes this installed interface and its heuristic limits. --section commands lists '
            'registered commands and output formats. --section implies JSON.'
        ),
        ('lixity about --json', 'lixity about --section commands'),
    ),
    'mcp': (
        'AGENTS.md#model-context-protocol-mcp-server',
        (
            'Start this command with no arguments to serve read-only tools over standard input and '
            'output using JSON-RPC 2.0. Discover tools and prompts with tools/list and prompts/list. '
            'Send manuscript text, analysis settings or the port of a managed service in tool requests.'
        ),
        ('lixity mcp',),
    ),
    'completion': (
        'INSTALLATION.md#optional-shell-completion',
        (
            'Prints a shell completion script to stdout; it does not install or source it. Redirect it '
            'to a user-writable shell completion directory using the installation instructions.'
        ),
        ('lixity completion bash', 'lixity completion zsh'),
    ),
    'read-aloud': (
        'AUDIO.md#lixity-read-aloud',
        (
            'Renders via the matching native worker or an explicit external profile (new defaults use '
            'speed 1.1; MP3 needs FFmpeg). Segment cache is skipped on --preview; --project + --chapter '
            'retains WAV in .lixity/audio/exports/. Export/plan flags never synthesize or start workers.'
        ),
        ('lixity read-aloud --project ./novel --preview --plan-only',
         'lixity read-aloud --project ./novel --preview --speed 1.0 -o preview.wav'),
    ),
    'audio-export-plan': (
        'AUDIO.md#audio-export-and-external-providers',
        (
            'Writes a timeline JSON (default) or lossy --ssml plan without workers, saved audio or '
            'provider calls. Use read-aloud --plan-only for the native speech plan.'
        ),
        ('lixity audio-export-plan --project ./novel -o manuscript.timeline.json',
         'lixity audio-export-plan --project ./novel --chapter 2 --ssml -o chapter-2.ssml'),
    ),
    'audio-status': (
        'AUDIO.md#audio-status',
        (
            'Probes Qwen endpoints (or --engine / MLX ZONOS3 runtime/cache readiness) read-only without '
            'starting workers or loading weights.'
        ),
        ('lixity audio-status --project ./novel --json', 'lixity audio-status --engine qwen3-base --json'),
    ),
    'audio-microphone': (
        'AUDIO.md#microphone-settings-and-calibration-audio-microphone-audio-calibrate-audio-reference-record',
        (
            'Inspects inputs/mixers (status, devices), sets ALSA gain (set --gain), or runs a test '
            'capture (calibrate) via local capture tools.'
        ),
        ('lixity audio-microphone devices --json',
         'lixity audio-microphone set --card 1 --control Mic --gain 35'),
    ),
    'audio-calibrate': (
        'AUDIO.md#microphone-settings-and-calibration-audio-microphone-audio-calibrate-audio-reference-record',
        (
            'Records a short temporary capture (with optional ALSA --gain) to measure level and suggest '
            'mixer adjustments.'
        ),
        ('lixity audio-calibrate --duration 8 --countdown 4 --json', 'lixity audio-calibrate --gain 35'),
    ),
    'audio-reference': (
        'AUDIO.md#experimental-reference-voices',
        (
            'Manages project voice references under .lixity/audio-references/ (create, inspect, record, '
            'generate via VoiceDesign, calibration-text, reference-take, probe-script with '
            '--target-seconds 120–180). Review transcript fidelity yourself.'
        ),
        ('lixity audio-reference calibration-text --language en --variant short',
         'lixity audio-reference create --project ./novel --audio reference.wav --transcript-file '
         'reference.txt',
         'lixity audio-reference probe-script --project ./novel --target-seconds 150'),
    ),
    'audio-import': (
        'AUDIO.md#retain-or-import-chapter-audio',
        (
            'Imports mono/stereo 16-bit PCM WAV (8–192 kHz, ≤ 200 MiB) into .lixity/audio/exports/ using '
            'reviewed --source-sha256 from audio-direction inspect (no format check or ASR).'
        ),
        ('lixity audio-direction inspect --project ./novel',
         'lixity audio-import --project ./novel --chapter 2 --audio chapter-2.wav --source-sha256 '
         'REVIEWED_FULL_MANUSCRIPT_SHA256'),
    ),
    'audio-transcribe': (
        'AUDIO.md#mlx-audio-on-apple-silicon',
        (
            'Sends one audio file to an OpenAI-compatible MLX-Audio endpoint (default Parakeet TDT v3 '
            'at 127.0.0.1:8000); review output text and word timestamps separately.'
        ),
        ('lixity audio-transcribe chapter-2.wav --language de -o chapter-2.asr.json',
         'lixity audio-import-transcript chapter-2.wav chapter-2.asr.json --language de -o '
         'chapter-2.words.json'),
    ),
    'audio-import-transcript': (
        'AUDIO.md#inspect-and-compare-externally-generated-audio',
        (
            'Converts an external ASR JSON object (words[] or segments[].words[]) and audio SHA-256 '
            'into lixity-audio-transcript/1 without running recognition.'
        ),
        ('lixity audio-import-transcript chapter-2.wav whisper-output.json --language en -o '
         'chapter-2.words.json',
         'lixity audio-import-transcript chapter-2.wav whisper-output.json --model local-recognizer'),
    ),
    'audio-inspect': (
        'AUDIO.md#inspect-and-compare-externally-generated-audio',
        (
            'Audits WAV/FLAC/MP3 signal properties locally (FFmpeg for compressed formats); supply '
            '--plan plus --transcript for text/pause comparison.'
        ),
        ('lixity audio-inspect chapter-2.wav',
         'lixity audio-inspect chapter-2.wav --plan chapter-2.timeline.json --transcript '
         'chapter-2.words.json --language en'),
    ),
    'audio-verify': (
        'AUDIO.md#inspect-and-compare-externally-generated-audio',
        (
            'Compares WAV/FLAC/MP3 against required --plan (and optional --transcript for text/pause '
            'alignment) without running speech recognition.'
        ),
        ('lixity audio-verify chapter-2.wav --plan chapter-2.timeline.json',
         'lixity audio-verify chapter-2.wav --plan chapter-2.timeline.json --transcript '
         'chapter-2.words.json --language en'),
    ),
    'audio-direction': (
        'AUDIO.md#passage-direction',
        (
            'inspect reads anchors/hashes; add writes a new range; save/remove update '
            '.lixity/audio-directions.json with --expected-* hashes without editing prose or synthesizing.'
        ),
        ('lixity audio-direction inspect --project ./novel',
         "lixity audio-direction add --project ./novel --chapter 1 --line 5 --instruction 'Read calmly.'"),
    ),
    'audio-migrate': (
        'AUDIO.md#audio-settings-upgrades-and-recovery',
        (
            'Previews schema migrations by default; --apply requires --expected-snapshot and an '
            'external --backup ZIP before updating root-local audio settings.'
        ),
        ('lixity audio-migrate --project ./novel --to-schema-5',
         'lixity audio-migrate --project ./novel --to-schema-5 --apply --expected-snapshot REVIEWED_TOKEN '
         '--backup ../novel-audio-schema5.zip',
         'lixity audio-migrate --project ./novel --to-schema-6'),
    ),
    'service': (
        'INSTALLATION.md#running-the-server',
        "",
        (),
    ),
    'research': (
        'research/USAGE.md',
        "",
        (),
    ),
}


def finish_command_help(parser: argparse.ArgumentParser, name: str) -> None:
    """Append task help after command-specific parser construction is complete."""
    from .site import docs_url

    manual, notes, examples = COMMAND_HELP[name]
    sections: list[str] = []
    if notes:
        sections.append(textwrap.fill(notes, width=76, break_long_words=False, break_on_hyphens=False))
    if name in {"read-aloud", "audio-export-plan", "audio-direction"}:
        sections.append(textwrap.fill(
            "VoiceDesign generates segments independently and role-specific direction can change the voice. "
            "Base uses a saved reference and skips free-form direction. Compare short read-aloud --preview takes. "
            "--no-direction skips passage cues and voices while keeping pronunciation and tempo.",
            width=76, break_long_words=False, break_on_hyphens=False))
    if name in {"read-aloud", "audio-export-plan"}:
        from .speech_profiles import QWEN_VOICES

        sections.append(textwrap.fill(
            "qwen3 preset voices: " + ", ".join(QWEN_VOICES) + " (no German-native preset). "
            "IMS-Toucan supports reference voices, IPA and structured prosody; F5/Piper details live "
            "in the audio manual.",
            width=76, break_long_words=False, break_on_hyphens=False))
    if parser.epilog:
        sections.append(parser.epilog)
    if examples:
        sections.append("Examples:\n" + "\n".join("  " + example for example in examples))
    if docs_url(manual) not in (parser.epilog or ""):
        sections.append("Manual: " + docs_url(manual))
    parser.epilog = "\n\n".join(sections)
    parser.formatter_class = GroupedHelpFormatter
    parser.set_defaults(cli_group=command_group(name))
    group_options(parser, name)


AUDIO_OPTION_HELP: dict[str, dict[str, str]] = {'read-aloud': {'--output': 'WAV/MP3 target for rendering; plan/SSML/timeline file for export (export '
                            'default: stdout; audio default: workspace-root/<slug>[-preview|-chapter-N].wav)',
                '--chapter': 'Select a 1-based manuscript chapter for rendering or export; also constrains '
                             'previews',
                '--language': 'Override speech language for this invocation (default: saved profile, then '
                              'project setting or en)',
                '--plan-only': 'Print the native speech-plan JSON, or write it with -o; no synthesis',
                '--fresh-audio': 'Recompute speech segments and refresh enabled cache entries instead of '
                                 'reusing them',
                '--speech-target': 'Native execution target (default: local); Jetson supports Qwen only and '
                                   'needs its configured SSH forward; external profiles use their provider '
                                   'URL',
                '--engine': 'Select a native engine, local Pokka or MLX-Audio on Apple Silicon, '
                            'or an OpenAI-compatible provider',
                '--voice': 'Qwen preset, design for VoiceDesign, reference for reference engines, thorsten '
                           "for Coqui, a Pokka preset, or the external provider's voice identifier"},
 'audio-microphone': {'action': 'status (default): inspect mixer; devices: list inputs; set: change '
                                'gain; calibrate: measure a test recording',
                      '--gain': 'set/calibrate: requested ALSA raw gain (implementation accepts 0-100; '
                                'actual mixer range depends on hardware)',
                      '--card': 'status/set: ALSA card index or ID (uses the default mixer if omitted)',
                      '--control': 'status/set: explicit ALSA mixer control',
                      '--device': 'status/calibrate: capture input ID from audio-microphone devices'},
 'audio-calibrate': {'--duration': 'Recording length in seconds, 1-30 (default: %(default)s)',
                     '--gain': 'Attempt to set the input ALSA capture gain before recording (accepted 0-100; '
                               'hardware range varies)',
                     '--device': 'Capture input ID from audio-microphone devices (uses the system default if omitted)'},
 'audio-reference': {'--project': 'Existing explicit project root; required except for calibration-text',
                     '--audio': 'create: {minimum}-{maximum} second mono 16-bit PCM WAV at 24 kHz '
                                '(maximum {mib} MiB)',
                     '--duration': 'Record for {minimum}-{maximum} seconds. Overrides project audio_recording.reference_seconds. '
                                   'Defaults to {default:g} seconds or {maximum} for the full phonetic calibration text.',
                     '--gain': 'record: attempt default ALSA mixer gain before capture (accepted 0-100; '
                               'hardware range varies)',
                     '--language': 'generate/calibration-text/record --calibration-text: text language '
                                   '(default: de); probe-script: explicit override, otherwise project language '
                                   'including auto',
                     '--variant': 'calibration-text or record --calibration-text: passage variant (default: '
                                  'phonetic); generate ignores this option',
                      '--target-seconds': 'probe-script: target duration from 120 to 180 seconds (default: '
                                          '%(default)s)',
                     '--transcript-file': 'create/record: exact UTF-8 transcript (record prefers a nonempty '
                                          '--transcript)',
                     '--output': 'record only: write raw WAV; without a transcript this is the only retained '
                                 'audio'},
 'audio-import-transcript': {'transcript': 'External ASR JSON object with words[] or segments[].words[]',
                             '--model': 'Recognizer provenance label (default: model/asr_model field, '
                                        'otherwise unknown)',
                             '--output': 'Write converted transcript JSON to this file (default: stdout)'},
 'audio-direction': {'--expected-source': 'save/remove: observed source_sha256 from inspect',
                     '--expected-settings': 'save/remove: observed settings_sha256 from inspect',
                     '--expected-direction': 'save/remove: observed direction_sha256 from inspect',
                     '--pause-before': 'add: silence before the selected range, 0-10 seconds',
                     '--pause-after': 'add: silence after the selected range, 0-10 seconds',
                     '--start': 'add: inclusive 0-based offset in passage spoken Unicode code points '
                                '(default: 0)',
                     '--end': 'add: exclusive offset in passage spoken Unicode code points (default: passage '
                              'end)'},
 'audio-migrate': {'--replace': 'Piper replacement mode: choose PROFILE=QWEN_PRESET for every removed '
                                'profile; repeat as needed',
                   '--instructions': 'Piper replacement mode: explicit PROFILE=TEXT delivery instructions '
                                     '(default: empty)',
                   '--backup': 'Apply only: new non-overwriting configuration backup ZIP outside the project',
                   '--expected-snapshot': 'Apply only: exact snapshot from the reviewed preview with '
                                          'identical choices'}}

AUDIO_OPTION_HELP["audio-export-plan"] = {
    **AUDIO_OPTION_HELP["read-aloud"],
    "--output": "Write timeline JSON or SSML to this file (default: stdout)",
    "--plan-only": "Already enabled; use read-aloud --plan-only for native speech-plan JSON",
}


def group_options(parser: argparse.ArgumentParser, name: str) -> None:
    """Present dense option lists by task, preserving actions and exclusions."""
    groups: list[tuple[str, str, tuple[str, ...]]] = []
    if name in {"read-aloud", "audio-export-plan"}:
        groups = [
            ("Text and output", "Choose the source, scope and destination", (
                "--project", "--output", "--chapter", "--preview", "--preview-line", "--language")),
            ("Voice and delivery", "Overrides apply to this invocation; they do not save profiles", (
                "--profile", "--engine", "--voice", "--reference-id", "--voice-description",
                "--instructions", "--speed", "--no-direction", "--keep-markers")),
            ("Plan export", "No synthesis request; valid project/profile settings are still required", (
                "--plan-only", "--timeline", "--ssml")),
            ("Worker, provider and cache", "Rendering-only flags do not generate audio in plan-export mode", (
                "--speech-target", "--base-url", "--model", "--api-key-env", "--supports-instructions",
                "--no-audio-cache", "--fresh-audio", "--progress")),
        ]
    elif name == "audio-reference":
        groups = [
            ("Project reference", "Read or explicitly retain a reference in this project", (
                "--project", "--reference-id", "--audio", "--transcript-file", "--transcript")),
            ("Microphone recording", "Options for record; no browser microphone permission is involved", (
                "--duration", "--gain", "--device", "--calibration-text", "--output")),
            ("Reading text and synthetic voice", "Check each option's applicable actions", (
                "--language", "--variant", "--voice-description")),
        ]
    elif name == "export-site":
        groups = [
            ("Project and destination", "Inspect with --preflight or write with --output", (
                "--project", "--manuscript", "--language", "--output", "--preflight", "--json")),
            ("Reader selection", "Review is the default; reader/companion require a publication profile", (
                "--mode", "--publication-profile", "--max-chapter", "--analysis", "--include-audio")),
            ("Retained research", "Review the selected content and permissions before sharing", (
                "--include-research", "--include-source-files")),
        ]
    thresholds = ("--preset", "--z-mild", "--z-strong", "--fdr-q", "--fdr-method",
                  "--dim-threshold", "--flag-min-severity", "--min-chapters")
    if name not in {"service", "research"} and "--preset" in parser._option_string_actions:
        note = ("These shared switches do not change this command's measurements"
                if name in {"analyze", "dialogue", "pacing", "showing"}
                else "Optional overrides; displayed defaults are built-in values, before project settings")
        groups.append(("Review thresholds", note, thresholds))
    for title, description, options in groups:
        actions = [parser._option_string_actions[option] for option in options
                   if option in parser._option_string_actions]
        if not actions:
            continue
        group = parser.add_argument_group(title, description)
        for action in actions:
            if action in parser._optionals._group_actions:
                parser._optionals._group_actions.remove(action)
                group._group_actions.append(action)
