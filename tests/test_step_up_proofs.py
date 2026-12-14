"""Compare the checked Lean step-up arithmetic with Python on binary inputs."""

import math
import os
import shutil
import subprocess
from itertools import product
from pathlib import Path

import pytest

from lixity.style_fingerprint import benjamini_hochberg, benjamini_yekutieli


def _families():
    for m, offset, level in product(range(17), range(5), range(17)):
        yield [((k + offset) // 3) / 64 for k in range(1, m + 1)], level / 64
    for p in (math.nextafter(0.05, 0.0), 0.05, math.nextafter(0.05, 1.0)):
        yield [p] * 43, 0.05
    for numerator in (5, 6, 7):
        yield [numerator / 64] * 3, 11 / 64


def test_lean_step_up_agrees_with_python():
    lean = os.environ.get("LEAN") or shutil.which("lean")
    if not lean:
        pytest.skip("Optional Lean 4 toolchain unavailable")
    path = Path(__file__).resolve().parents[1] / "proofs" / "StepUp.lean"
    out = subprocess.run(  # noqa: S603 - local compiler and the checked-in specification only.
        [lean, "--run", str(path)], text=True, capture_output=True, timeout=60, check=False,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    for (probabilities, q), line in zip(_families(), out.stdout.splitlines(), strict=True):
        cells = [(i, "asl", p) for i, p in enumerate(probabilities, 1)]
        for selector, size in zip((benjamini_hochberg, benjamini_yekutieli), line.split(), strict=True):
            expected = [(i, "asl") for i in range(1, int(size) + 1)]
            assert selector(cells[::-1], q) == expected, (selector.__name__, probabilities, q)
