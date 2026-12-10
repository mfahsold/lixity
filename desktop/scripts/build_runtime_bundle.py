#!/usr/bin/env python3
"""Build a relocatable, offline-capable Python 3.12 core runtime bundle for Lixity Desktop.

The core bundle contains only:
  - A relocatable python-build-standalone CPython 3.12 runtime
  - The verified Lixity wheel and its 3 runtime dependencies (pydantic, rich, orjson)

Optional OCR, linguistics (spaCy/Stanza) and speech-synthesis workers stay outside
the desktop core bundle in explicit user-managed runtimes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "desktop" / "runtime-manifest.json"
STRIP_STDLIB_DIRS = (
    "test",
    "tests",
    "idlelib",
    "tkinter",
    "turtledemo",
    "ensurepip",
    "lib2to3",
)
STRIP_SITE_PACKAGE_PREFIXES = (
    "pip",
    "setuptools",
    "wheel",
)
STRIP_LIB_GLOBS = (
    "pkgconfig",
    "tcl*",
    "tk*",
    "itcl*",
    "thread*",
    "libtcl*",
    "libtk*",
)
KEEP_POSIX_BIN_NAMES = ("python3.12",)


def host_target_triple() -> str:
    machine = platform.machine().lower()
    arch = "aarch64" if machine in ("arm64", "aarch64") else "x86_64"
    if sys.platform == "darwin":
        return f"{arch}-apple-darwin"
    if sys.platform.startswith("linux"):
        return f"{arch}-unknown-linux-gnu"
    if os.name == "nt":
        return f"{arch}-pc-windows-msvc"
    raise RuntimeError(f"Unsupported desktop host platform: {sys.platform} ({machine})")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_uv_python(series: str) -> Path:
    """Locate an already-installed uv managed python-build-standalone root."""
    uv_bin = shutil.which("uv")
    if uv_bin is None:
        raise RuntimeError("uv is not on PATH; pass --python-dir or --python-archive explicitly")
    res = subprocess.run(  # noqa: S603 - explicit uv command
        [uv_bin, "python", "find", "--managed-python", series],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError(
            f"No uv-managed Python {series} found; run `uv python install {series}` "
            "or pass --python-dir / --python-archive"
        )
    exe = Path(res.stdout.strip()).resolve()
    # Unix: <root>/bin/python3.12 -> <root>; Windows: <root>/python.exe -> <root>
    return exe.parent.parent if exe.parent.name == "bin" else exe.parent


def extract_verified_archive(archive: Path, dest: Path, expected_sha256: str | None) -> None:
    if expected_sha256:
        actual = sha256_file(archive)
        if actual.lower() != expected_sha256.lower():
            raise ValueError(
                f"SHA-256 mismatch for {archive.name}: expected {expected_sha256}, got {actual}"
            )
    dest.mkdir(parents=True, exist_ok=True)
    destination = dest.resolve()
    with tarfile.open(archive, "r:*") as tf:
        members = tf.getmembers()
        for member in members:
            if member.issym() or member.islnk():
                raise ValueError(f"Unsafe archive link member: {member.name}")
            if not (member.isfile() or member.isdir()):
                raise ValueError(f"Unsafe archive special member: {member.name}")
            member_path = (dest / member.name).resolve()
            if not member_path.is_relative_to(destination):
                raise ValueError(f"Unsafe archive member path: {member.name}")
        tf.extractall(dest, filter="data", members=members)


def copy_python_tree(source_root: Path, dest_python: Path) -> None:
    if dest_python.exists():
        shutil.rmtree(dest_python)
    shutil.copytree(source_root, dest_python, symlinks=True)


def _remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink(missing_ok=True)
    elif path.is_dir():
        shutil.rmtree(path)


def strip_runtime_bloat(python_root: Path, *, keep_exe_name: str = "python3.12") -> None:
    is_posix_layout = (python_root / "bin").is_dir() and not (python_root / "python.exe").is_file()
    lib_candidates = (
        list(python_root.glob("lib/python3.*")) if is_posix_layout else [python_root / "Lib"]
    )
    for lib_dir in lib_candidates:
        if not lib_dir.is_dir():
            continue
        for name in STRIP_STDLIB_DIRS:
            target = lib_dir / name
            if target.is_dir() and not target.is_symlink():
                shutil.rmtree(target)
        # Strip packaging/installer tools (pip includes Windows .exe launcher stubs).
        site_packages = lib_dir / "site-packages"
        if site_packages.is_dir():
            for prefix in STRIP_SITE_PACKAGE_PREFIXES:
                for entry in list(site_packages.glob(prefix)) + list(
                    site_packages.glob(f"{prefix}-*.dist-info")
                ):
                    _remove_path(entry)
        # Strip Tcl/Tk dynamic extension since tkinter is excluded.
        dynload = lib_dir / "lib-dynload"
        if dynload.is_dir():
            for tk_ext in list(dynload.glob("_tkinter*")):
                _remove_path(tk_ext)
        for cache_dir in list(lib_dir.rglob("__pycache__")):
            if cache_dir.is_dir() and not cache_dir.is_symlink():
                shutil.rmtree(cache_dir)

    # Remove unused POSIX Tcl/Tk libraries and pkgconfig metadata.
    # Guard strictly on POSIX layout so case-insensitive Windows NTFS never treats
    # python/Lib (the stdlib, including threading.py!) as python/lib.
    if is_posix_layout:
        lib_root = python_root / "lib"
        if lib_root.is_dir():
            for pattern in STRIP_LIB_GLOBS:
                for match in list(lib_root.glob(pattern)):
                    _remove_path(match)

        # Prune redundant POSIX bin symlinks (python, python3) and build-host scripts so
        # native bundlers (e.g. Tauri) do not dereference symlinks into duplicate copies.
        posix_bin = python_root / "bin"
        keep_names = {keep_exe_name, *KEEP_POSIX_BIN_NAMES}
        for entry in list(posix_bin.iterdir()):
            if entry.name not in keep_names:
                _remove_path(entry)
    else:
        # Remove pip/wheel script launchers and Tcl/Tk DLLs on Windows runtimes.
        win_scripts = python_root / "Scripts"
        if win_scripts.is_dir():
            for entry in list(win_scripts.iterdir()):
                if entry.name.lower().startswith(("pip", "wheel")):
                    _remove_path(entry)
        win_dlls = python_root / "DLLs"
        if win_dlls.is_dir():
            for pattern in ("_tkinter*", "tcl*.dll", "tk*.dll"):
                for match in list(win_dlls.glob(pattern)):
                    _remove_path(match)

    # Remove unused static libraries, Tcl assets and C headers not needed at runtime.
    for extra in ("include", "share", "tcl"):
        target = python_root / extra
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)


def bundled_python_exe(bundle_root: Path, relpath: str) -> Path:
    root = bundle_root.resolve()
    for relative in (
        relpath,
        "python/bin/python3.12",
        "python/bin/python3",
        "python/bin/python",
        "python/python.exe",
    ):
        candidate = bundle_root / relative
        try:
            resolved = candidate.resolve(strict=True)
        except (OSError, RuntimeError):
            continue
        if resolved.is_relative_to(root) and resolved.is_file():
            return candidate
    raise FileNotFoundError(f"Could not locate bundled Python executable under {bundle_root}")


def install_lixity_into_bundle(
    python_exe: Path,
    wheel: Path,
    *,
    find_links: Path | None,
    offline: bool,
) -> None:
    uv_bin = shutil.which("uv")
    if uv_bin is not None:
        cmd = [
            uv_bin,
            "pip",
            "install",
            "--python",
            str(python_exe),
            "--break-system-packages",
            "--reinstall-package",
            "lixity",
        ]
        if offline:
            cmd.append("--offline")
        if find_links is not None:
            cmd.extend(["--find-links", str(find_links)])
        cmd.append(str(wheel))
    else:
        cmd = [
            str(python_exe),
            "-m",
            "pip",
            "install",
            "--break-system-packages",
            "--no-warn-script-location",
            "--force-reinstall",
        ]
        if offline:
            cmd.append("--no-index")
        if find_links is not None:
            cmd.extend(["--find-links", str(find_links)])
        cmd.append(str(wheel))
    subprocess.run(cmd, check=True)  # noqa: S603 - explicit installer invocation


def directory_size_bytes(path: Path) -> int:
    total = 0
    for item in path.rglob("*"):
        if item.is_file() and not item.is_symlink():
            total += item.stat().st_size
    return total


def _release_checks() -> Any:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts import check_release

    return check_release


def find_default_wheel() -> Path:
    """Select the sole wheel only after validating the complete current dist set."""
    checks = _release_checks()
    version = checks.source_version(ROOT)
    dist = ROOT / "dist"
    expected_name = f"lixity-{version}-py3-none-any.whl"
    current = dist / expected_name
    if dist.is_symlink() or not dist.is_dir():
        raise FileNotFoundError("No wheel found in dist/; run `make build` first or pass --wheel")
    wheels = sorted(dist.glob("lixity-*-py3-none-any.whl"))
    if current.is_symlink() or (current.exists() and not current.is_file()):
        raise ValueError(f"current wheel must be a regular non-symlink artifact: {expected_name}")
    if not current.is_file():
        if wheels:
            raise ValueError(f"stale wheel artifacts in dist/: expected {expected_name}")
        raise FileNotFoundError("No wheel found in dist/; run `make build` first or pass --wheel")
    if len(wheels) != 1:
        raise ValueError("multiple wheel artifacts in dist/; retain exactly the current source-version wheel")
    checks.validate(ROOT, dist)
    checks.verify_checksums(dist, version)
    return current


def select_wheel(wheel: Path | None) -> Path:
    if wheel is None:
        return find_default_wheel()
    _release_checks().validate_wheel(ROOT, wheel)
    return wheel.resolve()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default=host_target_triple(), help="Target triple (default: current host)")
    parser.add_argument("--wheel", type=Path, default=None, help="Path to a verified current-source lixity wheel")
    parser.add_argument("--output", type=Path, default=None, help="Destination bundle directory")
    parser.add_argument("--python-dir", type=Path, default=None, help="Existing standalone Python root directory")
    parser.add_argument("--python-archive", type=Path, default=None, help="Standalone Python tar archive")
    parser.add_argument("--expected-sha256", default=None, help="Expected SHA-256 for --python-archive")
    parser.add_argument("--auto-uv", action="store_true", help="Copy uv's managed Python 3.12 standalone runtime")
    parser.add_argument("--find-links", type=Path, default=None, help="Optional local wheelhouse for offline installs")
    parser.add_argument("--offline", action="store_true", help="Forbid network access while installing dependencies")
    parser.add_argument("--no-strip", action="store_true", help="Keep stdlib tests/headers (larger bundle)")
    args = parser.parse_args(argv)

    from generate_third_party_notices import check_notices

    try:
        check_notices()
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    targets: dict[str, Any] = manifest["targets"]
    if args.target not in targets:
        raise SystemExit(f"Unsupported target triple: {args.target} (known: {', '.join(sorted(targets))})")
    target_spec = targets[args.target]

    try:
        wheel = select_wheel(args.wheel)
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    output = (args.output or (ROOT / "desktop" / "build" / "runtime" / args.target)).resolve()
    python_dest = output / "python"
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True, exist_ok=True)

    if args.python_archive is not None:
        expected = args.expected_sha256 or target_spec.get("archive_sha256")
        extract_verified_archive(args.python_archive.resolve(), output, expected)
    elif args.python_dir is not None:
        copy_python_tree(args.python_dir.resolve(), python_dest)
    elif args.auto_uv:
        source_root = discover_uv_python(manifest["python_series"])
        copy_python_tree(source_root, python_dest)
    else:
        raise SystemExit("Specify one of --python-archive, --python-dir, or --auto-uv")

    python_exe = bundled_python_exe(output, target_spec["python_relpath"])
    install_lixity_into_bundle(
        python_exe,
        wheel,
        find_links=args.find_links.resolve() if args.find_links else None,
        offline=args.offline,
    )
    if not args.no_strip:
        strip_runtime_bloat(output / "python", keep_exe_name=python_exe.resolve().name)

    # Record installed package versions and bundle metadata.
    inspect_cmd = [
        str(python_exe),
        "-I",
        "-c",
        (
            "import importlib.metadata as m, json, platform, sys; "
            "pkgs = sorted((d.metadata['Name'], d.version) for d in m.distributions()); "
            "print(json.dumps({'python': platform.python_version(), 'packages': dict(pkgs)}))"
        ),
    ]
    meta_proc = subprocess.run(inspect_cmd, capture_output=True, text=True, check=False)  # noqa: S603
    if meta_proc.returncode != 0:
        raise RuntimeError(
            f"Bundled Python metadata inspection failed (exit {meta_proc.returncode}):\n"
            f"stdout: {meta_proc.stdout}\nstderr: {meta_proc.stderr}"
        )
    runtime_meta = json.loads(meta_proc.stdout)
    size_bytes = directory_size_bytes(output)
    bundle_manifest = {
        "schema_version": "lixity-runtime-bundle/1",
        "target": args.target,
        "python_relpath": python_exe.relative_to(output).as_posix(),
        "python_version": runtime_meta["python"],
        "wheel": wheel.name,
        "wheel_sha256": sha256_file(wheel),
        "packages": runtime_meta["packages"],
        "uncompressed_bytes": size_bytes,
    }
    (output / "runtime-bundle-manifest.json").write_text(
        json.dumps(bundle_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"[OK] Built Lixity runtime bundle for {args.target} at {output} "
        f"({size_bytes / (1024 * 1024):.1f} MiB uncompressed, Python {runtime_meta['python']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
