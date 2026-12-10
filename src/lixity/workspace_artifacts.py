"""Stable export paths and archive rotation for manuscript builds."""

import os
import re
import shutil
import tempfile
from collections.abc import Iterable
from re import Pattern

TIMESTAMP_PATTERN = r"_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}(?:-\d{2}-\d{6}(?:_\d{6,})?)?"


def update_stable_link(link_path: str, source_file: str) -> bool:
    """Updates a stable symlink pointing to ``source_file``.

    Falls back to a real file copy if the filesystem does not support
    symlinks. The prepared link or copy replaces the stable path atomically;
    a failure leaves the previous stable artifact in place. Returns ``False``
    on filesystem failure and ``True`` on success.
    """
    try:
        if not os.path.isfile(source_file):
            return False
        directory = os.path.dirname(os.path.abspath(link_path))
        with tempfile.TemporaryDirectory(dir=directory, prefix=".lixity-link-") as staging:
            temp_path = os.path.join(staging, "artifact")
            target = os.path.relpath(os.path.abspath(source_file), directory)
            try:
                # The relative target is interpreted from the final directory.
                os.symlink(target, temp_path)
            except (OSError, NotImplementedError):
                shutil.copyfile(source_file, temp_path)
                with open(temp_path, "rb+") as staged:
                    os.fsync(staged.fileno())
            os.replace(temp_path, link_path)
        return True
    except OSError:
        return False


def archive_timestamped(
    export_dir: str,
    pattern: "str | Pattern[str]",
    keep_basenames: Iterable[str],
    archive_subdir: str = "archive",
) -> int:
    """Archives timestamped artefacts that are not listed in ``keep_basenames``.

    - Source symlinks and non-files are skipped (stable references remain).
    - Archive files with the same name are replaced atomically on the same
      filesystem. Failure preserves both the source and any existing target;
      cross-filesystem moves raise instead of falling back to a partial copy.
      Each move is independent; earlier successful moves are not rolled back.
    - Returns: number of archived files.
    """
    archive_dir = os.path.join(export_dir, archive_subdir)
    os.makedirs(archive_dir, exist_ok=True)

    compiled: Pattern[str] = re.compile(pattern) if isinstance(pattern, str) else pattern
    keep = set(keep_basenames)

    archived = 0
    with os.scandir(export_dir) as entries:
        for entry in sorted(entries, key=lambda item: item.name):
            if entry.name in keep or not compiled.match(entry.name):
                continue
            if entry.is_file(follow_symlinks=False):
                os.replace(entry.path, os.path.join(archive_dir, entry.name))
                archived += 1
    return archived


def prune_archive(
    archive_dir: str,
    keep_last: int = 10,
    timestamp_pattern: str = TIMESTAMP_PATTERN,
) -> int:
    """Trims an archive to the last ``keep_last`` versions per artefact family.

    The family results from the file name without timestamp (e.g. all
    ``Buch_taschenbuch_*.pdf``). Sorting is lexicographic – for
    minute and microsecond timestamps this corresponds to chronological order.
    Returns: number of deleted old versions.
    """
    if not os.path.isdir(archive_dir):
        return 0

    families: dict[str, list[str]] = {}
    with os.scandir(archive_dir) as entries:
        for entry in sorted(entries, key=lambda item: item.name):
            if entry.is_file(follow_symlinks=False):
                family = re.sub(timestamp_pattern, "", entry.name)
                families.setdefault(family, []).append(entry.name)

    removed = 0
    for versions in families.values():
        if len(versions) <= keep_last:
            continue
        for name in versions[: len(versions) - keep_last]:
            os.remove(os.path.join(archive_dir, name))
            removed += 1
    return removed
