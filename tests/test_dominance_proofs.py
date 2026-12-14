"""Compare the Lean dominance and one-cue sensitivity rules with the profile engine."""

import os
import shutil
import subprocess
from itertools import product
from pathlib import Path

import pytest

from lixity.style_profile import (
    ProfileThresholds,
    default_mix_sensitive,
    dominance_from_hits,
    mixed_tense,
)


def _cases():
    yield from product((0, 1, 2, 5), range(32), range(32))
    for n in (100, 2**53, 10**400):
        for p in range(3 * n - 3, 3 * n + 2):
            for a in (n, 2 * n):
                yield 1, p, a
                yield 1, a, p


def test_lean_dominance_and_sensitivity_agree_with_python():
    lean = os.environ.get("LEAN") or shutil.which("lean")
    if not lean:
        pytest.skip("Optional Lean 4 toolchain unavailable")
    path = Path(__file__).resolve().parents[1] / "proofs" / "Dominance.lean"
    out = subprocess.run(  # noqa: S603 - local compiler and the checked-in specification only.
        [lean, "--run", str(path)], text=True, capture_output=True, timeout=60, check=False,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    thresholds = ProfileThresholds()
    for (ceiling, p, a), row in zip(_cases(), out.stdout.splitlines(), strict=True):
        # Only the dominance ceiling varies. Mixture always uses the defaults.
        label = dominance_from_hits(p, a, ceiling)
        mixed = mixed_tense(p, a, thresholds)[0]
        if mixed:
            reduced = (p - 1, a) if p <= a else (p, a - 1)
            lost = not mixed_tense(*reduced, thresholds)[0]
            if p == a:
                assert lost == (not mixed_tense(p, a - 1, thresholds)[0])
        else:
            lost = False
        assert default_mix_sensitive(p, a) == lost, (p, a)
        assert row == f"{label} {mixed} {lost}".lower(), (ceiling, p, a)
