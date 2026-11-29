"""Shared traversal for public documentation maintenance.

Reserved local material is pruned before descent so documentation tools do not
read or rewrite it. Staging applies its own reviewed publication allowlist to
the paths returned here.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path

LOCAL_ONLY_DIRECTORIES = frozenset({"private", "confidential", "secrets"})


def is_public_document_path(relative: Path) -> bool:
    """Apply the case-insensitive local-only exclusions to a docs-relative path."""
    parts = tuple(part.casefold() for part in relative.parts)
    if not parts:
        return True
    name = parts[-1]
    return not (
        LOCAL_ONLY_DIRECTORIES.intersection(parts)
        or any(part.startswith("credentials") for part in parts)
        or name == "client_secret.json"
        or (name.startswith("client_secret_") and name.endswith(".json"))
    )


def iter_public_paths(source: Path) -> Iterator[Path]:
    """Yield non-excluded paths without descending into reserved directories."""
    if source.is_symlink():
        raise ValueError("Documentation source root must not be a symlink")
    if not source.is_dir():
        return

    def walk(directory: Path) -> Iterator[Path]:
        for path in sorted(directory.iterdir()):
            if not is_public_document_path(path.relative_to(source)):
                continue
            yield path
            if path.is_dir() and not path.is_symlink():
                yield from walk(path)

    yield from walk(source)


def iter_public_documents(source: Path, *, suffixes: Iterable[str] = ()) -> Iterator[Path]:
    """Yield public files, optionally restricted to case-insensitive suffixes."""
    accepted = frozenset(suffix.casefold() for suffix in suffixes)
    for path in iter_public_paths(source):
        if path.is_file() and not path.is_symlink() and (not accepted or path.suffix.casefold() in accepted):
            yield path
