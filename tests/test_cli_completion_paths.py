"""Shell completion keeps real manuscript and project names intact."""

import shutil
import subprocess

import pytest

from lixity.cli import _completion_scripts


@pytest.mark.parametrize("words, expected", [
    (("analyze", "--project", "My"), {"My Novel"}),
    (("project-backup", "--output", "My"), {"My Novel"}),
    (("research", "search", "--project", "My"), {"My Novel"}),
    (("profile", "Draft"), {"Draft [1].md", "Draft 1.md"}),
    (("dashboard", "--output", "Draft"), {"Draft [1].md", "Draft 1.md"}),
])
def test_bash_completion_preserves_each_path_as_one_candidate(tmp_path, words, expected):
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("Bash is unavailable")

    (tmp_path / "My Novel").mkdir()
    (tmp_path / "Draft [1].md").touch()
    (tmp_path / "Draft 1.md").touch()
    script, _ = _completion_scripts()
    probe = '''
unset COMP_LINE
COMP_WORDS=(lixity "$@")
COMP_CWORD=$#
_lixity_complete
printf '%s\n' "${COMPREPLY[@]}"
'''
    result = subprocess.run(  # noqa: S603 - resolved Bash and synthetic test arguments
        [bash, "--noprofile", "--norc", "-s", "--", *words], input=script + probe,
        cwd=tmp_path, capture_output=True, text=True, check=True,
    )
    assert not result.stderr
    assert set(result.stdout.splitlines()) == expected
