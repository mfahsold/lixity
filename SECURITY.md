# Security policy

## Report a vulnerability privately

Email [mfahsold@googlemail.com](mailto:mfahsold@googlemail.com?subject=Lixity%20security%20report)
with the subject **Lixity security report**. Use this address for suspected
vulnerabilities and accidental exposure of private data. Keep the report and
follow-up details out of public issues, pull requests and discussions.

Tell us which part of Lixity is affected, what access is required, and what
data or actions could be exposed. Include your OS and the version, build or
deployment you tested:

| Where you saw it | What to include |
| --- | --- |
| CLI or Python API | Output of `lixity --version`, Python version and install method |
| Local browser workspace | Running version from `lixity doctor`, browser version and route without workspace IDs or query parameters |
| Desktop app | Version from **About Lixity**, OS and architecture, installer filename and source commit if available |
| Public website, demo or exercise | Public URL, browser version and [deployment source](https://lixity.de/deployment.json) |

Describe the observed behavior and, if possible, use a small synthetic example.
A first report can be brief. Review any logs or screenshots before sending.
Keep manuscript text, recordings, agreement details, credentials and
private project paths out of email. If sensitive evidence is essential,
ask about a safe way to share it before attaching anything.

The maintainer will coordinate investigation, affected versions and disclosure
with you. Please agree on timing before sharing details publicly.
[Maintainer response procedure](CONTRIBUTING.md#handling-security-reports)

## What this policy covers

Report issues in the [latest published Python release](https://github.com/mfahsold/lixity/releases/latest),
current source, desktop builds distributed by the project, or the public
site and its demos. Reports about earlier versions are welcome. Fixes are
developed on `main`. Backports are considered case by case.

## Where your data goes

- **Local workspace.** Built-in analysis and bundled interface assets work
  offline. Project files, revisions, archives and generated files live under
  the storage you use. Use OS access controls and review exports before
  sharing them. Live maps can disclose your IP address and the area in view
  to the tile provider. Package installation and update checks can also use
  the network. [Architecture and trust boundaries](docs/ARCHITECTURE.md#presentation-and-trust-boundaries)
- **Browser service and desktop app.** The browser service binds to loopback
  for one trusted local user. Local processes with access to the port or project
  files are inside its trust boundary. Network hosting and shared accounts are
  outside the supported configuration. The service checks the request host
  and browser origin metadata when present, uses a restrictive content policy,
  and bounds uploads and artifact reads. The desktop host starts a separate
  loopback process on an OS-assigned port and authenticates its WebView through
  a single-use handshake and session cookie. Privileged host requests use a
  separate per-launch credential. Project and revision checks guard applicable
  requests against stale selections.
  [HTTP contract](docs/AGENTS.md#operating-boundaries) ·
  [Desktop architecture](docs/ARCHITECTURE.md#desktop-host-boundary)
- **Research and Zotero.** Retained originals, excerpts and revision history
  can appear in backups and exports. Withdrawal preserves historical references.
  Preview eligible source removal with purge's dry run. Existing copies outside
  the archive must be managed separately. The optional Zotero bridge reads a
  selected library through Zotero's local API. Selected attachments can be
  retained in the project, and Lixity and Zotero backups cover different data.
  [Withdrawal and purge](docs/research/USAGE.md#withdrawal-vs-purge) ·
  [Zotero bridge](docs/research/USAGE.md#zotero-desktop-bridge)
- **Agreements.** Preview and download return the generated document without
  keeping a server-side copy or recipient registry. Store downloaded and
  signed copies privately. [Agreement generator](docs/USAGE.md#nda-agreements)
- **Audio.** Treat recordings, transcripts, voice references and speech plans
  as private project data. An explicitly configured remote speech provider can
  receive the text to render and, where supported, a voice reference or
  transcript. Keep provider keys in their configured environment variables.
  Install optional runtimes and model files from the documented sources.
  [Audio export and providers](docs/AUDIO.md#audio-export-and-external-providers) ·
  [Audio runtime setup](docs/INSTALLATION.md#speech-synthesis-setup)
- **MCP.** The included server offers read-only tools over local stdio.
  A connected client can receive manuscript and research excerpts and controls
  what it transmits or retains. [MCP contract](docs/AGENTS.md#model-context-protocol-mcp-server)

## Install and update

Use [the installation guide](https://lixity.de/guides/installation.html) for
the published Python package and current desktop distribution status. Desktop
previews have their own signing status. Check the build's source revision and
checksum and use the platform instructions before opening it. **Check for
Updates** reads the appropriate catalog. Installation is manual.
[Desktop update procedure](docs/INSTALLATION.md#update-a-desktop-test-build)

## Maintainer checks

Run the tests for the affected surface and follow the release qualification
procedure for the distribution you ship. Audit the Python runtime and optional
environments separately, and include vendored browser assets and desktop
dependencies where applicable. Review Pages artifacts and diagnostic output for
private data before publishing. The maintainer guide owns the commands,
the release gates and the disclosure procedure.
[Dependency checks](CONTRIBUTING.md#ci-and-test-environments) ·
[Security response](CONTRIBUTING.md#handling-security-reports)
