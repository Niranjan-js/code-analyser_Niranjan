"""
Feature tests for CLICK-002: Reusable Command Configuration Presets.
Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
"""
from __future__ import annotations

import pytest

import click
from click.testing import CliRunner


@pytest.fixture(autouse=True)
def _reset_presets():
    try:
        from click.presets import Preset

        Preset.clear_registry()
    except ImportError:
        Preset = None
    yield
    if Preset is not None:
        Preset.clear_registry()


def test_preset_decorator_and_multi_command_reuse():
    @click.preset("auth")
    @click.option("--token", required=True, help="API auth token")
    @click.option("--endpoint", default="https://api.example.com", help="API endpoint")
    def _auth_options():
        pass

    assert callable(_auth_options)

    @click.command()
    @click.apply_preset("auth")
    def push(token, endpoint):
        click.echo(f"push:{token}@{endpoint}")

    @click.command()
    @click.apply_preset("auth")
    def pull(token, endpoint):
        click.echo(f"pull:{token}@{endpoint}")

    runner = CliRunner()
    r1 = runner.invoke(push, ["--token", "t1"])
    assert r1.exit_code == 0, r1.output
    assert r1.output.strip() == "push:t1@https://api.example.com"

    r2 = runner.invoke(pull, ["--token", "t2", "--endpoint", "https://custom.local"])
    assert r2.exit_code == 0, r2.output
    assert r2.output.strip() == "pull:t2@https://custom.local"


def test_preset_options_appear_in_help_and_direct_apply():
    from click.presets import apply_preset, preset

    @preset("logging")
    @click.option("--verbose", is_flag=True, help="Enable verbose logging")
    def _log_opts():
        pass

    @click.command()
    def status(verbose):
        click.echo(f"verbose={verbose}")

    apply_preset(status, "logging")

    runner = CliRunner()
    help_res = runner.invoke(status, ["--help"])
    assert help_res.exit_code == 0
    assert "--verbose" in help_res.output
    assert "Enable verbose logging" in help_res.output

    run_res = runner.invoke(status, ["--verbose"])
    assert run_res.exit_code == 0, run_res.output
    assert run_res.output.strip() == "verbose=True"


def test_preset_conflict_on_duplicate_apply_and_name():
    from click.presets import Preset, PresetConflictError

    @click.preset("auth")
    @click.option("--token", default="x")
    def _stub():
        pass

    with pytest.raises(PresetConflictError):
        Preset("auth")

    with pytest.raises(PresetConflictError):
        @click.command()
        @click.apply_preset("auth")
        @click.apply_preset("auth")
        def dup_cmd(token):
            pass

    with pytest.raises(KeyError):
        Preset.get("nonexistent")
