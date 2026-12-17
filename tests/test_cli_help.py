"""Help is complete, readable and safe without a project or running services."""
from __future__ import annotations

import socket
import subprocess

import pytest

from lixity.cli import _COMMANDS, main


def test_top_level_help_groups_every_registered_command(capsys):
    with pytest.raises(SystemExit) as stopped:
        main(["--help"])
    assert stopped.value.code == 0
    result = capsys.readouterr()
    assert not result.err
    for heading in ("Projects and local app", "Manuscript analysis", "Reports and sharing", "Audio", "Setup and automation"):
        assert heading + ":" in result.out
    for command, _ in _COMMANDS:
        assert command in result.out
    assert "COMMAND --help" in result.out
    assert "README.md" in result.out


@pytest.mark.parametrize("command", [name for name, _ in _COMMANDS])
def test_command_help_needs_no_project_network_or_process(command, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LIXITY_DIR", str(tmp_path / "missing-project"))
    monkeypatch.setenv("LIXITY_PORT", "invalid")

    def forbidden(*args, **kwargs):
        raise AssertionError("Help must not start a process or contact a service")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    with pytest.raises(SystemExit) as stopped:
        main([command, "--help"])
    assert stopped.value.code == 0
    result = capsys.readouterr()
    assert not result.err
    assert "usage: lixity " + command in result.out
    assert "https://lixity.de/" in result.out
    assert list(tmp_path.iterdir()) == []


def test_every_published_example_parses_without_dispatch():
    import shlex

    from lixity.cli import _build_parser
    from lixity.cli_help import COMMAND_HELP

    parser = _build_parser()
    assert set(COMMAND_HELP) == {name for name, _ in _COMMANDS}
    for _, _, examples in COMMAND_HELP.values():
        for example in examples:
            arguments = shlex.split(example)
            assert arguments.pop(0) == "lixity"
            parser.parse_args(arguments)


def test_service_project_positional_parses_before_and_after_options():
    from lixity.cli import _build_parser, _normalize_service_argv

    parser = _build_parser()
    for argv in (
        ["service", "restart", "--port", "8765", "--json", "novel-project"],
        ["service", "restart", "novel-project", "--port", "8765", "--json"],
        ["service", "start", "--json", "--language", "de", "novel-project"],
    ):
        args = parser.parse_args(_normalize_service_argv(list(argv)))
        assert args.command == "service"
        assert args.project == "novel-project"
        assert args.json is True
    # Other commands and option values are left untouched.
    assert _normalize_service_argv(["service", "status", "--json"]) == ["service", "status", "--json"]
    assert _normalize_service_argv(["analyze", "--json", "x.md"]) == ["analyze", "--json", "x.md"]


def test_help_presentation_preserves_exclusive_audio_exports(capsys):
    from lixity.cli import _build_parser

    with pytest.raises(SystemExit) as stopped:
        _build_parser().parse_args(["read-aloud", "--ssml", "--timeline"])
    assert stopped.value.code == 2
    assert "not allowed with argument" in capsys.readouterr().err


def test_shared_manuscript_options_survive_command_specific_registration():
    from lixity.cli import _build_parser

    full = _build_parser()
    for name in ("analyze", "profile", "excerpt", "dialogue", "pacing", "showing", "style", "pdf"):
        argv = [name, "draft.md", "--language", "de"]
        if name != "pdf":
            argv.append("--json")
        if name == "excerpt":
            argv.extend(["--paragraph", "1"])
        for parser in (full, _build_parser(name)):
            args = parser.parse_args(argv)
            assert args.file == "draft.md"
            assert args.language == "de"
            assert args.json is (name != "pdf")
