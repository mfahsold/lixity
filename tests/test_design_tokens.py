"""Keep the shared design tokens the single colour source.

``src/lixity/ui/assets/design-tokens.css`` is the canonical foundation for the
bundled dashboards and the staged Pages. A surface that hard-codes a colour
drifts away from it silently, so this check records the remaining literals
explicitly: a new one fails until it is either replaced by a token or added
here with its reason.

The desktop shell reads the same file at compile time
(``desktop/src-tauri/src/window_chrome.rs`` via ``include_str!``), so the
tokens it looks up are checked here as well.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENS = ROOT / "src/lixity/ui/assets/design-tokens.css"
WINDOW_CHROME = ROOT / "desktop/src-tauri/src/window_chrome.rs"

# Surfaces that consume the shared tokens.
SURFACES = {
    "dashboard": ROOT / "src/lixity/ui/assets/dashboard.css",
    "reader": ROOT / "src/lixity/ui/assets/manuscript-reader.css",
    "site": ROOT / "docs/assets/site.css",
    "sandbox": ROOT / "docs/assets/sandbox.css",
}

# Remaining literals, reviewed 14 December 2026. Replace with a token when the
# semantic role is clear; keep the entry until then.
ALLOWED_LITERALS = {
    "dashboard": {},
    "reader": {},
    "site": {
        "#0d2338": "header ink shade",
        "#fff": "bare white fallback",
    },
    "sandbox": {},
}

LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}\b")

# Translucent composites (rgba() shadows and washes) stay surface-local and are
# deliberately out of scope: they blend with whatever is behind them and are
# not palette colours.


def _normalize(literal: str) -> str:
    return literal.lower()


def _literals(text: str) -> set[str]:
    return {_normalize(m) for m in LITERAL.findall(text)}


def _token_colours() -> set[str]:
    return _literals(TOKENS.read_text(encoding="utf-8"))


def test_surfaces_only_use_shared_token_colours() -> None:
    known = _token_colours()
    problems = []
    for name, path in SURFACES.items():
        allowed = {_normalize(k) for k in ALLOWED_LITERALS[name]}
        problems.extend(
            f"{name}: {literal} in {path.relative_to(ROOT)}"
            for literal in sorted(_literals(path.read_text(encoding="utf-8")) - known - allowed)
        )
    assert not problems, (
        "New colour literals outside design-tokens.css. Use a shared token, or "
        "add the literal to ALLOWED_LITERALS with its reason:\n" + "\n".join(problems)
    )


def test_allowed_literals_stay_current() -> None:
    """An allowlisted literal that disappeared must be removed from the list."""
    known = _token_colours()
    stale = []
    for name, path in SURFACES.items():
        present = _literals(path.read_text(encoding="utf-8"))
        for literal, reason in ALLOWED_LITERALS[name].items():
            if _normalize(literal) not in present or _normalize(literal) in known:
                stale.append(f"{name}: {literal} ({reason})")
    assert not stale, "Remove these ALLOWED_LITERALS entries:\n" + "\n".join(stale)


def test_desktop_shell_reads_existing_tokens() -> None:
    """The Rust shell looks up token names that the shared file defines."""
    source = WINDOW_CHROME.read_text(encoding="utf-8") + (
        ROOT / "desktop/src-tauri/src/design_tokens.rs"
    ).read_text(encoding="utf-8")
    # Production lookups only; the modules' own tests use deliberate misses.
    source = source.split("#[cfg(test)]", 1)[0]
    names = set(re.findall(r"\"(--[a-z0-9-]+)\"", source))
    assert names, "the desktop shell no longer looks up tokens by name"
    defined = set(re.findall(r"^\s*(--[a-z0-9-]+)\s*:", TOKENS.read_text(encoding="utf-8"), re.M))
    assert names <= defined, f"Tokens referenced from Rust but missing in design-tokens.css: {sorted(names - defined)}"
