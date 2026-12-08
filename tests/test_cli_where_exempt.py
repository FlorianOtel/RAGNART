"""
Tests for the configuration exemption of `ragnart where` (v0.4b, session S1).

`where` names the notebook the working directory is in. It never reads the configuration, so it must work
with neither --config nor RAGNART_CONFIG set. Every other command reads the configuration, so with neither
set it refuses cleanly (exit 128, a message naming the two ways to give a path) and reads no file.

The working directory is a tmp folder; no configuration file and no database is used.
"""

from __future__ import annotations

import pytest

from ragnart import cli


@pytest.fixture
def no_config(monkeypatch, tmp_path):
    """Run with neither RAGNART_CONFIG nor --config, from a folder that is not a notebook."""
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_where_works_with_neither_config_source(no_config, capsys):
    # Outside a notebook `where` exits 1 with its own message. It does not refuse for want of a configuration.
    code = cli.main(["where"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "not inside a ragnart project" in captured.err
    assert "configuration" not in captured.err


def test_where_takes_no_config_flag(no_config):
    # `where` is config-free by design, so it does not accept --config at all.
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["where", "--config", "anything.yaml"])

    assert exc.value.code == 2


@pytest.mark.parametrize("argv", [["status"], ["check-ignore", "somefile"], ["ls-files", "--ignored"]])
def test_other_commands_refuse_with_neither_config_source(no_config, capsys, argv):
    code = cli.main(argv)

    captured = capsys.readouterr()
    assert code == cli.EXIT_FATAL
    assert "--config PATH" in captured.err
    assert "RAGNART_CONFIG" in captured.err


@pytest.mark.parametrize(
    "argv",
    [
        ["check-ignore", "--config", "x.yaml"],
        ["ls-files", "--config", "x.yaml"],
        ["status", "--config", "x.yaml"],
        ["init", "name", "--dir", "somewhere", "--config", "x.yaml"],
        ["add", "file", "--config", "x.yaml"],
        ["commit", "--config", "x.yaml"],
    ],
)
def test_every_command_but_where_accepts_config(no_config, argv):
    # Each command except `where` takes --config, so the operator can name a file on the command line.
    args = cli.build_parser().parse_args(argv)

    assert args.config == "x.yaml"


def test_where_inside_a_notebook_with_no_configuration_names_the_host_as_none(no_config, monkeypatch, capsys):
    # Inside a notebook `where` still works with neither source: the host line says so, and the exit code is 0.
    from ragnart import config as config_module

    monkeypatch.setattr(config_module, "CONFIG_POINTER_PATH", str(no_config / "no-pointer"))
    root = no_config / "ACME-Q2"
    (root / ".ragnart" / "provenance").mkdir(parents=True)
    (root / "resources").mkdir()
    (root / ".ragnart" / "project.toml").write_text(
        'format = 1\nname = "ACME-Q2"\nid = "11111111-2222-3333-4444-555555555555"\ngrounding = "strict"\n',
        encoding="utf-8",
    )
    (root / ".ragnart" / "index.json").write_text(
        '{"format": 2, "registry": "home", "next": {"Resource": 1, "Collateral": 1}, "items": []}', encoding="utf-8",
    )
    monkeypatch.chdir(root / "resources")

    code = cli.main(["where"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_OK
    assert captured.out.splitlines() == [
        "notebook: ACME-Q2",
        f"folder: {root}",
        "index registry: home",
        "scope: name:ACME-Q2",
        "host registry: none (no configuration)",
        "grounding: strict",
    ]
