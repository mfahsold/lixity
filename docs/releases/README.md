# Lixity release notes

Use the [latest published GitHub release](https://github.com/mfahsold/lixity/releases/latest)
for downloads. The checkout reports its declared version in
[`src/lixity/_version.py`](https://github.com/mfahsold/lixity/blob/main/src/lixity/_version.py).
Match the desktop preview and its build receipt by source commit.

## One supported line: 0.x until the 4.0 gates pass

Lixity is not finished yet, so the supported line stays **0.x** (currently
v0.9.4). Within 0.x, a **minor** increment ships user-visible changes and a
**patch** increment ships fixes, documentation, and maintenance. Only the
latest 0.x release is the supported preview; older 0.x releases remain
available as downloads but are not maintained separately. Desktop preview
builds identify themselves by source commit and build receipt, not by a
second version line.

The 1.x through 3.x tags (v1.0.0 to v3.0.1) predate the current line and are
historical. They are **burned**: their numbers must not be reused, because
the tags, packages, and updater ordering already exist. Numbering gaps in
that history (for example no v1.1.0, v1.20.0, v1.21.0, or v0.7.8) are
historical accidents, not releases to backfill. The current line began with
[v0.3.0](v0.3.0.md), after [v3.0.1](legacy/v3.0.1.md); the reset marked the
product's maturity before public desktop previews.
[Changelog archive](https://github.com/mfahsold/lixity/blob/main/CHANGELOG-ARCHIVE.md)

The first stable line will be **4.0.0** — not 1.0.0, which is already a
historical tag. It is released only when every gate passes:

1. The task-based author study is complete and its findings reviewed.
2. Installer qualification passes on every supported platform: fresh
   install, upgrade, and rollback, with the sample opened in the installed
   app.
3. A reviewed migration path exists for existing projects, preserving
   retained sources, immutable revisions, and evidence links.
4. The supported-line policy above is restated for the 4.0 line (only the
   latest stable line is maintained).

Tooling enforces the numbering part of this policy: `release-prepare`
rejects 1.x–3.x versions outright and accepts a major >= 4 version only with
explicit stable-gates confirmation (`--stable-gates-confirmed`, or
`STABLE_GATES_CONFIRMED=1` with `make release-prepare`); the release source
preflight rejects burned lines as well. Product, JSON-response, and archive
schema numbers remain independent of the release version.
