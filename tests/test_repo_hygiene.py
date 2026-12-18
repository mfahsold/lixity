"""Public-repository hygiene: planning notes, local state and secrets stay out.

The repository is public. Local planning lives in ignored directories such as
``.planning/`` and ``.artifacts/``; this test fails when such content, obvious
credentials or machine-local paths become tracked anyway. It intentionally
contains no private project names, so the guard itself is publishable.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_PATHS = (
    ".planning/", ".artifacts/", ".worktrees/", ".superpowers/", ".opencode/",
    ".claude/", ".cursor/", ".codex/", ".agent/", ".remember/", ".local/",
    ".pytest-artifacts/", "exports/", "nda/", ".screenshots/",
    "playwright-report/", "test-results/", ".playwright-cli/",
    "outreach/", "logs/", "manuscripts/", "private/", "research/", "backup/", "backups/",
    "build/", "dist/", "dist-desktop/", "dist-verified/", ".release-candidate/",
    "desktop/build/", "desktop/target/", "desktop/src-tauri/gen/",
)
FORBIDDEN_SUFFIXES = (".key", ".pem", ".p8", ".p12", ".pfx", ".jks", ".keystore")
FORBIDDEN_NAMES = ("uv.lock", ".pypirc", ".netrc", ".npmrc", "nohup.out")
#: Process, database and editor leftovers that belong to a working copy only.
FORBIDDEN_STATE_ENDINGS = (".log", ".pid", ".sock", ".sqlite", ".sqlite3",
                           ".sqlite-wal", ".sqlite-shm", ".sqlite-journal",
                           ".sqlite3-wal", ".sqlite3-shm", ".sqlite3-journal",
                           ".db", ".db-wal", ".db-shm", ".db-journal",
                           ".swp", ".swo", ".orig", ".bak")
BINARY_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".webm", ".mp4", ".pdf",
                   ".woff2", ".whl", ".gz", ".tar", ".zip", ".so", ".dylib", ".bin")
SECRET_PATTERNS = (
    re.compile(r"hf_[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"glpat-[A-Za-z0-9_-]{20,}"),
)
#: Documented placeholders (``/home/demo``, ``/Users/you``, ``/Users/Shared``)
#: are allowed; any other machine-local home directory is not.
LOCAL_PATH_PATTERNS = (
    re.compile(r"/home/(?!demo\b)[A-Za-z0-9._-]+/"),
    re.compile(r"/Users/(?!you/|Shared/)[A-Za-z0-9._-]+/"),
)
#: Raw assistant serialization belongs to neither documentation nor product data.
TRANSCRIPT_PATTERNS = (re.compile(r"<\|(?:start|end|message)\|>"),)


def tracked_files() -> list[str]:
    git = shutil.which("git")
    assert git is not None, "git is required for the repository hygiene check"
    result = subprocess.run(  # noqa: S603 - resolved git executable
        [git, "ls-files"], cwd=ROOT, check=True, capture_output=True, text=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def test_no_planning_or_local_state_is_tracked() -> None:
    offenders = [name for name in tracked_files()
                 if name.startswith(FORBIDDEN_PATHS) or ".lixity" in Path(name).parts
                 or Path(name).name in FORBIDDEN_NAMES]
    assert offenders == [], f"Local planning or tool state must not be tracked: {offenders}"


def test_no_ignored_paths_are_tracked() -> None:
    git = shutil.which("git")
    assert git is not None
    result = subprocess.run(  # noqa: S603 - resolved git executable, repository-owned ignores only
        [git, "ls-files", "--cached", "--ignored", "--exclude-per-directory=.gitignore", "-z"],
        cwd=ROOT, check=True, capture_output=True,
    )
    count = result.stdout.count(b"\0")
    assert count == 0, f"{count} ignored paths are tracked. Review the tracked paths privately."


def test_ignore_rules_distinguish_local_outputs_from_source(tmp_path: Path) -> None:
    git = shutil.which("git")
    assert git is not None
    subprocess.run([git, "init", "--quiet", "--template="], cwd=tmp_path, check=True)  # noqa: S603
    shutil.copyfile(ROOT / ".gitignore", tmp_path / ".gitignore")
    ignored = (
        "dist-desktop/Lixity.dmg", "dist-verified/SHA256SUMS",
        ".release-candidate/release.cdx.json", ".pytest_cache_py310/v/cache/lastfailed",
        "logs/workspace.jsonl", "outreach/calendar.json", "samples/.lixity/cache.sqlite3",
        "venv3.12/bin/python", "venv/bin/python", "venv-dev/bin/python", "venv_test/bin/python",
        "blob-report/report.zip", "playwright/.cache/session", "scripts/editor/npm-debug.log.1",
        "cache.sqlite3-mj1234", "cache.db-mj1234", "cache.sqlite-mj1234",
        "cache.sqlite-journal", "cache.sqlite3-journal", "cache.db-journal",
        "scripts/editor/node_modules/package/index.js",
        "private/application.md", "docs/guides/private/notes.html",
        "docs/research/Confidential/agreement.pdf", "tests/confidential/fixture.py",
        "docs/guides/PRIVATE/draft.html", "docs/examples/ConFidential/notes.md",
        "docs/assets/SECRETS/scratch.png", "docs/research/Credentials-demo/notes.md",
        "docs/research/CLIENT_SECRET.JSON", "docs/research/Client_Secret_DEMO.JSON",
        "outreach/account.json", "manuscripts/example.md", "research/HEAD.json",
        "client_secret.json", "docs/research/client_secret_DEMO.json", "signing/AuthKey_DEMO.p8",
        ".envrc", ".env.production", ".env/bin/python", ".direnv/cache", "lixity.toml",
        "docs/._guide.md", "docs/#draft.md#", ".agents/skills/local-test/SKILL.md",
    )
    source = (
        "docs/guides/venvsetup/index.md", "docs/research/USAGE.md", "docs/examples/build/guide.md", "docs/examples/dist/guide.md",
        "desktop/Cargo.lock", "scripts/editor/package-lock.json", ".env.example", ".env.template",
        "samples/example/lixity.toml", "samples/example/manuscript.md",
        "src/lixity/research/models.py", "docs/guides/private-writing.html",
        "docs/examples/report.pdf", "docs/assets/demo.mp4", "tests/fixtures/workspace.zip",
        ".agents/skills/lixity", ".agents/skills/lixity-filmcraft",
    )
    result = subprocess.run(  # noqa: S603 - resolved git executable
        [git, "-c", "core.excludesFile=", "-c", "core.ignoreCase=false", "check-ignore", "--stdin"],
        input="\n".join((*ignored, *source)) + "\n", cwd=tmp_path,
        check=True, capture_output=True, text=True,
    )
    assert set(result.stdout.splitlines()) == set(ignored)


def test_no_process_or_editor_state_is_tracked() -> None:
    offenders = [name for name in tracked_files()
                 if Path(name).name.endswith(FORBIDDEN_STATE_ENDINGS)]
    assert offenders == [], f"Process or editor state must not be tracked: {offenders}"


def test_no_credentials_or_private_keys_are_tracked() -> None:
    offenders = []
    for name in tracked_files():
        path = Path(name)
        private_key = path.suffix in FORBIDDEN_SUFFIXES or path.name.startswith(("id_rsa", "id_ed25519", "id_ecdsa"))
        environment = path.name in (".env", ".envrc") or (
            path.name.startswith(".env.") and path.name not in (".env.example", ".env.template")
        )
        if private_key or environment:
            offenders.append(name)
    assert offenders == [], f"Credentials or private keys must not be tracked: {offenders}"


def test_tracked_text_files_carry_no_secrets_local_paths_or_transcripts() -> None:
    offenders = []
    for name in tracked_files():
        path = Path(name)
        if path.suffix in BINARY_SUFFIXES:
            continue
        try:
            text = (ROOT / name).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        patterns = (*SECRET_PATTERNS, *LOCAL_PATH_PATTERNS)
        if name.startswith("docs/") or name in ("README.md", "CONTRIBUTING.md", "AGENTS.md", "AGENT_PROFILE.md"):
            patterns += TRANSCRIPT_PATTERNS
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                offenders.append(f"{name}: {pattern.pattern}")
    assert offenders == [], f"Secrets, local paths or assistant transcripts found: {offenders}"
